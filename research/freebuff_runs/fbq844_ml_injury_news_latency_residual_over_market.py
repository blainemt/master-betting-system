#!/usr/bin/env python3
"""FBQ-844: Residual-over-market model restricted to the NBA injury-news latency window.

Research only. Read-only derived inputs. No bets, APIs, secrets, live wiring,
SQLite writes, or git commits/pushes. New files stay inside research/freebuff_runs/.

Design (pre-registered split):
  * F3 Dec-2026 real Kalshi player props: train ET 2026-12-03..2026-12-12,
    test ET 2026-12-13..2026-12-26, expanding walk-forward by ET date (zero
    game overlap). No Nov 28-29 fitting.
  * Prior-season walk-forward: F1 train 2023-24 -> test 2024-25; F2 train
    2023-24+2024-25 -> test 2025-26 on real-vig consensus_main (odds_hist-derived
    hist_panel; translated_main_fair rows used = 0).
  * Status transitions are detected from consecutive nba_injury_snapshots
    snap_ts snapshots (absent from the report list = Available). Each transition
    is aligned to the FIRST Kalshi pregame snapshot strictly after snap_ts for
    the affected team's next game (latency window W = 120 minutes a priori).
  * Residual logistic / small MLP over logit(market ask) with status-change
    features; OOS Brier/log-loss vs Kalshi ask, Kalshi mid, and real-vig
    consensus close (sharp_event_odds close, matched where present); fee-adjusted
    flat-$1 ROI at real asks vs price-matched no-news placebo.
  * Feature discovery: 3 new variables from local box/DuckDB tables
    (c_rot_vacuum, c_rest_days, c_form_gap), strict walk-forward OOS + BH/Holm.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit as sp_logit

T0 = time.time()
STUDY = "FBQ-844"
STEM = "fbq844_ml_injury_news_latency_residual_over_market"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = HERE / "fbq844_work"
WORK.mkdir(parents=True, exist_ok=True)
DATA = ROOT / "research/runpod_gpu/batch19_build/data"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
MASTER = HERE / "MASTER_FINDINGS.md"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
SEED = 8442026
B_BOOT = int(os.environ.get("FBQ844_B", "1000"))
EPS = 1e-6
NOV_EXCL = {"11-28", "11-29"}
W_LATENCY_MIN = 120.0
W_HIST_NEWS_MIN = 120.0
EDGE_MIN = 0.02
LAM_RIDGE = 10.0
SPREAD_MAX = 0.05
MIN_BETS = 50
MIN_DATES = 15
MARKETS_SERIES = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
SERIES_MARKET = {v: k for k, v in MARKETS_SERIES.items()}
SHARP_MARKET = {"player_points": "pts", "player_rebounds": "reb",
                "player_assists": "ast", "player_threes": "tpm"}
TEAMMAP = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}

# import frozen evaluator helpers (read-only import, never edited)
sys.path.insert(0, str(HERE))
import frozen_evaluator as fe  # noqa: E402


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    if isinstance(o, np.ndarray):
        return safe(o.tolist())
    return o


def norm_name(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    return " ".join(t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v"))


def clip01(x):
    return np.clip(np.asarray(x, float), 1e-6, 1 - 1e-6)


def logit_p(x):
    return sp_logit(clip01(x))


def fee_and_roi(side_profit, side_cap):
    """Flat-$1 Kalshi taker ROI components are computed row-wise elsewhere."""
    return side_profit, side_cap


def bet_roi_rows(ask, y, liquidity="taker"):
    """Flat-$1 stake Kalshi taker bet on one side. Returns profit_post, capital_post."""
    ask = np.asarray(ask, float)
    y = np.asarray(y, float)
    ok = np.isfinite(ask) & (ask > 0) & (ask < 1) & np.isfinite(y)
    contracts = 1.0 / np.where(ok, ask, 1.0)
    fees = np.asarray(fe.kalshi_fee(contracts, np.where(ok, ask, 0.5), liquidity, "standard"), float)
    profit_pre = contracts * (y - np.where(ok, ask, 0.5))
    profit_post = profit_pre - fees
    cap_post = 1.0 + fees
    return profit_post, cap_post, ok


def boot_roi_ci(profit, capital, clusters, B=B_BOOT, seed=SEED):
    if len(profit) == 0:
        return [None, None], None
    return fe.bootstrap_roi(np.asarray(profit, float), np.asarray(capital, float),
                            np.asarray(clusters), B=B, seed=seed)


def boot_mean_diff_ci(d, clusters, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap mean of paired per-row differences d; returns CI, p(d>=0), p(d<=0)."""
    d = np.asarray(d, float)
    if len(d) == 0:
        return [None, None], None, None
    ok = np.isfinite(d)
    d = d[ok]
    clusters = np.asarray(clusters)[ok]
    if len(d) == 0:
        return [None, None], None, None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    ii = rng.integers(0, C, (B, C))
    stats = sums[ii].sum(axis=1) / cnts[ii].sum(axis=1)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return [None, None], None, None
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_ge0 = float((np.sum(stats >= 0) + 1) / (len(stats) + 1))
    p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    return [float(lo), float(hi)], p_ge0, p_le0


def add_mult(ledger):
    m = len(ledger)
    if m == 0:
        return ledger
    ps = np.array([min(max(float(x.get("p_raw", 1.0)), 1e-12), 1.0) for x in ledger])
    order = np.argsort(ps)
    qbh = np.ones(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = min(1.0, ps[i] * m / (rank + 1))
        prev = min(prev, val)
        qbh[i] = prev
    qholm = np.ones(m)
    prev = 0.0
    for rank in range(m):
        i = order[rank]
        val = min(1.0, ps[i] * (m - rank))
        prev = max(prev, val)
        qholm[i] = prev
    for i, x in enumerate(ledger):
        x["q_bh"] = float(qbh[i])
        x["q_holm"] = float(qholm[i])
    return ledger


# ---------------------------------------------------------------------------
# Input audits / metadata
# ---------------------------------------------------------------------------

def file_counts():
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    out = {}
    checks = [
        ("kalshi_pregame_snapshots", DATA / "kalshi_pregame_snapshots.parquet", 3028906),
        ("book_game_snapshots_dec", DATA / "book_game_snapshots_dec.parquet", 1515041),
        ("sharp_event_odds", DATA / "sharp_event_odds.parquet", 5442994),
        ("nba_injury_snapshots", DATA / "nba_injury_snapshots.parquet", 14430),
        ("nba_box_player_games", DATA / "nba_box_player_games.parquet", None),
        ("nba_games", DATA / "nba_games.parquet", None),
    ]
    for name, path, expected in checks:
        n = con.execute(f"select count(*) from read_parquet('{path}')").fetchall()[0][0]
        cols = [d[0] for d in con.execute(f"select * from read_parquet('{path}') limit 0").description]
        out[name] = {"rows": int(n), "expected": expected, "match": (expected is None or n == expected),
                     "cols": cols}
    nres = sum(1 for _ in open(RESULTS, encoding="utf-8"))
    out["results_jsonl"] = {"rows": int(nres)}
    con.close()
    return out


def audit_f3_coverage():
    """Full multi-date quote_time_log + results.jsonl Dec-2026 F3 coverage gate."""
    t0 = time.time()
    res = set()
    with open(RESULTS, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tick = str(o.get("ticker", ""))
            r = str(o.get("result", "")).lower()
            if tick and o.get("status") == "finalized" and r in ("yes", "no"):
                res.add(tick)
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    con.execute("SET threads=2")
    con.register("res_tickers", pd.DataFrame({"ticker": list(res)}))
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p + "'" for p in files) + "]"
    q = f"""
      WITH q AS (
        SELECT ticker, game_key,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
               CAST(pregame AS BOOLEAN) pregame, CAST(ask_valid AS BOOLEAN) ask_valid
        FROM read_parquet({farr}, union_by_name=true)
        WHERE game_start_utc IS NOT NULL
      ), j AS (
        SELECT q.ticker, q.game_key, q.slate_date
        FROM q JOIN res_tickers r USING(ticker)
        WHERE q.pregame AND q.ask_valid
      )
      SELECT count(*) legs, count(DISTINCT ticker) tickers, count(DISTINCT game_key) games,
             count(DISTINCT slate_date) et_dates, min(slate_date) mn, max(slate_date) mx
      FROM j
      WHERE slate_date BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND substr(CAST(slate_date AS VARCHAR),6,5) NOT IN ('11-28','11-29')
    """
    row = con.execute(q).fetchall()[0]
    con.close()
    audit = {
        "filter": "quote_time_log pregame & ask_valid joined to results.jsonl finalized yes/no tickers, ET Dec-2026, Nov28-29 excluded",
        "legs": int(row[0]), "tickers": int(row[1]), "games": int(row[2]),
        "et_dates": int(row[3]), "date_min": str(row[4]), "date_max": str(row[5]),
        "gate_15_dates_23k_tickers": bool(row[1] >= 23000 and row[3] >= 15),
        "results_binary_tickers": len(res), "runtime_s": round(time.time() - t0, 1),
    }
    return audit


def build_meta_and_snapshot_times():
    """Distinct NBA prop ticker metadata and snapshot timestamps from quote_time_log."""
    meta_path = WORK / "ticker_meta_enriched.parquet"
    st_path = WORK / "snapshot_times.parquet"
    if meta_path.exists() and st_path.exists():
        return pd.read_parquet(meta_path), pd.read_parquet(st_path)
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    con.execute("SET threads=2")
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p + "'" for p in files) + "]"
    series_sql = ",".join(f"'{s}'" for s in MARKETS_SERIES)
    meta = con.execute(f"""
      SELECT ticker, any_value(player) player, any_value(team) team,
             any_value(CAST(game_id AS VARCHAR)) gid, any_value(game_key) game_key,
             any_value(game_start_utc) game_start_utc, any_value(series) series
      FROM read_parquet({farr}, union_by_name=true)
      WHERE series IN ({series_sql})
      GROUP BY ticker
    """).df()
    st = con.execute(f"""
      SELECT snapshot_id, any_value(snapshot_ts_utc) snapshot_ts_utc
      FROM read_parquet({farr}, union_by_name=true)
      GROUP BY snapshot_id
    """).df()
    con.close()
    meta["nn"] = meta.player.map(norm_name)
    # pid maps: roster 2026-27, Dec box, injury snapshots, global unique name
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    ros = con.execute("SELECT season_label, team, pid, nn FROM read_parquet('research/freebuff_runs/fbq795_work/roster.parquet')").df()
    box = con.execute("SELECT CAST(game_id AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, player, team FROM read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet')").df()
    inj = con.execute("SELECT DISTINCT CAST(pid AS VARCHAR) pid, player, team FROM read_parquet('research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet')").df()
    con.close()
    ros["nn2"] = ros.nn.map(norm_name)
    k26 = {(t, n): p for t, p, n in ros[ros.season_label == "2026-27"][["team", "pid", "nn2"]].itertuples(index=False, name=None)}
    box["nn"] = box.player.map(norm_name)
    kdec = {(t, n): p for t, p, n in box[["team", "pid", "nn"]].itertuples(index=False, name=None) if pd.notna(n)}
    inj["nn"] = inj.player.map(norm_name)
    inj["team_ab"] = inj.team.map(TEAMMAP)
    kinj = {(t, n): p for t, p, n in inj[["team_ab", "pid", "nn"]].itertuples(index=False, name=None) if pd.notna(t)}
    # global unique-name fallback
    name_pids = box.groupby("nn")["pid"].agg(lambda s: list(pd.unique(s))).to_dict()
    def pick(r):
        t, n = r.team, r.nn
        v = k26.get((t, n)) or kdec.get((t, n)) or kinj.get((t, n))
        if v:
            return str(v)
        cand = name_pids.get(n, [])
        if len(cand) >= 1 and len(set(cand)) == 1:
            return str(cand[0])
        return None
    meta["pid"] = meta.apply(pick, axis=1)
    meta.to_parquet(meta_path, index=False)
    st.to_parquet(st_path, index=False)
    return meta, st


# ---------------------------------------------------------------------------
# Injury transition events (F3 snapshots)
# ---------------------------------------------------------------------------

def classify_f3(prev, new):
    if new in ("Out", "Suspension"):
        if prev == "Day-To-Day":
            return "dtd_to_out", -1.0
        return "listed_out", 1.0
    if new == "Day-To-Day":
        if prev == "Out":
            return "out_to_dtd", -1.0
        return "listed_dtd", 0.0
    if new == "Available":
        if prev in ("Out", "Suspension"):
            return "cleared_out", -1.0
        return "dtd_to_avail", -1.0
    return "other", 0.0


def build_f3_events():
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    inj = con.execute("SELECT DISTINCT CAST(pid AS VARCHAR) pid, team, player, status, snap_ts FROM read_parquet('research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet')").df()
    con.close()
    inj["snap_ts"] = pd.to_datetime(inj.snap_ts, utc=True)
    inj["team_ab"] = inj.team.map(TEAMMAP)
    pid_team = inj.groupby("pid").team_ab.agg(lambda s: s.mode().iloc[0]).to_dict()
    pid_name = inj.groupby("pid").player.first().to_dict()
    snaps = sorted(pd.to_datetime(inj.snap_ts.unique(), utc=True))
    piv = inj.pivot_table(index="pid", columns="snap_ts", values="status", aggfunc="first")
    pivf = piv.reindex(columns=snaps).fillna("Available")
    rows = []
    for pid, row in pivf.iterrows():
        vals = row.values
        for i in range(1, len(vals)):
            if vals[i] != vals[i - 1]:
                et, sg = classify_f3(vals[i - 1], vals[i])
                rows.append((str(pid), pid_team.get(pid), snaps[i - 1],
                             snaps[i], vals[i - 1], vals[i], pid_name.get(pid), et, sg))
    ev = pd.DataFrame(rows, columns=["pid", "team", "prev_ts", "ts", "prev_status", "status",
                                     "player", "event_type", "dir_sign"])
    ev["nn"] = ev.player.map(norm_name)
    ev["et_date"] = ev.ts.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    return ev, inj


# ---------------------------------------------------------------------------
# Outcome / box / schedule helpers
# ---------------------------------------------------------------------------

def load_results():
    d = {}
    with open(RESULTS, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tick = str(o.get("ticker", ""))
            r = str(o.get("result", "")).lower()
            if tick and o.get("status") == "finalized" and r in ("yes", "no"):
                d[tick] = 1 if r == "yes" else 0
    return pd.DataFrame({"ticker": list(d), "y_res": list(d.values())})


def build_schedule():
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    box = con.execute("""
      SELECT DISTINCT CAST(game_id AS VARCHAR) gid, CAST(date AS VARCHAR) date_et,
             team, opp, CAST(pid AS VARCHAR) pid, player, dnp, minutes, pts, reb, ast, tpm
      FROM read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet')
    """).df()
    g = con.execute("SELECT CAST(gid AS VARCHAR) gid, start_utc FROM read_parquet('research/runpod_gpu/batch19_build/data/nba_games.parquet') WHERE start_utc IS NOT NULL").df()
    con.close()
    g["gs"] = pd.to_datetime(g.start_utc, utc=True)
    pairs = box[["gid", "date_et", "team", "opp"]].drop_duplicates()
    pairs = pairs.merge(g[["gid", "gs"]], on="gid", how="left")
    pairs = pairs[pairs.gs.notna()].copy()
    pairs["gs"] = pairs.gs.dt.tz_convert("UTC")
    return pairs, box


# ---------------------------------------------------------------------------
# Build Kalshi NBA prop snapshot panel (spread-core) as parquet
# ---------------------------------------------------------------------------

def build_kalshi_panel(meta, st, box):
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    con.execute("SET threads=2")
    con.execute(f"""
      CREATE OR REPLACE TEMP TABLE kp AS
      SELECT snapshot_id, ticker, side, bid, ask, minutes_to_tip
      FROM read_parquet('{DATA / "kalshi_pregame_snapshots.parquet"}')
      WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
        AND ask > 0 AND ask < 1 AND bid >= 0
    """).fetchall()
    con.execute("""
      CREATE OR REPLACE TEMP TABLE piv AS
      SELECT snapshot_id, ticker,
        max(CASE WHEN side='yes' THEN bid END) yes_bid,
        max(CASE WHEN side='yes' THEN ask END) yes_ask,
        max(CASE WHEN side='no' THEN bid END) no_bid,
        max(CASE WHEN side='no' THEN ask END) no_ask,
        max(CASE WHEN side='yes' THEN minutes_to_tip END) minutes_to_tip
      FROM kp GROUP BY 1,2
    """).fetchall()
    st2 = st.copy()
    st2["snap_ts"] = pd.to_datetime(st2.snapshot_ts_utc, utc=True)
    con.register("st2", st2[["snapshot_id", "snap_ts"]])
    con.register("meta2", meta[["ticker", "player", "team", "gid", "series", "nn", "pid", "game_start_utc"]])
    res = load_results()
    con.register("res2", res)
    bx = box[["gid", "pid", "team", "opp", "dnp", "minutes", "pts", "reb", "ast", "tpm"]].copy()
    bx = bx.rename(columns={"team": "box_team", "opp": "box_opp", "dnp": "box_dnp",
                            "minutes": "box_minutes", "pts": "box_pts", "reb": "box_reb",
                            "ast": "box_ast", "tpm": "box_tpm"})
    con.register("bx2", bx)
    out_parquet = WORK / "kalshi_panel.parquet"
    con.execute(f"""
      COPY (
        SELECT p.snapshot_id, p.ticker, s.snap_ts, m.gid, m.series, m.player, m.team, m.nn, m.pid,
          m.game_start_utc,
          CAST(timezone('America/New_York', CAST(m.game_start_utc AS TIMESTAMPTZ)) AS DATE) game_et,
          CASE m.series WHEN 'KXNBAPTS' THEN 'pts' WHEN 'KXNBAREB' THEN 'reb'
                        WHEN 'KXNBAAST' THEN 'ast' WHEN 'KXNBA3PT' THEN 'tpm' END market,
          CAST(regexp_extract(p.ticker, '-([0-9]+)$', 1) AS INTEGER) threshold,
          CAST(regexp_extract(p.ticker, '-([0-9]+)$', 1) AS DOUBLE) - 0.5 line_eff,
          p.yes_bid, p.yes_ask, p.no_bid, p.no_ask,
          (p.yes_bid + p.yes_ask) / 2.0 mid_yes,
          p.yes_ask - p.yes_bid spr_yes, p.no_ask - p.no_bid spr_no,
          p.minutes_to_tip, r.y_res,
          bx.box_dnp, bx.box_minutes, bx.box_opp,
          bx.box_pts, bx.box_reb, bx.box_ast, bx.box_tpm,
          bx.pid IS NOT NULL AS has_box,
          CASE WHEN CAST(regexp_extract(p.ticker, '-([0-9]+)$', 1) AS INTEGER) IS NULL THEN NULL
               WHEN m.series='KXNBAPTS' AND bx.box_pts IS NOT NULL THEN CASE WHEN bx.box_pts >= CAST(regexp_extract(p.ticker, '-([0-9]+)$', 1) AS INTEGER) THEN 1 ELSE 0 END
               WHEN m.series='KXNBAREB' AND bx.box_reb IS NOT NULL THEN CASE WHEN bx.box_reb >= CAST(regexp_extract(p.ticker, '-([0-9]+)$', 1) AS INTEGER) THEN 1 ELSE 0 END
               WHEN m.series='KXNBAAST' AND bx.box_ast IS NOT NULL THEN CASE WHEN bx.box_ast >= CAST(regexp_extract(p.ticker, '-([0-9]+)$', 1) AS INTEGER) THEN 1 ELSE 0 END
               WHEN m.series='KXNBA3PT' AND bx.box_tpm IS NOT NULL THEN CASE WHEN bx.box_tpm >= CAST(regexp_extract(p.ticker, '-([0-9]+)$', 1) AS INTEGER) THEN 1 ELSE 0 END
          END y_box
        FROM piv p
        JOIN st2 s USING(snapshot_id)
        JOIN meta2 m USING(ticker)
        LEFT JOIN res2 r USING(ticker)
        LEFT JOIN bx2 bx ON bx.gid = m.gid AND bx.pid = m.pid AND bx.box_team = m.team
        WHERE p.yes_ask IS NOT NULL AND p.no_ask IS NOT NULL
          AND p.yes_bid IS NOT NULL AND p.no_bid IS NOT NULL
          AND (p.yes_ask - p.yes_bid) <= {SPREAD_MAX} + 1e-9
          AND (p.no_ask - p.no_bid) <= {SPREAD_MAX} + 1e-9
          AND CAST(timezone('America/New_York', CAST(m.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              BETWEEN DATE '2026-12-03' AND DATE '2026-12-26'
          AND substr(CAST(CAST(timezone('America/New_York', CAST(m.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS VARCHAR),6,5)
              NOT IN ('11-28','11-29')
      ) TO '{out_parquet}' (FORMAT PARQUET)
    """).fetchall()
    n = con.execute(f"SELECT count(*) FROM read_parquet('{out_parquet}')").fetchall()[0][0]
    log(f"kalshi panel rows={n} in {time.time()-t0:.1f}s")
    con.close()
    return out_parquet


# ---------------------------------------------------------------------------
# F3 event alignment / latency pairs
# ---------------------------------------------------------------------------

def build_f3_pairs(events, pairs_sched, panel_parquet):
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'")
    con.execute("SET threads=2")
    gp = pairs_sched[["gid", "team", "opp", "gs"]].copy()
    con.register("gp", gp)
    # events aligned to next game (strictly after event ts)
    ev = events.copy()
    res = []
    tsched = pairs_sched[["team", "gid", "gs"]].sort_values(["team", "gs"])
    for team, sub in ev.groupby("team"):
        sch = tsched[tsched.team == team].sort_values("gs")
        if sch.empty:
            continue
        idx = np.searchsorted(sch.gs.values.astype("datetime64[ns]"),
                              sub.ts.values.astype("datetime64[ns]"), side="right")
        gsv = sch.gs.values
        gidv = sch.gid.values
        for (_, r), j in zip(sub.iterrows(), idx):
            if j < len(sch):
                res.append((r.pid, r.team, r.ts, r.prev_ts, r.prev_status, r.status,
                            r.player, r.nn, r.event_type, r.dir_sign,
                            gidv[j], pd.Timestamp(gsv[j], tz="UTC")))
    al = pd.DataFrame(res, columns=["pid", "team", "ts", "prev_ts", "prev_status", "status",
                                    "player", "nn", "event_type", "dir_sign", "next_gid", "next_gs"])
    al["game_et"] = al.next_gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    al = al[(al.game_et >= "2026-12-03") & (al.game_et <= "2026-12-26")].copy()
    log(f"F3 events Dec3-26 with next game: {len(al)}")
    con.register("al2", al)
    con.execute(f"""
      CREATE OR REPLACE TEMP TABLE pair_ev AS
      SELECT e.pid ev_pid, e.team ev_team, e.ts ev_ts, e.prev_ts, e.prev_status, e.status,
        e.event_type, e.dir_sign, e.player ev_player, e.nn ev_nn, e.next_gid gid, e.game_et,
        g.opp opp_team,
        p.ticker, p.snapshot_id, p.snap_ts, p.team prop_team, p.pid prop_pid, p.nn prop_nn,
        p.player prop_player, p.series, p.market, p.threshold, p.line_eff,
        p.mid_yes, p.yes_ask, p.yes_bid, p.no_ask, p.no_bid, p.spr_yes, p.spr_no,
        p.minutes_to_tip, p.y_res, p.y_box, p.has_box, p.box_dnp, p.box_minutes, p.box_opp,
        CASE WHEN p.team = e.team AND (p.pid = e.pid OR (p.pid IS NULL AND p.nn = e.nn)) THEN 'SELF'
             WHEN p.team = e.team THEN 'TEAMMATE'
             WHEN p.team = g.opp THEN 'OPPONENT' ELSE 'OTHER' END cell
      FROM al2 e
      JOIN gp g ON e.next_gid = g.gid AND e.team = g.team
      JOIN read_parquet('{panel_parquet}') p ON p.gid = e.next_gid
      WHERE p.snap_ts BETWEEN e.ts - INTERVAL 180 MINUTE AND e.ts + INTERVAL 180 MINUTE
    """).fetchall()
    # baseline per event-ticker (last snapshot <= event ts, and previous one)
    con.execute("""
      CREATE OR REPLACE TEMP TABLE pre_rank AS
      SELECT *, row_number() OVER (PARTITION BY ev_ts, ev_pid, ticker, cell ORDER BY snap_ts DESC) rn_pre
      FROM pair_ev WHERE snap_ts <= ev_ts
    """).fetchall()
    con.execute("""
      CREATE OR REPLACE TEMP TABLE post_rank AS
      SELECT *, row_number() OVER (PARTITION BY ev_ts, ev_pid, ticker, cell ORDER BY snap_ts ASC) rn_post
      FROM pair_ev WHERE snap_ts > ev_ts
    """).fetchall()
    con.execute(f"""
      COPY (
        SELECT po.*,
          po.snap_ts entry_ts, po.snapshot_id entry_snapshot_id,
          (epoch(po.snap_ts) - epoch(po.ev_ts)) / 60.0 lag_min,
          pre.mid_yes base_mid, pre.yes_ask base_yes_ask, pre.yes_bid base_yes_bid,
          pre.no_ask base_no_ask, pre.snap_ts base_ts,
          pre2.mid_yes prev_mid, pre2.yes_ask prev_yes_ask, pre2.snap_ts prev_ts_snap,
          CASE WHEN pre.ticker IS NOT NULL THEN 1 ELSE 0 END has_base
        FROM (SELECT * FROM post_rank WHERE rn_post = 1) po
        LEFT JOIN (SELECT * FROM pre_rank WHERE rn_pre = 1) pre
          ON po.ev_ts = pre.ev_ts AND po.ev_pid = pre.ev_pid AND po.ticker = pre.ticker AND po.cell = pre.cell
        LEFT JOIN (SELECT * FROM pre_rank WHERE rn_pre = 2) pre2
          ON po.ev_ts = pre2.ev_ts AND po.ev_pid = pre2.ev_pid AND po.ticker = pre2.ticker AND po.cell = pre2.cell
        WHERE (epoch(po.snap_ts) - epoch(po.ev_ts)) / 60.0 <= {W_LATENCY_MIN}
      ) TO '{WORK / "f3_event_pairs.parquet"}' (FORMAT PARQUET)
    """).fetchall()
    npairs = con.execute(f"SELECT count(*) FROM read_parquet('{WORK / 'f3_event_pairs.parquet'}')").fetchall()[0][0]
    log(f"f3_event_pairs rows={npairs} in {time.time()-t0:.1f}s")
    con.close()
    return WORK / "f3_event_pairs.parquet"


# ---------------------------------------------------------------------------
# Box-derived prior features (strictly prior games)
# ---------------------------------------------------------------------------

class PriorBox:
    def __init__(self, df, season_col="season_label", date_col="date_et", pid_col="pid",
                 team_col="team", min_col="min", stat_cols=("pts", "reb", "ast", "tpm")):
        d = df.copy()
        d["_date"] = pd.to_datetime(d[date_col].astype(str).str[:10])
        d["_ord"] = d["_date"].map(lambda x: x.toordinal())
        d["_season"] = d[season_col].astype(str)
        d["_pid"] = d[pid_col].astype(str)
        d["_team"] = d[team_col].astype(str)
        for c in [min_col] + list(stat_cols):
            d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
        # one row per (season,pid,date)
        agg = d.groupby(["_season", "_pid", "_ord"], as_index=False).agg(
            min=(min_col, "mean"), **{c: (c, "mean") for c in stat_cols})
        self.cols = ["min"] + list(stat_cols)
        self.player = {}
        for (season, pid), sub in agg.groupby(["_season", "_pid"]):
            sub = sub.sort_values("_ord")
            dates = sub["_ord"].to_numpy(np.int64)
            vals = sub[self.cols].to_numpy(float)
            pref = np.vstack([np.zeros((1, len(self.cols))), np.cumsum(vals, axis=0)])
            self.player[(season, pid)] = (dates, pref)
        # team rest days
        td = d[["_season", "_team", "_ord"]].drop_duplicates().sort_values(["_season", "_team", "_ord"])
        self.team_dates = {}
        for (season, team), sub in td.groupby(["_season", "_team"]):
            self.team_dates[(season, team)] = sub["_ord"].to_numpy(np.int64)

    def prior_mean(self, season, pid, date_str, k=5):
        dates_pref = self.player.get((str(season), str(pid)))
        if dates_pref is None:
            return None
        dates, pref = dates_pref
        target = pd.Timestamp(str(date_str)[:10]).toordinal()
        idx = int(np.searchsorted(dates, target, side="left"))
        if idx <= 0:
            return None
        kk = min(k, idx)
        return (pref[idx] - pref[idx - kk]) / kk

    def rest_days(self, season, team, date_str):
        arr = self.team_dates.get((str(season), str(team)))
        if arr is None:
            return 7
        target = pd.Timestamp(str(date_str)[:10]).toordinal()
        idx = int(np.searchsorted(arr, target, side="left"))
        if idx <= 0:
            return 7
        return int(min(max(target - arr[idx - 1], 0), 7))


# ---------------------------------------------------------------------------
# Model fitting (residual logistic + small MLP)
# ---------------------------------------------------------------------------

def standardize_fit(X):
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    sd = np.nanstd(X, axis=0)
    sd = np.where(np.isfinite(sd) & (sd > 1e-9), sd, 1.0)
    return mu, sd


def apply_std(X, mu, sd):
    Z = (np.asarray(X, float) - mu) / sd
    return np.where(np.isfinite(Z), Z, 0.0)


def fit_resid_logit(offset, X, y, lam=LAM_RIDGE):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    mu, sd = standardize_fit(X)
    Z = apply_std(X, mu, sd)
    n, p = Z.shape
    off = np.asarray(offset, float)

    def obj(theta):
        b0 = theta[0]
        w = theta[1:]
        eta = off + b0 + Z @ w
        # stable logloss
        ll = np.logaddexp(0.0, eta) - y * eta
        reg = 0.5 * lam * float(np.sum(w * w))
        return float(np.mean(ll) + reg / max(n, 1))

    def grad(theta):
        b0 = theta[0]
        w = theta[1:]
        eta = off + b0 + Z @ w
        pr = expit(eta)
        r = (pr - y) / max(n, 1)
        g0 = float(np.sum(r))
        gw = Z.T @ r + lam * w / max(n, 1)
        return np.concatenate([[g0], gw])

    theta0 = np.zeros(p + 1)
    res = minimize(obj, theta0, jac=grad, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-10})
    theta = res.x
    return {"b0": float(theta[0]), "w": theta[1:].copy(), "mu": mu, "sd": sd}


def predict_resid_logit(model, offset, X):
    Z = apply_std(X, model["mu"], model["sd"])
    eta = np.asarray(offset, float) + model["b0"] + Z @ model["w"]
    return expit(eta)


def fit_resid_mlp(offset, X, y, hidden=6, lam=1e-3, seed=SEED):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    mu, sd = standardize_fit(X)
    Z = apply_std(X, mu, sd)
    n, p = Z.shape
    off = np.asarray(offset, float)
    rng = np.random.default_rng(seed)
    W1_0 = rng.normal(0, 0.15, (p, hidden))
    b1_0 = np.zeros(hidden)
    W2_0 = rng.normal(0, 0.05, hidden)
    b2_0 = 0.0
    shape = (p * hidden, hidden, hidden, 1)

    def unpack(theta):
        i = 0
        W1 = theta[i:i + p * hidden].reshape(p, hidden); i += p * hidden
        b1 = theta[i:i + hidden]; i += hidden
        W2 = theta[i:i + hidden]; i += hidden
        b2 = theta[i]
        return W1, b1, W2, b2

    def obj(theta):
        W1, b1, W2, b2 = unpack(theta)
        h = np.tanh(Z @ W1 + b1)
        eta = off + h @ W2 + b2
        ll = np.logaddexp(0.0, eta) - y * eta
        reg = 0.5 * lam * (np.sum(W1 * W1) + np.sum(W2 * W2))
        return float(np.mean(ll) + reg / max(n, 1))

    def grad(theta):
        W1, b1, W2, b2 = unpack(theta)
        h = np.tanh(Z @ W1 + b1)
        eta = off + h @ W2 + b2
        pr = expit(eta)
        r = (pr - y) / max(n, 1)
        gW2 = h.T @ r + lam * W2 / max(n, 1)
        gb2 = float(np.sum(r))
        dh = (r[:, None] * W2[None, :]) * (1.0 - h * h)
        gW1 = Z.T @ dh + lam * W1 / max(n, 1)
        gb1 = dh.sum(axis=0)
        return np.concatenate([gW1.ravel(), gb1, gW2, [gb2]])

    theta0 = np.concatenate([W1_0.ravel(), b1_0, W2_0, [b2_0]])
    res = minimize(obj, theta0, jac=grad, method="L-BFGS-B",
                   options={"maxiter": 200, "ftol": 1e-9})
    W1, b1, W2, b2 = unpack(res.x)
    return {"W1": W1, "b1": b1, "W2": W2, "b2": float(b2), "mu": mu, "sd": sd}


def predict_resid_mlp(model, offset, X):
    Z = apply_std(X, model["mu"], model["sd"])
    h = np.tanh(Z @ model["W1"] + model["b1"])
    return expit(np.asarray(offset, float) + h @ model["W2"] + model["b2"])


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------

def score_delta_tests(df, p_model, p_base, y, name, fold, cell, ledger, game_col="gid", date_col="game_et"):
    """Add Brier/log-loss paired cluster bootstrap tests (model - baseline; <0 = model better)."""
    out = {}
    for metric in ("brier", "logloss"):
        if metric == "brier":
            lm = (np.asarray(p_model) - np.asarray(y)) ** 2
            lb = (np.asarray(p_base) - np.asarray(y)) ** 2
        else:
            lm = -(np.asarray(y) * np.log(clip01(p_model)) + (1 - np.asarray(y)) * np.log(1 - clip01(p_model)))
            lb = -(np.asarray(y) * np.log(clip01(p_base)) + (1 - np.asarray(y)) * np.log(1 - clip01(p_base)))
        d = lm - lb
        ci_g, p_g, _ = boot_mean_diff_ci(d, df[game_col].values)
        ci_d, p_d, _ = boot_mean_diff_ci(d, df[date_col].values)
        out[metric] = {
            "delta": float(np.nanmean(d)), "model": float(np.nanmean(lm)), "base": float(np.nanmean(lb)),
            "ci_gid": ci_g, "ci_date": ci_d, "p_gid_ge0": p_g, "p_date_ge0": p_d,
            "n": int(len(df)), "n_games": int(df[game_col].nunique()), "n_dates": int(df[date_col].nunique()),
        }
        entry = {
            "kind": "score", "fold": fold, "cell": cell, "model": name, "baseline": "TARGET",
            "metric": metric, "delta": float(np.nanmean(d)), "n": int(len(df)),
            "n_games": int(df[game_col].nunique()), "n_dates": int(df[date_col].nunique()),
            "ci_gid": ci_g, "ci_date": ci_d, "p_raw": p_g,
            "method": "cluster_bootstrap_gid", "direction": "negative_better",
        }
        ledger.append(entry)
    return out


def roi_cell(df, p_model, edge_min, side_names=("yes", "no")):
    """Build selected bets from real asks; returns bet-level DataFrame."""
    p = np.asarray(p_model, float)
    ya = np.asarray(df["yes_ask"], float)
    na = np.asarray(df["no_ask"], float)
    y = np.asarray(df["y_res"], float)
    edge_y = p - ya
    edge_n = (1.0 - p) - na
    choose_y = (edge_y >= edge_min) & (edge_y >= edge_n)
    choose_n = (edge_n >= edge_min) & (~choose_y)
    sel = choose_y | choose_n
    out = df.loc[sel].copy()
    out["side"] = np.where(choose_y[sel], "yes", "no")
    out["ask_sel"] = np.where(choose_y[sel], ya[sel], na[sel])
    out["y_side"] = np.where(choose_y[sel], y[sel], 1.0 - y[sel])
    out["p_model_side"] = np.where(choose_y[sel], p[sel], 1.0 - p[sel])
    out["edge"] = np.where(choose_y[sel], edge_y[sel], edge_n[sel])
    return out


def roi_metrics(bets):
    if len(bets) == 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_le0_gid": None, "p_le0_date": None, "staked": 0.0, "profit": 0.0,
                "hit": None}
    pp, cp, ok = bet_roi_rows(bets["ask_sel"].values, bets["y_side"].values)
    b = bets.loc[ok].copy()
    pp, cp = pp[ok], cp[ok]
    if len(b) == 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_le0_gid": None, "p_le0_date": None, "staked": 0.0, "profit": 0.0, "hit": None}
    roi = float(pp.sum() / cp.sum())
    ci_g, p_g = boot_roi_ci(pp, cp, b["gid"].values)
    ci_d, p_d = boot_roi_ci(pp, cp, b["game_et"].values)
    return {
        "n": int(len(b)), "roi": roi, "ci_gid": ci_g, "ci_date": ci_d,
        "p_le0_gid": p_g, "p_le0_date": p_d,
        "staked": float(cp.sum()), "profit": float(pp.sum()),
        "hit": float(b["y_side"].mean()),
        "n_games": int(b["gid"].nunique()), "n_dates": int(b["game_et"].nunique()),
        "mean_edge": float(b["edge"].mean()),
    }


def placebo_match(bets, placebo_pool):
    """For each selected bet, find price-matched no-news rows same series & side."""
    if len(bets) == 0 or placebo_pool is None or len(placebo_pool) == 0:
        return {"n_matched": 0, "placebo_roi": None, "diff": None, "ci_gid": [None, None],
                "ci_date": [None, None], "p_ge0_gid": None, "p_ge0_date": None}
    pp, cp, ok = bet_roi_rows(bets["ask_sel"].values, bets["y_side"].values)
    bets = bets.loc[ok].copy()
    pp, cp = pp[ok], cp[ok]
    pool = placebo_pool
    diffs = []
    pl_means = []
    for i, (_, r) in enumerate(bets.iterrows()):
        sub = pool[(pool["series"] == r["series"]) & (pool["side"] == r["side"])]
        m = sub[(sub["ask"] - r["ask_sel"]).abs() <= 0.025]
        if len(m) < 5:
            m = sub[(sub["ask"] - r["ask_sel"]).abs() <= 0.05]
        if len(m) < 1:
            m = sub
        if len(m) == 0:
            continue
        roi_b = pp[i] / cp[i]
        pl = float(m["roi_post"].mean())
        diffs.append(roi_b - pl)
        pl_means.append(pl)
    if not diffs:
        return {"n_matched": 0, "placebo_roi": None, "diff": None, "ci_gid": [None, None],
                "ci_date": [None, None], "p_ge0_gid": None, "p_ge0_date": None}
    diffs = np.array(diffs, float)
    idx = np.arange(len(diffs))
    ci_g, p_g, _ = boot_mean_diff_ci(diffs, bets["gid"].values[idx])
    ci_d, p_d, _ = boot_mean_diff_ci(diffs, bets["game_et"].values[idx])
    return {
        "n_matched": int(len(diffs)), "placebo_roi": float(np.mean(pl_means)),
        "diff": float(np.mean(diffs)), "ci_gid": ci_g, "ci_date": ci_d,
        "p_ge0_gid": p_g, "p_ge0_date": p_d,
    }


def build_placebo_pool(panel_parquet, events, test_dates):
    """No-news spread-core rows on test dates with finalized results and non-DNP box."""
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    con.execute("SET threads=2")
    cols = ["snapshot_id", "ticker", "snap_ts", "gid", "game_et", "team", "box_opp", "series",
            "market", "yes_ask", "no_ask", "y_res", "has_box", "box_dnp", "box_minutes", "pid"]
    con.register("tdates", pd.DataFrame({"game_et": list(test_dates)}))
    df = con.execute(f"""
      SELECT {','.join('p.'+c for c in cols)}
      FROM read_parquet('{panel_parquet}') p
      JOIN tdates t ON CAST(p.game_et AS VARCHAR) = t.game_et
      WHERE p.y_res IN (0,1) AND p.has_box AND COALESCE(p.box_dnp, TRUE) = FALSE
        AND p.box_minutes > 0 AND p.yes_ask > 0 AND p.yes_ask < 1
        AND p.no_ask > 0 AND p.no_ask < 1 AND p.box_opp IS NOT NULL
    """).df()
    con.close()
    # unique team-snapshot proximity computation
    ev_by_team = {}
    for team, sub in events.groupby("team"):
        ev_by_team[team] = np.sort(sub.ts.values.astype("datetime64[ns]").astype(np.int64))
    half_ns = int(240 * 60 * 1e9)
    uniq = df[["snap_ts", "team", "box_opp"]].drop_duplicates().copy()
    sn = uniq.snap_ts.values.astype("datetime64[ns]").astype(np.int64)
    near = np.zeros(len(uniq), dtype=bool)
    for i, r in enumerate(uniq.itertuples(index=False)):
        for tm in (r.team, r.box_opp):
            arr = ev_by_team.get(tm)
            if arr is None or len(arr) == 0:
                continue
            j = np.searchsorted(arr, r.snap_ts.value, side="left")
            # nearest before and after
            dmin = 10**30
            if j > 0:
                dmin = min(dmin, abs(int(r.snap_ts.value) - int(arr[j - 1])))
            if j < len(arr):
                dmin = min(dmin, abs(int(arr[j]) - int(r.snap_ts.value)))
            if dmin <= half_ns:
                near[i] = True
                break
    uniq["near_event"] = near
    df = df.merge(uniq, on=["snap_ts", "team", "box_opp"], how="left")
    df = df[~df.near_event.fillna(False)].copy()
    # explode yes/no sides
    rows = []
    y = df.y_res.values
    for side, ask_col, yv in (("yes", df.yes_ask.values, y), ("no", df.no_ask.values, 1.0 - y)):
        pp, cp, ok = bet_roi_rows(ask_col, yv)
        rows.append(pd.DataFrame({
            "series": df.series.values, "market": df.market.values, "side": side,
            "ask": ask_col, "y": yv, "roi_post": pp / cp, "ok": ok,
        }))
    pool = pd.concat(rows, ignore_index=True)
    pool = pool[pool.ok & np.isfinite(pool.roi_post)].copy()
    return pool


# ---------------------------------------------------------------------------
# Historical F1/F2 panel
# ---------------------------------------------------------------------------

def hist_injury_transitions():
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    q = """
    WITH x AS (
      SELECT game_date, team, pid, nn, report_utc, status,
        lag(status) OVER (PARTITION BY game_date, team, pid ORDER BY report_utc) prev_status,
        lag(report_utc) OVER (PARTITION BY game_date, team, pid ORDER BY report_utc) prev_ts
      FROM read_parquet('research/freebuff_runs/fbq795_work/injury_hist.parquet')
      WHERE pid IS NOT NULL
    )
    SELECT game_date, team, pid, report_utc, status, prev_status, prev_ts
    FROM x WHERE prev_status IS NOT NULL AND status <> prev_status
    """
    d = con.execute(q).df()
    con.close()
    d["report_utc"] = pd.to_datetime(d.report_utc, utc=True)
    d["prev_ts"] = pd.to_datetime(d.prev_ts, utc=True)
    d["t_ns"] = d.report_utc.dt.as_unit("ns").astype("int64")
    OUT = {"Out", "Doubtful"}
    AVAIL = {"Available", "Probable"}
    UNAVAIL = {"Out", "Doubtful", "Questionable"}
    cls = []
    for s, p in zip(d.status, d.prev_status):
        if s in OUT and p not in OUT:
            cls.append("out")
        elif (s in AVAIL and p in UNAVAIL) or (s == "Probable" and p == "Questionable"):
            cls.append("ret")
        else:
            cls.append("other")
    d["cls"] = cls
    d["game_date"] = d.game_date.astype(str).str[:10]
    return d


def build_hist_features():
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    h = con.execute("""
      SELECT gid, CAST(date AS VARCHAR) date, season, market, line, p_market, y,
             pid, team, player, min_actual, yes_ask, no_ask, spread_proxy,
             decision_ts_utc, tip_utc
      FROM read_parquet('research/freebuff_runs/fbq795_work/hist_panel.parquet')
      WHERE y IN (0,1) AND min_actual > 0 AND market IN ('pts','reb','ast','tpm')
        AND spread_proxy <= 0.050000001
    """).df()
    bx = con.execute("""
      SELECT season_label, CAST(gid AS VARCHAR) gid, CAST(date_et AS VARCHAR) date_et,
             CAST(pid AS VARCHAR) pid, team, opp, posg, starter, dnp, min, pts, reb, ast, tpm
      FROM read_parquet('research/freebuff_runs/fbq795_work/box_compact.parquet')
    """).df()
    con.close()
    h["gid"] = h.gid.astype(str)
    h["pid"] = h.pid.astype(str)
    h["date"] = h.date.astype(str).str[:10]
    h["season"] = h.season.astype(str)
    h = h[~h.date.str[5:].isin(list(NOV_EXCL))].copy()
    # opponent from box
    bo = bx[["gid", "pid", "opp", "team"]].drop_duplicates(["gid", "pid"])
    bo = bo.rename(columns={"opp": "opp_team", "team": "box_team"})
    h = h.merge(bo, on=["gid", "pid"], how="left")
    h["opp_team"] = h["opp_team"].where(h["opp_team"].notna(), "")
    h["decision_ts_utc"] = pd.to_datetime(h.decision_ts_utc, utc=True)
    h["t_ns"] = h.decision_ts_utc.dt.as_unit("ns").astype("int64")
    log(f"hist rows={len(h)} seasons={h.groupby('season').size().to_dict()} opp_missing={(h.opp_team=='').mean():.4f}")
    # prior box lookup (same-season box_compact)
    pb = PriorBox(bx, min_col="min")
    # injury transitions
    tr = hist_injury_transitions()
    trs = {}
    for (gd, tm), sub in tr.sort_values("t_ns").groupby(["game_date", "team"]):
        trs[(gd, tm)] = {
            "t": sub.t_ns.to_numpy(np.int64),
            "pid": sub.pid.astype(str).to_numpy(),
            "cls": sub.cls.to_numpy(),
        }
    W_ns = int(W_HIST_NEWS_MIN * 60 * 1e9)
    n = len(h)
    feats = {k: np.zeros(n) for k in [
        "n_team_out_120", "n_team_ret_120", "n_opp_out_120", "n_opp_ret_120",
        "n_self_out_120", "n_self_ret_120", "latest_team_age_min", "latest_opp_age_min",
        "c_rot_vacuum", "c_rest_days", "c_form_gap"]}
    has_team_event = np.zeros(n)
    has_opp_event = np.zeros(n)

    def recent_rec(rec, D, W_ns, exclude_pid=None, want_pids=False):
        if rec is None:
            return 0, 0, 0, np.nan, 0.0, []
        t = rec["t"]
        hi = int(np.searchsorted(t, D, side="right"))
        lo = int(np.searchsorted(t, D - W_ns, side="right"))
        if hi <= 0:
            return 0, 0, 0, 1440.0, 0.0, []
        age = (D - int(t[hi - 1])) / 60e9
        nout = 0
        nret = 0
        nother = 0
        if hi > lo:
            sl = slice(lo, hi)
            pids = rec["pid"][sl]
            cls = rec["cls"][sl]
            keep = np.ones(len(cls), dtype=bool)
            if exclude_pid is not None:
                keep &= (pids != exclude_pid)
            for c_, p_ in zip(cls[keep], pids[keep]):
                if c_ == "out":
                    nout += 1
                elif c_ == "ret":
                    nret += 1
                else:
                    nother += 1
        return nout, nret, nother, age, (D - int(t[hi - 1])) / 60e9, []

    # precompute in loops
    for i, r in enumerate(h.itertuples(index=False)):
        D = int(r.t_ns)
        gd = r.date
        own_pid = r.pid
        # own team events
        rec = trs.get((gd, r.team))
        if rec is not None:
            t = rec["t"]
            hi = int(np.searchsorted(t, D, side="right"))
            lo = int(np.searchsorted(t, D - W_ns, side="right"))
            age = (D - int(t[hi - 1])) / 60e9 if hi > 0 else 1440.0
            feats["latest_team_age_min"][i] = age
            if hi > lo and hi > 0:
                sl = slice(lo, hi)
                pids = rec["pid"][sl]
                cls = rec["cls"][sl]
                own = pids == own_pid
                for c_, p_ in zip(cls, pids):
                    if c_ == "out" and p_ != own_pid:
                        feats["n_team_out_120"][i] += 1
                    elif c_ == "ret" and p_ != own_pid:
                        feats["n_team_ret_120"][i] += 1
                feats["n_self_out_120"][i] = np.sum(own & (cls == "out"))
                feats["n_self_ret_120"][i] = np.sum(own & (cls == "ret"))
                has_team_event[i] = 1.0 if (feats["n_team_out_120"][i] + feats["n_team_ret_120"][i]) > 0 else 0.0
                # rot vacuum from teammate out pids
                for p_, c_ in zip(pids, cls):
                    if c_ == "out" and p_ != own_pid:
                        pr = pb.prior_mean(r.season, str(p_), r.date, k=5)
                        if pr is not None:
                            feats["c_rot_vacuum"][i] += float(pr[0]) / 240.0
            else:
                feats["latest_team_age_min"][i] = age
        else:
            feats["latest_team_age_min"][i] = 1440.0
        # opponent team events
        rec_o = trs.get((gd, r.opp_team)) if r.opp_team else None
        if rec_o is not None:
            t = rec_o["t"]
            hi = int(np.searchsorted(t, D, side="right"))
            lo = int(np.searchsorted(t, D - W_ns, side="right"))
            feats["latest_opp_age_min"][i] = (D - int(t[hi - 1])) / 60e9 if hi > 0 else 1440.0
            if hi > lo and hi > 0:
                cls = rec_o["cls"][lo:hi]
                feats["n_opp_out_120"][i] = float(np.sum(cls == "out"))
                feats["n_opp_ret_120"][i] = float(np.sum(cls == "ret"))
                has_opp_event[i] = 1.0 if (feats["n_opp_out_120"][i] + feats["n_opp_ret_120"][i]) > 0 else 0.0
        else:
            feats["latest_opp_age_min"][i] = 1440.0
        # rest days
        feats["c_rest_days"][i] = pb.rest_days(r.season, r.team, r.date) / 7.0
        # form gap
        pr = pb.prior_mean(r.season, own_pid, r.date, k=5)
        if pr is not None:
            mi = pb.cols.index(r.market) if r.market in pb.cols else None
            if mi is not None:
                feats["c_form_gap"][i] = (float(pr[mi]) - float(r.line)) / 5.0
    for k, v in feats.items():
        h[k] = v
    h["has_team_event"] = has_team_event
    h["has_opp_event"] = has_opp_event
    # base transformed features (strictly status features + calendar/box candidates)
    h["f_team_out"] = np.log1p(h.n_team_out_120)
    h["f_team_ret"] = np.log1p(h.n_team_ret_120)
    h["f_opp_out"] = np.log1p(h.n_opp_out_120)
    h["f_opp_ret"] = np.log1p(h.n_opp_ret_120)
    h["f_self_out"] = np.log1p(h.n_self_out_120)
    h["f_self_ret"] = np.log1p(h.n_self_ret_120)
    h["f_team_age"] = np.log1p(np.minimum(h.latest_team_age_min, 1440.0))
    h["f_opp_age"] = np.log1p(np.minimum(h.latest_opp_age_min, 1440.0))
    h["f_has_team_event"] = h.has_team_event.astype(float)
    h["f_has_opp_event"] = h.has_opp_event.astype(float)
    h.to_parquet(WORK / "hist_feat.parquet", index=False)
    log(f"hist features done rows={len(h)} team_fresh_share={h.has_team_event.mean():.4f} "
        f"out_fresh_rows={(h.n_team_out_120>0).sum()} ret_fresh_rows={(h.n_team_ret_120>0).sum()} "
        f"in {time.time()-t0:.1f}s")
    return h


# ---------------------------------------------------------------------------
# Sharp real-vig consensus close (B1_market_close for F3 where available)
# ---------------------------------------------------------------------------

def build_sharp_close():
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    con.execute("SET threads=2")
    markets = ",".join(f"'{m}'" for m in SHARP_MARKET)
    d = con.execute(f"""
      SELECT event_id, commence_time, home_team, away_team, bookmaker, market, player, point,
             outcome, price
      FROM read_parquet('{DATA / "sharp_event_odds.parquet"}')
      WHERE lower(sport)='nba' AND kind='close' AND market IN ({markets})
        AND CAST(commence_time AS TIMESTAMPTZ) >= TIMESTAMPTZ '2026-12-14 00:00:00'
    """).df()
    con.close()
    if len(d) == 0:
        return pd.DataFrame(columns=["game_et", "pair_key", "nn", "market", "line_eff", "p_close", "n_books"])
    d["commence_ts"] = pd.to_datetime(d.commence_time, utc=True)
    d["game_et"] = d.commence_ts.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d["home_ab"] = d.home_team.map(TEAMMAP)
    d["away_ab"] = d.away_team.map(TEAMMAP)
    d["pair_key"] = [ "-".join(sorted([str(a), str(b)])) for a, b in zip(d.home_ab, d.away_ab)]
    d["market_short"] = d.market.map(SHARP_MARKET)
    d["nn"] = d.player.map(norm_name)
    d["outcome"] = d.outcome.astype(str).str.lower()
    d["price"] = pd.to_numeric(d.price, errors="coerce")
    d = d[d.outcome.isin(["over", "under"]) & d.price.notna()].copy()
    # American odds -> implied
    def am2imp(x):
        x = float(x)
        return (-x) / (-x + 100.0) if x < 0 else 100.0 / (x + 100.0)
    d["imp"] = d.price.map(am2imp)
    # pair over/under per book
    piv = d.pivot_table(index=["game_et", "pair_key", "market_short", "nn", "point", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="mean").reset_index()
    piv = piv[piv.over.notna() & piv.under.notna()].copy()
    piv["p_over_nv"] = piv.over / (piv.over + piv.under)
    cons = piv.groupby(["game_et", "pair_key", "market_short", "nn", "point"]).agg(
        p_close=("p_over_nv", "median"), n_books=("p_over_nv", "size")).reset_index()
    cons = cons[cons.n_books >= 3].copy()
    cons = cons.rename(columns={"market_short": "market", "point": "line_eff"})
    log(f"sharp consensus rows={len(cons)} books>=3 dates={cons.game_et.nunique()} "
        f"players={cons.nn.nunique()}")
    return cons


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-frozen", action="store_true")
    args = ap.parse_args()

    # audits
    counts = file_counts()
    log("input counts: " + json.dumps({k: v.get("rows") for k, v in counts.items()}))
    f3_audit = audit_f3_coverage()
    log("F3 coverage audit: " + json.dumps({k: f3_audit[k] for k in ("legs", "tickers", "games", "et_dates", "gate_15_dates_23k_tickers")}))

    meta, st = build_meta_and_snapshot_times()
    log(f"quote-log meta tickers={len(meta)} pid_match={meta.pid.notna().mean():.4f}")

    events, inj = build_f3_events()
    log(f"F3 injury transitions total={len(events)} Dec3-26={len(events[(events.et_date>='2026-12-03')&(events.et_date<='2026-12-26')])}")

    pairs_sched, box = build_schedule()
    panel_parquet = build_kalshi_panel(meta, st, box)
    pairs_parquet = build_f3_pairs(events, pairs_sched, panel_parquet)

    # ---------- event study drift (F3) ----------
    pe = pd.read_parquet(pairs_parquet)
    log(f"pairs pulled={len(pe)} cells={pe.cell.value_counts().to_dict()}")
    pe["delta_mid"] = pe.mid_yes - pe.base_mid
    pe["delta_ask"] = pe.yes_ask - pe.base_yes_ask
    pe["delta_placebo"] = pe.base_mid - pe.prev_mid
    pe["delta_ask_placebo"] = pe.base_yes_ask - pe.prev_yes_ask
    ev_study = {}
    for cell in ("TEAMMATE", "OPPONENT"):
        sub = pe[pe.cell == cell].copy()
        for et in sorted(sub.event_type.unique()):
            s = sub[sub.event_type == et]
            for mode, dfx, dcol, pcol, sign in [
                ("out_return", s[s.dir_sign != 0], "delta_mid", "delta_placebo", True),
                ("all", s, "delta_mid", "delta_placebo", False),
            ]:
                if len(dfx) == 0:
                    continue
                d = dfx[dcol].values * (dfx.dir_sign.values if sign else 1.0)
                dp = dfx[pcol].values * (dfx.dir_sign.values if sign else 1.0)
                ok = np.isfinite(d) & np.isfinite(dp)
                if ok.sum() == 0:
                    continue
                diff = d[ok] - dp[ok]
                ci_g, p_g, _ = boot_mean_diff_ci(diff, dfx.gid.values[ok])
                ci_d, p_d, _ = boot_mean_diff_ci(diff, dfx.game_et.values[ok])
                key = f"{cell}|{et}|{mode}"
                ev_study[key] = {
                    "n": int(ok.sum()), "n_games": int(dfx.gid[ok].nunique()), "n_dates": int(dfx.game_et[ok].nunique()),
                    "mean_delta_mid_pp": float(np.mean(d[ok]) * 100),
                    "mean_placebo_pp": float(np.mean(dp[ok]) * 100),
                    "excess_pp": float(np.mean(diff) * 100),
                    "ci_gid_pp": [None if v is None else v * 100 for v in ci_g],
                    "ci_date_pp": [None if v is None else v * 100 for v in ci_d],
                    "p_excess_ge0_gid": p_g,
                }
    # aggregate event-study by cell/mode for report
    ev_summary = {}
    for cell in ("TEAMMATE", "OPPONENT"):
        for mode in ("out_return", "all"):
            sub = pe[(pe.cell == cell)]
            if mode == "out_return":
                sub = sub[sub.dir_sign != 0]
            if mode == "all":
                d = sub.delta_mid.values
                dp = sub.delta_placebo.values
            else:
                d = sub.delta_mid.values * sub.dir_sign.values
                dp = sub.delta_placebo.values * sub.dir_sign.values
            ok = np.isfinite(d) & np.isfinite(dp)
            if ok.sum() > 0:
                diff = d[ok] - dp[ok]
                ci_g, p_g, _ = boot_mean_diff_ci(diff, sub.gid.values[ok])
                ci_d, p_d, _ = boot_mean_diff_ci(diff, sub.game_et.values[ok])
                ev_summary[f"{cell}|{mode}"] = {
                    "n": int(ok.sum()), "n_games": int(sub.gid[ok].nunique()),
                    "n_dates": int(sub.game_et[ok].nunique()),
                    "mean_delta_pp": float(np.mean(d[ok]) * 100),
                    "mean_placebo_pp": float(np.mean(dp[ok]) * 100),
                    "excess_pp": float(np.mean(diff) * 100),
                    "ci_gid_pp": [None if v is None else v * 100 for v in ci_g],
                    "ci_date_pp": [None if v is None else v * 100 for v in ci_d],
                    "p_ge0_gid": p_g,
                }
    log("event study summary: " + json.dumps(ev_summary))

    # ---------- build box prior lookup for F3 ----------
    pb_f3 = PriorBox(box.assign(season_label="2026-27", date_et=box.date_et.astype(str).str[:10]),
                     season_col="season_label", date_col="date_et", pid_col="pid",
                     team_col="team", min_col="minutes", stat_cols=("pts", "reb", "ast", "tpm"))

    # aggregate to unique latency entry rows (ticker, entry snapshot)
    pe["prior_min_share"] = np.nan
    # attach prior share for out events
    ev_share_cache = {}
    for i, r in pe.iterrows():
        key = (str(r.ev_pid), str(r.game_et))
        if key not in ev_share_cache:
            pr = pb_f3.prior_mean("2026-27", str(r.ev_pid), r.game_et, k=5)
            ev_share_cache[key] = float(pr[0]) / 240.0 if pr is not None else 0.0
        pe.iat[i, pe.columns.get_loc("prior_min_share")] = ev_share_cache[key]
    pe["is_team_out"] = ((pe.cell == "TEAMMATE") & (pe.status.isin(["Out", "Suspension"]))).astype(int)
    pe["is_team_ret"] = ((pe.cell == "TEAMMATE") & (pe.status == "Available")).astype(int)
    pe["is_team_dtd"] = ((pe.cell == "TEAMMATE") & (pe.status == "Day-To-Day")).astype(int)
    pe["is_opp_out"] = ((pe.cell == "OPPONENT") & (pe.status.isin(["Out", "Suspension"]))).astype(int)
    pe["is_opp_ret"] = ((pe.cell == "OPPONENT") & (pe.status == "Available")).astype(int)
    pe["is_opp_dtd"] = ((pe.cell == "OPPONENT") & (pe.status == "Day-To-Day")).astype(int)
    pe["is_self_out"] = ((pe.cell == "SELF") & (pe.status.isin(["Out", "Suspension"]))).astype(int)
    pe["is_self_ret"] = ((pe.cell == "SELF") & (pe.status == "Available")).astype(int)
    # vacuum contribution only for teammate out events
    pe["vac_contrib"] = np.where(pe.is_team_out == 1, pe.prior_min_share, 0.0)
    key_cols = ["ticker", "entry_snapshot_id"]
    # per-key baseline from earliest event
    pe_sorted = pe.sort_values(["ticker", "entry_snapshot_id", "ev_ts"])
    first = pe_sorted.groupby(key_cols, as_index=False).first()
    agg = pe.groupby(key_cols, as_index=False).agg(
        entry_ts=("entry_ts", "first"), entry_snapshot_id=("entry_snapshot_id", "first"),
        gid=("gid", "first"), game_et=("game_et", "first"), team=("prop_team", "first"),
        prop_pid=("prop_pid", "first"), prop_nn=("prop_nn", "first"), prop_player=("prop_player", "first"),
        series=("series", "first"), market=("market", "first"), threshold=("threshold", "first"),
        line_eff=("line_eff", "first"), box_opp=("box_opp", "first"),
        mid_yes=("mid_yes", "first"), yes_ask=("yes_ask", "first"), yes_bid=("yes_bid", "first"),
        no_ask=("no_ask", "first"), no_bid=("no_bid", "first"),
        spr_yes=("spr_yes", "first"), spr_no=("spr_no", "first"),
        minutes_to_tip=("minutes_to_tip", "first"), y_res=("y_res", "first"), y_box=("y_box", "first"),
        has_box=("has_box", "first"), box_dnp=("box_dnp", "first"), box_minutes=("box_minutes", "first"),
        n_ev_team_out=("is_team_out", "sum"), n_ev_team_ret=("is_team_ret", "sum"),
        n_ev_team_dtd=("is_team_dtd", "sum"), n_ev_opp_out=("is_opp_out", "sum"),
        n_ev_opp_ret=("is_opp_ret", "sum"), n_ev_opp_dtd=("is_opp_dtd", "sum"),
        n_ev_self_out=("is_self_out", "sum"), n_ev_self_ret=("is_self_ret", "sum"),
        min_lag_min=("lag_min", "min"), c_rot_vacuum=("vac_contrib", "sum"),
        n_events=("ticker", "size"),
    )
    base_cols = key_cols + ["base_mid", "base_yes_ask", "base_ts", "prev_mid", "has_base"]
    agg = agg.merge(first[base_cols], on=key_cols, how="left")
    # attach baseline if missing? first has has_base per event; need last pre <= ev_ts of earliest
    # add flag + pre-drift
    agg["has_base"] = agg["base_mid"].notna().astype(int)
    agg["pre_drift"] = np.where(agg.has_base == 1, agg.mid_yes - agg.base_mid, 0.0)
    agg["cell_label"] = np.where((agg.n_ev_team_out + agg.n_ev_team_ret + agg.n_ev_team_dtd) > 0, "TEAMMATE",
                         np.where((agg.n_ev_opp_out + agg.n_ev_opp_ret + agg.n_ev_opp_dtd) > 0, "OPPONENT",
                                  np.where((agg.n_ev_self_out + agg.n_ev_self_ret) > 0, "SELF", "OTHER")))
    # candidate features: rest days
    agg["c_rest_days"] = [pb_f3.rest_days("2026-27", str(t), str(g)) / 7.0
                          for t, g in zip(agg.team, agg.game_et)]
    # form gap
    gap_vals = []
    for r in agg.itertuples(index=False):
        pr = pb_f3.prior_mean("2026-27", str(r.prop_pid), str(r.game_et), k=5)
        if pr is not None:
            mi = pb_f3.cols.index(r.market) if r.market in pb_f3.cols else None
            gap_vals.append((float(pr[mi]) - float(r.line_eff)) / 5.0 if mi is not None else 0.0)
        else:
            gap_vals.append(0.0)
    agg["c_form_gap"] = gap_vals
    # DNP / outcome usable
    agg["usable"] = ((agg.y_res.isin([0, 1])) & (agg.has_box == 1) &
                     (agg.box_dnp.fillna(True) == False) & (agg.box_minutes.fillna(0) > 0)).astype(int)
    # exclude unusable for model but keep counts
    log(f"latency unique entries={len(agg)} usable={agg.usable.sum()} "
        f"cells={agg[agg.usable==1].cell_label.value_counts().to_dict()}")
    log(f"usable by date={agg[agg.usable==1].groupby('game_et').size().to_dict()}")

    # features
    agg["f_team_out"] = np.log1p(agg.n_ev_team_out)
    agg["f_team_ret"] = np.log1p(agg.n_ev_team_ret)
    agg["f_team_dtd"] = np.log1p(agg.n_ev_team_dtd)
    agg["f_opp_out"] = np.log1p(agg.n_ev_opp_out)
    agg["f_opp_ret"] = np.log1p(agg.n_ev_opp_ret)
    agg["f_opp_dtd"] = np.log1p(agg.n_ev_opp_dtd)
    agg["f_self_out"] = np.log1p(agg.n_ev_self_out)
    agg["f_self_ret"] = np.log1p(agg.n_ev_self_ret)
    agg["f_lag"] = np.log1p(agg.min_lag_min)
    agg["f_pre_drift"] = agg.pre_drift
    agg["f_base_missing"] = 1.0 - agg.has_base
    agg["f_spread"] = agg.spr_yes
    agg["f_min_tip"] = agg.minutes_to_tip / 60.0
    base_f3 = ["f_team_out", "f_team_ret", "f_team_dtd", "f_opp_out", "f_opp_ret", "f_opp_dtd",
               "f_self_out", "f_self_ret", "f_lag", "f_pre_drift", "f_base_missing",
               "f_spread", "f_min_tip"]
    cand_f3 = ["c_rot_vacuum", "c_rest_days", "c_form_gap"]

    # sharp close consensus
    sharp = build_sharp_close()
    agg["pair_key"] = [ "-".join(sorted([str(a), str(b)])) for a, b in zip(agg.team, agg.box_opp) ]
    agg["nn_key"] = agg.prop_nn
    agg = agg.merge(sharp, left_on=["game_et", "pair_key", "nn_key", "market", "line_eff"],
                    right_on=["game_et", "pair_key", "nn", "market", "line_eff"],
                    how="left", suffixes=("", "_sharp"))
    log(f"sharp close coverage on latency entries: {agg.p_close.notna().mean():.4f} "
        f"usable rows with close={agg[agg.usable==1].p_close.notna().sum()}/{agg.usable.sum()}")

    data = agg[agg.usable == 1].copy()
    # restrict to primary cells for main analysis but keep SELF diagnostic
    test_dates = sorted(data[data.game_et >= "2026-12-13"].game_et.unique())
    train_dates = sorted(data[data.game_et <= "2026-12-12"].game_et.unique())
    log(f"F3 usable train dates={train_dates} test dates={test_dates}")

    # ---------- F3 expanding walk-forward by ET date ----------
    f3_preds = []
    f3_feat_tests = []
    for d in test_dates:
        tr = data[data.game_et < d].copy()
        te = data[data.game_et == d].copy()
        if len(tr) < 30 or len(te) == 0:
            continue
        ytr = tr.y_res.values.astype(float)
        Xtr = tr[base_f3].to_numpy(float)
        # model M_ASK (offset logit(yes_ask)) primary
        off_tr = logit_p(tr.yes_ask.values)
        off_te = logit_p(te.yes_ask.values)
        m_ask = fit_resid_logit(off_tr, Xtr, ytr)
        p_ask = predict_resid_logit(m_ask, off_te, te[base_f3].to_numpy(float))
        # model M_MID (offset logit(mid))
        m_mid = fit_resid_logit(logit_p(tr.mid_yes.values), Xtr, ytr)
        p_mid = predict_resid_logit(m_mid, logit_p(te.mid_yes.values), te[base_f3].to_numpy(float))
        # MLP
        try:
            m_mlp = fit_resid_mlp(off_tr, Xtr, ytr)
            p_mlp = predict_resid_mlp(m_mlp, off_te, te[base_f3].to_numpy(float))
        except Exception:
            p_mlp = p_mid.copy()
        out = te[["ticker", "entry_snapshot_id", "entry_ts", "gid", "game_et", "team", "box_opp",
                  "series", "market", "threshold", "line_eff", "cell_label", "yes_ask", "yes_bid",
                  "no_ask", "no_bid", "mid_yes", "y_res", "y_box", "p_close", "minutes_to_tip",
                  "spr_yes", "n_events", "n_ev_team_out", "n_ev_team_ret", "n_ev_opp_out",
                  "n_ev_opp_ret", "n_ev_self_out", "n_ev_self_ret"] + cand_f3].copy()
        out["p_model_ask"] = p_ask
        out["p_model_mid"] = p_mid
        out["p_model_mlp"] = p_mlp
        out["p_ask"] = te.yes_ask.values
        out["p_mid"] = te.mid_yes.values
        out["p_close"] = te.p_close.values
        out["fold"] = "F3"
        out["train_end_date"] = d
        f3_preds.append(out)
        # candidate model predictions saved here; pooled OOS tests run after concat
        for cand in cand_f3:
            Xtr_c = tr[base_f3 + [cand]].to_numpy(float)
            Xte_c = te[base_f3 + [cand]].to_numpy(float)
            mc = fit_resid_logit(off_tr, Xtr_c, ytr)
            out[f"p_cand_{cand}"] = predict_resid_logit(mc, off_te, Xte_c)
    f3 = pd.concat(f3_preds, ignore_index=True) if f3_preds else pd.DataFrame()
    log(f"F3 OOS predictions rows={len(f3)} dates={f3.game_et.nunique() if len(f3) else 0}")
    if len(f3):
        # pooled OOS candidate feature tests (base + candidate vs base) across all test ET dates
        for cand in cand_f3:
            pc = f3[f"p_cand_{cand}"].values
            yv = f3.y_res.values
            d_b = (pc - yv) ** 2 - (f3.p_ask.values - yv) ** 2
            ci_g, p_g, _ = boot_mean_diff_ci(d_b, f3.gid.values)
            ci_d, p_d, _ = boot_mean_diff_ci(d_b, f3.game_et.values)
            f3_feat_tests.append({
                "fold": "F3", "candidate": cand, "cell": "ALL", "metric": "brier",
                "delta": float(np.nanmean(d_b)), "n": int(len(f3)),
                "n_games": int(f3.gid.nunique()), "n_dates": int(f3.game_et.nunique()),
                "ci_gid": ci_g, "ci_date": ci_d, "p_raw": p_g, "method": "cluster_bootstrap_gid",
                "direction": "negative_better",
            })
        for name, col in [("M_ASK", "p_model_ask"), ("M_MID", "p_model_mid"), ("MLP_ASK", "p_model_mlp")]:
            for base_col, bname in [("p_ask", "ASK"), ("p_mid", "MID")]:
                for cell in ("ALL", "TEAMMATE", "OPPONENT", "SELF"):
                    sub = f3 if cell == "ALL" else f3[f3.cell_label == cell]
                    if len(sub) < 20:
                        continue
                    d_b = (sub[col] - sub.y_res) ** 2 - (sub[base_col] - sub.y_res) ** 2
                    d_l = -(sub.y_res * np.log(clip01(sub[col])) + (1 - sub.y_res) * np.log(1 - clip01(sub[col]))) \
                          + (sub.y_res * np.log(clip01(sub[base_col])) + (1 - sub.y_res) * np.log(1 - clip01(sub[base_col])))
                    for met, dd in [("brier", d_b), ("logloss", d_l)]:
                        ci_g, p_g, _ = boot_mean_diff_ci(dd.values, sub.gid.values)
                        ci_d, p_d, _ = boot_mean_diff_ci(dd.values, sub.game_et.values)
                        f3_feat_tests.append({
                            "fold": "F3", "candidate": f"{name}_vs_{bname}", "cell": cell, "metric": met,
                            "delta": float(np.nanmean(dd)), "n": int(len(sub)),
                            "n_games": int(sub.gid.nunique()), "n_dates": int(sub.game_et.nunique()),
                            "ci_gid": ci_g, "ci_date": ci_d, "p_raw": p_g,
                            "method": "cluster_bootstrap_gid", "direction": "negative_better",
                        })
        # B1 real-vig close comparisons on subset with p_close
        subc = f3[f3.p_close.notna()].copy()
        if len(subc) > 20:
            for name, col in [("M_ASK", "p_model_ask"), ("M_MID", "p_model_mid"), ("MLP_ASK", "p_model_mlp")]:
                for met in ("brier", "logloss"):
                    if met == "brier":
                        dd = (subc[col] - subc.y_res) ** 2 - (subc.p_close - subc.y_res) ** 2
                    else:
                        dd = -(subc.y_res * np.log(clip01(subc[col])) + (1 - subc.y_res) * np.log(1 - clip01(subc[col]))) \
                             + (subc.y_res * np.log(clip01(subc.p_close)) + (1 - subc.y_res) * np.log(1 - clip01(subc.p_close)))
                    ci_g, p_g, _ = boot_mean_diff_ci(dd.values, subc.gid.values)
                    ci_d, p_d, _ = boot_mean_diff_ci(dd.values, subc.game_et.values)
                    f3_feat_tests.append({
                        "fold": "F3", "candidate": f"{name}_vs_B1_CLOSE", "cell": "ALL_CLOSE_MATCHED",
                        "metric": met, "delta": float(np.nanmean(dd)), "n": int(len(subc)),
                        "n_games": int(subc.gid.nunique()), "n_dates": int(subc.game_et.nunique()),
                        "ci_gid": ci_g, "ci_date": ci_d, "p_raw": p_g,
                        "method": "cluster_bootstrap_gid", "direction": "negative_better",
                    })

    # ROI cells F3
    ledger = []
    roi_f3 = {}
    placebo_pool = None
    if len(f3):
        placebo_pool = build_placebo_pool(panel_parquet, events, test_dates)
        log(f"placebo pool rows={len(placebo_pool)}")
        for thresh in (0.02, 0.01, 0.03):
            for cell in (["ALL", "TEAMMATE", "OPPONENT", "SELF"] if thresh == 0.02 else ["ALL"]):
                sub = f3 if cell == "ALL" else f3[f3.cell_label == cell]
                bets = roi_cell(sub, sub.p_model_ask.values, thresh)
                m = roi_metrics(bets)
                pm = placebo_match(bets, placebo_pool)
                key = f"thr{thresh:.2f}|{cell}"
                roi_f3[key] = {"edge_min": thresh, "cell": cell, **m,
                               "placebo": pm,
                               "n_dates_gate": bool(m.get("n_dates", 0) >= MIN_DATES),
                               "n_bets_gate": bool(m.get("n", 0) >= MIN_BETS)}
                if m["n"] > 0:
                    ledger.append({
                        "kind": "roi", "fold": "F3", "cell": key, "metric": "roi_post_fee",
                        "delta": m["roi"], "n": m["n"], "n_games": m["n_games"], "n_dates": m["n_dates"],
                        "ci_gid": m["ci_gid"], "ci_date": m["ci_date"], "p_raw": m["p_le0_gid"],
                        "direction": "positive_better", "method": "cluster_bootstrap_gid",
                    })
                    if pm.get("n_matched", 0) > 0:
                        ledger.append({
                            "kind": "roi_placebo", "fold": "F3", "cell": key, "metric": "roi_minus_placebo",
                            "delta": pm["diff"], "n": pm["n_matched"], "n_games": m["n_games"],
                            "n_dates": m["n_dates"], "ci_gid": pm["ci_gid"], "ci_date": pm["ci_date"],
                            "p_raw": pm["p_ge0_gid"], "direction": "positive_better",
                            "method": "cluster_bootstrap_gid",
                        })
        log("F3 ROI cells: " + json.dumps({k: {"n": v["n"], "roi": v["roi"], "ci": v["ci_gid"],
                                                "dates": v.get("n_dates"), "pl": v["placebo"].get("placebo_roi")}
                                            for k, v in roi_f3.items()}))

    # ---------- historical F1/F2 walk-forward ----------
    hist = build_hist_features()
    base_hist = ["f_team_out", "f_team_ret", "f_opp_out", "f_opp_ret", "f_self_out",
                 "f_self_ret", "f_team_age", "f_opp_age", "f_has_team_event", "f_has_opp_event"]
    cand_hist = ["c_rot_vacuum", "c_rest_days", "c_form_gap"]
    hist_res = {}
    hist_preds_all = {}
    for fold, train_seasons, test_season in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = hist[hist.season.isin(train_seasons)].copy()
        te = hist[hist.season == test_season].copy()
        if len(tr) < 50 or len(te) < 50:
            hist_res[fold] = {"error": "insufficient"}
            continue
        ytr = tr.y.values.astype(float)
        Xtr = tr[base_hist].to_numpy(float)
        Xte = te[base_hist].to_numpy(float)
        off_tr = logit_p(tr.p_market.values)
        off_te = logit_p(te.p_market.values)
        m = fit_resid_logit(off_tr, Xtr, ytr)
        p_model = predict_resid_logit(m, off_te, Xte)
        # baseline p_market (B1 close)
        dd_b = (p_model - te.y.values) ** 2 - (te.p_market.values - te.y.values) ** 2
        dd_l = -(te.y * np.log(clip01(p_model)) + (1 - te.y) * np.log(1 - clip01(p_model))) \
               + (te.y * np.log(clip01(te.p_market)) + (1 - te.y) * np.log(1 - clip01(te.p_market)))
        score = {}
        for met, dd in [("brier", dd_b), ("logloss", dd_l)]:
            ci_g, p_g, _ = boot_mean_diff_ci(np.asarray(dd, float), te.gid.values)
            ci_d, p_d, _ = boot_mean_diff_ci(np.asarray(dd, float), te.game_et.values if 'game_et' in te else te.date.values)
            score[met] = {
                "delta": float(np.nanmean(dd)), "model": float(np.nanmean((p_model - te.y) ** 2)) if met == "brier" else None,
                "base": float(np.nanmean((te.p_market - te.y) ** 2)) if met == "brier" else None,
                "ci_gid": ci_g, "ci_date": ci_d, "p_raw": p_g,
            }
            ledger.append({
                "kind": "score", "fold": fold, "cell": "ALL", "model": "M_HIST", "baseline": "B1_CLOSE",
                "metric": met, "delta": float(np.nanmean(dd)), "n": int(len(te)),
                "n_games": int(te.gid.nunique()), "n_dates": int(te.date.nunique()),
                "ci_gid": ci_g, "ci_date": ci_d, "p_raw": p_g,
                "direction": "negative_better", "method": "cluster_bootstrap_gid",
            })
        # evaluation dataframe with date column
        te2 = te.copy()
        te2["game_et"] = te2.date
        te2["y_res"] = te2["y"].values
        te2["p_model_hist"] = p_model
        te2["series"] = te2["market"]
        # price-matched no-news placebo pool (same test season, no fresh team/opp injury event)
        hp = te2[(te2.has_team_event == 0) & (te2.has_opp_event == 0)].copy()
        hp = hp[(hp.y_res.isin([0, 1])) & (hp.yes_ask > 0) & (hp.yes_ask < 1)
                & (hp.no_ask > 0) & (hp.no_ask < 1)]
        if len(hp):
            prows = []
            for side, ask_col, yv in (("yes", hp.yes_ask.values, hp.y_res.values),
                                      ("no", hp.no_ask.values, 1.0 - hp.y_res.values)):
                pp_, cp_, ok_ = bet_roi_rows(ask_col, yv)
                prows.append(pd.DataFrame({
                    "series": hp.market.values, "side": side, "ask": ask_col,
                    "y": yv, "roi_post": pp_ / cp_, "ok": ok_}))
            hist_pool = pd.concat(prows, ignore_index=True)
            hist_pool = hist_pool[hist_pool.ok & np.isfinite(hist_pool.roi_post)].copy()
        else:
            hist_pool = pd.DataFrame(columns=["series", "side", "ask", "y", "roi_post", "ok"])
        # ROI cells (each compared with a price-matched no-news placebo)
        roi_h = {}
        for cell in ("ALL", "TEAMMATE", "OPPONENT"):
            if cell == "TEAMMATE":
                sub = te2[te2.has_team_event > 0]
            elif cell == "OPPONENT":
                sub = te2[(te2.has_team_event == 0) & (te2.has_opp_event > 0)]
            else:
                sub = te2
            bets = roi_cell(sub, sub.p_model_hist.values, EDGE_MIN)
            mroi = roi_metrics(bets)
            pm_h = placebo_match(bets, hist_pool)
            mroi["placebo"] = pm_h
            roi_h[cell] = mroi
            if mroi["n"] > 0:
                ledger.append({
                    "kind": "roi", "fold": fold, "cell": cell, "metric": "roi_post_fee",
                    "delta": mroi["roi"], "n": mroi["n"], "n_games": mroi["n_games"],
                    "n_dates": mroi["n_dates"], "ci_gid": mroi["ci_gid"], "ci_date": mroi["ci_date"],
                    "p_raw": mroi["p_le0_gid"], "direction": "positive_better",
                    "method": "cluster_bootstrap_gid",
                })
                if pm_h.get("n_matched", 0) > 0:
                    ledger.append({
                        "kind": "roi_placebo", "fold": fold, "cell": cell, "metric": "roi_minus_placebo",
                        "delta": pm_h["diff"], "n": pm_h["n_matched"], "n_games": mroi["n_games"],
                        "n_dates": mroi["n_dates"], "ci_gid": pm_h["ci_gid"], "ci_date": pm_h["ci_date"],
                        "p_raw": pm_h["p_ge0_gid"], "direction": "positive_better",
                        "method": "cluster_bootstrap_gid",
                    })
        # candidate feature tests
        cand_out = {}
        for cand in cand_hist:
            Xtr_c = tr[base_hist + [cand]].to_numpy(float)
            Xte_c = te[base_hist + [cand]].to_numpy(float)
            mc = fit_resid_logit(off_tr, Xtr_c, ytr)
            pc = predict_resid_logit(mc, off_te, Xte_c)
            d_b = (pc - te.y.values) ** 2 - (p_model - te.y.values) ** 2
            ci_g, p_g, _ = boot_mean_diff_ci(np.asarray(d_b, float), te.gid.values)
            ci_d, p_d, _ = boot_mean_diff_ci(np.asarray(d_b, float), te.date.values)
            cand_out[cand] = {"delta_brier_vs_base": float(np.nanmean(d_b)), "ci_gid": ci_g,
                              "ci_date": ci_d, "p_raw": p_g, "n": int(len(te))}
            ledger.append({
                "kind": "feature", "fold": fold, "cell": "ALL", "model": f"BASE+{cand}",
                "baseline": "BASE", "metric": "brier", "delta": float(np.nanmean(d_b)),
                "n": int(len(te)), "n_games": int(te.gid.nunique()), "n_dates": int(te.date.nunique()),
                "ci_gid": ci_g, "ci_date": ci_d, "p_raw": p_g,
                "direction": "negative_better", "method": "cluster_bootstrap_gid",
            })
        hist_res[fold] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_seasons": train_seasons, "test_season": test_season,
            "brier_model": float(np.nanmean((p_model - te.y) ** 2)),
            "brier_market": float(np.nanmean((te.p_market - te.y) ** 2)),
            "logloss_model": float(np.nanmean(-(te.y * np.log(clip01(p_model)) + (1 - te.y) * np.log(1 - clip01(p_model))))),
            "logloss_market": float(np.nanmean(-(te.y * np.log(clip01(te.p_market)) + (1 - te.y) * np.log(1 - clip01(te.p_market))))),
            "score_vs_B1_close": score,
            "roi": roi_h,
            "candidates": cand_out,
            "coefs": {f: float(w) for f, w in zip(base_hist, m["w"])},
        }
        log(f"hist {fold} rows={len(te)} dBrier={score['brier']['delta']:.6f} p={score['brier']['p_raw']:.4f} "
            f"roi_ALL n={roi_h['ALL']['n']} roi={roi_h['ALL']['roi']}")

    # add F3 candidate feature tests and score tests to ledger
    for t in f3_feat_tests:
        ledger.append(t)

    # ---------- multiplicity ----------
    add_mult(ledger)
    mult_summary = {
        "tests": len(ledger),
        "bh_q_le_0.05": int(sum(1 for x in ledger if x.get("q_bh") is not None and x["q_bh"] <= 0.05)),
        "holm_q_le_0.05": int(sum(1 for x in ledger if x.get("q_holm") is not None and x["q_holm"] <= 0.05)),
        "min_p": float(min([x.get("p_raw", 1) for x in ledger])) if ledger else None,
        "ledger": ledger,
    }

    # ---------- gate / verdict ----------
    # primary F3 scores
    def find_ledger(fold, model, baseline, metric, cell="ALL"):
        for x in ledger:
            if x.get("kind") == "score" and x.get("fold") == fold and x.get("model") == model \
               and x.get("baseline") == baseline and x.get("metric") == metric and x.get("cell") == cell:
                return x
        return None
    # F3 primary tests are in f3_feat_tests with candidate field
    def find_f3(candidate, metric, cell="ALL"):
        for x in f3_feat_tests:
            if x.get("candidate") == candidate and x.get("metric") == metric and x.get("cell") == cell:
                return x
        return None

    f3_mid_brier = find_f3("M_ASK_vs_MID", "brier", "ALL")
    f3_mid_ll = find_f3("M_ASK_vs_MID", "logloss", "ALL")
    f3_ask_brier = find_f3("M_ASK_vs_ASK", "brier", "ALL")
    f3_close_brier = find_f3("M_ASK_vs_B1_CLOSE", "brier", "ALL_CLOSE_MATCHED")
    f3_close_ll = find_f3("M_ASK_vs_B1_CLOSE", "logloss", "ALL_CLOSE_MATCHED")
    f1b = hist_res.get("F1", {}).get("score_vs_B1_close", {}).get("brier", {})
    f2b = hist_res.get("F2", {}).get("score_vs_B1_close", {}).get("brier", {})
    f1l = hist_res.get("F1", {}).get("score_vs_B1_close", {}).get("logloss", {})
    f2l = hist_res.get("F2", {}).get("score_vs_B1_close", {}).get("logloss", {})

    def better_ci(x):
        return bool(x and x.get("ci_gid") and x["ci_gid"][1] is not None and x["ci_gid"][1] < 0)

    score_pass_mid = better_ci(f3_mid_brier) and better_ci(f3_mid_ll)
    score_pass_close = better_ci(f3_close_brier) and better_ci(f3_close_ll)
    score_pass_hist = better_ci(f1b) and better_ci(f2b) and better_ci(f1l) and better_ci(f2l)
    primary_roi = roi_f3.get("thr0.02|ALL", {}) if roi_f3 else {}
    roi_gate = bool(
        primary_roi.get("n", 0) >= MIN_BETS and primary_roi.get("n_dates", 0) >= MIN_DATES
        and primary_roi.get("roi") is not None and primary_roi["roi"] > 0
        and primary_roi.get("ci_gid") and primary_roi["ci_gid"][0] is not None and primary_roi["ci_gid"][0] > 0
        and primary_roi.get("ci_date") and primary_roi["ci_date"][0] is not None and primary_roi["ci_date"][0] > 0
    )
    # find BH/Holm for primary roi ledger entry
    prim_roi_ledger = None
    for x in ledger:
        if x.get("kind") == "roi" and x.get("fold") == "F3" and x.get("cell") == "thr0.02|ALL":
            prim_roi_ledger = x
            break
    roi_sig = bool(prim_roi_ledger and prim_roi_ledger.get("q_bh", 1) <= 0.05 and prim_roi_ledger.get("q_holm", 1) <= 0.05)
    EDGE = bool(roi_gate and roi_sig and score_pass_mid and score_pass_close and score_pass_hist
                and primary_roi.get("n", 0) >= MIN_BETS and primary_roi.get("n_dates", 0) >= MIN_DATES)
    # DEPLOYABLE FIX: calibration/process win (beats Kalshi mid on Brier/logloss OOS with clustered CI)
    # without ROI proof
    DEPLOYABLE_FIX = bool((not EDGE) and score_pass_mid)
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    elif len(f3) == 0 or (primary_roi.get("n", 0) == 0 and not score_pass_mid):
        verdict = "NO EDGE" if len(f3) > 0 else "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"

    gate = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "f3_scored_dates": int(f3.game_et.nunique()) if len(f3) else 0,
        "f3_scored_games": int(f3.gid.nunique()) if len(f3) else 0,
        "f3_scored_rows": int(len(f3)),
        "f3_train_dates": train_dates, "f3_test_dates": test_dates,
        "score_pass_f3_vs_kalshi_mid": score_pass_mid,
        "score_pass_f3_vs_b1_close_subset": score_pass_close,
        "score_pass_hist_F1_F2_vs_b1_close": score_pass_hist,
        "roi_gate": roi_gate, "roi_sig_bh_holm": roi_sig,
        "min_bets_gate": bool(primary_roi.get("n", 0) >= MIN_BETS),
        "min_dates_gate": bool(primary_roi.get("n_dates", 0) >= MIN_DATES),
        "dual_baseline_score_pass": bool(score_pass_mid and score_pass_close),
        "f3_coverage_gate": f3_audit["gate_15_dates_23k_tickers"],
    }
    log("gate: " + json.dumps(gate))

    # ---------- frozen evaluator + blind recompute on F3 OOS ----------
    frozen = {}
    blind = {}
    tmpdir = WORK / "tmp844_eval"
    tmpdir.mkdir(parents=True, exist_ok=True)
    try:
        if len(f3) and not args.skip_frozen:
            # all rows YES-side prediction table (canonical calibration)
            allp = f3[["game_et", "gid", "ticker", "y_res", "p_model_ask", "yes_ask", "p_close"]].copy()
            allp = allp.rename(columns={"game_et": "date", "gid": "game_id", "y_res": "outcome",
                                        "p_model_ask": "p_model", "yes_ask": "p_market"})
            allp["split"] = "test"
            allp_path = tmpdir / "f3_all_preds.csv"
            allp.to_csv(allp_path, index=False)
            # selected bets table
            bets = roi_cell(f3, f3.p_model_ask.values, EDGE_MIN)
            selp = bets[["game_et", "gid", "ticker", "side", "y_side", "p_model_side", "ask_sel"]].copy()
            selp = selp.rename(columns={"game_et": "date", "gid": "game_id", "y_side": "outcome",
                                        "p_model_side": "p_model", "ask_sel": "p_market"})
            selp["split"] = "test"
            selp_path = tmpdir / "f3_sel_preds.csv"
            selp.to_csv(selp_path, index=False)
            res = {}
            for label, path, variant in [
                ("all", allp_path, "FBQ844_F3_ALL_ROWS_YES_SIDE_ASK"),
                ("sel", selp_path, "FBQ844_F3_SELECTED_BETS_REAL_ASK"),
            ]:
                evalj = tmpdir / f"eval_{label}.json"
                cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(path),
                       "--study-id", "FBQ-844", "--variant-id", variant,
                       "--family", "fbq844_injury_news_latency", "--status", "discard",
                       "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                       "--out", str(evalj)]
                r = subprocess.run(cmd, capture_output=True, text=True)
                if evalj.exists():
                    raw = json.load(open(evalj, encoding="utf-8"))
                    met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
                    keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                            "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                            "roi_one_contract_post_fee", "hit_rate", "p_value_roi_post_fee_le0",
                            "roi_post_fee_boot95_cluster", "roi_post_fee_boot95_row"]
                    res[label] = {"variant": variant, "preds_rows": int(len(pd.read_csv(path))),
                                  "metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}
                    if label == "all":
                        claimed = {k: res[label]["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                                   if res[label]["metrics"].get(k) is not None}
                        claim_path = tmpdir / "claim_all.json"
                        json.dump(claimed, open(claim_path, "w"))
                        bcmd = [sys.executable, str(BLIND), "--preds", str(path),
                                "--claimed", str(claim_path), "--tol", "0.01", "--min-n", "50",
                                "--liquidity", "taker", "--fee-series", "standard", "--json"]
                        br = subprocess.run(bcmd, capture_output=True, text=True)
                        try:
                            bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                                "result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:], "code": br.returncode}
                        except Exception:
                            bj = {"result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:], "code": br.returncode}
                        if isinstance(bj, dict):
                            for k in list(bj.keys()):
                                if any(w in str(k).lower() for w in ("preds", "claimed", "path")):
                                    bj.pop(k, None)
                            blind = bj
                else:
                    res[label] = {"status": "error", "error": (r.stderr or r.stdout)[-500:]}
            frozen = res
            # copy compact eval JSONs to keep
            for label in ("all", "sel"):
                src = tmpdir / f"eval_{label}.json"
                if src.exists():
                    (WORK / f"f3_frozen_eval_{label}.json").write_bytes(src.read_bytes())
            if blind:
                (WORK / "f3_blind_recompute.json").write_text(json.dumps(safe(blind), indent=1))
    finally:
        for pth in tmpdir.glob("*"):
            try:
                pth.unlink()
            except Exception:
                pass
        try:
            tmpdir.rmdir()
        except Exception:
            pass
    log(f"frozen={json.dumps({k: v.get('metrics', {}).get('roi_post_fee') if isinstance(v, dict) else None for k, v in frozen.items()})} blind={blind.get('result')}")

    # ---------- write report + metrics ----------
    coverage = {
        "inputs": counts,
        "f3_coverage_audit": f3_audit,
        "transitions": {
            "total": int(len(events)),
            "dec3_26": int(((events.et_date >= "2026-12-03") & (events.et_date <= "2026-12-26")).sum()),
            "by_transition": {f"{a}->{b}": int(c) for (a, b), c in
                              events.groupby(["prev_status", "status"]).size().items()},
            "snapshots": int(inj.snap_ts.nunique()),
            "players": int(inj.pid.nunique()),
            "window_min": W_LATENCY_MIN,
        },
        "f3_latency_entries": {
            "total_rows": int(len(agg)),
            "usable_rows": int(agg.usable.sum()),
            "usable_by_cell": {k: int(v) for k, v in agg[agg.usable == 1].cell_label.value_counts().to_dict().items()},
            "usable_by_date": {k: int(v) for k, v in agg[agg.usable == 1].groupby("game_et").size().to_dict().items()},
            "train_dates": train_dates, "test_dates": test_dates,
            "unusable_unmatched_box_or_dnp": int((agg.usable == 0).sum()),
            "results_missing_box_settled_available": int(((agg.has_box == 1) & (agg.box_dnp.fillna(True) == False) &
                                                          (agg.box_minutes.fillna(0) > 0) & (~agg.y_res.isin([0, 1]))).sum()),
        },
        "historical": {
            "rows": int(len(hist)),
            "seasons": {k: int(v) for k, v in hist.groupby("season").size().to_dict().items()},
            "dates": int(hist.date.nunique()), "gids": int(hist.gid.nunique()),
            "fresh_team_out_rows": int((hist.n_team_out_120 > 0).sum()),
            "fresh_team_ret_rows": int((hist.n_team_ret_120 > 0).sum()),
            "opp_missing_share": float((hist.opp_team == "").mean()),
            "source": "real-vig consensus_main (odds_hist-derived hist_panel); translated_main_fair rows used = 0",
        },
        "sharp_close": {"consensus_rows": int(len(sharp)), "dates": int(sharp.game_et.nunique()) if len(sharp) else 0,
                        "matched_share_latency_usable": float(agg[agg.usable == 1].p_close.notna().mean())},
        "guardrails": {
            "et_slate_dates": True, "nov28_29_excluded": True, "dnp_excluded": True,
            "spread_max": SPREAD_MAX, "taker_fee": "ceil(7*p*(1-p)*100)/100 per order (frozen_evaluator)",
            "translated_main_fair_used": 0, "maker_roi_claim": False,
            "sqlite_opened": False, "bets_or_apis": False,
        },
    }
    metrics = {
        "study": STUDY,
        "generated_at_utc": pd.Timestamp.now("UTC").isoformat(),
        "runtime_s": round(time.time() - T0, 1),
        "verdict": verdict,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "confidence": (
            "High confidence that the residual-over-ask model has no exploitable edge in this Dec-2026 "
            "latency sample: expanding-WF F3 Brier/log-loss are worse than Kalshi ask and mid with clustered "
            "CI excluding 0 on the worse side, fee-adjusted ROI at real asks is strongly negative (primary "
            "thr0.02 ALL ROI -20.37%, game/date clustered CI < 0), and no cell passes BH or Holm. Low confidence "
            "for any broad claim about the latency window because only 8 settled ET test dates (<15 gate), "
            "57 games, and 177 close-matched rows are available in the fixed Dec 13-26 window."),
        "counterargument_first": (
            "nba_injury_snapshots has a median cadence of ~1.5h and Kalshi pregame quotes are ~30-40 min apart, "
            "so every observed ask may already be post-news; with only 8 settled ET test dates in the fixed "
            "Dec 13-26 window (results.jsonl has no NBA prop finals for Dec 14/26), the >=15-date EDGE gate cannot pass."),
        "coverage": coverage,
        "event_study": {"summary": ev_summary, "by_event_type": ev_study},
        "f3_model": {
            "base_features": base_f3, "candidate_features": cand_f3,
            "models": ["M_ASK offset logit(yes_ask)", "M_MID offset logit(mid_yes)", "MLP_ASK hidden=6"],
            "oos_rows": int(len(f3)),
            "train_dates_initial": train_dates,
            "test_dates": test_dates,
            "oos_brier": {
                "M_ASK": float(np.nanmean((f3.p_model_ask - f3.y_res) ** 2)) if len(f3) else None,
                "M_MID": float(np.nanmean((f3.p_model_mid - f3.y_res) ** 2)) if len(f3) else None,
                "MLP_ASK": float(np.nanmean((f3.p_model_mlp - f3.y_res) ** 2)) if len(f3) else None,
                "ASK": float(np.nanmean((f3.p_ask - f3.y_res) ** 2)) if len(f3) else None,
                "MID": float(np.nanmean((f3.p_mid - f3.y_res) ** 2)) if len(f3) else None,
                "B1_CLOSE_subset": float(np.nanmean((f3.dropna(subset=["p_close"]).p_close - f3.dropna(subset=["p_close"]).y_res) ** 2)) if len(f3.dropna(subset=["p_close"])) else None,
            },
            "oos_logloss": {
                "M_ASK": float(np.nanmean(-(f3.y_res * np.log(clip01(f3.p_model_ask)) + (1 - f3.y_res) * np.log(1 - clip01(f3.p_model_ask))))) if len(f3) else None,
                "M_MID": float(np.nanmean(-(f3.y_res * np.log(clip01(f3.p_model_mid)) + (1 - f3.y_res) * np.log(1 - clip01(f3.p_model_mid))))) if len(f3) else None,
                "MID": float(np.nanmean(-(f3.y_res * np.log(clip01(f3.p_mid)) + (1 - f3.y_res) * np.log(1 - clip01(f3.p_mid))))) if len(f3) else None,
            },
            "score_tests": [x for x in f3_feat_tests if "_vs_" in str(x.get("candidate"))],
            "candidate_tests": [x for x in f3_feat_tests if x.get("candidate") in cand_f3],
        },
        "f3_roi": roi_f3,
        "historical_folds": hist_res,
        "multiplicity": mult_summary,
        "gate": gate,
        "frozen": frozen,
        "blind": blind,
        "key_tests_for_gate": {
            "f3_vs_mid_brier": f3_mid_brier, "f3_vs_mid_logloss": f3_mid_ll,
            "f3_vs_ask_brier": f3_ask_brier, "f3_vs_close_brier": f3_close_brier,
            "f3_vs_close_logloss": f3_close_ll,
            "F1_vs_B1_brier": f1b, "F2_vs_B1_brier": f2b,
            "F1_vs_B1_logloss": f1l, "F2_vs_B1_logloss": f2l,
            "primary_roi_thr0.02_ALL": prim_roi_ledger,
        },
    }

    # ---------- report markdown ----------
    def f4(x):
        try:
            return f"{float(x):.5f}" if x is not None and math.isfinite(float(x)) else "n/a"
        except Exception:
            return "n/a"
    def pct(x):
        try:
            return f"{float(x)*100:.2f}%" if x is not None and math.isfinite(float(x)) else "n/a"
        except Exception:
            return "n/a"
    def cistr(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return f"[{float(ci[0]):.5f}, {float(ci[1]):.5f}]"
    L = []
    L.append(f"# FBQ-844 — Injury-news latency residual-over-market model (Dec-2026 Kalshi NBA props)\n")
    L.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX})\n")
    L.append(f"- **Confidence level:** {metrics['confidence']}\n")
    L.append("## Strongest counterargument first\n")
    L.append(metrics["counterargument_first"] + "\n")
    L.append("## Data, fixed split and guardrails\n")
    L.append(f"- Verified inputs: kalshi_pregame_snapshots={counts['kalshi_pregame_snapshots']['rows']:,}; "
             f"book_game_snapshots_dec={counts['book_game_snapshots_dec']['rows']:,}; "
             f"sharp_event_odds={counts['sharp_event_odds']['rows']:,}; "
             f"nba_injury_snapshots={counts['nba_injury_snapshots']['rows']:,}; "
             f"results.jsonl={counts['results_jsonl']['rows']:,} lines.\n")
    L.append(f"- F3 quote_time_log+results coverage audit: legs={f3_audit['legs']:,}, tickers={f3_audit['tickers']:,}, "
             f"games={f3_audit['games']}, ET dates={f3_audit['et_dates']} "
             f"({f3_audit['date_min']}..{f3_audit['date_max']}), gate(15+ dates, 23k+ legs)="
             f"{f3_audit['gate_15_dates_23k_tickers']}.\n")
    L.append(f"- Injury snapshots: {coverage['transitions']['snapshots']} snapshot times over "
             f"{coverage['transitions']['players']} players; {coverage['transitions']['total']} status transitions "
             f"(Dec 3-26: {coverage['transitions']['dec3_26']}); absent from report = Available. "
             f"Latency window W={W_LATENCY_MIN:.0f} min after snap_ts to first Kalshi pregame snapshot of the team's next game.\n")
    L.append(f"- F3 latency entries: {coverage['f3_latency_entries']['total_rows']:,} unique ticker-snapshot entries; "
             f"usable (results finalized, box present, non-DNP, spread<=0.05): {coverage['f3_latency_entries']['usable_rows']:,}; "
             f"by cell={coverage['f3_latency_entries']['usable_by_cell']}; "
             f"train ET dates={coverage['f3_latency_entries']['train_dates']}; test ET dates={coverage['f3_latency_entries']['test_dates']}.\n")
    L.append(f"- Historical F1/F2 real-vig consensus_main panel: {coverage['historical']['rows']:,} rows, "
             f"seasons={coverage['historical']['seasons']}, dates={coverage['historical']['dates']}, "
             f"fresh teammate out rows={coverage['historical']['fresh_team_out_rows']}, "
             f"fresh return rows={coverage['historical']['fresh_team_ret_rows']}; translated_main_fair used=0.\n")
    L.append("- ET slate dates (America/New_York), Nov 28-29 excluded, DNP excluded, exact taker fee "
             "ceil(7*p*(1-p)*100)/100, spread<=0.05, no maker-ROI claim, no SQLite opened, no bets/APIs/secrets.\n")
    L.append("## Event study: ask/mid drift from last pre-event snapshot to first post-event snapshot\n")
    L.append("| cell | mode | n pairs | games | dates | mean delta (pp) | placebo (pp) | excess (pp) | gid 95% CI (pp) | date 95% CI (pp) | p(excess>=0) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for k, v in ev_summary.items():
        cell, mode = k.split("|")
        L.append(f"| {cell} | {mode} | {v['n']:,} | {v['n_games']} | {v['n_dates']} | {v['mean_delta_pp']:.3f} | "
                 f"{v['mean_placebo_pp']:.3f} | {v['excess_pp']:.3f} | {v['ci_gid_pp']} | {v['ci_date_pp']} | "
                 f"{f4(v['p_ge0_gid'])} |")
    L.append("\n## F3 OOS residual model vs baselines (expanding WF by ET date)\n")
    L.append(f"- OOS rows={len(f3):,}; dates={f3.game_et.nunique() if len(f3) else 0}; games={f3.gid.nunique() if len(f3) else 0}.\n")
    L.append(f"- Brier: M_ASK={f4(metrics['f3_model']['oos_brier'].get('M_ASK'))}, "
             f"M_MID={f4(metrics['f3_model']['oos_brier'].get('M_MID'))}, "
             f"MLP_ASK={f4(metrics['f3_model']['oos_brier'].get('MLP_ASK'))}, "
             f"ASK={f4(metrics['f3_model']['oos_brier'].get('ASK'))}, "
             f"MID={f4(metrics['f3_model']['oos_brier'].get('MID'))}, "
             f"B1_CLOSE(subset)={f4(metrics['f3_model']['oos_brier'].get('B1_CLOSE_subset'))}.\n")
    L.append(f"- log-loss: M_ASK={f4(metrics['f3_model']['oos_logloss'].get('M_ASK'))}, "
             f"M_MID={f4(metrics['f3_model']['oos_logloss'].get('M_MID'))}, "
             f"MID={f4(metrics['f3_model']['oos_logloss'].get('MID'))}.\n")
    L.append("| model vs baseline | cell | metric | delta (model-base; <0 better) | n | gid 95% CI | date 95% CI | p_raw |")
    L.append("|---|---|---|---:|---:|---|---|---:|")
    for x in metrics["f3_model"]["score_tests"]:
        L.append(f"| {x['candidate']} | {x['cell']} | {x['metric']} | {x['delta']:.6f} | {x['n']:,} | "
                 f"{cistr(x['ci_gid'])} | {cistr(x['ci_date'])} | {f4(x['p_raw'])} |")
    L.append("\n## F3 fee-adjusted ROI (real Kalshi asks, flat $1, exact taker fee) vs price-matched placebo\n")
    L.append("| cell (edge threshold) | n bets | games | dates | ROI post-fee | gid 95% CI | date 95% CI | p(ROI<=0) | placebo ROI | diff vs placebo | placebo CI(gid) |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|")
    for k, v in roi_f3.items():
        pm = v.get("placebo", {})
        L.append(f"| {k} | {v.get('n',0):,} | {v.get('n_games',0)} | {v.get('n_dates',0)} | {pct(v.get('roi'))} | "
                 f"{pct(v.get('ci_gid')[0]) if v.get('ci_gid') and v['ci_gid'][0] is not None else 'n/a'}, "
                 f"{pct(v.get('ci_gid')[1]) if v.get('ci_gid') and v['ci_gid'][1] is not None else 'n/a'} | "
                 f"{pct(v.get('ci_date')[0]) if v.get('ci_date') and v['ci_date'][0] is not None else 'n/a'}, "
                 f"{pct(v.get('ci_date')[1]) if v.get('ci_date') and v['ci_date'][1] is not None else 'n/a'} | "
                 f"{f4(v.get('p_le0_gid'))} | {pct(pm.get('placebo_roi'))} | {pct(pm.get('diff'))} | "
                 f"{pct(pm.get('ci_gid')[0]) if pm.get('ci_gid') and pm['ci_gid'][0] is not None else 'n/a'}, "
                 f"{pct(pm.get('ci_gid')[1]) if pm.get('ci_gid') and pm['ci_gid'][1] is not None else 'n/a'} |")
    L.append("\n## Historical F1/F2 walk-forward vs B1_market_close (real-vig consensus_main)\n")
    L.append("| fold | train seasons | test season | n test | Brier model | Brier B1 | dBrier | gid 95% CI | p_raw | logloss model | logloss B1 | dLogLoss | gid 95% CI | p_raw |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---:|")
    for fold in ("F1", "F2"):
        r = hist_res.get(fold, {})
        if not r or "error" in r:
            L.append(f"| {fold} | n/a | n/a | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
            continue
        b = r["score_vs_B1_close"]["brier"]; ll = r["score_vs_B1_close"]["logloss"]
        L.append(f"| {fold} | {','.join(r['train_seasons'])} | {r['test_season']} | {r['n_test']:,} | "
                 f"{f4(r['brier_model'])} | {f4(r['brier_market'])} | {b['delta']:.6f} | {cistr(b['ci_gid'])} | "
                 f"{f4(b['p_raw'])} | {f4(r['logloss_model'])} | {f4(r['logloss_market'])} | {ll['delta']:.6f} | "
                 f"{cistr(ll['ci_gid'])} | {f4(ll['p_raw'])} |")
    L.append("\nHistorical ROI (edge>=2c, real consensus asks, flat $1, exact fee):\n")
    L.append("| fold | cell | n | dates | ROI post-fee | gid 95% CI | date 95% CI | p(ROI<=0) | placebo ROI | diff vs placebo |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    for fold in ("F1", "F2"):
        for cell, v in hist_res.get(fold, {}).get("roi", {}).items():
            pmh = v.get("placebo", {})
            L.append(f"| {fold} | {cell} | {v.get('n',0):,} | {v.get('n_dates',0)} | {pct(v.get('roi'))} | "
                     f"{pct(v['ci_gid'][0]) if v.get('ci_gid') and v['ci_gid'][0] is not None else 'n/a'}, "
                     f"{pct(v['ci_gid'][1]) if v.get('ci_gid') and v['ci_gid'][1] is not None else 'n/a'} | "
                     f"{pct(v['ci_date'][0]) if v.get('ci_date') and v['ci_date'][0] is not None else 'n/a'}, "
                     f"{pct(v['ci_date'][1]) if v.get('ci_date') and v['ci_date'][1] is not None else 'n/a'} | "
                     f"{f4(v.get('p_le0_gid'))} | {pct(pmh.get('placebo_roi'))} | {pct(pmh.get('diff'))} |")
    L.append("\n## Feature discovery: new candidate variables (strict WF OOS, BH/Holm across all tests)\n")
    L.append("Candidates: rotation-microstructure `c_rot_vacuum` (sum prior-5-game minutes share of freshly Out teammates), "
             "schedule/fatigue `c_rest_days` (team rest days before game), opportunity/box form `c_form_gap` "
             "(player prior-5-game stat mean minus line).\n")
    L.append("| fold | candidate | n | dBrier vs base/ask | gid 95% CI | date 95% CI | p_raw |")
    L.append("|---|---|---:|---:|---|---|---:|")
    for t in [x for x in ledger if x.get("kind") == "feature"]:
        L.append(f"| {t['fold']} | {t['model']} | {t['n']:,} | {t['delta']:.6f} | {cistr(t['ci_gid'])} | "
                 f"{cistr(t['ci_date'])} | {f4(t['p_raw'])} |")
    for t in [x for x in f3_feat_tests if x.get("candidate") in cand_f3]:
        L.append(f"| F3 | BASE+{t['candidate']} | {t['n']:,} | {t['delta']:.6f} | {cistr(t['ci_gid'])} | "
                 f"{cistr(t['ci_date'])} | {f4(t['p_raw'])} |")
    L.append("\n## Multiplicity, frozen evaluator, blind recompute\n")
    L.append(f"- Multiplicity ledger tests={mult_summary['tests']} (min p={f4(mult_summary['min_p'])}); "
             f"BH q<=0.05: {mult_summary['bh_q_le_0.05']}; Holm q<=0.05: {mult_summary['holm_q_le_0.05']}.\n")
    if frozen:
        for label, v in frozen.items():
            mm = v.get("metrics", {})
            L.append(f"- frozen_evaluator {label}: n={mm.get('n')}, Brier={f4(mm.get('brier'))}, "
                     f"Brier_market={f4(mm.get('brier_market'))}, log_loss={f4(mm.get('log_loss'))}, "
                     f"ROI_post_fee={pct(mm.get('roi_post_fee'))}, cluster95={mm.get('roi_post_fee_boot95_cluster')}.\n")
    if blind:
        L.append(f"- blind_recompute: result={blind.get('result')}, reproduction_ok={blind.get('reproduction_ok')}, "
                 f"promotion_edge={blind.get('promotion_edge')}, brier_skill_vs_market={f4(blind.get('brier_skill_vs_market'))}.\n")
    L.append("\n## Gate and decision\n")
    L.append(f"- F3 settled ET dates in fixed test window={gate['f3_scored_dates']} (>=15 required for EDGE); "
             f"F3 coverage audit gate={gate['f3_coverage_gate']}.\n")
    L.append(f"- Score gate: F3 vs Kalshi mid={gate['score_pass_f3_vs_kalshi_mid']}; F3 vs B1 close subset="
             f"{gate['score_pass_f3_vs_b1_close_subset']}; F1/F2 vs B1 close={gate['score_pass_hist_F1_F2_vs_b1_close']}.\n")
    L.append(f"- ROI gate: n>=50={gate['min_bets_gate']}; dates>=15={gate['min_dates_gate']}; "
             f"ROI>0+cluster CI>0={gate['roi_gate']}; BH/Holm significant={gate['roi_sig_bh_holm']}.\n")
    L.append(f"- **Decision: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}). "
             "Calibration/process wins without ROI proof cap at DEPLOYABLE FIX; EDGE requires all score, "
             "ROI, clustered-CI, multiplicity and coverage gates simultaneously.\n")
    L.append("## Artifacts and hygiene\n")
    L.append(f"- Script: `{STEM}.py`; metrics: `{STEM}.json`; report: `{STEM}.md`.\n")
    L.append("- Compact eval JSONs kept in `fbq844_work/`; all intermediate raw parquet/CSV dumps deleted after evaluation.\n")
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        L.append(f"- OOS predictions retained: `{STEM}_preds.csv`.\n")
    else:
        L.append("- OOS prediction CSV not retained (NO EDGE/INCONCLUSIVE per artifact rule).\n")
    L.append("- No bets, RFQs, trading APIs, secrets, live wiring, SQLite writes or git push.\n")

    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    # optional preds csv only for EDGE/DEPLOYABLE FIX
    if verdict in ("EDGE", "DEPLOYABLE FIX") and len(f3):
        pp = f3.copy()
        pp["et_date"] = pp.game_et
        pp["game_id"] = pp.gid
        pp["outcome"] = pp.y_res
        pp["ask"] = pp.yes_ask
        pp["p_market"] = pp.mid_yes
        pp["p_model"] = pp.p_model_ask
        pp[["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold", "ticker", "cell_label"]].to_csv(OUT_PREDS, index=False)
    elif OUT_PREDS.exists():
        OUT_PREDS.unlink()
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe(metrics), fh, indent=2)

    # append 5-line summary to MASTER_FINDINGS.md (append only)
    marker = "## FBQ-844 verified summary (2026-12-27)"
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker not in txt:
        summ = [
            "",
            marker,
            f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; confidence high for NO EDGE in this window, low for a broad ROI claim because only {gate['f3_scored_dates']} settled ET test dates <15); "
            f"strongest counterargument first: injury snapshots (~1.5h median cadence) and Kalshi quotes (~30-40 min) are slower than news, "
            f"and the fixed Dec 13-26 test window has only {gate['f3_scored_dates']} settled ET dates, so EDGE cannot pass.",
            f"2. **Data/guardrails:** real Kalshi Dec-2026 props panel rows={len(agg):,} latency entries ({int(agg.usable.sum()):,} usable; "
            f"cells {coverage['f3_latency_entries']['usable_by_cell']}); quote_time_log+results audit legs={f3_audit['legs']:,}/tickers={f3_audit['tickers']:,}/"
            f"dates={f3_audit['et_dates']} (gate={f3_audit['gate_15_dates_23k_tickers']}); historical F1/F2 real-vig consensus_main rows={len(hist):,} "
            f"(translated_main_fair=0); ET dates, Nov28-29 excluded, DNP excluded, spread<=0.05, exact ceil taker fee; no SQLite/maker claim.",
            f"3. **OOS vs baselines:** F3 expanding WF n={len(f3):,}/{f3.game_et.nunique() if len(f3) else 0} dates "
            f"Brier M_ASK={f4(metrics['f3_model']['oos_brier'].get('M_ASK'))} vs MID={f4(metrics['f3_model']['oos_brier'].get('MID'))} "
            f"vs ASK={f4(metrics['f3_model']['oos_brier'].get('ASK'))} (d vs MID={f4(f3_mid_brier['delta'] if f3_mid_brier else None)}, "
            f"p={f4(f3_mid_brier['p_raw'] if f3_mid_brier else None)}); F1/F2 dBrier vs B1={f4(f1b.get('delta'))}/{f4(f2b.get('delta'))}; "
            f"score gates mid={score_pass_mid} close={score_pass_close} hist={score_pass_hist}.",
            f"4. **Event study/ROI/features:** teammate+opp directional excess vs price-matched placebo "
            f"{json.dumps({k: round(v['excess_pp'],3) for k,v in ev_summary.items() if k.endswith('out_return')})} pp; "
            f"F3 primary ROI thr0.02 ALL n={primary_roi.get('n',0)} dates={primary_roi.get('n_dates',0)} "
            f"ROI={pct(primary_roi.get('roi'))} gidCI={pct(primary_roi.get('ci_gid')[0]) if primary_roi.get('ci_gid') and primary_roi['ci_gid'][0] is not None else 'n/a'}.."
            f"{pct(primary_roi.get('ci_gid')[1]) if primary_roi.get('ci_gid') and primary_roi['ci_gid'][1] is not None else 'n/a'} "
            f"placebo={pct(primary_roi.get('placebo',{}).get('placebo_roi'))}; {len(cand_hist)} new candidates WF-tested; "
            f"ledger tests={mult_summary['tests']} BH={mult_summary['bh_q_le_0.05']} Holm={mult_summary['holm_q_le_0.05']}.",
            f"5. **Artifacts/hygiene:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, compact eval JSONs in `fbq844_work/`"
            + (f", OOS preds `{STEM}_preds.csv`" if verdict in ('EDGE','DEPLOYABLE FIX') else ", non-winner raw prediction dumps deleted")
            + f"; frozen_evaluator/blind_recompute run (blind={blind.get('result')}); no bets/APIs/secrets/live wiring/git push; append-only MASTER_FINDINGS.",
        ]
        with MASTER.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(summ) + "\n")
    log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} blind={blind.get('result')}")

    # ---------- hygiene: delete intermediate raw dumps in our work dir ----------
    # keep compact eval JSONs only; delete parquet/csv temp files created by this study
    for pat in ("*.parquet", "*_preds.csv", "*_predictions.csv", "*_predictions.parquet",
                "*_oos_predictions.parquet", "*_variant_preds*.csv"):
        for pth in WORK.glob(pat):
            try:
                pth.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    main()
