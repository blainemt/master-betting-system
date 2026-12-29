#!/usr/bin/env python3
"""FBQ-571: High-Frequency T-90m to T-5m Lineup-Lock & Scratch Repricing Latency
on Kalshi Orderbooks vs Stale Pre-Tip Quotes.

Research only. Read-only SQLite on data/odds_hist.db (URI mode=ro).
Zero live wiring, bets, APIs or secrets. Local Python + NumPy + DuckDB compute.

CoS-064 guardrails:
  (1) zero translated_main_fair (fair == ask) rows used; real-vig consensus
      close probabilities and real Kalshi asks only.
  (2) ET slate_date from UTC timestamps (America/New_York), Nov 28-29 excluded,
      full 15+ ET-date / 23k+ leg Dec-2026 F3 quote_time_log + results.jsonl gate.
  (3) maker ROI uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
      with strict min ask <= L fill rule and maker adverse selection priced.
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
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

T0 = time.time()
STUDY = "FBQ-571"
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq571_env_sub15m_lineup_lock_kalshi_repricing_latency"
SCRIPT = os.path.join(HERE, STEM + ".py")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER_MD = os.path.join(HERE, "MASTER_FINDINGS.md")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
ODDS_DB = os.path.join(ROOT, "data", "odds_hist.db")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
VERIFY = os.path.join(HERE, "verify_study_evidence.py")
FBQ137_CSV = os.path.join(HERE, "fbq137_book_time_to_tip_calibration_consensus_export.csv")
FS_NBA = os.path.join(HERE, "fs_nba_base.parquet")
FS_NHL = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
FS_NFL = os.path.join(HERE, "fs_nfl_contracts_features.parquet")
FS_NFL_DS = os.path.join(HERE, "fs_nfl_dataset.parquet")
FS_PARLAY_LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
TMP_PREDS = os.path.join(HERE, "_fbq571_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq571_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq571_tmp_claim.json")

ET = ZoneInfo("America/New_York")
SEED = 571
B = 2000
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_ET_DATES = 15
MIN_LEGS = 23000
BAD_MMDD = ("11-28", "11-29")
MIN_FORMAL_N = 20

TARGET_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
                 "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
NBA_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"]
NHL_SERIES = ["KXNHLPTS"]
F3_GROUPS = ["ALL", "NBA", "NCAAB", "NHL"]
F3_STAR_ARMS = ["SAME_1", "OPP_1", "SAME_2", "OPP_2"]
F3_QUOTE_ARMS = ["MODEL_EDGE_3", "MODEL_EDGE_5", "MODEL_EDGE_8"]
F3_ALL_ARMS = F3_STAR_ARMS + F3_QUOTE_ARMS
HIST_GROUPS = ["ALL", "NBA", "NHL", "NFL"]
HIST_ARMS = ["ALL", "CORE_BAND", "LINEUP_LOCK", "LINEUP_SHOCK"]
HIST_MODELS = ["M_CLOSE", "M_LINEUP", "M_LATENCY", "M_FULL", "M_T2735U"]
HIST_FEAT_BASE = ["logit_pmkt", "f_lock", "f_shock", "f_usage", "f_prior_sd",
                  "f_steam", "f_move", "f_span", "has_steam"]
HIST_FEATS = {
    "M_CLOSE": ["logit_pmkt"],
    "M_LINEUP": ["logit_pmkt", "f_lock", "f_shock", "f_usage", "f_prior_sd"],
    "M_LATENCY": ["logit_pmkt", "f_steam", "f_move", "f_span", "has_steam"],
    "M_FULL": HIST_FEAT_BASE,
    "M_T2735U": HIST_FEAT_BASE + ["logit_x_shock", "logit_x_steam", "shock_x_usage",
                                  "steam_x_span", "lock_x_logit", "shock_x_steam"],
}
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]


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
    if o is pd.NA:
        return None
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
    s = str(s).lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def to_et_date(series):
    ts = pd.to_datetime(series, utc=True, errors="coerce")
    return ts.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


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
        return dict(mean=float(v.mean()), ci95=[None, None], p=1.0,
                    n=int(len(v)), n_clusters=int(C))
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
    qg, qd = bh_adjust(pg), bh_adjust(pdt)
    hg, hd = holm_adjust(pg), holm_adjust(pdt)
    for i, t in enumerate(TESTS):
        t["q_gid"] = safe(qg[i], 8)
        t["q_date"] = safe(qd[i], 8)
        t["holm_gid"] = safe(hg[i], 8)
        t["holm_date"] = safe(hd[i], 8)


def metric_arrays(y, p_mkt, p_mod, metric):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mkt, float), 1e-6, 1.0 - 1e-6)
    pd_ = np.clip(np.asarray(p_mod, float), 1e-6, 1.0 - 1e-6)
    if metric == "dBrier":
        return (pm - y) ** 2 - (pd_ - y) ** 2
    ll_m = -(y * np.log(pm) + (1.0 - y) * np.log(1.0 - pm))
    ll_d = -(y * np.log(pd_) + (1.0 - y) * np.log(1.0 - pd_))
    return ll_m - ll_d


# ---------------------------------------------------------------------------
# guards / audits
# ---------------------------------------------------------------------------
def guard_no_overwrite():
    out = {"targets": {}, "ok": True}
    for p in (SCRIPT, OUT_JSON, OUT_MD):
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                           cwd=ROOT, capture_output=True, text=True)
        tracked = (r.returncode == 0)
        out["targets"][rel] = {"git_tracked": tracked,
                               "exists": os.path.exists(p)}
        if tracked:
            out["ok"] = False
    return out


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
            "SELECT price_source, count(*) AS n FROM read_parquet('"
            + FS_PARLAY_LEGS + "') GROUP BY 1").fetchdf()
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
    df = df.dropna(subset=["ticker"]).drop_duplicates("ticker", keep="last")
    dates = pd.to_datetime(df["ts"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["res_date_et"] = dates
    return df[["ticker", "y_yes", "res_date_et"]], len(rows), int(df["y_yes"].notna().sum())


def audit_f3_coverage(results_df, res_rows, res_settled):
    con = duckdb.connect()
    con.execute("SET threads=4")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    q = f"""
    WITH f AS (
      SELECT ticker, series, game_key,
             strftime(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE series IN ({ph}) AND pregame AND ask_valid
        AND side IN ('yes','no')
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
    res_dates = sorted(d for d in results_df["res_date_et"].dropna().unique()
                       if str(d).startswith("2026-12"))
    out = {
        "quote_time_log_valids_tickers": int(tick["ticker"].nunique()),
        "quote_time_log_et_dates": int(tick["slate_date"].nunique()),
        "quote_time_log_date_min": str(tick["slate_date"].min()),
        "quote_time_log_date_max": str(tick["slate_date"].max()),
        "settled_tickers": int(settled["ticker"].nunique()),
        "settled_et_dates": int(settled["slate_date"].nunique()),
        "settled_series_rows": {str(k): int(v) for k, v in
                                settled.groupby("series")["ticker"].nunique().items()},
        "results_rows": int(res_rows),
        "results_settled": int(res_settled),
        "results_dec_et_dates": int(len(res_dates)),
        "min_dates_required": MIN_ET_DATES,
        "min_legs_required": MIN_LEGS,
        "nov28_29_excluded": True,
        "gate_pass": bool(int(settled["slate_date"].nunique()) >= MIN_ET_DATES and
                          int(tick["ticker"].nunique()) >= MIN_LEGS and
                          int(settled["ticker"].nunique()) >= MIN_LEGS),
    }
    log(f"F3 audit: valids={out['quote_time_log_valids_tickers']:,} "
        f"dates={out['quote_time_log_et_dates']} settled={out['settled_tickers']:,} "
        f"settled_dates={out['settled_et_dates']} gate={out['gate_pass']}")
    return out


# ---------------------------------------------------------------------------
# DNP exclusion (box scores, UTC -> ET slate_date)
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


# ---------------------------------------------------------------------------
# F3 panel: T-90m..T-5m Kalshi quote trajectories + star-leg jump lag
# ---------------------------------------------------------------------------
def fetch_f3_quotes_and_close():
    con = duckdb.connect()
    con.execute("SET threads=4")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    base_where = f"""
      pregame AND ask_valid AND side IN ('yes','no') AND series IN ({ph})
      AND bid IS NOT NULL AND ask IS NOT NULL AND bid>0 AND ask>0 AND ask<1
      AND (ask-bid)>=0 AND (ask-bid)<=0.050001
      AND minutes_to_tip > 0 AND game_start_utc IS NOT NULL
      AND strftime(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') >= '2026-12-01'
      AND strftime(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') < '2027-01-01'
      AND strftime(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') NOT IN ('2026-11-28','2026-11-29')
    """
    q = f"""
    SELECT ticker, side, any_value(series) AS series, any_value(game_key) AS gid,
           any_value(game_start_utc) AS game_start_utc,
           any_value(game_date_pt) AS game_date_pt,
           snapshot_id, any_value(snapshot_ts_utc) AS ts,
           any_value(minutes_to_tip) AS mtt, any_value(player) AS player,
           any_value(line) AS line,
           avg(bid) AS bid, avg(ask) AS ask, avg(mid) AS mid,
           avg(volume) AS vol, avg(open_interest) AS oi,
           any_value(model_p) AS model_p, any_value(injury_status) AS injury_status
    FROM read_parquet('{QTL_GLOB}', union_by_name=true)
    WHERE {base_where}
      AND minutes_to_tip BETWEEN 5 AND 90
    GROUP BY ticker, side, snapshot_id
    """
    df = con.execute(q).fetchdf()
    log(f"F3 T-90..T-5 valid quote rows={len(df):,} tickers={df['ticker'].nunique():,}")
    qc = f"""
    SELECT ticker, side, series, game_key AS gid,
           bid AS bid_close, ask AS ask_close, ((bid+ask)/2.0) AS mid_close,
           minutes_to_tip AS mtt_close, snapshot_ts_utc AS ts_close
    FROM read_parquet('{QTL_GLOB}', union_by_name=true)
    WHERE {base_where}
      AND minutes_to_tip BETWEEN 5 AND 720
    QUALIFY row_number() OVER (PARTITION BY ticker, side
            ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) = 1
    """
    close = con.execute(qc).fetchdf().drop_duplicates(["ticker", "side"])
    con.close()
    for c in ["bid", "ask", "mid", "mtt", "vol", "oi"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[np.isfinite(df["bid"]) & np.isfinite(df["ask"]) & np.isfinite(df["mtt"])].copy()
    df["ts"] = pd.to_datetime(df["ts"], utc=True, errors="coerce")
    df["t_num"] = df["ts"].astype("int64")
    df["slate_date"] = pd.to_datetime(df["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["spread"] = df["ask"] - df["bid"]
    df = df[(df["mtt"] >= 5.0) & (df["mtt"] <= 90.0)].copy()
    for c in ["bid_close", "ask_close", "mid_close", "mtt_close"]:
        if c in close.columns:
            close[c] = pd.to_numeric(close[c], errors="coerce")
    close["ts_close"] = pd.to_datetime(close["ts_close"], utc=True, errors="coerce")
    return df, close


def attach_results_and_dnp(df, results_df, dnp_nba, dnp_nhl):
    d = df.merge(results_df[["ticker", "y_yes"]], on="ticker", how="left")
    d["y"] = np.where(d["side"].astype(str) == "yes", d["y_yes"], 1.0 - d["y_yes"])
    d["pk"] = d["player"].map(norm_name)
    is_nba_prop = d["series"].isin(NBA_SERIES)
    is_nhl_prop = d["series"].isin(NHL_SERIES)
    keys = list(zip(d["pk"], d["slate_date"]))
    d["is_dnp"] = ((is_nba_prop & np.asarray([k in dnp_nba for k in keys])) |
                   (is_nhl_prop & np.asarray([k in dnp_nhl for k in keys])))
    return d


def build_f3_signals(f3q, close, results_df):
    """Build unique star-jump lag signal opportunities per ticker-side and arm."""
    dnp_nba, dnp_nhl = parse_nba_dnp(), parse_nhl_dnp()
    log(f"DNP exclusion sets: nba={len(dnp_nba)} nhl={len(dnp_nhl)}")
    both = attach_results_and_dnp(f3q, results_df, dnp_nba, dnp_nhl)
    both = both.merge(close[["ticker", "side", "mid_close", "ask_close", "bid_close", "mtt_close"]],
                      on=["ticker", "side"], how="left")
    yes = both[both["side"] == "yes"].copy()
    yes = yes.sort_values(["ticker", "mtt"], ascending=[True, False]).reset_index(drop=True)
    yes["snap_key"] = yes["snapshot_id"].astype(str)
    g = yes.groupby("ticker", sort=False)
    yes["prev_mid"] = g["mid"].shift(1)
    yes["prev_t"] = g["t_num"].shift(1)
    yes["prev_mtt"] = g["mtt"].shift(1)
    yes["prev_snap"] = g["snap_key"].shift(1)
    yes["jump"] = yes["mid"] - yes["prev_mid"]
    yes["jump_gap_min"] = yes["prev_mtt"] - yes["mtt"]
    jumps = yes[np.isfinite(yes["jump"]) & (np.abs(yes["jump"]) >= 0.05)].copy()
    star_dates = sorted(jumps["slate_date"].dropna().unique().tolist())
    # propagate each star jump to other tickers in same game at snapshots >= jump snapshot
    jj = jumps[["gid", "snap_key", "mtt", "ticker", "jump", "slate_date"]].rename(columns={
        "ticker": "star_ticker", "snap_key": "star_snap", "mtt": "star_mtt",
        "jump": "star_jump", "slate_date": "star_date"})
    m = yes.merge(jj, on="gid", how="inner")
    m = m[(m["ticker"] != m["star_ticker"]) & (m["snap_key"] >= m["star_snap"]) &
          m["prev_snap"].notna() & (m["prev_snap"] <= m["star_snap"])].copy()
    # target own move in yes terms from its previous snapshot to current snapshot
    m["own_yes_move"] = m["mid"] - m["prev_mid"]
    # attach both-side quote for target at this snapshot_id
    both_small = both[["ticker", "side", "snapshot_id", "bid", "ask", "mid", "spread",
                       "model_p", "player", "line", "y", "is_dnp", "slate_date", "gid",
                       "series", "mtt", "t_num", "ts", "mid_close", "ask_close",
                       "bid_close", "mtt_close"]]
    m_yes = m[["ticker", "snapshot_id", "gid", "series", "game_start_utc", "slate_date",
               "mtt", "t_num", "ts", "player", "line", "own_yes_move", "star_ticker",
               "star_jump", "star_mtt", "star_date", "prev_mid", "prev_mtt",
               "jump_gap_min", "mid_close", "ask_close", "bid_close", "mtt_close"]].copy()

    out_frames = []
    stats = {}
    for arm, sign in [("SAME", 1.0), ("OPP", -1.0)]:
        # side: yes if sign*star_jump > 0 else no
        side = np.where(sign * m_yes["star_jump"].to_numpy(float) > 0, "yes", "no")
        r = m_yes.copy()
        r["side"] = side
        r = r.merge(both_small, on=["ticker", "side", "snapshot_id"], how="inner",
                    suffixes=("", "_q"))
        # chosen-side close quote (m_yes close was YES orientation only)
        for c in ["mid_close", "ask_close", "bid_close", "mtt_close"]:
            if (c + "_q") in r.columns:
                r[c] = r[c + "_q"]
        # side-oriented own move and expected move magnitude
        r["side_sign"] = np.where(r["side"] == "yes", 1.0, -1.0)
        r["own_side_move"] = r["side_sign"] * r["own_yes_move"]
        r["expected_move"] = np.abs(r["star_jump"])
        r["stale_gap"] = r["expected_move"] - r["own_side_move"]
        r["gap_from_star_min"] = (pd.to_numeric(r["mtt"], errors="coerce") -
                                   pd.to_numeric(r["star_mtt"], errors="coerce")).abs()
        r["edge_model"] = pd.to_numeric(r["model_p"], errors="coerce") - pd.to_numeric(r["ask"], errors="coerce")
        r["side_yes"] = (r["side"] == "yes").astype(float)
        for th, label in [(0.01, "1"), (0.02, "2")]:
            s = r[(np.isfinite(r["stale_gap"]) & (r["stale_gap"] >= th) &
                   r["ask"].notna() & r["y"].notna() & (~r["is_dnp"]))].copy()
            s = s.sort_values(["ticker", "side", "mtt"], ascending=[True, True, False])
            s = s.drop_duplicates(["ticker", "side"], keep="first")
            s["arm"] = f"{arm}_{label}"
            out_frames.append(s)
            stats[f"{arm}_{label}"] = {
                "n_rows": int(len(s)), "n_dates": int(s["slate_date"].nunique()),
                "n_games": int(s["gid"].nunique()), "n_tickers": int(s["ticker"].nunique()),
            }
            log(f"F3 arm {arm}_{label}: n={len(s):,} dates={s['slate_date'].nunique()} "
                f"games={s['gid'].nunique()}")
    sig = pd.concat(out_frames, ignore_index=True) if out_frames else pd.DataFrame()

    # quote-time supplementary model-edge arms (nearest T-45 snapshot per ticker-side)
    tgt = both[np.isfinite(both["y"]) & (~both["is_dnp"]) & both["model_p"].notna()].copy()
    tgt["dist45"] = (tgt["mtt"] - 45.0).abs()
    tgt = tgt.sort_values(["ticker", "side", "dist45", "mtt"], ascending=[True, True, True, False])
    tgt = tgt.drop_duplicates(["ticker", "side"], keep="first").copy()
    tgt["own_side_move"] = 0.0
    tgt["expected_move"] = 0.0
    tgt["stale_gap"] = 0.0
    tgt["gap_from_star_min"] = 0.0
    tgt["edge_model"] = pd.to_numeric(tgt["model_p"], errors="coerce") - pd.to_numeric(tgt["ask"], errors="coerce")
    tgt["side_yes"] = (tgt["side"] == "yes").astype(float)
    for th, label in [(0.03, "MODEL_EDGE_3"), (0.05, "MODEL_EDGE_5"), (0.08, "MODEL_EDGE_8")]:
        s = tgt[tgt["edge_model"] >= th].copy()
        s["arm"] = label
        out_frames.append(s)
        stats[label] = {"n_rows": int(len(s)), "n_dates": int(s["slate_date"].nunique()),
                        "n_games": int(s["gid"].nunique()), "n_tickers": int(s["ticker"].nunique())}
        log(f"F3 arm {label}: n={len(s):,} dates={s['slate_date'].nunique()} "
            f"games={s['gid'].nunique()}")
    if out_frames:
        sig = pd.concat(out_frames, ignore_index=True)
    stats["star_dates"] = star_dates
    stats["n_star_jumps"] = int(len(jumps))
    stats["n_star_games"] = int(jumps["gid"].nunique())
    stats["cadence_min_median"] = safe(yes["jump_gap_min"].median()) if len(yes) else None
    stats["n_target_tickers"] = int(both["ticker"].nunique())
    stats["n_target_dates"] = int(both["slate_date"].nunique())
    stats["dnp_excluded_rows"] = int(both["is_dnp"].sum())
    stats["close_matched_rows"] = int(both["mid_close"].notna().sum())

    # descriptive repricing response at next snapshot after star jump
    nxt = []
    for gid, grp in yes.groupby("gid", sort=False):
        snap_meta = grp.groupby("snap_key").agg(mtt=("mtt", "median")).reset_index()
        snap_meta = snap_meta.sort_values("mtt", ascending=False)  # earliest first
        snaps = snap_meta["snap_key"].tolist()
        by_s = {sk: sub for sk, sub in grp.groupby("snap_key")}
        mtt_by_s = dict(zip(snap_meta["snap_key"], snap_meta["mtt"]))
        for si, s0 in enumerate(snaps):
            jrows = jumps[(jumps["gid"] == gid) & (jumps["snap_key"] == s0)]
            if len(jrows) == 0:
                continue
            st = jrows.iloc[0]
            for s1 in snaps[si + 1:]:
                other = by_s[s1]
                other = other[other["ticker"] != st["ticker"]]
                if len(other) == 0:
                    continue
                base = by_s[s0].set_index("ticker")["mid"]
                cur = other.set_index("ticker")["mid"]
                common = base.index.intersection(cur.index)
                if len(common) == 0:
                    continue
                dlt = (cur.loc[common] - base.loc[common]).to_numpy(float)
                sj = float(st["jump"])
                same_resp = np.sign(sj) * dlt
                nxt.append({
                    "dt_min": float(mtt_by_s[s0] - mtt_by_s[s1]),
                    "n_other": len(common),
                    "same_pos_frac": float(np.mean(same_resp > 0.01)),
                    "same_neg_frac": float(np.mean(same_resp < -0.01)),
                    "same_abs_med": float(np.median(np.abs(same_resp))),
                    "same_resp_2c_frac": float(np.mean(same_resp >= 0.02)),
                })
                break
    if nxt:
        nx = pd.DataFrame(nxt)
        stats["next_snapshot_response"] = {
            "n_events": int(len(nx)), "median_dt_min": safe(nx["dt_min"].median()),
            "mean_same_pos_frac": safe(nx["same_pos_frac"].mean()),
            "mean_same_neg_frac": safe(nx["same_neg_frac"].mean()),
            "mean_same_abs_med": safe(nx["same_abs_med"].mean()),
            "mean_same_resp_2c_frac": safe(nx["same_resp_2c_frac"].mean()),
        }
    else:
        stats["next_snapshot_response"] = {"n_events": 0}
    return sig, stats


# ---------------------------------------------------------------------------
# historical F1/F2 panel (real-vig consensus close B1_market_close)
# ---------------------------------------------------------------------------
def load_steam137():
    try:
        d = pd.read_csv(FBQ137_CSV, usecols=[
            "sport", "season", "event_id", "pkey", "market", "line_r", "bucket",
            "p", "n_books", "date", "gid", "outcome"])
    except Exception as e:
        log(f"fbq137 load error: {e}")
        return pd.DataFrame(columns=["sport", "season", "event_id", "pkey", "market",
                                     "line_r", "steam137", "has_steam"])
    d = d[d["bucket"].isin(["early", "late"])].copy()
    d["line_r"] = pd.to_numeric(d["line_r"], errors="coerce").round(3)
    d["p"] = pd.to_numeric(d["p"], errors="coerce")
    e = d[d["bucket"] == "early"].drop_duplicates(
        ["sport", "season", "event_id", "pkey", "market", "line_r"], keep="last")
    l = d[d["bucket"] == "late"].drop_duplicates(
        ["sport", "season", "event_id", "pkey", "market", "line_r"], keep="last")
    m = e[["sport", "season", "event_id", "pkey", "market", "line_r", "p"]].rename(
        columns={"p": "p_early137"}).merge(
        l[["sport", "season", "event_id", "pkey", "market", "line_r", "p"]].rename(
            columns={"p": "p_late137"}),
        on=["sport", "season", "event_id", "pkey", "market", "line_r"], how="inner")
    m["steam137"] = m["p_late137"] - m["p_early137"]
    m["has_steam"] = 1.0
    return m[["sport", "season", "event_id", "pkey", "market", "line_r", "steam137", "has_steam"]]


def build_hist_nba(steam137):
    cols = ["event_id", "gid", "date_et", "season", "market", "player", "team", "line",
            "nv_over", "over", "mean_stat", "sd_stat", "min_mean", "starter_pf",
            "p_pf36", "prior_over_main", "open_med", "max_span", "open_lead",
            "lead_min", "nbooks_all", "pp_min_lt24" if False else "p_min_lt24"]
    b = pd.read_parquet(FS_NBA, columns=cols)
    b["p_mkt"] = pd.to_numeric(b["nv_over"], errors="coerce")
    b["y"] = pd.to_numeric(b["over"], errors="coerce")
    b = b[np.isfinite(b["p_mkt"]) & np.isfinite(b["y"])].copy()
    b["sport"] = "NBA"
    b["season"] = b["season"].astype(str)
    b["date"] = pd.to_datetime(b["date_et"], errors="coerce").dt.strftime("%Y-%m-%d")
    b["gid"] = b["gid"].astype(str)
    b["event_id"] = b["event_id"].astype(str)
    b["pkey"] = b["player"].map(norm_name)
    b["line_r"] = pd.to_numeric(b["line"], errors="coerce").round(3)
    b["sd_stat"] = pd.to_numeric(b["sd_stat"], errors="coerce")
    b["mean_stat"] = pd.to_numeric(b["mean_stat"], errors="coerce")
    b["min_mean"] = pd.to_numeric(b["min_mean"], errors="coerce")
    b["open_med"] = pd.to_numeric(b["open_med"], errors="coerce")
    b["max_span"] = pd.to_numeric(b["max_span"], errors="coerce")
    b["starter_pf"] = pd.to_numeric(b["starter_pf"], errors="coerce")
    # expected starter from prior minutes (top 5 prior-minutes teammates in game/team)
    b["_prior_min"] = b["min_mean"].fillna(0.0)
    team_g = b.groupby(["gid", "team"], sort=False)
    b["_exp_rank"] = team_g["_prior_min"].rank(method="first", ascending=False)
    b["_exp_starter"] = (b["_exp_rank"] <= 5).astype(float)
    b["_top2"] = (b["_exp_rank"] <= 2).astype(float)
    # teammate expected-star out: top-2 prior minute teammate with starter_pf==0
    def _star_out(gr):
        out = np.zeros(len(gr), dtype=float)
        top = gr[gr["_top2"] > 0]
        n_top = len(top)
        n_out = int(((top["starter_pf"] == 0)).sum())
        for i, (idx, row) in enumerate(gr.iterrows()):
            own = 1 if (row["_top2"] > 0 and row["starter_pf"] == 0) else 0
            if own:
                out[i] = float(max(0, n_out - 1))
            else:
                out[i] = float(n_out)
        return pd.Series(out, index=gr.index)
    b["teammate_star_out"] = team_g.apply(_star_out).reset_index(level=[0, 1], drop=True)
    b["player_exp_benched"] = ((b["_exp_starter"] > 0) & (b["starter_pf"] == 0)).astype(float)
    b["f_lock"] = b["starter_pf"].fillna(0.0)
    b["f_shock"] = ((b["teammate_star_out"] > 0) | (b["player_exp_benched"] > 0)).astype(float)
    b["f_usage"] = pd.to_numeric(b["p_pf36"], errors="coerce").fillna(0.0)
    b["f_prior_sd"] = b["sd_stat"].fillna(0.0)
    # opening-line implied prob movement (pre-tip line movement proxy)
    sd = b["sd_stat"].replace(0, np.nan)
    om = b["open_med"].fillna(b["line"])
    p_open_est = 1.0 - norm.cdf((om - b["mean_stat"]) / sd)
    b["f_steam"] = (b["p_mkt"] - p_open_est).fillna(0.0)
    b["f_move"] = (pd.to_numeric(b["open_med"], errors="coerce") - pd.to_numeric(b["line"], errors="coerce")).fillna(0.0)
    b["f_span"] = np.log1p(pd.to_numeric(b["max_span"], errors="coerce").fillna(0.0))
    b["has_steam"] = 1.0
    # join fbq137 steam as supplementary signal
    s = steam137[steam137["sport"] == "NBA"]
    if len(s):
        b = b.merge(s[["season", "event_id", "pkey", "market", "line_r", "steam137", "has_steam"]],
                    on=["season", "event_id", "pkey", "market", "line_r"], how="left",
                    suffixes=("", "_137"))
        use137 = b["steam137"].notna()
        b.loc[use137, "f_steam"] = b.loc[use137, "steam137"]
        b.loc[use137, "has_steam"] = b.loc[use137, "has_steam_137"]
    keep = ["sport", "season", "date", "gid", "y", "p_mkt", "logit_pmkt", "f_lock",
            "f_shock", "f_usage", "f_prior_sd", "f_steam", "f_move", "f_span",
            "has_steam"]
    b["logit_pmkt"] = logit(b["p_mkt"])
    b["sport"] = "NBA"
    return b[keep].copy()


def build_hist_nhl(steam137):
    n = pd.read_parquet(FS_NHL)
    n["p_mkt"] = pd.to_numeric(n["market_p"], errors="coerce")
    n["y"] = pd.to_numeric(n["y"], errors="coerce")
    n = n[np.isfinite(n["p_mkt"]) & np.isfinite(n["y"])].copy()
    n["sport"] = "NHL"
    n["season"] = n["season"].astype(str)
    n["date"] = pd.to_datetime(n["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    n["gid"] = n["gid"].astype(str)
    n["event_id"] = n["event_id"].astype(str)
    n["pkey"] = n["player"].map(norm_name)
    n["line_r"] = pd.to_numeric(n["line"], errors="coerce").round(3)
    toi = pd.to_numeric(n["toi_prior"], errors="coerce")
    backup = pd.to_numeric(n["backup"], errors="coerce").fillna(0.0)
    n["f_lock"] = ((toi.fillna(0) >= 15.0) | (backup >= 0.5)).astype(float)
    # backup goalie start = confirmed pregame lineup shock; debut/re-entry = low prior TOI
    n["f_shock"] = ((backup >= 0.5) | (toi.fillna(0) < 10.0)).astype(float)
    n["f_usage"] = pd.to_numeric(n["pp_share_prior"], errors="coerce").fillna(0.0)
    n["f_prior_sd"] = toi.fillna(0.0)
    n["f_steam"] = 0.0
    n["has_steam"] = 0.0
    n["f_move"] = 0.0
    n["f_span"] = 0.0
    s = steam137[steam137["sport"] == "NHL"]
    if len(s):
        n = n.merge(s[["season", "event_id", "pkey", "market", "line_r", "steam137", "has_steam"]],
                    on=["season", "event_id", "pkey", "market", "line_r"], how="left",
                    suffixes=("", "_137"))
        m = n["steam137"].notna()
        n.loc[m, "f_steam"] = n.loc[m, "steam137"]
        n.loc[m, "has_steam"] = n.loc[m, "has_steam_137"].fillna(0.0)
    n["logit_pmkt"] = logit(n["p_mkt"])
    keep = ["sport", "season", "date", "gid", "y", "p_mkt", "logit_pmkt", "f_lock",
            "f_shock", "f_usage", "f_prior_sd", "f_steam", "f_move", "f_span",
            "has_steam"]
    return n[keep].copy()


def build_hist_nfl(steam137):
    n = pd.read_parquet(FS_NFL)
    n["p_mkt"] = pd.to_numeric(n["market_p"], errors="coerce")
    n["y"] = pd.to_numeric(n["y"], errors="coerce")
    n = n[np.isfinite(n["p_mkt"]) & np.isfinite(n["y"])].copy()
    n["sport"] = "NFL"
    n["season"] = n["season"].astype(int).map(
        lambda x: f"{x}-{(x + 1) % 100:02d}" if x >= 2000 else str(x))
    n["date"] = pd.to_datetime(n["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    n["gid"] = n["gid"].astype(str)
    n["event_id"] = n["event_id"].astype(str)
    n["pkey"] = n["player"].map(norm_name)
    n["line_r"] = pd.to_numeric(n["line"], errors="coerce").round(3)
    snap_ewm = pd.to_numeric(n["snap_pct_ewm5"], errors="coerce")
    snap_last = pd.to_numeric(n["snap_pct_last"], errors="coerce").fillna(0.0)
    gpp = pd.to_numeric(n["games_played_prior"], errors="coerce").fillna(99.0)
    n["f_lock"] = (snap_ewm.fillna(0.0) >= 0.5).astype(float)
    n["f_shock"] = ((snap_last <= 0.05) | (gpp <= 1.0)).astype(float)
    usage = pd.to_numeric(n["target_share_ewm5"], errors="coerce")
    if "wopr_ewm5" in n.columns:
        usage = usage.fillna(pd.to_numeric(n["wopr_ewm5"], errors="coerce"))
    n["f_usage"] = usage.fillna(0.0)
    n["f_prior_sd"] = snap_ewm.fillna(0.0)
    n["f_steam"] = 0.0
    n["has_steam"] = 0.0
    n["f_move"] = 0.0
    n["f_span"] = 0.0
    s = steam137[steam137["sport"] == "NFL"]
    if len(s):
        n = n.merge(s[["season", "event_id", "pkey", "market", "line_r", "steam137", "has_steam"]],
                    on=["season", "event_id", "pkey", "market", "line_r"], how="left",
                    suffixes=("", "_137"))
        m = n["steam137"].notna()
        n.loc[m, "f_steam"] = n.loc[m, "steam137"]
        n.loc[m, "has_steam"] = n.loc[m, "has_steam_137"].fillna(0.0)
    n["logit_pmkt"] = logit(n["p_mkt"])
    keep = ["sport", "season", "date", "gid", "y", "p_mkt", "logit_pmkt", "f_lock",
            "f_shock", "f_usage", "f_prior_sd", "f_steam", "f_move", "f_span",
            "has_steam"]
    return n[keep].copy()


def add_hist_interactions(df):
    d = df.copy()
    d["logit_x_shock"] = d["logit_pmkt"] * d["f_shock"]
    d["logit_x_steam"] = d["logit_pmkt"] * d["f_steam"]
    d["shock_x_usage"] = d["f_shock"] * d["f_usage"]
    d["steam_x_span"] = d["f_steam"] * d["f_span"]
    d["lock_x_logit"] = d["f_lock"] * d["logit_pmkt"]
    d["shock_x_steam"] = d["f_shock"] * d["f_steam"]
    return d


def hist_arm_mask(df, arm):
    if arm == "ALL":
        return np.ones(len(df), bool)
    if arm == "CORE_BAND":
        p = df["p_mkt"].to_numpy(float)
        return (p >= 0.35) & (p <= 0.65)
    if arm == "LINEUP_LOCK":
        return df["f_lock"].to_numpy(float) >= 0.5
    if arm == "LINEUP_SHOCK":
        return df["f_shock"].to_numpy(float) >= 0.5
    return np.zeros(len(df), bool)


def fit_predict_logit(tr, te, feats):
    med = {}
    for c in feats:
        s = pd.to_numeric(tr[c], errors="coerce")
        m = float(s.median()) if s.notna().any() else 0.0
        med[c] = m
    Xtr = np.column_stack([pd.to_numeric(tr[c], errors="coerce").fillna(med[c]).to_numpy(float)
                           for c in feats])
    Xte = np.column_stack([pd.to_numeric(te[c], errors="coerce").fillna(med[c]).to_numpy(float)
                           for c in feats])
    ytr = tr["y"].to_numpy(float)
    if len(np.unique(ytr)) < 2 or len(tr) < 50:
        return None
    sc = StandardScaler()
    Xtr_s = sc.fit_transform(Xtr)
    Xte_s = sc.transform(Xte)
    clf = LogisticRegression(C=0.1, max_iter=2000, solver="lbfgs")
    clf.fit(Xtr_s, ytr.astype(int))
    return np.clip(clf.predict_proba(Xte_s)[:, 1], 1e-6, 1.0 - 1e-6)


def run_hist_models(hist_df):
    hist_summary = []
    fold_meta = {}
    for group in HIST_GROUPS:
        if group == "ALL":
            g = hist_df
        else:
            g = hist_df[hist_df["sport"] == group].copy()
        if len(g) == 0:
            continue
        for fold, tr_seasons, te_season in FOLDS:
            tr = g[g["season"].isin(tr_seasons)].copy()
            te = g[g["season"] == te_season].copy()
            gid_ov = len(set(tr["gid"]) & set(te["gid"]))
            tmax_tr = tr["date"].max() if len(tr) else None
            tmin_te = te["date"].min() if len(te) else None
            fold_meta[f"{group}|{fold}"] = {
                "train_seasons": tr_seasons, "test_season": te_season,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "gid_overlap": int(gid_ov), "train_date_max": str(tmax_tr),
                "test_date_min": str(tmin_te),
                "train_before_test": bool(tmax_tr is not None and tmin_te is not None and
                                          str(tmax_tr) < str(tmin_te)),
            }
            if len(tr) < 50 or len(te) < MIN_FORMAL_N or gid_ov != 0:
                continue
            for model, feats in HIST_FEATS.items():
                try:
                    p_mod = fit_predict_logit(tr, te, feats)
                except Exception as e:
                    log(f"hist fit error {group} {fold} {model}: {e}")
                    p_mod = None
                if p_mod is None:
                    continue
                te2 = te.copy()
                te2["p_mod"] = p_mod
                for arm in HIST_ARMS:
                    mask = hist_arm_mask(te2, arm)
                    sub = te2[mask]
                    if len(sub) < MIN_FORMAL_N or sub["y"].nunique() < 2:
                        continue
                    y = sub["y"].to_numpy(float)
                    pm = sub["p_mkt"].to_numpy(float)
                    pdv = sub["p_mod"].to_numpy(float)
                    rec = {
                        "fold": fold, "group": group, "model": model, "arm": arm,
                        "n": int(len(sub)), "n_games": int(sub["gid"].astype(str).nunique()),
                        "n_dates": int(sub["date"].nunique()), "n_train": int(len(tr)),
                        "hit": safe(y.mean()), "mean_market": safe(pm.mean()),
                        "mean_model": safe(pdv.mean()),
                    }
                    for metric in ("dBrier", "dLogLoss"):
                        vals = metric_arrays(y, pm, pdv, metric)
                        rg = boot_mean(vals, sub["gid"].astype(str).to_numpy(),
                                       seed=SEED + 1000 + len(sub) % 997)
                        rd = boot_mean(vals, sub["date"].astype(str).to_numpy(),
                                       seed=SEED + 2000 + len(sub) % 997)
                        rec[metric] = safe(rg["mean"])
                        rec[f"{metric}_ci_gid"] = [safe(rg["ci95"][0]), safe(rg["ci95"][1])]
                        rec[f"{metric}_ci_date"] = [safe(rd["ci95"][0]), safe(rd["ci95"][1])]
                        tid = f"{model}|{fold}|{group}|{arm}|{metric}"
                        rec[f"id_{metric}"] = tid
                        add_formal(tid, "FBQ571_HIST", fold, metric,
                                   rg["mean"], rg["ci95"], rd["ci95"],
                                   rg["p"], rd["p"], len(sub), rg["n_clusters"],
                                   {"model": model, "group": group, "arm": arm,
                                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
                    hist_summary.append(rec)
            log(f"hist {group} {fold}: train={len(tr):,} test={len(te):,} "
                f"gid_overlap={gid_ov}")
    return hist_summary, fold_meta


def run_nfl_expanding_2020():
    """Descriptive NFL full multi-season chronological expanding WF audit 2020-2025.
    No prop market price exists in allowed inputs for 2020-2022, so this cannot
    satisfy the mandatory B1_market_close gate; reported as descriptive only.
    """
    try:
        d = pd.read_parquet(FS_NFL_DS)
    except Exception as e:
        return {"error": str(e)}
    d = d[np.isfinite(pd.to_numeric(d["receiving_yards"], errors="coerce"))].copy()
    d["season"] = pd.to_numeric(d["season"], errors="coerce").astype(int)
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    d["gid"] = d["gid"].astype(str)
    d["y"] = (pd.to_numeric(d["receiving_yards"], errors="coerce") >=
              pd.to_numeric(d["receiving_yards_ewm5"], errors="coerce")).astype(float)
    d["snap_ewm5"] = pd.to_numeric(d["snap_pct_ewm5"], errors="coerce")
    d["snap_last"] = pd.to_numeric(d["snap_pct_last"], errors="coerce")
    d["usage"] = pd.to_numeric(d["target_share_ewm5"], errors="coerce")
    d["f_lock"] = (d["snap_ewm5"].fillna(0.0) >= 0.5).astype(float)
    d["f_shock"] = ((d["snap_last"].fillna(0.0) <= 0.05) |
                    (pd.to_numeric(d["games_played_prior"], errors="coerce").fillna(99) <= 1)).astype(float)
    d["f_usage"] = d["usage"].fillna(0.0)
    d["f_steam"] = 0.0
    d["logit_pmkt"] = 0.0
    d["p_mkt"] = 0.5
    d = d[np.isfinite(d["y"]) & (pd.to_numeric(d["games_played_prior"], errors="coerce") >= 1)]
    rows = []
    for te_season in range(2021, 2026):
        tr = d[(d["season"] >= 2020) & (d["season"] < te_season)]
        te = d[d["season"] == te_season]
        if len(tr) < 200 or len(te) < 200:
            continue
        base_p = float(tr["y"].mean())
        feats = ["snap_ewm5", "usage", "f_lock", "f_shock"]
        tr2 = tr.copy(); tr2["logit_pmkt"] = 0.0
        te2 = te.copy(); te2["logit_pmkt"] = 0.0
        try:
            p_mod = fit_predict_logit(tr2, te2, feats)
        except Exception:
            p_mod = None
        if p_mod is None:
            continue
        y = te2["y"].to_numpy(float)
        brier_base = float(np.mean((base_p - y) ** 2))
        brier_mod = float(np.mean((p_mod - y) ** 2))
        pb = np.clip(np.full(len(y), base_p), 1e-6, 1 - 1e-6)
        pm = np.clip(p_mod, 1e-6, 1 - 1e-6)
        ll_base = float(-np.mean(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
        ll_mod = float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
        rows.append({"test_season": te_season, "train_seasons": list(range(2020, te_season)),
                     "n_train": int(len(tr)), "n_test": int(len(te)),
                     "brier_baseline": safe(brier_base), "brier_model": safe(brier_mod),
                     "dBrier_vs_train_mean": safe(brier_base - brier_mod),
                     "logloss_baseline": safe(ll_base), "logloss_model": safe(ll_mod),
                     "dLogLoss_vs_train_mean": safe(ll_base - ll_mod)})
    return {"note": "descriptive only: no prop market B1_market_close for 2020-2022; "
                    "outcome is receiving_yards >= prior ewm5 receiving_yards",
            "folds": rows}


# ---------------------------------------------------------------------------
# F3 evaluation: taker ROI + OOS calibration vs B1_market_close
# ---------------------------------------------------------------------------
def eval_f3_arms(sig_df, hist_like=False):
    f3_summary = []
    if len(sig_df) == 0:
        return f3_summary, pd.DataFrame()
    # keep only fields and dedupe to unique arm/ticker/side already done per arm
    for arm in F3_ALL_ARMS:
        a = sig_df[sig_df["arm"] == arm].copy()
        if len(a) == 0:
            continue
        for group in F3_GROUPS:
            if group == "ALL":
                g = a
            elif group == "NBA":
                g = a[a["series"].isin(NBA_SERIES)]
            elif group == "NCAAB":
                g = a[a["series"].isin(NCAAB_SERIES)]
            else:
                g = a[a["series"].isin(NHL_SERIES)]
            if len(g) < MIN_FORMAL_N:
                continue
            y = g["y"].to_numpy(float)
            ask = pd.to_numeric(g["ask"], errors="coerce").to_numpy(float)
            ok = np.isfinite(y) & np.isfinite(ask) & (ask > 0) & (ask < 1)
            if ok.sum() < MIN_FORMAL_N or len(np.unique(y[ok])) < 2:
                continue
            g = g[ok].copy()
            y, ask = g["y"].to_numpy(float), g["ask"].to_numpy(float)
            fee = taker_fee(ask)
            cost = ask + fee
            profit = y - cost
            rg = boot_ratio(profit, cost, g["gid"].astype(str).to_numpy(),
                            seed=SEED + 3000 + len(g) % 991)
            rd = boot_ratio(profit, cost, g["slate_date"].astype(str).to_numpy(),
                            seed=SEED + 3100 + len(g) % 991)
            rec = {
                "group": group, "arm": arm, "n": int(len(g)),
                "n_dates": int(g["slate_date"].nunique()),
                "n_games": int(g["gid"].astype(str).nunique()),
                "hit": safe(y.mean()), "mean_ask": safe(ask.mean()),
                "roi_taker_ceil": safe(rg["roi"]),
                "roi_ci_gid": [safe(rg["ci95"][0]), safe(rg["ci95"][1])],
                "roi_ci_date": [safe(rd["ci95"][0]), safe(rd["ci95"][1])],
                "roi_p_le0_gid": safe(rg["p_le0"]),
            }
            add_formal(f"F3|{group}|{arm}|taker_roi_ceil", "FBQ571_F3_ROI", "F3",
                       "taker_roi_ceil", rg["roi"], rg["ci95"], rd["ci95"],
                       rg["p_le0"], rd["p_le0"], len(g), rg["n_clusters"],
                       {"group": group, "arm": arm, "n_dates": rec["n_dates"],
                        "n_games": rec["n_games"]})
            # OOS calibration vs B1_market_close mid_close using time split by date
            cal = g[np.isfinite(g["mid_close"]) & np.isfinite(g["mid"])].copy()
            if len(cal) >= 60 and cal["y"].nunique() >= 2:
                dates = sorted(cal["slate_date"].dropna().unique())
                if len(dates) >= 4:
                    cut = dates[int(math.floor(0.4 * len(dates)))]
                    tr = cal[cal["slate_date"] < cut]
                    te = cal[cal["slate_date"] >= cut]
                    if len(tr) >= 30 and len(te) >= 30 and tr["y"].nunique() >= 2:
                        feats = ["logit_mid", "stale_gap", "abs_star_jump", "mtt",
                                 "spread", "edge_model", "side_yes"]
                        c2 = cal.copy()
                        c2["logit_mid"] = logit(c2["mid"])
                        c2["abs_star_jump"] = np.abs(pd.to_numeric(c2["expected_move"], errors="coerce").fillna(0.0))
                        tr = c2[c2["slate_date"] < cut]
                        te = c2[c2["slate_date"] >= cut]
                        try:
                            p_mod = fit_predict_logit(tr, te, feats)
                        except Exception:
                            p_mod = None
                        if p_mod is not None:
                            yc = te["y"].to_numpy(float)
                            pm = te["mid_close"].to_numpy(float)
                            pdv = p_mod
                            for metric in ("dBrier", "dLogLoss"):
                                vals = metric_arrays(yc, pm, pdv, metric)
                                bg = boot_mean(vals, te["gid"].astype(str).to_numpy(),
                                               seed=SEED + 3200 + len(te) % 991)
                                bd = boot_mean(vals, te["slate_date"].astype(str).to_numpy(),
                                               seed=SEED + 3300 + len(te) % 991)
                                rec[metric] = safe(bg["mean"])
                                rec[f"{metric}_ci_gid"] = [safe(bg["ci95"][0]), safe(bg["ci95"][1])]
                                rec[f"{metric}_ci_date"] = [safe(bd["ci95"][0]), safe(bd["ci95"][1])]
                                rec["cal_n_test"] = int(len(te))
                                rec["cal_cut_date"] = str(cut)
                                add_formal(f"F3|{group}|{arm}|{metric}", "FBQ571_F3_CAL", "F3",
                                           metric, bg["mean"], bg["ci95"], bd["ci95"],
                                           bg["p"], bd["p"], len(te), bg["n_clusters"],
                                           {"group": group, "arm": arm,
                                            "n_dates": int(te["slate_date"].nunique())})
            f3_summary.append(rec)
    log(f"F3 summary rows={len(f3_summary)}")
    return f3_summary, sig_df


# ---------------------------------------------------------------------------
# maker fill-conditional simulation via maker_fill_simulator.py
# ---------------------------------------------------------------------------
def run_maker_sim(sig_df):
    out = {"available": False,
           "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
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
    # arm flags per ticker-side
    flags = {}
    for arm in F3_ALL_ARMS:
        s = sig_df[sig_df["arm"] == arm][["ticker", "side"]].drop_duplicates()
        s["flag_" + arm] = 1
        flags[arm] = s
    for arm, s in flags.items():
        sdf = sdf.merge(s, on=["ticker", "side"], how="left")
        sdf["flag_" + arm] = sdf["flag_" + arm].fillna(0).astype(int)
    sdf["ask"] = pd.to_numeric(sdf["ask"], errors="coerce")
    sdf["bid"] = pd.to_numeric(sdf["bid"], errors="coerce")
    sdf = sdf[np.isfinite(sdf["ask"]) & np.isfinite(sdf["bid"])].copy()
    for c in ["L_bid", "L_1c", "fill_bid", "fill_1c"]:
        sdf[c] = pd.to_numeric(sdf[c], errors="coerce")
    sdf["fill_bid"] = sdf["fill_bid"].fillna(0).astype(bool)
    sdf["fill_1c"] = sdf["fill_1c"].fillna(0).astype(bool)
    sdf["hit"] = pd.to_numeric(sdf["hit"], errors="coerce").fillna(0).astype(int)
    out.update({
        "available": True, "n_rows": int(len(sdf)),
        "n_tickers": int(sdf["ticker"].nunique()),
        "n_dates": int(sdf["slate_date"].nunique()),
        "dates": sorted(sdf["slate_date"].unique().tolist()),
        "diagnostic_only_lt15_dates": bool(sdf["slate_date"].nunique() < MIN_ET_DATES),
        "arm_overlap": {arm: int((sdf["flag_" + arm] == 1).sum()) for arm in F3_ALL_ARMS},
    })
    maker_rows = []
    for arm in F3_ALL_ARMS:
        sub_all = sdf[sdf["flag_" + arm] == 1].copy()
        if len(sub_all) == 0:
            continue
        for post, lcol, fcol in [("bid", "L_bid", "fill_bid"),
                                 ("bid1c", "L_1c", "fill_1c")]:
            sub = sub_all.copy()
            filled = sub[sub[fcol]].copy()
            nf = len(filled)
            rec = {
                "arm": arm, "posting": post, "n": int(len(sub)),
                "n_filled": int(nf),
                "n_dates": int(sub["slate_date"].nunique()),
                "n_games": int(sub["gid"].astype(str).nunique()),
                "fill_rate": safe(nf / max(len(sub), 1)),
                "y_all": safe(sub["hit"].mean()),
                "y_fill": safe(filled["hit"].mean()) if nf else None,
                "adverse_vs_all": safe(filled["hit"].mean() - sub["hit"].mean()) if nf else None,
                "ask_crosses_bid_pretip_rate": safe(
                    pd.to_numeric(sub.get("ask_crosses_bid_pretip"), errors="coerce").mean())
                if "ask_crosses_bid_pretip" in sub.columns else None,
            }
            if nf >= MIN_FORMAL_N:
                Lf = filled[lcol].to_numpy(float)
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
                add_formal(f"MAKER|{arm}|{post}|maker_roi_fill_ceil",
                           "FBQ571_F3_MAKER", "F3", "maker_roi_fill_ceil",
                           rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                           nf, rg["n_clusters"],
                           {"arm": arm, "posting": post,
                            "n_dates": rec["n_dates"]})
            maker_rows.append(rec)
    out["n_maker_cells"] = len(maker_rows)
    return out, maker_rows


# ---------------------------------------------------------------------------
# frozen evaluator + blind recompute (primary F3 star-jump arm)
# ---------------------------------------------------------------------------
def run_frozen_eval(sig_df):
    fsum = {"preds_rows": 0, "variant": "FBQ571_PRIMARY_STAR_JUMP_LAG"}
    blind = None
    tmp_paths = [TMP_PREDS, TMP_EVAL, TMP_CLAIM]
    try:
        a = sig_df[(sig_df["arm"] == "OPP_1") & (sig_df["series"].isin(TARGET_SERIES))].copy()
        a = a[np.isfinite(a["y"]) & np.isfinite(a["ask"]) & np.isfinite(a["mid_close"])]
        if len(a) < 40:
            a = sig_df[(sig_df["arm"] == "OPP_1")].copy()
            a = a[np.isfinite(a["y"]) & np.isfinite(a["ask"]) & np.isfinite(a["mid_close"])]
        if len(a) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind
        a = a.sort_values(["ticker", "mtt"], ascending=[True, False]).drop_duplicates(
            ["ticker", "side"], keep="first")
        # OOS recalibration time split for canonical p_model
        a["logit_mid"] = logit(a["mid"])
        a["abs_star_jump"] = np.abs(pd.to_numeric(a["expected_move"], errors="coerce").fillna(0.0))
        dates = sorted(a["slate_date"].dropna().unique())
        cut = dates[int(math.floor(0.4 * len(dates)))] if len(dates) >= 4 else None
        feats = ["logit_mid", "stale_gap", "abs_star_jump", "mtt", "spread",
                 "edge_model", "side_yes"]
        p_model = None
        if cut is not None:
            tr = a[a["slate_date"] < cut]
            te = a[a["slate_date"] >= cut]
            if len(tr) >= 30 and len(te) >= 40 and tr["y"].nunique() >= 2:
                try:
                    p_model = fit_predict_logit(tr, te, feats)
                    a = te.copy()
                except Exception:
                    p_model = None
        if p_model is None:
            p_model = np.clip(pd.to_numeric(a.get("model_p"), errors="coerce").fillna(
                pd.to_numeric(a["mid"], errors="coerce")).to_numpy(float), 0.005, 0.995)
            a = a.copy()
        pdf = pd.DataFrame({
            "outcome": a["y"].astype(int).to_numpy(),
            "p_market": np.clip(a["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(p_model, 0.005, 0.995),
            "p_close": np.clip(a["mid_close"].to_numpy(float), 0.005, 0.995),
            "date": a["slate_date"].astype(str).to_numpy(),
            "gid": a["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(a["slate_date"].nunique())
        fsum["cut_date"] = str(cut)
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ-571", "--variant-id", "FBQ571_PRIMARY_STAR_JUMP_LAG",
               "--family", "fbq571_star_jump_lag", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: safe(met.get(k)) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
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
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons",
                          "blocks", "notes"] if k in bj}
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
        for pth in glob.glob(os.path.join(HERE, "_fbq571_tmp_*")):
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


def attach_q_to_summaries(hist_summary, f3_summary, maker_rows):
    tmap = {t["id"]: t for t in TESTS}
    for r in hist_summary:
        for metric in ("dBrier", "dLogLoss"):
            tid = r.get(f"id_{metric}")
            t = tmap.get(tid)
            if t:
                r[f"{metric}_q_gid"] = t.get("q_gid")
                r[f"{metric}_q_date"] = t.get("q_date")
                r[f"{metric}_holm_gid"] = t.get("holm_gid")
    for r in f3_summary:
        tid = f"F3|{r['group']}|{r['arm']}|taker_roi_ceil"
        t = tmap.get(tid)
        if t:
            r["roi_q_gid"] = t.get("q_gid")
            r["roi_q_date"] = t.get("q_date")
            r["roi_holm_gid"] = t.get("holm_gid")
        for metric in ("dBrier", "dLogLoss"):
            t2 = tmap.get(f"F3|{r['group']}|{r['arm']}|{metric}")
            if t2:
                r[f"{metric}_q_gid"] = t2.get("q_gid")
                r[f"{metric}_q_date"] = t2.get("q_date")
    for r in maker_rows:
        tid = f"MAKER|{r['arm']}|{r['posting']}|maker_roi_fill_ceil"
        t = tmap.get(tid)
        if t:
            r["roi_q_gid"] = t.get("q_gid")
            r["roi_q_date"] = t.get("q_date")


def compute_gates(cov, f3cov, hist_summary, f3_summary, maker_rows):
    tmap = {t["id"]: t for t in TESTS}
    hist_pass = []
    for model in HIST_MODELS:
        for group in HIST_GROUPS:
            for arm in HIST_ARMS:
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
                    hist_pass.append({"model": model, "group": group, "arm": arm,
                                      "cells": cells})
    f3_taker_pass, f3_maker_pass, f3_cal_pass = [], [], []
    for t in TESTS:
        if t["family"] == "FBQ571_F3_ROI" and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES and \
                    (t["ci_gid"][0] or 0) > 0 and (t.get("q_gid") or 1) <= 0.05:
                f3_taker_pass.append({
                    "group": t["extra"].get("group"), "arm": t["extra"].get("arm"),
                    "est": t["est"], "q_gid": t.get("q_gid"),
                    "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
        if t["family"] == "FBQ571_F3_CAL" and pass_cell(t):
            f3_cal_pass.append({
                "group": t["extra"].get("group"), "arm": t["extra"].get("arm"),
                "metric": t["metric"], "est": t["est"], "q_gid": t.get("q_gid"),
                "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
        if t["family"] == "FBQ571_F3_MAKER" and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES:
                f3_maker_pass.append({
                    "arm": t["extra"].get("arm"), "posting": t["extra"].get("posting"),
                    "est": t["est"], "q_gid": t.get("q_gid")})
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
        f"- **FBQ-571** (High-frequency T-90m..T-5m lineup-lock & scratch repricing latency on Kalshi orderbooks vs stale pre-tip quotes): verdict **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) — F1/F2 OOS beat B1_market_close cells={len(g['hist_pass_cells'])}; F3 taker ROI pass cells={len(g['f3_taker_pass_cells'])}; F3 coverage gate={g['f3_coverage_gate']}.",
        f"- F3 Dec-2026 real Kalshi: quote_time_log valid tickers={f3c['quote_time_log_valids_tickers']:,} over {f3c['quote_time_log_et_dates']} ET dates; settled legs={f3c['settled_tickers']:,} over {f3c['settled_et_dates']} ET dates; T-90..T-5 trajectory rows={cov['f3_panel']['n_trajectory_rows']:,}, {cov['f3_panel']['n_target_dates']} dates, star jumps>=5c={cov['f3_panel']['n_star_jumps']}, DNP excluded={cov['f3_panel']['dnp_excluded_rows']}; spread<=0.05, exact ceil taker fee, Nov 28-29 excluded, zero translated_main_fair rows.",
        f"- Historical F1/F2 real-vig consensus close panel rows={cov['hist_panel_rows']:,}: NBA={hs.get('NBA',0):,}, NHL={hs.get('NHL',0):,}, NFL={hs.get('NFL',0):,}; odds_hist.db read-only audit rows={cov['odds_hist_readonly_audit'].get('prop_lines_by_sport', {})}; formal tests={res['formal_summary']['n_tests']} with B={B} game- and ET-date-clustered bootstrap + BH/Holm.",
        f"- Maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: rows={mk.get('n_rows')}, dates={mk.get('n_dates')} (<15 diagnostic), strict min ask<=L fill rule, maker fee ceil(0.0175*p*(1-p)*100)/100, adverse selection priced; maker pass cells={len(g['f3_maker_pass_cells'])}.",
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
    L.append("# FBQ-571 — High-Frequency T-90m to T-5m Lineup-Lock & Scratch Repricing Latency on Kalshi Orderbooks vs Stale Pre-Tip Quotes")
    L.append("")
    L.append(f"- Study: **{STUDY}**; generated: {datetime.now().isoformat(timespec='seconds')}; seed: {SEED}; bootstrap B: {B}.")
    L.append(f"- Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- F3 global audit: **{f3c['quote_time_log_valids_tickers']:,}** unique real-Kalshi tickers over **{f3c['quote_time_log_et_dates']}** ET dates "
             f"({f3c['quote_time_log_date_min']}..{f3c['quote_time_log_date_max']}); settled legs **{f3c['settled_tickers']:,}** over **{f3c['settled_et_dates']}** ET dates; "
             f"15+ date / 23k+ leg gate=**{f3c['gate_pass']}**.")
    fp = cov["f3_panel"]
    L.append(f"- F3 T-90m..T-5m trajectory panel: rows={fp['n_trajectory_rows']:,}, target tickers={fp['n_target_tickers']:,}, dates={fp['n_target_dates']}, "
             f"star jumps >=5c={fp['n_star_jumps']:,} across {fp['n_star_games']} games; cadence median={fmt(fp.get('cadence_min_median'),1)} min; DNP excluded rows={fp['dnp_excluded_rows']:,}.")
    for arm in F3_ALL_ARMS:
        st = fp["arm_stats"].get(arm)
        if st:
            L.append(f"- F3 arm `{arm}`: n={st['n_rows']:,}, dates={st['n_dates']}, games={st['n_games']}, tickers={st['n_tickers']:,}.")
    nr = fp.get("next_snapshot_response", {})
    L.append(f"- Descriptive next-snapshot response after star jump: events={nr.get('n_events',0)}, median dt={fmt(nr.get('median_dt_min'),1)} min, "
             f"same-direction >1c frac={fmt(nr.get('mean_same_pos_frac'),3)}, opposite >1c frac={fmt(nr.get('mean_same_neg_frac'),3)}, "
             f"median |same response|={fmt(nr.get('mean_same_abs_med'),4)}. Sub-15m transient lag is NOT directly observable at the ~30-min quote_time_log cadence.")
    L.append(f"- Historical F1/F2 real-vig consensus close panel rows={cov['hist_panel_rows']:,}: "
             f"NBA={cov['hist_panel_counts'].get('NBA',0):,}, NHL={cov['hist_panel_counts'].get('NHL',0):,}, NFL={cov['hist_panel_counts'].get('NFL',0):,}.")
    L.append(f"- Read-only `data/odds_hist.db` audit: rows by sport={json.dumps(cov['odds_hist_readonly_audit'].get('prop_lines_by_sport', {}), default=str)}. "
             "Historical prop snapshots are sparse/coarse (mostly one near-tip snapshot plus occasional early snapshot), so F1/F2 latency features are pregame proxies, not minute-level trajectories.")
    L.append(f"- CoS-064 guardrails: (1) zero `translated_main_fair` rows used (available banned rows={cov['banned_sources_audit'].get('translated_main_fair_rows_available_banned',0):,}); "
             "real-vig consensus and real Kalshi asks only; (2) ET `slate_date` UTC->America/New_York everywhere; Nov 28-29 excluded; full 15+ ET-date / 23k+ leg F3 gate; "
             "(3) maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not touched).")
    L.append("")
    L.append("## 2. Historical F1/F2 OOS vs B1_market_close (real-vig consensus close)")
    L.append("")
    L.append("dBrier/dLogLoss > 0 means model beats B1_market_close. Full formal cells are in the metrics JSON.")
    L.append("")
    L.append("| fold | group | model | arm | n | dBrier | dBrier CI(gid) | dLogLoss | q_gid |")
    L.append("|---|---|---|---|---:|---:|---|---:|---:|")
    for r in res["hist_summary"][:80]:
        ci = r.get("dBrier_ci_gid", [None, None])
        q = r.get("dBrier_q_gid")
        L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['arm']} | {r['n']} | "
                 f"{fmt(r.get('dBrier'),5)} | [{fmt(ci[0],5)},{fmt(ci[1],5)}] | "
                 f"{fmt(r.get('dLogLoss'),5)} | {fmt(q,3)} |")
    if not res["hist_summary"]:
        L.append("| - | - | - | - | 0 | n/a | n/a | n/a | n/a |")
    L.append("")
    ne = cov.get("nfl_expanding_2020_2025", {})
    if ne.get("folds"):
        L.append("NFL full multi-season chronological expanding WF folds 2020/2021-2025 (descriptive only; no prop market price exists for 2020-2022, so not gate-eligible):")
        L.append("")
        L.append("| test_season | train_seasons | n_train | n_test | dBrier vs train mean | dLogLoss vs train mean |")
        L.append("|---|---|---:|---:|---:|---:|")
        for r in ne["folds"]:
            L.append(f"| {r['test_season']} | {','.join(str(x) for x in r['train_seasons'])} | "
                     f"{r['n_train']} | {r['n_test']} | {fmt(r.get('dBrier_vs_train_mean'),5)} | "
                     f"{fmt(r.get('dLogLoss_vs_train_mean'),5)} |")
        L.append("")
    L.append("## 3. F3 Dec-2026 star-jump lag arms (real asks, exact fee, DNP excluded)")
    L.append("")
    L.append("| group | arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | q_gid | dBrier |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|")
    for r in res["f3_summary"]:
        ci = r.get("roi_ci_gid", [None, None])
        L.append(f"| {r['group']} | {r['arm']} | {r['n']} | {r['n_dates']} | {fmt(r.get('hit'),4)} | "
                 f"{fmt(r.get('mean_ask'),4)} | {fmt(r.get('roi_taker_ceil'),4)} | "
                 f"[{fmt(ci[0],4)},{fmt(ci[1],4)}] | {fmt(r.get('roi_q_gid'),3)} | {fmt(r.get('dBrier'),5)} |")
    if not res["f3_summary"]:
        L.append("| - | - | 0 | 0 | n/a | n/a | n/a | n/a | n/a |")
    L.append("")
    L.append("## 4. Maker fill-conditional simulation (shadow_sim.parquet; diagnostic)")
    L.append("")
    mk = res["maker_sim"]
    L.append(f"- source={mk.get('source')}; rows={mk.get('n_rows')}; tickers={mk.get('n_tickers')}; dates={mk.get('n_dates')} "
             f"(<15 dates diagnostic only={mk.get('diagnostic_only_lt15_dates')}); arm overlap={json.dumps(mk.get('arm_overlap', {}), default=str)}.")
    L.append("")
    L.append("| arm | posting | n | filled | fill rate | y_all | y_fill | adverse vs all | maker ROI fill | ROI CI(gid) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in res["maker_summary"]:
        ci = r.get("roi_ci_gid", [None, None])
        L.append(f"| {r['arm']} | {r['posting']} | {r['n']} | {r['n_filled']} | {fmt(r.get('fill_rate'),3)} | "
                 f"{fmt(r.get('y_all'),4)} | {fmt(r.get('y_fill'),4)} | {fmt(r.get('adverse_vs_all'),4)} | "
                 f"{fmt(r.get('maker_roi_fill_ceil'),4)} | [{fmt(ci[0],4)},{fmt(ci[1],4)}] |")
    if not res["maker_summary"]:
        L.append("| - | - | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a |")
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
             "`research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/freebuff_runs/fs_nfl_contracts_features.parquet`, "
             "`research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`, "
             "`research/forward_tracker/results.jsonl`, `data/odds_hist.db`.")
    L.append("- Why it missed / next hypothesis: minute-scale historical quote trajectories and timestamped lineup-lock/inactive feeds for F1/F2 are absent in allowed inputs; F3 quote_time_log cadence is ~30 min so <15m transient lag cannot be observed directly. Next test should use a true sub-5-minute orderbook recorder with timestamped official lineup/inactive feeds.")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    gchk = guard_no_overwrite()
    if not gchk["ok"]:
        raise SystemExit("NO-OVERWRITE GUARD: target report/json/script is git-tracked; aborting.")
    odds_audit = audit_odds_db()
    banned_audit = audit_banned_sources()
    results_df, res_rows, res_settled = load_results_df()
    f3_cov = audit_f3_coverage(results_df, res_rows, res_settled)

    # historical F1/F2 panels
    steam137 = load_steam137()
    hist_nba = add_hist_interactions(build_hist_nba(steam137))
    hist_nhl = add_hist_interactions(build_hist_nhl(steam137))
    hist_nfl = add_hist_interactions(build_hist_nfl(steam137))
    hist_df = pd.concat([hist_nba, hist_nhl, hist_nfl], ignore_index=True)
    hist_counts = {
        "NBA": int(len(hist_nba)), "NHL": int(len(hist_nhl)),
        "NFL": int(len(hist_nfl)), "ALL": int(len(hist_df)),
        "NBA_seasons": hist_nba["season"].value_counts().sort_index().to_dict(),
        "NHL_seasons": hist_nhl["season"].value_counts().sort_index().to_dict(),
        "NFL_seasons": hist_nfl["season"].value_counts().sort_index().to_dict(),
    }
    log(f"historical panel rows={len(hist_df):,} {hist_counts['NBA']}/{hist_counts['NHL']}/{hist_counts['NFL']}")
    hist_summary, fold_meta = run_hist_models(hist_df)
    nfl_exp = run_nfl_expanding_2020()

    # F3 panel & signals
    f3q, close = fetch_f3_quotes_and_close()
    sig_df, f3stats = build_f3_signals(f3q, close, results_df)
    f3_panel_cov = {
        "n_trajectory_rows": int(len(f3q)),
        "n_target_tickers": f3stats.get("n_target_tickers", 0),
        "n_target_dates": f3stats.get("n_target_dates", 0),
        "n_star_jumps": f3stats.get("n_star_jumps", 0),
        "n_star_games": f3stats.get("n_star_games", 0),
        "star_dates": f3stats.get("star_dates", []),
        "cadence_min_median": f3stats.get("cadence_min_median"),
        "dnp_excluded_rows": f3stats.get("dnp_excluded_rows", 0),
        "close_matched_rows": f3stats.get("close_matched_rows", 0),
        "arm_stats": {k: v for k, v in f3stats.items()
                      if k in F3_ALL_ARMS},
        "next_snapshot_response": f3stats.get("next_snapshot_response", {}),
    }
    f3_summary, _ = eval_f3_arms(sig_df)
    maker_audit, maker_rows = run_maker_sim(sig_df)
    frozen, blind = run_frozen_eval(sig_df)
    apply_multiplicity()
    attach_q_to_summaries(hist_summary, f3_summary, maker_rows)
    gates = compute_gates(hist_counts, f3_cov, hist_summary, f3_summary, maker_rows)

    limitations = [
        "Historical T-90m..T-5m minute-scale Kalshi quote trajectories do not exist in allowed F1/F2 inputs; "
        "data/odds_hist.db prop_lines is sparse and coarse (most events have a single near-tip snapshot), so F1/F2 "
        "tests use pregame real-vig consensus close B1_market_close plus strictly-prior lineup-lock/scratch and line-movement proxies.",
        "No timestamped T-90 lineup/inactive feed exists for 2023-2025 seasons in allowed inputs; NBA lineup lock uses the "
        "pregame starter flag plus prior-minutes expected-starter/top-2 teammate scratch proxies, NHL uses pregame backup-goalie/prior-TOI "
        "proxies, and NFL uses prior snap/target role and return-from-absence proxies. These are proxies, not official inactive announcements.",
        "F3 quote_time_log snapshots are ~30 minutes apart (and stop before tip for some series), so sub-15-minute transient repricing "
        "lag cannot be directly observed; star-jump stale arms cover fewer ET dates than the global 15+ date F3 coverage gate.",
        "NFL formal B1_market_close folds only exist for 2023-2025 prop contracts; full 2020-2025 chronological expanding NFL audit uses "
        "fs_nfl_dataset outcome vs prior-mean baseline and is descriptive only (no prop market price for 2020-2022).",
        "Maker fill-conditional simulation uses fbq404_work/shadow_sim.parquet covering 10 ET dates (<15), so maker ROI/AS cells are diagnostic only and cannot satisfy the 15+ ET-date gate.",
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
            "hist_panel_rows": int(len(hist_df)),
            "hist_fold_meta": fold_meta,
            "nfl_expanding_2020_2025": nfl_exp,
        },
        "feature_groups": {
            "models": {k: v for k, v in HIST_FEATS.items()},
            "hist_arms": HIST_ARMS, "f3_star_arms": F3_STAR_ARMS,
            "f3_quote_arms": F3_QUOTE_ARMS,
            "B1_market_close": "F1/F2 real-vig consensus close probability (nv_over/market_p); F3 real Kalshi latest pre-tip mid",
            "f3_signal": "star jump |delta mid|>=5c in same game; target stale side move < |star jump|; SAME/OPP side direction; stale gap >=1c/2c",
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
    if "**FBQ-571**" not in existing and verify_res.get("returncode") == 0:
        append_master_findings(output)
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS append skipped (already present or verifier not PASS)")
    print(f"FBQ-571 DONE verdict={gates['verdict']} EDGE={gates['EDGE']} "
          f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} hist_pass={len(gates['hist_pass_cells'])} "
          f"f3_taker_pass={len(gates['f3_taker_pass_cells'])} formal_tests={len(TESTS)} "
          f"f3_dates={f3_cov['settled_et_dates']} f3_legs={f3_cov['settled_tickers']} "
          f"runtime={time.time()-T0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
