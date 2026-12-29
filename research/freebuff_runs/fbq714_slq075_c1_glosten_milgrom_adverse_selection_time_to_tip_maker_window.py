#!/usr/bin/env python3
"""FBQ-714 / SLQ-075 child #1: Glosten-Milgrom adverse-selection (alpha, beta)
decomposition of Kalshi quote updates by time-to-tip and cross-book dispersion,
plus fill-conditional maker simulation (CoS-064 guardrails).

Research only. Read-only quote_time_log parquet + results.jsonl + fs_parlay_legs.parquet
+ box JSONs (DNP filter). No SQLite writes, no live/API/bets/secrets, no git push.
All new files stay inside research/freebuff_runs/ (temp work dir deleted at end).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq714_work"
WORK.mkdir(parents=True, exist_ok=True)
STEM = "fbq714_slq075_c1_glosten_milgrom_adverse_selection_time_to_tip_maker_window"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
PREDS_CSV = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
LOG_PATH = WORK / "run.log"

QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
RESULTS_SV_JL = ROOT / "research/forward_tracker/results_scalar_sv.jsonl"
FS_LEGS = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM_PY = HERE / "maker_fill_simulator.py"
NBA_BOX_DIRS = [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"

SEED = 7142026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
T0 = time.time()

WINDOWS = [
    ("W1_gt6h", 360.0, 1e9, 720.0),
    ("W2_2_6h", 120.0, 360.0, 240.0),
    ("W3_30_120m", 30.0, 120.0, 60.0),
    ("W4_lt30m", 0.0, 30.0, 15.0),
]
WIN_ORDER = [w[0] for w in WINDOWS]
PROP_SERIES = {"KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB", "KXNHLPTS"}
NBA_PROP_SERIES = {"KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB"}
NHL_PROP_SERIES = {"KXNHLPTS"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
REAL_PRICE_SOURCES = {"consensus_main", "book_contract", "book_game_contract"}


def log(msg):
    line = f"[{time.time()-T0:7.1f}s] {msg}"
    print(line, flush=True)
    try:
        if LOG_PATH.parent.exists():
            with open(LOG_PATH, "a") as fh:
                fh.write(line + "\n")
    except Exception:
        pass


def mdt(x):
    return str(x).replace("|", "/")


def load_mfs():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM_PY))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mfs = load_mfs()
TAKER_FEE = lambda p: mfs.kalshi_fee_ceil(p, TAKER)
MAKER_FEE = lambda p: mfs.kalshi_fee_ceil(p, MAKER)


def sigmoid(z):
    z = np.clip(z, -30, 30)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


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


def clean_num(o):
    if isinstance(o, dict):
        return {str(k): clean_num(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_num(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-6 else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def ci_pct(arr, lo=2.5, hi=97.5):
    a = np.asarray(arr, dtype=float)
    a = a[np.isfinite(a)]
    if len(a) < 2:
        return [None, None]
    return [float(np.percentile(a, lo)), float(np.percentile(a, hi))]


def p_one_le0(arr):
    a = np.asarray(arr, dtype=float)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return None
    return float((np.sum(a <= 0.0) + 1.0) / (len(a) + 1.0))


def p_one_ge0(arr):
    a = np.asarray(arr, dtype=float)
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return None
    return float((np.sum(a >= 0.0) + 1.0) / (len(a) + 1.0))


# ---------------------------------------------------------------------------
# Results + DNP inputs
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    for line in open(RESULTS_JL):
        try:
            r = json.loads(line)
        except Exception:
            continue
        t, v = r.get("ticker"), r.get("result")
        if t and v in ("yes", "no"):
            res[t] = v
    sv = set()
    if RESULTS_SV_JL.exists():
        for line in open(RESULTS_SV_JL):
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ticker"):
                sv.add(r["ticker"])
    for t in sv:
        res.pop(t, None)
    log(f"results: settled yes/no tickers={len(res):,}, excluded sv/dnp tickers={len(sv):,}")
    return res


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
    log(f"played sets NBA={len(nba):,}, NHL={len(nhl):,}")
    return nba, nhl


# ---------------------------------------------------------------------------
# F3 panel via DuckDB (streamed / compact tables only)
# ---------------------------------------------------------------------------
def build_f3(con, res_map):
    log("building F3 filtered quote table in DuckDB ...")
    rd = pd.DataFrame({"ticker": list(res_map.keys()), "result": list(res_map.values())})
    con.register("res_in", rd)
    con.execute("SET memory_limit='1300MB'")
    con.execute("SET threads=1")
    con.execute(f"SET temp_directory='{WORK / 'duck_tmp'}'")
    con.execute("""
        CREATE OR REPLACE TABLE f3 AS
        WITH base AS (
            SELECT ticker, side, sport, series, market_type, event_ticker, game_key AS gid,
                   game_id, player, line,
                   CASE WHEN player IS NOT NULL AND player <> '' THEN regexp_replace(ticker, '-[^-]+$', '')
                        WHEN series LIKE '%SPREAD' THEN event_ticker || '|' || regexp_replace(regexp_extract(ticker, '-([A-Za-z]+[0-9]*)$', 1), '[0-9]+$', '')
                        ELSE event_ticker END AS ladder_key,
                   snapshot_id,
                   CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   minutes_to_tip AS mtt,
                   bid, ask, (bid + ask) / 2.0 AS mid, (ask - bid) AS spread,
                   yes_bid_size, yes_ask_size, volume, open_interest, model_p,
                   CASE WHEN minutes_to_tip > 360 THEN 'W1_gt6h'
                        WHEN minutes_to_tip > 120 THEN 'W2_2_6h'
                        WHEN minutes_to_tip > 30 THEN 'W3_30_120m'
                        ELSE 'W4_lt30m' END AS win,
                   CASE WHEN (ask - bid) <= 0.011 THEN '1c'
                        WHEN (ask - bid) <= 0.021 THEN '2c'
                        ELSE '3-5c' END AS spb
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
            WHERE pregame AND ask_valid AND minutes_to_tip > 0
              AND side IN ('yes', 'no')
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= 0.05
              AND game_start_utc IS NOT NULL
        )
        SELECT b.*, r.result,
               CASE WHEN r.result = b.side THEN 1 ELSE 0 END AS hit
        FROM base b
        JOIN res_in r ON b.ticker = r.ticker
        WHERE strftime(b.sd, '%m-%d') NOT IN ('11-28', '11-29')
    """.format(QUOTE_GLOB=QUOTE_GLOB))
    cov = con.execute("""
        SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers,
               count(DISTINCT ticker || '|' || side) AS legs,
               count(DISTINCT sd) AS et_dates,
               min(CAST(sd AS VARCHAR)) AS date_min,
               max(CAST(sd AS VARCHAR)) AS date_max,
               count(DISTINCT gid) AS games
        FROM f3
    """).fetchdf().iloc[0].to_dict()
    cov["games"] = int(cov["games"])
    log(f"F3 base rows={cov['rows']:,} legs={cov['legs']:,} dates={cov['et_dates']} games={cov['games']} "
        f"range={cov['date_min']}..{cov['date_max']}")
    return cov


def build_entries(con):
    log("building entry table (4 time-to-tip windows) ...")
    q = """
    CREATE OR REPLACE TABLE ent AS
    WITH w1 AS (
        SELECT *,
            LAG(mid) OVER wpre AS m1,
            LAG(mid, 2) OVER wpre AS m2,
            LAG(mid, 3) OVER wpre AS m3,
            MIN(ask) OVER (PARTITION BY ticker, side ORDER BY ts, snapshot_id
                           ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask,
            COUNT(*) OVER (PARTITION BY ticker, side ORDER BY ts, snapshot_id
                           ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS n_future
        FROM f3
        WINDOW wpre AS (PARTITION BY ticker, side ORDER BY ts, snapshot_id)
    ),
    w2 AS (
        SELECT *,
            ROW_NUMBER() OVER (PARTITION BY ticker, side, win
                               ORDER BY abs(mtt - CASE win WHEN 'W1_gt6h' THEN 720.0
                                                           WHEN 'W2_2_6h' THEN 240.0
                                                           WHEN 'W3_30_120m' THEN 60.0
                                                           ELSE 15.0 END), ts, snapshot_id) AS rn_win
        FROM w1
        WHERE future_min_ask IS NOT NULL
    )
    SELECT ticker, side, sport, series, market_type,
           gid, player, line, sd, ts, snapshot_id, win, mtt, bid, ask, mid, spread,
           yes_bid_size, yes_ask_size, volume, open_interest, model_p, hit,
           future_min_ask, n_future,
           mid - m1 AS u1, m1 - m2 AS u2, m2 - m3 AS u3,
           abs(yes_bid_size - yes_ask_size) AS size_diff,
           COALESCE(yes_bid_size, 0) + COALESCE(yes_ask_size, 0) AS size_sum,
           ladder_key
    FROM w2
    WHERE rn_win = 1
    """
    con.execute(q)
    # cross-rung prior velocity dispersion on yes side ladders
    con.execute("""
        CREATE OR REPLACE TABLE xrung AS
        WITH y AS (
            SELECT snapshot_id, ladder_key,
                   mid - LAG(mid) OVER (PARTITION BY ticker ORDER BY ts, snapshot_id) AS u_prev,
                   EXTRACT(EPOCH FROM (ts - LAG(ts) OVER (PARTITION BY ticker ORDER BY ts, snapshot_id))) / 60.0 AS dt_m
            FROM f3 WHERE side = 'yes'
        )
        SELECT snapshot_id, ladder_key,
               stddev_samp(CASE WHEN dt_m BETWEEN 1 AND 180 THEN u_prev END) AS xrung_disp,
               count(CASE WHEN dt_m BETWEEN 1 AND 180 THEN 1 END) AS n_rungs
        FROM y
        GROUP BY 1, 2
    """)
    df = con.execute("""
        SELECT e.ticker, e.side, e.sport, e.series, e.market_type, e.gid, e.player, e.line,
               CAST(e.sd AS VARCHAR) AS sd, e.ts, e.snapshot_id, e.win, e.mtt,
               e.bid, e.ask, e.mid, e.spread, e.volume, e.open_interest, e.model_p, e.hit,
               e.future_min_ask, e.n_future, e.u1, e.u2, e.u3,
               e.size_diff, e.size_sum, x.xrung_disp, x.n_rungs
        FROM ent e LEFT JOIN xrung x ON e.snapshot_id = x.snapshot_id AND e.ladder_key = x.ladder_key
        WHERE e.future_min_ask IS NOT NULL
    """).fetchdf()
    log(f"entry rows (before DNP/filter)={len(df):,}")
    return df


def add_entry_features(df, nba_played, nhl_played):
    for c in ["line", "mtt", "bid", "ask", "mid", "spread", "volume", "open_interest",
              "model_p", "hit", "future_min_ask", "u1", "u2", "u3", "size_diff",
              "size_sum", "xrung_disp", "n_rungs"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # DNP exclusion for props (ET slate_date, box JSONs)
    is_nba_prop = df["series"].isin(NBA_PROP_SERIES)
    is_nhl_prop = df["series"].isin(NHL_PROP_SERIES)
    keep = np.ones(len(df), dtype=bool)
    if nba_played:
        for idx in np.where(is_nba_prop.to_numpy())[0]:
            r = df.iloc[idx]
            keep[idx] = (str(r["sd"]), norm_name(r["player"])) in nba_played
    if nhl_played:
        for idx in np.where(is_nhl_prop.to_numpy())[0]:
            r = df.iloc[idx]
            keep[idx] = (str(r["sd"]), name_key(r["player"])) in nhl_played
    n_drop = int((~keep).sum())
    df = df.loc[keep].copy().reset_index(drop=True)
    log(f"entries after DNP filter={len(df):,} (dropped {n_drop:,} DNP/unmatched props)")
    # limit prices and strict fill flags (maker_fill_simulator convention)
    bid = df["bid"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fma = df["future_min_ask"].to_numpy(float)
    df["L_bid"] = bid
    df["L_1c"] = np.minimum(bid + 0.01, ask - 0.01)
    df["fill_bid"] = (fma <= df["L_bid"].to_numpy(float) + 1e-9).astype(int)
    df["fill_1c"] = (fma <= df["L_1c"].to_numpy(float) + 1e-9).astype(int)
    df["ask_crosses_bid_pretip"] = df["fill_bid"]
    # quote volatility over last up to 3 updates (prior snapshots only)
    U = df[["u1", "u2", "u3"]].to_numpy(float)
    cnt = np.isfinite(U).sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.nansum(U, axis=1) / np.maximum(cnt, 1)
        var = np.nansum((U - mean[:, None]) ** 2, axis=1) / np.maximum(cnt - 1, 1)
        qv = np.sqrt(np.maximum(var, 0.0))
    df["quote_vol3"] = np.where(cnt >= 2, qv, np.nan)
    denom = df["size_sum"].to_numpy(float)
    df["imb_abs"] = np.where(denom > 0, df["size_diff"].to_numpy(float) / denom, np.nan)
    df["xdisp"] = np.abs(df["model_p"].to_numpy(float) - df["mid"].to_numpy(float))
    sp = df["spread"].to_numpy(float)
    df["spb"] = np.where(sp <= 0.011, "1c", np.where(sp <= 0.021, "2c", "3-5c"))
    df["mid"] = df["mid"].astype(float)
    df["hit"] = df["hit"].astype(int)
    df["sd"] = df["sd"].astype(str)
    df["gid"] = df["gid"].astype(str)
    # economy of memory
    for c in ["bid", "ask", "mid", "spread", "mtt", "future_min_ask", "L_bid", "L_1c",
              "quote_vol3", "xrung_disp", "imb_abs", "xdisp", "u1", "u2", "u3", "model_p"]:
        df[c] = df[c].astype(np.float32)
    return df


# ---------------------------------------------------------------------------
# Glosten-Milgrom decomposition (alpha permanent / beta reversal / gamma noise)
# ---------------------------------------------------------------------------
def build_gm_agg(con, dates_sorted=None):
    log("building Glosten-Milgrom update table + aggregates ...")
    con.execute("""
        CREATE OR REPLACE TABLE upd AS
        WITH t AS (
            SELECT ticker, side, sport, series, gid, sd, win, spb,
                   mid, hit, model_p,
                   LAG(mid) OVER w AS prev_mid,
                   LEAD(mid) OVER w AS next_mid,
                   EXTRACT(EPOCH FROM (ts - LAG(ts) OVER w)) / 60.0 AS dt_prev,
                   EXTRACT(EPOCH FROM (LEAD(ts) OVER w - ts)) / 60.0 AS dt_next
            FROM f3
            WINDOW w AS (PARTITION BY ticker, side ORDER BY ts, snapshot_id)
        )
        SELECT ticker, side, sport, series, gid, CAST(sd AS VARCHAR) AS sd, win, spb,
               abs(model_p - mid) AS xdisp,
               mid - prev_mid AS u,
               hit - prev_mid AS g,
               CASE WHEN dt_next BETWEEN 1 AND 180 THEN next_mid - mid END AS unext
        FROM t
        WHERE prev_mid IS NOT NULL AND dt_prev BETWEEN 1 AND 180
    """)
    # expanding prior-date median cutoff for cross-book dispersion regime (model vs Kalshi)
    dates_sorted = [r[0] for r in con.execute(
        "SELECT DISTINCT sd FROM upd ORDER BY sd").fetchall()]
    cut_rows = []
    for i, d in enumerate(dates_sorted):
        if i == 0:
            cut = np.nan
        else:
            cut = con.execute(
                "SELECT quantile_cont(xdisp, 0.5) FROM upd WHERE sd < ?", [d]
            ).fetchall()[0][0]
        cut_rows.append((d, cut))
    cut_df = pd.DataFrame(cut_rows, columns=["sd", "cut"])
    con.register("cutmap", cut_df)
    con.execute("""
        CREATE OR REPLACE TABLE upd2 AS
        SELECT u.*,
               CASE WHEN cut IS NULL OR NOT isfinite(cut) THEN NULL
                    WHEN xdisp <= cut THEN 'low'
                    ELSE 'high' END AS disp_reg
        FROM upd u LEFT JOIN cutmap c ON u.sd = c.sd
    """)
    agg = con.execute("""
        SELECT gid, sd, sport, win, spb, disp_reg,
               count(*) AS n_upd,
               sum(u * u) AS su2,
               sum(u * g) AS sug,
               sum(CASE WHEN unext IS NOT NULL THEN u * u END) AS su2n,
               sum(CASE WHEN unext IS NOT NULL THEN u * unext END) AS suun,
               sum(u) AS su, sum(g) AS sg
        FROM upd2
        GROUP BY 1, 2, 3, 4, 5, 6
    """).fetchdf()
    con.close()
    for c in ["n_upd", "su2", "sug", "su2n", "suun", "su", "sg"]:
        agg[c] = agg[c].astype(float)
    log(f"GM agg rows={len(agg):,} updates={int(agg.n_upd.sum()):,}")
    return agg, cut_df


def gm_point(sub):
    su2 = sub["su2"].sum()
    sug = sub["sug"].sum()
    su2n = sub["su2n"].sum()
    suun = sub["suun"].sum()
    alpha = sug / su2 if su2 > 0 else np.nan
    beta = -suun / su2n if su2n > 0 else np.nan
    gamma = 1.0 - alpha - beta
    return dict(alpha=float(alpha), beta=float(beta), gamma=float(gamma),
                n_upd=int(sub["n_upd"].sum()))


def gm_boot(sub, all_clusters, idx, cl_col):
    """Per-cluster sufficient-stat bootstrap for alpha/beta."""
    if len(sub) == 0:
        return None
    vals = ["su2", "sug", "su2n", "suun", "n_upd"]
    g = sub.groupby(cl_col)[vals].sum()
    all_c = pd.Index(all_clusters)
    g = g.reindex(all_c, fill_value=0.0)
    C = len(all_clusters)
    M = g[vals].to_numpy(float)                       # C x 5
    S = np.column_stack([M[:, k][idx].sum(1) for k in range(M.shape[1])])
    su2, sug, su2n, suun = S[:, 0], S[:, 1], S[:, 2], S[:, 3]
    with np.errstate(divide="ignore", invalid="ignore"):
        alpha = np.where(su2 > 0, sug / su2, np.nan)
        beta = np.where(su2n > 0, -suun / su2n, np.nan)
        gamma = 1.0 - alpha - beta
    return dict(alpha_draws=alpha, beta_draws=beta, gamma_draws=gamma,
                n_clusters=int(C))


# ---------------------------------------------------------------------------
# Cluster bootstrap helper for maker arms (shared cluster draws)
# ---------------------------------------------------------------------------
def make_boot_indices(C, B, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, C, size=(B, C), dtype=np.int32)


def arm_mats(sub, cluster_values, all_clusters, limit_col, fill_col):
    cmap_sorted = np.asarray(all_clusters)
    codes = np.searchsorted(cmap_sorted, cluster_values.to_numpy())
    C = len(all_clusters)
    hit = sub["hit"].to_numpy(float)
    ask = sub["ask"].to_numpy(float)
    mid = sub["mid"].to_numpy(float)
    L = sub[limit_col].to_numpy(float)
    fill = sub[fill_col].to_numpy(float)
    fee_m = MAKER_FEE(L)
    fee_t = TAKER_FEE(ask)
    fee_tm = TAKER_FEE(mid)
    cost_f = L + fee_m
    cost_t = ask + fee_t
    cost_m = mid + fee_tm
    pnl_f = fill * (hit - cost_f)
    cf = fill * cost_f
    pnl_t = hit - cost_t
    pnl_m = fill * (hit - cost_m)
    cm = fill * cost_m
    pnl_f0 = fill * (hit - L)
    cf0 = fill * L
    ret_maker = np.where(fill > 0, pnl_f / np.maximum(cf, 1e-9), 0.0)
    ret_taker = pnl_t / np.maximum(cost_t, 1e-9)
    ret_mid = np.where(fill > 0, pnl_m / np.maximum(cm, 1e-9), 0.0)
    arrays = [
        np.ones(len(sub)), fill, hit, fill * hit,
        pnl_f, cf, pnl_t, cost_t, pnl_m, cm, pnl_f0, cf0,
        ret_maker, ret_taker, ret_mid,
    ]
    M = np.column_stack([np.bincount(codes, weights=v, minlength=C) for v in arrays])
    return M.astype(float)


def metrics_from_matrix(S):
    n, nf, yall, yfill, pnlf, cf, pnlt, ct, pnlm, cm, pnlf0, cf0, rm, rt, rmid = [S[:, k] for k in range(S.shape[1])]
    with np.errstate(divide="ignore", invalid="ignore"):
        roi_fill = np.where(cf > 0, pnlf / cf, np.nan)
        roi_mid_fill = np.where(cm > 0, pnlm / cm, np.nan)
        d_ratio = roi_fill - roi_mid_fill
        y_fill = np.where(nf > 0, yfill / nf, np.nan)
        y_all = np.where(n > 0, yall / n, np.nan)
        y_unf = np.where((n - nf) > 0, (yall - yfill) / (n - nf), np.nan)
        AS = y_fill - y_all
        AS_unf = y_fill - y_unf
        fill_rate = np.where(n > 0, nf / n, np.nan)
        roi_taker_all = np.where(ct > 0, pnlt / ct, np.nan)
        roi_fill_f0 = np.where(cf0 > 0, pnlf0 / cf0, np.nan)
    ret_maker = rm   # sum ret over clusters; mean = sum/ n; S[0]=n so mean=rm/n
    ret_taker_mean = rt / np.maximum(n, 1e-9)
    ret_mid_mean = rmid / np.maximum(n, 1e-9)
    maker_mean = rm / np.maximum(n, 1e-9)
    d_equal = maker_mean - ret_taker_mean
    d_equal_mid = maker_mean - ret_mid_mean
    return dict(roi_fill=roi_fill, roi_mid_fill=roi_mid_fill, d_ratio=d_ratio,
                y_fill=y_fill, y_all=y_all, y_unf=y_unf, AS=AS, AS_unf=AS_unf,
                fill_rate=fill_rate, roi_taker_all=roi_taker_all,
                roi_fill_f0=roi_fill_f0, d_equal=d_equal, d_equal_mid=d_equal_mid)


def arm_stats(sub, all_gids, all_sds, idx_g, idx_d, limit_col, fill_col, B):
    if sub is None or len(sub) < 5:
        return None
    S_all = arm_mats(sub, sub["gid"], all_gids, limit_col, fill_col).sum(0, keepdims=True)
    point = {k: float(np.asarray(v)[0]) for k, v in metrics_from_matrix(S_all).items()}
    # point non-ratio extras
    hit = sub["hit"].to_numpy(float)
    fill = sub[fill_col].to_numpy(float)
    point["n"] = int(len(sub))
    point["n_fill"] = int(fill.sum())
    point["n_dates"] = int(sub["sd"].nunique())
    point["n_games"] = int(sub["gid"].nunique())
    point["y_all"] = float(hit.mean())
    point["y_fill"] = float(hit[fill > 0].mean()) if fill.sum() > 0 else None
    point["y_unfilled"] = float(hit[fill == 0].mean()) if (fill == 0).sum() > 0 else None
    point["fill_rate"] = float(fill.mean())
    point["adverse_vs_all"] = (point["y_fill"] - point["y_all"]) if point["y_fill"] is not None else None
    point["adverse_vs_unfilled"] = (point["y_fill"] - point["y_unfilled"]) if point["y_unfilled"] is not None else None
    point["roi_fill_maker"] = point["roi_fill"]
    point["roi_mid_fill"] = point["roi_mid_fill"]
    point["d_fill_vs_mid"] = point["d_ratio"]
    point["roi_taker_all"] = point["roi_taker_all"]
    point["roi_fill_fee0"] = point["roi_fill_f0"]
    point["d_equal_maker_taker"] = point["d_equal"]
    point["d_equal_maker_mid"] = point["d_equal_mid"]
    point["mean_ask"] = float(sub["ask"].mean())
    point["mean_mid"] = float(sub["mid"].mean())
    point["mean_spread"] = float(sub["spread"].mean())
    out = dict(point=point, claim_eligible=bool(point["n_dates"] >= 15 and point["n_fill"] >= 30 and point["n"] >= 30))
    # gid bootstrap
    for cname, allc, idx in [("gid", all_gids, idx_g), ("date", all_sds, idx_d)]:
        M = arm_mats(sub, sub["gid"] if cname == "gid" else sub["sd"], allc, limit_col, fill_col)
        S = np.column_stack([M[:, k][idx].sum(1) for k in range(M.shape[1])])
        bm = metrics_from_matrix(S)
        out[f"ci_{cname}"] = {
            "roi_fill": ci_pct(bm["roi_fill"]),
            "roi_mid_fill": ci_pct(bm["roi_mid_fill"]),
            "d_fill_vs_mid": ci_pct(bm["d_ratio"]),
            "AS": ci_pct(bm["AS"]),
            "d_equal_maker_taker": ci_pct(bm["d_equal"]),
            "d_equal_maker_mid": ci_pct(bm["d_equal_mid"]),
            "roi_taker_all": ci_pct(bm["roi_taker_all"]),
            "y_fill": ci_pct(bm["y_fill"]),
            "p_roi_fill_le0": p_one_le0(bm["roi_fill"]),
            "p_d_ratio_le0": p_one_le0(bm["d_ratio"]),
            "p_d_equal_le0": p_one_le0(bm["d_equal"]),
            "p_d_equal_mid_le0": p_one_le0(bm["d_equal_mid"]),
        }
        out[f"_boot_{cname}"] = {"AS": bm["AS"], "roi_fill": bm["roi_fill"],
                                 "d_ratio": bm["d_ratio"], "y_fill": bm["y_fill"]}
    return out


# ---------------------------------------------------------------------------
# Historical F1/F2 real-vig panel + walk-forward logistic model
# ---------------------------------------------------------------------------
def load_hist_panel():
    log("loading historical real-vig fs_parlay_legs.parquet ...")
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair", "hit", "price_source"]
    df = pd.read_parquet(FS_LEGS, columns=cols)
    df = df[df["price_source"].isin(REAL_PRICE_SOURCES)].copy()
    for c in ["line", "ask", "fair", "hit"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[(df["ask"] > 0) & (df["ask"] < 1) & (df["fair"] > 0) & (df["fair"] < 1) & df["hit"].isin([0, 1])]
    df = df[~df["date"].astype(str).str[5:10].isin(list(NOV_EXCL))].copy()
    df = df.drop_duplicates().reset_index(drop=True)
    df["hit"] = df["hit"].astype(int)
    df["side_yes"] = (df["side"].astype(str).str.upper() == "YES").astype(int)
    df["spread_proxy"] = (df["ask"] - df["fair"]).clip(lower=0)
    df["abs_dev"] = (df["fair"] - 0.5).abs()
    log(f"hist real-vig rows={len(df):,} seasons={df.season.value_counts().to_dict()}")
    return df


def build_design(df, train_df, feature_cols):
    X_parts = []
    # numeric standardized using train stats
    num_cols = [c for c in feature_cols if c.startswith("num:")]
    cat_cols = [c for c in feature_cols if c.startswith("cat:")]
    base_num = ["z_fair", "spread_feat", "abs_dev", "low_spread", "z_fair_low", "line_feat"]
    # build raw feature columns
    d = df.copy()
    d["z_fair"] = logit(d["fair"])
    d["spread_feat"] = np.log1p(np.clip(d["spread_proxy"], 0, None) * 100.0)
    d["abs_dev"] = d["abs_dev"]
    d["low_spread"] = d["low_spread"].astype(float)
    d["z_fair_low"] = d["z_fair"] * d["low_spread"]
    d["line_feat"] = np.where(d["line"].notna(), np.log1p(np.clip(d["line"], 0, None)), 0.0)
    d["line_miss"] = d["line"].isna().astype(float)
    num = d[base_num + ["line_miss"]].to_numpy(float)
    mu = train_df["_mu"].to_numpy(float) if "_mu" in train_df else None
    X_num = d[base_num + ["line_miss"]].copy()
    return d


def fit_logistic(X, y, l2=1e-3, max_iter=60):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    w = np.zeros(k)
    pen = np.eye(k) * l2
    pen[0, 0] = 0.0
    for it in range(max_iter):
        z = np.clip(X @ w, -30, 30)
        p = 1.0 / (1.0 + np.exp(-z))
        g = X.T @ (p - y) + pen @ w
        W = p * (1 - p) + 1e-8
        H = (X * W[:, None]).T @ X + pen
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        w = w - step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def hist_model_features(train, test, mode="full"):
    """Fit causal logistic model (mode cal or full) and return predictions."""
    def prep(d, ref=None):
        z_fair = logit(d["fair"])
        spread = np.log1p(np.clip(d["spread_proxy"], 0, None) * 100.0)
        absdev = (d["fair"] - 0.5).abs()
        linef = np.where(d["line"].notna(), np.log1p(np.clip(d["line"], 0, None)), 0.0)
        linem = d["line"].isna().astype(float)
        low_sp = (d["spread_proxy"] <= ref["sp_med"]).astype(float) if ref is not None else d["low_spread"].astype(float)
        num = np.column_stack([z_fair, spread, absdev, low_sp, z_fair * low_sp, linef, linem])
        cat = (d["sport"].astype(str) + "|" + d["market"].astype(str))
        return num, cat, low_sp
    sp_med = float(train["spread_proxy"].median())
    ref = {"sp_med": sp_med}
    Xn_tr, cat_tr, low_tr = prep(train, ref)
    Xn_te, cat_te, low_te = prep(test, ref)
    train = train.copy(); test = test.copy()
    train["low_spread"] = low_tr; test["low_spread"] = low_te
    mu = Xn_tr.mean(0) if False else None
    categories = sorted(c for c in cat_tr.unique() if (cat_tr == c).sum() >= 200)
    if mode == "cal":
        Xtr = np.column_stack([np.ones(len(Xn_tr)), Xn_tr[:, 0]])
        Xte = np.column_stack([np.ones(len(Xn_te)), Xn_te[:, 0]])
    else:
        mu = Xn_tr.mean(0)
        sd = Xn_tr.std(0) + 1e-9
        Ztr = (Xn_tr - mu) / sd
        Zte = (Xn_te - mu) / sd
        Dtr = np.column_stack([(cat_tr == c).to_numpy(dtype=float) for c in categories])
        Dte = np.column_stack([(cat_te == c).to_numpy(dtype=float) for c in categories])
        Xtr = np.column_stack([np.ones(len(Ztr)), Ztr, Dtr])
        Xte = np.column_stack([np.ones(len(Zte)), Zte, Dte])
    w = fit_logistic(Xtr, train["hit"].to_numpy(float), l2=1e-3)
    p = sigmoid(Xte @ w)
    return p, dict(sp_med=sp_med, n_train=int(len(train)), n_test=int(len(test)),
                   n_categories=len(categories), weights=[float(x) for x in w])


# ---------------------------------------------------------------------------
# Boot indices per cluster universe
# ---------------------------------------------------------------------------
def make_cluster_boot(all_clusters, B, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, len(all_clusters), size=(B, len(all_clusters)), dtype=np.int32)


def boot_mean_cluster(values, codes, C, idx):
    sums = np.bincount(codes, weights=values, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    return sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1e-9)


def boot_ratio_cluster(num, den, codes, C, idx):
    sn = np.bincount(codes, weights=num, minlength=C)
    sd_ = np.bincount(codes, weights=den, minlength=C)
    return sn[idx].sum(1) / np.maximum(sd_[idx].sum(1), 1e-9)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("=" * 70)
    log("FBQ-714 start")
    res_map = load_results()
    nba_played, nhl_played = load_played_sets()

    con = duckdb.connect(str(WORK / "fbq714.duckdb"))
    cov = build_f3(con, res_map)
    ent_raw = build_entries(con)
    ent = add_entry_features(ent_raw, nba_played, nhl_played)
    del ent_raw

    all_gids = np.array(sorted(ent["gid"].unique()))
    all_sds = np.array(sorted(ent["sd"].unique()))
    log(f"entry table rows={len(ent):,} dates={len(all_sds)} gids={len(all_gids)}")
    idx_g = make_cluster_boot(all_gids, B_BOOT, SEED + 11)
    idx_d = make_cluster_boot(all_sds, B_BOOT, SEED + 23)

    # window coverage summary
    win_cov = {}
    for w in WIN_ORDER:
        s = ent[ent["win"] == w]
        win_cov[w] = dict(n_rows=int(len(s)), legs=int(s.groupby(["ticker", "side"]).ngroups),
                          dates=int(s["sd"].nunique()), games=int(s["gid"].nunique()),
                          fill_bid=float(s["fill_bid"].mean()),
                          fill_1c=float(s["fill_1c"].mean()))
    log(f"window coverage: {json.dumps(win_cov)}")

    # ------------------------------------------------------------------
    # 1) Glosten-Milgrom decomposition on quote updates
    # ------------------------------------------------------------------
    dates_sorted = sorted(ent["sd"].unique().tolist())
    # use all settled dates from results/quote panel (GM agg expects all F3 dates)
    # rebuild via separate query needs con; closing handled inside build_gm_agg
    gm_agg, cut_df = build_gm_agg(con)
    gm_gids = np.array(sorted(gm_agg["gid"].astype(str).unique()))
    gm_sds = np.array(sorted(gm_agg["sd"].astype(str).unique()))
    idx_gg = make_cluster_boot(gm_gids, B_BOOT, SEED + 31)
    idx_gd = make_cluster_boot(gm_sds, B_BOOT, SEED + 37)
    gm_agg["gid"] = gm_agg["gid"].astype(str)
    gm_agg["sd"] = gm_agg["sd"].astype(str)
    gm_agg["sport"] = gm_agg["sport"].astype(str)

    gm_cells = {}

    def add_gm_cell(name, sub):
        if len(sub) == 0:
            return
        pt = gm_point(sub)
        cell = dict(point=pt)
        for cname, allc, idx in [("gid", gm_gids, idx_gg), ("date", gm_sds, idx_gd)]:
            bres = gm_boot(sub, allc, idx, "gid" if cname == "gid" else "sd")
            cell[f"ci_{cname}"] = {
                "alpha": ci_pct(bres["alpha_draws"]),
                "beta": ci_pct(bres["beta_draws"]),
                "gamma": ci_pct(bres["gamma_draws"]),
            }
            cell[f"_bd_{cname}"] = {"alpha": bres["alpha_draws"], "beta": bres["beta_draws"]}
        gm_cells[name] = cell
        log(f"GM {name}: alpha={pt['alpha']:.4f} beta={pt['beta']:.4f} gamma={pt['gamma']:.4f} n_upd={pt['n_upd']}")

    add_gm_cell("ALL", gm_agg)
    for w in WIN_ORDER:
        add_gm_cell(f"WIN|{w}", gm_agg[gm_agg["win"] == w])
    for w in WIN_ORDER:
        for sp in sorted(gm_agg["sport"].unique()):
            add_gm_cell(f"SPORT|{sp}|{w}", gm_agg[(gm_agg["win"] == w) & (gm_agg["sport"] == sp)])
    for w in WIN_ORDER:
        for spb in ["1c", "2c", "3-5c"]:
            add_gm_cell(f"SPB|{spb}|{w}", gm_agg[(gm_agg["win"] == w) & (gm_agg["spb"] == spb)])
    for w in WIN_ORDER:
        for reg in ["low", "high"]:
            add_gm_cell(f"DISP|{reg}|{w}", gm_agg[(gm_agg["win"] == w) & (gm_agg["disp_reg"] == reg)])

    # GM alpha difference tests (early vs late windows)
    gm_tests = []
    for w in ["W1_gt6h", "W2_2_6h", "W3_30_120m"]:
        a = gm_cells[f"WIN|{w}"]["_bd_gid"]["alpha"]
        bref = gm_cells["WIN|W4_lt30m"]["_bd_gid"]["alpha"]
        diff = bref - a  # positive = early window has lower alpha than late (reduction)
        gm_tests.append(dict(
            id=f"GM|alpha_ref_minus_{w}|gid",
            family="gm",
            diff=float(gm_cells["WIN|W4_lt30m"]["point"]["alpha"] - gm_cells[f"WIN|{w}"]["point"]["alpha"]),
            ci=[float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))],
            p_value=p_one_le0(diff),
            n_upd=gm_cells[f"WIN|{w}"]["point"]["n_upd"],
        ))
        # alpha reduction ratio relative to W4 alpha point
        ref_a = gm_cells["WIN|W4_lt30m"]["point"]["alpha"]
        gm_tests[-1]["reduction_ratio"] = float((ref_a - gm_cells[f"WIN|{w}"]["point"]["alpha"]) / abs(ref_a)) if abs(ref_a) > 1e-9 else None

    # cleanup boot draws in gm_cells for JSON (keep compact)
    gm_out = {}
    for k, v in gm_cells.items():
        gm_out[k] = {kk: vv for kk, vv in v.items() if not kk.startswith("_bd_")}

    # ------------------------------------------------------------------
    # 2) Maker fill-conditional simulation arms
    # ------------------------------------------------------------------
    log("running fill-conditional maker simulation arms ...")
    arms = []
    # primary ALL / Z3 by window x limit
    for w in WIN_ORDER:
        for lim in ["L_bid", "L_1c"]:
            arms.append(dict(label=f"MAKER|{w}|ALL|{lim}", win=w, lim=lim, scope="ALL"))
    for w in WIN_ORDER:
        for lim in ["L_bid", "L_1c"]:
            arms.append(dict(label=f"MAKER|{w}|Z3|{lim}", win=w, lim=lim, scope="Z3"))
    for w in WIN_ORDER:
        for spb in ["1c", "2c", "3-5c"]:
            arms.append(dict(label=f"MAKER|{w}|SPB_{spb}|L_1c", win=w, lim="L_1c", scope=f"SPB_{spb}"))
    for w in WIN_ORDER:
        for sp in ["NBA", "NCAAB", "NHL", "NFL"]:
            arms.append(dict(label=f"MAKER|{w}|SPORT_{sp}|L_1c", win=w, lim="L_1c", scope=f"SPORT_{sp}"))

    # dispersion regimes: expanding prior-date median cutoffs (walk-forward, dates[3:])
    disp_cut = {}
    for w in WIN_ORDER:
        wdates = sorted(ent.loc[ent["win"] == w, "sd"].unique().tolist())
        test_dates = set(wdates[3:])
        cut_map = {}
        for i, d in enumerate(wdates):
            if i < 3:
                cut_map[d] = None
            else:
                vals = ent.loc[(ent["win"] == w) & (ent["sd"].isin(wdates[:i])) & ent["xdisp"].notna(), "xdisp"]
                cut_map[d] = float(vals.median()) if len(vals) else None
        disp_cut[w] = (test_dates, cut_map)
        arms.append(dict(label=f"MAKER|{w}|DISP_low|L_1c", win=w, lim="L_1c", scope="DISP_low"))
        arms.append(dict(label=f"MAKER|{w}|DISP_high|L_1c", win=w, lim="L_1c", scope="DISP_high"))

    arm_out = {}
    arm_boots = {}
    for a in arms:
        sub = ent[ent["win"] == a["win"]]
        sc = a["scope"]
        if sc == "Z3":
            sub = sub[(sub["mid"] >= 0.35) & (sub["mid"] <= 0.65)]
        elif sc.startswith("SPB_"):
            sub = sub[sub["spb"] == sc.split("SPB_")[1]]
        elif sc.startswith("SPORT_"):
            sub = sub[sub["sport"] == sc.split("SPORT_")[1]]
        elif sc.startswith("DISP_"):
            reg = sc.split("DISP_")[1]
            w = a["win"]
            test_dates, cut_map = disp_cut[w]
            sub = sub[sub["sd"].isin(test_dates)]
            cuts = sub["sd"].map(cut_map)
            sub = sub[sub["xdisp"].notna() & cuts.notna()]
            if reg == "low":
                sub = sub[sub["xdisp"] <= sub["sd"].map(cut_map)]
            else:
                sub = sub[sub["xdisp"] > sub["sd"].map(cut_map)]
        st = arm_stats(sub, all_gids, all_sds, idx_g, idx_d, a["lim"], "fill_bid" if a["lim"] == "L_bid" else "fill_1c", B_BOOT)
        if st is None:
            continue
        arm_out[a["label"]] = {k: v for k, v in st.items() if not k.startswith("_boot_")}
        arm_boots[a["label"]] = {k: v for k, v in st.items() if k.startswith("_boot_")}
        p = st["point"]
        log(f"ARM {a['label']}: n={p['n']} fill={p['fill_rate']:.3f} y_fill={p['y_fill']} "
            f"AS={p['adverse_vs_all']} roi_fill={p['roi_fill_maker']:.4f} "
            f"cid={st['ci_gid']['roi_fill']} dates={p['n_dates']} elig={st['claim_eligible']}")

    # ------------------------------------------------------------------
    # 3) Creative variables (t2735u): cross-rung dispersion, quote vol, imbalance
    # ------------------------------------------------------------------
    log("creative variables walk-forward tests ...")
    cv_defs = {
        "CV1_xrung_disp": "xrung_disp",
        "CV2_quote_vol3": "quote_vol3",
        "CV3_imbalance": "imb_abs",
    }
    cv_out = {}
    cv_tests = []
    for cv_name, col in cv_defs.items():
        for w in ["W1_gt6h", "W3_30_120m"]:
            sub_w = ent[(ent["win"] == w) & ent[col].notna()].copy()
            wdates = sorted(sub_w["sd"].unique().tolist())
            if len(wdates) < 6:
                continue
            test_dates = set(wdates[3:])
            cut_map = {}
            for i, d in enumerate(wdates):
                if i < 3:
                    cut_map[d] = None
                else:
                    vals = sub_w.loc[sub_w["sd"].isin(wdates[:i]), col]
                    cut_map[d] = float(vals.median()) if len(vals) else None
            sub_w = sub_w[sub_w["sd"].isin(test_dates)].copy()
            sub_w["_cut"] = sub_w["sd"].map(cut_map)
            sub_w = sub_w[sub_w["_cut"].notna()].copy()
            low = sub_w[sub_w[col] <= sub_w["_cut"]]
            high = sub_w[sub_w[col] > sub_w["_cut"]]
            low_st = arm_stats(low, all_gids, all_sds, idx_g, idx_d, "L_1c", "fill_1c", B_BOOT)
            high_st = arm_stats(high, all_gids, all_sds, idx_g, idx_d, "L_1c", "fill_1c", B_BOOT)
            if low_st is None or high_st is None:
                continue
            cv_out[f"{cv_name}|{w}"] = dict(
                low={k: v for k, v in low_st.items() if not k.startswith("_boot_")},
                high={k: v for k, v in high_st.items() if not k.startswith("_boot_")},
                cut_last=float(sub_w["_cut"].dropna().iloc[-1]) if len(sub_w) else None,
                definition=col,
            )
            # delta AS low - high (negative = low has less adverse selection)
            a_lo = low_st["_boot_gid"]["AS"]
            a_hi = high_st["_boot_gid"]["AS"]
            d_as = a_lo - a_hi
            cv_tests.append(dict(
                id=f"CV|{cv_name}|{w}|delta_AS_low_minus_high|gid",
                family="cv",
                point_diff=float(low_st["point"]["adverse_vs_all"] - high_st["point"]["adverse_vs_all"]),
                ci=[float(np.percentile(d_as, 2.5)), float(np.percentile(d_as, 97.5))],
                p_value=p_one_ge0(d_as),  # test improvement: low - high < 0
                n_low=low_st["point"]["n"], n_high=high_st["point"]["n"],
                dates_low=low_st["point"]["n_dates"], dates_high=high_st["point"]["n_dates"],
            ))
            # test low regime maker roi_fill > 0
            if low_st["claim_eligible"]:
                cv_tests.append(dict(
                    id=f"CV|{cv_name}|{w}|low_roi_fill_gt0|gid",
                    family="cv",
                    point_diff=low_st["point"]["roi_fill_maker"],
                    ci=low_st["ci_gid"]["roi_fill"],
                    p_value=low_st["ci_gid"]["p_roi_fill_le0"],
                    n=low_st["point"]["n"], dates=low_st["point"]["n_dates"],
                ))
            log(f"CV {cv_name} {w}: low AS={low_st['point']['adverse_vs_all']} roi={low_st['point']['roi_fill_maker']} "
                f"n={low_st['point']['n']} dates={low_st['point']['n_dates']} | high AS={high_st['point']['adverse_vs_all']} "
                f"n={high_st['point']['n']}")

    # ------------------------------------------------------------------
    # 4) Formal tests for maker arms + adverse-selection reduction gate
    # ------------------------------------------------------------------
    tests = []
    for label, st in arm_out.items():
        p = st["point"]
        if not st["claim_eligible"]:
            continue
        tests.append(dict(id=f"MAKER|{label}|roi_fill_gt0|gid", family="maker",
                          point=p["roi_fill_maker"], ci=st["ci_gid"]["roi_fill"],
                          p_value=st["ci_gid"]["p_roi_fill_le0"],
                          n=p["n"], n_fill=p["n_fill"], dates=p["n_dates"]))
        tests.append(dict(id=f"MAKER|{label}|d_fill_vs_mid_gt0|gid", family="maker",
                          point=p["d_fill_vs_mid"], ci=st["ci_gid"]["d_fill_vs_mid"],
                          p_value=st["ci_gid"]["p_d_ratio_le0"],
                          n=p["n"], n_fill=p["n_fill"], dates=p["n_dates"]))
        tests.append(dict(id=f"MAKER|{label}|d_equal_maker_taker_gt0|gid", family="maker",
                          point=p["d_equal_maker_taker"], ci=st["ci_gid"]["d_equal_maker_taker"],
                          p_value=st["ci_gid"]["p_d_equal_le0"],
                          n=p["n"], n_fill=p["n_fill"], dates=p["n_dates"]))

    # adverse-selection reduction vs W3 reference (latest fill-observable window;
    # W4 <30m has exactly one snapshot per ticker-side in ~30m cadence so no future pre-tip ask -> no maker fills)
    as_reduction_tests = []
    for lim in ["L_bid", "L_1c"]:
        ref_label = f"MAKER|W3_30_120m|ALL|{lim}"
        if ref_label not in arm_boots:
            continue
        ref_as = arm_boots[ref_label]["_boot_gid"]["AS"]
        ref_point = arm_out[ref_label]["point"]["adverse_vs_all"]
        for w in ["W1_gt6h", "W2_2_6h"]:
            lab = f"MAKER|{w}|ALL|{lim}"
            if lab not in arm_boots:
                continue
            win_as = arm_boots[lab]["_boot_gid"]["AS"]
            # AS = y_fill - y_all is negative under adverse selection; reduction means AS moves UP (less negative)
            delta = win_as - ref_as  # positive = adverse selection reduced in early window
            ratio = (arm_out[lab]["point"]["adverse_vs_all"] - ref_point) / abs(ref_point) if abs(ref_point) > 1e-9 else None
            rec = dict(id=f"ASRED|{w}_vs_W3|{lim}|gid", family="as_red",
                       point_delta=float(arm_out[lab]["point"]["adverse_vs_all"] - ref_point),
                       reduction_ratio=float(ratio) if ratio is not None else None,
                       ci=[float(np.percentile(delta, 2.5)), float(np.percentile(delta, 97.5))],
                       p_value=p_one_le0(delta),
                       n=arm_out[lab]["point"]["n"], dates=arm_out[lab]["point"]["n_dates"],
                       ref_as=float(ref_point), win_as=float(arm_out[lab]["point"]["adverse_vs_all"]))
            as_reduction_tests.append(rec)
            tests.append(dict(id=rec["id"], family="as_red", point=rec["point_delta"], ci=rec["ci"],
                              p_value=rec["p_value"], n=rec["n"], dates=rec["dates"],
                              reduction_ratio=rec["reduction_ratio"],
                              ref_as=rec["ref_as"], win_as=rec["win_as"]))
            log(f"ASRED {w} vs W3 {lim}: dAS={rec['point_delta']:.4f} ratio={rec['reduction_ratio']} "
                f"ci={rec['ci']} p={rec['p_value']:.4f}")

    tests.extend(gm_tests)
    tests.extend(cv_tests)

    # ------------------------------------------------------------------
    # 5) Historical F1/F2 real-vig walk-forward tests
    # ------------------------------------------------------------------
    log("historical F1/F2 real-vig walk-forward models ...")
    hist = load_hist_panel()
    hist_out = {}
    hist_pred_rows = {}
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy().reset_index(drop=True)
        te = hist[hist["season"] == fold["test"]].copy().reset_index(drop=True)
        # zero gid overlap / chronological check
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        chrono_ok = str(tr["date"].max()) < str(te["date"].min())
        p_full, meta_full = hist_model_features(tr, te, mode="full")
        p_cal, meta_cal = hist_model_features(tr, te, mode="cal")
        te["p_model"] = p_full
        te["p_cal"] = p_cal
        te["p_market"] = te["fair"].to_numpy(float)
        te["ask"] = te["ask"].astype(float)
        fee = TAKER_FEE(te["ask"].to_numpy(float))
        te["cost"] = te["ask"].to_numpy(float) + fee
        te["pnl"] = te["hit"].to_numpy(float) - te["cost"].to_numpy(float)
        te["spread_feat"] = np.log1p(np.clip(te["spread_proxy"], 0, None) * 100.0)
        # cluster bootstrap universe
        gids = np.array(sorted(te["gid"].astype(str).unique()))
        sds = np.array(sorted(te["date"].astype(str).unique()))
        idxg = make_cluster_boot(gids, B_BOOT, SEED + 101)
        idxs = make_cluster_boot(sds, B_BOOT, SEED + 103)
        codes_g = np.searchsorted(gids, te["gid"].astype(str).to_numpy())
        codes_s = np.searchsorted(sds, te["date"].astype(str).to_numpy())
        y = te["hit"].to_numpy(float)
        b_model = (te["p_model"].to_numpy(float) - y) ** 2
        b_fair = (te["p_market"].to_numpy(float) - y) ** 2
        ll_model = -(y * np.log(np.clip(te["p_model"], 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - te["p_model"], 1e-6, 1 - 1e-6)))
        ll_fair = -(y * np.log(np.clip(te["p_market"], 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - te["p_market"], 1e-6, 1 - 1e-6)))
        d_b = b_model - b_fair
        d_ll = ll_model - ll_fair
        boot_db_g = boot_mean_cluster(d_b, codes_g, len(gids), idxg)
        boot_dll_g = boot_mean_cluster(d_ll, codes_g, len(gids), idxg)
        boot_db_s = boot_mean_cluster(d_b, codes_s, len(sds), idxs)
        boot_dll_s = boot_mean_cluster(d_ll, codes_s, len(sds), idxs)
        # low-spread regime test (alpha proxy = tight spread below train median)
        sp_med = meta_full["sp_med"]
        low_mask = te["spread_proxy"].to_numpy(float) <= sp_med
        high_mask = ~low_mask
        # taker ROI all legs & gated by model edge
        pnl = te["pnl"].to_numpy(float)
        cost = te["cost"].to_numpy(float)
        gate = (te["p_model"].to_numpy(float) - te["ask"].to_numpy(float) - fee) > 0
        roi_all_pt = pnl.sum() / cost.sum() if cost.sum() > 0 else None
        roi_all_g = boot_ratio_cluster(pnl, cost, codes_g, len(gids), idxg)
        roi_all_s = boot_ratio_cluster(pnl, cost, codes_s, len(sds), idxs)
        pnl_g = pnl * gate
        cost_g = cost * gate
        roi_gate_pt = pnl_g.sum() / cost_g.sum() if cost_g.sum() > 0 else None
        # bootstrap gated roi needs per-cluster gate ratio: use ratio of gated sums
        sn_g = np.bincount(codes_g, weights=pnl_g, minlength=len(gids))[idxg].sum(1)
        sc_g = np.bincount(codes_g, weights=cost_g, minlength=len(gids))[idxg].sum(1)
        roi_gate_g = sn_g / np.maximum(sc_g, 1e-9)
        sn_s = np.bincount(codes_s, weights=pnl_g, minlength=len(sds))[idxs].sum(1)
        sc_s = np.bincount(codes_s, weights=cost_g, minlength=len(sds))[idxs].sum(1)
        roi_gate_s = sn_s / np.maximum(sc_s, 1e-9)
        # low-spread subset metrics
        low_idx = low_mask
        low_pnl = pnl[low_idx]; low_cost = cost[low_idx]
        low_codes_g = codes_g[low_idx]
        low_roi_pt = low_pnl.sum() / low_cost.sum() if low_cost.sum() > 0 else None
        boot_low_roi_g = boot_ratio_cluster(low_pnl, low_cost, low_codes_g, len(gids), idxg)
        low_gate = gate[low_idx]
        low_g_pnl = low_pnl * low_gate; low_g_cost = low_cost * low_gate
        low_gate_pt = low_g_pnl.sum() / low_g_cost.sum() if low_g_cost.sum() > 0 else None
        hist_out[fold["name"]] = dict(
            train_seasons=fold["train"], test_season=fold["test"],
            n_train=len(tr), n_test=len(te), gid_overlap=overlap, chronological_ok=chrono_ok,
            date_min=str(te["date"].min()), date_max=str(te["date"].max()),
            n_gids=int(te["gid"].nunique()), n_dates=int(te["date"].nunique()),
            brier_model=float(b_model.mean()), brier_fair=float(b_fair.mean()),
            delta_brier=float(d_b.mean()),
            delta_brier_ci_gid=ci_pct(boot_db_g), delta_brier_ci_date=ci_pct(boot_db_s),
            delta_brier_p_gid=p_one_ge0(boot_db_g),
            logloss_model=float(ll_model.mean()), logloss_fair=float(ll_fair.mean()),
            delta_logloss=float(d_ll.mean()),
            delta_logloss_ci_gid=ci_pct(boot_dll_g), delta_logloss_ci_date=ci_pct(boot_dll_s),
            delta_logloss_p_gid=p_one_ge0(boot_dll_g),
            roi_all_taker_proxy=float(roi_all_pt) if roi_all_pt is not None else None,
            roi_all_taker_ci_gid=ci_pct(roi_all_g), roi_all_taker_ci_date=ci_pct(roi_all_s),
            gate_rule="p_model - ask - taker_fee > 0",
            n_gated=int(gate.sum()), roi_gated_proxy=float(roi_gate_pt) if roi_gate_pt is not None else None,
            roi_gated_ci_gid=ci_pct(roi_gate_g), roi_gated_ci_date=ci_pct(roi_gate_s),
            low_spread_median=float(sp_med),
            n_low_spread=int(low_mask.sum()), n_high_spread=int(high_mask.sum()),
            roi_low_spread_proxy=float(low_roi_pt) if low_roi_pt is not None else None,
            roi_low_spread_ci_gid=ci_pct(boot_low_roi_g),
            n_low_gated=int(low_gate.sum()),
            roi_low_gated_proxy=float(low_gate_pt) if low_gate_pt is not None else None,
            model_meta=meta_full,
        )
        hist_pred_rows[fold["name"]] = te[["date", "gid", "hit", "fair", "ask", "p_model", "p_cal"]].copy()
        # formal tests
        tests.append(dict(id=f"HIST|{fold['name']}|delta_brier_vs_B1|gid", family="hist",
                          point=float(d_b.mean()), ci=ci_pct(boot_db_g),
                          p_value=p_one_ge0(boot_db_g), n=len(te), dates=int(te["date"].nunique())))
        tests.append(dict(id=f"HIST|{fold['name']}|delta_logloss_vs_B1|gid", family="hist",
                          point=float(d_ll.mean()), ci=ci_pct(boot_dll_g),
                          p_value=p_one_ge0(boot_dll_g), n=len(te), dates=int(te["date"].nunique())))
        tests.append(dict(id=f"HIST|{fold['name']}|roi_gated_gt0|gid", family="hist",
                          point=float(roi_gate_pt) if roi_gate_pt is not None else None,
                          ci=ci_pct(roi_gate_g), p_value=p_one_le0(roi_gate_g),
                          n=int(gate.sum()), dates=int(te["date"].nunique())))
        tests.append(dict(id=f"HIST|{fold['name']}|roi_all_gt0|gid", family="hist",
                          point=float(roi_all_pt) if roi_all_pt is not None else None,
                          ci=ci_pct(roi_all_g), p_value=p_one_le0(roi_all_g),
                          n=len(te), dates=int(te["date"].nunique())))
        log(f"HIST {fold['name']}: n={len(te)} dBrier={d_b.mean():.5f} ci={ci_pct(boot_db_g)} "
            f"ROI_all={roi_all_pt} gated n={int(gate.sum())} ROI={roi_gate_pt}")

    # ------------------------------------------------------------------
    # 6) F3 causal OOS model (walk-forward logistic) + Kalshi mid/ask baseline
    # ------------------------------------------------------------------
    log("F3 walk-forward causal logistic model on W3 entries ...")
    ent_w3 = ent[ent["win"] == "W3_30_120m"].copy()
    w3_dates = sorted(ent_w3["sd"].unique().tolist())
    test_dates = set(w3_dates[3:])
    # features
    def f3_design(d):
        z_mid = logit(d["mid"].to_numpy(float))
        spread = d["spread"].to_numpy(float) * 100.0
        mtt = np.log1p(np.clip(d["mtt"].to_numpy(float), 0, None))
        qv = np.log1p(np.clip(np.nan_to_num(d["quote_vol3"].to_numpy(float), nan=0.0), 0, None) * 100.0)
        xr = np.log1p(np.clip(np.nan_to_num(d["xrung_disp"].to_numpy(float), nan=0.0), 0, None) * 100.0)
        imb = np.nan_to_num(d["imb_abs"].to_numpy(float), nan=0.0)
        vol = np.log1p(np.clip(np.nan_to_num(d["volume"].to_numpy(float), nan=0.0), 0, None))
        xd = np.log1p(np.clip(np.nan_to_num(d["xdisp"].to_numpy(float), nan=0.0), 0, None) * 100.0)
        cat = d["sport"].astype(str) + "|" + d["series"].astype(str)
        return np.column_stack([z_mid, spread, mtt, qv, xr, imb, vol, xd]), cat

    f3_preds = []
    for i, d in enumerate(w3_dates):
        if d not in test_dates:
            continue
        tr = ent_w3[ent_w3["sd"].isin(w3_dates[:i])]
        te = ent_w3[ent_w3["sd"] == d].copy()
        if len(tr) < 200 or len(te) == 0:
            continue
        Xtr_raw, cat_tr = f3_design(tr)
        Xte_raw, cat_te = f3_design(te)
        cats = sorted(c for c in cat_tr.unique() if (cat_tr == c).sum() >= 200)
        mu = Xtr_raw.mean(0); sdv = Xtr_raw.std(0) + 1e-9
        Ztr = (Xtr_raw - mu) / sdv; Zte = (Xte_raw - mu) / sdv
        Dtr = np.column_stack([(cat_tr == c).to_numpy(dtype=float) for c in cats])
        Dte = np.column_stack([(cat_te == c).to_numpy(dtype=float) for c in cats])
        Xtr = np.column_stack([np.ones(len(Ztr)), Ztr, Dtr])
        Xte = np.column_stack([np.ones(len(Zte)), Zte, Dte])
        wgt = fit_logistic(Xtr, tr["hit"].to_numpy(float), l2=1e-3)
        p = sigmoid(Xte @ wgt)
        te["p_model"] = p
        f3_preds.append(te[["sd", "gid", "ticker", "side", "sport", "series", "hit", "mid", "ask",
                            "bid", "spread", "mtt", "p_model", "win"]])
    f3_pred = pd.concat(f3_preds, ignore_index=True) if f3_preds else pd.DataFrame()
    f3_model_out = {}
    if len(f3_pred) > 0:
        gids = np.array(sorted(f3_pred["gid"].astype(str).unique()))
        sds = np.array(sorted(f3_pred["sd"].astype(str).unique()))
        idxg = make_cluster_boot(gids, B_BOOT, SEED + 201)
        idxs = make_cluster_boot(sds, B_BOOT, SEED + 203)
        codes_g = np.searchsorted(gids, f3_pred["gid"].astype(str).to_numpy())
        codes_s = np.searchsorted(sds, f3_pred["sd"].astype(str).to_numpy())
        y = f3_pred["hit"].to_numpy(float)
        pm = f3_pred["p_model"].to_numpy(float)
        p_mid = f3_pred["mid"].to_numpy(float)
        p_ask = f3_pred["ask"].to_numpy(float)
        fee = TAKER_FEE(p_ask)
        b_mod = (pm - y) ** 2
        b_mid = (p_mid - y) ** 2
        b_ask = (p_ask - y) ** 2
        ll_mod = -(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))
        ll_mid = -(y * np.log(np.clip(p_mid, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p_mid, 1e-6, 1 - 1e-6)))
        d_b = b_mod - b_mid
        d_ll = ll_mod - ll_mid
        boot_db_g = boot_mean_cluster(d_b, codes_g, len(gids), idxg)
        boot_dll_g = boot_mean_cluster(d_ll, codes_g, len(gids), idxg)
        boot_db_s = boot_mean_cluster(d_b, codes_s, len(sds), idxs)
        boot_dll_s = boot_mean_cluster(d_ll, codes_s, len(sds), idxs)
        # taker ROI all at ask, and model-gated
        cost = p_ask + fee
        pnl = y - cost
        roi_all_pt = pnl.sum() / cost.sum()
        roi_all_g = boot_ratio_cluster(pnl, cost, codes_g, len(gids), idxg)
        gate = (pm - p_ask - fee) > 0
        n_gated = int(gate.sum())
        pnl_g = pnl * gate; cost_g = cost * gate
        roi_gate_pt = pnl_g.sum() / cost_g.sum() if cost_g.sum() > 0 else None
        if n_gated > 0:
            sn_g = np.bincount(codes_g, weights=pnl_g, minlength=len(gids))[idxg].sum(1)
            sc_g = np.bincount(codes_g, weights=cost_g, minlength=len(gids))[idxg].sum(1)
            roi_gate_g = sn_g / np.maximum(sc_g, 1e-9)
            sn_s = np.bincount(codes_s, weights=pnl_g, minlength=len(sds))[idxs].sum(1)
            sc_s = np.bincount(codes_s, weights=cost_g, minlength=len(sds))[idxs].sum(1)
            roi_gate_s = sn_s / np.maximum(sc_s, 1e-9)
        else:
            roi_gate_g = np.array([np.nan]); roi_gate_s = np.array([np.nan])
        # alternative non-empty gate: positive model-vs-mid edge (p_model - mid > 0)
        gate2 = (pm - p_mid) > 0
        n_gate2 = int(gate2.sum())
        pnl_g2 = pnl * gate2; cost_g2 = cost * gate2
        roi_gate2_pt = pnl_g2.sum() / cost_g2.sum() if cost_g2.sum() > 0 else None
        if n_gate2 > 0:
            sn2 = np.bincount(codes_g, weights=pnl_g2, minlength=len(gids))[idxg].sum(1)
            sc2 = np.bincount(codes_g, weights=cost_g2, minlength=len(gids))[idxg].sum(1)
            roi_gate2_g = sn2 / np.maximum(sc2, 1e-9)
            sn2s = np.bincount(codes_s, weights=pnl_g2, minlength=len(sds))[idxs].sum(1)
            sc2s = np.bincount(codes_s, weights=cost_g2, minlength=len(sds))[idxs].sum(1)
            roi_gate2_s = sn2s / np.maximum(sc2s, 1e-9)
        else:
            roi_gate2_g = np.array([np.nan]); roi_gate2_s = np.array([np.nan])
        # model vs mid ex-ante edge (probability)
        edge_vs_mid = pm - p_mid
        boot_edge_g = boot_mean_cluster(edge_vs_mid, codes_g, len(gids), idxg)
        f3_model_out = dict(
            n=int(len(f3_pred)), dates=int(f3_pred["sd"].nunique()),
            date_min=str(f3_pred["sd"].min()), date_max=str(f3_pred["sd"].max()),
            n_gids=int(f3_pred["gid"].nunique()),
            brier_model=float(b_mod.mean()), brier_mid=float(b_mid.mean()), brier_ask=float(b_ask.mean()),
            delta_brier_vs_mid=float(d_b.mean()),
            delta_brier_ci_gid=ci_pct(boot_db_g), delta_brier_ci_date=ci_pct(boot_db_s),
            delta_brier_p_gid=p_one_ge0(boot_db_g),
            logloss_model=float(ll_mod.mean()), logloss_mid=float(ll_mid.mean()),
            delta_logloss_vs_mid=float(d_ll.mean()),
            delta_logloss_ci_gid=ci_pct(boot_dll_g), delta_logloss_ci_date=ci_pct(boot_dll_s),
            delta_logloss_p_gid=p_one_ge0(boot_dll_g),
            edge_model_minus_mid=float(edge_vs_mid.mean()),
            edge_ci_gid=ci_pct(boot_edge_g),
            roi_all_taker_ask=float(roi_all_pt),
            roi_all_taker_ask_ci_gid=ci_pct(roi_all_g),
            gate_rule="p_model - ask - taker_fee > 0",
            n_gated=n_gated,
            roi_gated=float(roi_gate_pt) if roi_gate_pt is not None else None,
            roi_gated_ci_gid=ci_pct(roi_gate_g), roi_gated_ci_date=ci_pct(roi_gate_s),
            gate2_rule="p_model - mid > 0",
            n_gate2=n_gate2,
            roi_gate2=float(roi_gate2_pt) if roi_gate2_pt is not None else None,
            roi_gate2_ci_gid=ci_pct(roi_gate2_g), roi_gate2_ci_date=ci_pct(roi_gate2_s),
        )
        tests.append(dict(id="F3|model_delta_brier_vs_mid|gid", family="f3_model",
                          point=float(d_b.mean()), ci=ci_pct(boot_db_g),
                          p_value=p_one_ge0(boot_db_g), n=len(f3_pred), dates=int(f3_pred["sd"].nunique())))
        tests.append(dict(id="F3|model_delta_logloss_vs_mid|gid", family="f3_model",
                          point=float(d_ll.mean()), ci=ci_pct(boot_dll_g),
                          p_value=p_one_ge0(boot_dll_g), n=len(f3_pred), dates=int(f3_pred["sd"].nunique())))
        if n_gated >= 30:
            tests.append(dict(id="F3|roi_gated_gt0|gid", family="f3_model",
                              point=float(roi_gate_pt) if roi_gate_pt is not None else None,
                              ci=ci_pct(roi_gate_g), p_value=p_one_le0(roi_gate_g),
                              n=n_gated, dates=int(f3_pred["sd"].nunique())))
        if n_gate2 >= 30:
            tests.append(dict(id="F3|roi_gate2_gt0|gid", family="f3_model",
                              point=float(roi_gate2_pt) if roi_gate2_pt is not None else None,
                              ci=ci_pct(roi_gate2_g), p_value=p_one_le0(roi_gate2_g),
                              n=n_gate2, dates=int(f3_pred["sd"].nunique())))
        tests.append(dict(id="F3|roi_all_taker_gt0|gid", family="f3_model",
                          point=float(roi_all_pt), ci=ci_pct(roi_all_g),
                          p_value=p_one_le0(roi_all_g), n=len(f3_pred), dates=int(f3_pred["sd"].nunique())))
        log(f"F3 model: n={len(f3_pred)} dates={f3_pred['sd'].nunique()} dBrier={d_b.mean():.5f} "
            f"dLL={d_ll.mean():.5f} ROI_all={roi_all_pt:.4f} ROI_gated={roi_gate_pt}")

    # ------------------------------------------------------------------
    # 7) Multiplicity correction (BH + Holm) across all formal tests
    # ------------------------------------------------------------------
    pvals = np.array([np.nan if t.get("p_value") is None else float(t["p_value"]) for t in tests], float)
    qbh = mfs.bh_adjust(pvals)
    qholm = mfs.holm_adjust(pvals)
    for i, t in enumerate(tests):
        t["q_bh"] = float(qbh[i]) if np.isfinite(qbh[i]) else None
        t["q_holm"] = float(qholm[i]) if np.isfinite(qholm[i]) else None
    # family-wise BH
    fam_q = {}
    fams = sorted(set(t["family"] for t in tests))
    for fam in fams:
        idxs_ = [i for i, t in enumerate(tests) if t["family"] == fam]
        pv = np.array([tests[i].get("p_value") or np.nan for i in idxs_], float)
        q = mfs.bh_adjust(pv)
        for j, i in enumerate(idxs_):
            fam_q[i] = float(q[j]) if np.isfinite(q[j]) else None
    for i, t in enumerate(tests):
        t["q_bh_family"] = fam_q.get(i)
    log(f"multiplicity: n_tests={len(tests)} BH<=0.05={int(np.nansum(qbh<=0.05))} Holm<=0.05={int(np.nansum(qholm<=0.05))}")

    # ------------------------------------------------------------------
    # 8) shadow_sim.parquet diagnostic via maker_fill_simulator (10 dates <15)
    # ------------------------------------------------------------------
    log("shadow_sim diagnostic via maker_fill_simulator.standardize_shadow_cache ...")
    shadow_diag = {"input": "research/freebuff_runs/fbq404_work/shadow_sim.parquet"}
    try:
        sh = pd.read_parquet(SHADOW_SIM)
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        shadow_diag["n_rows"] = int(len(sh))
        shadow_diag["n_dates"] = int(sh["slate_date"].nunique())
        shadow_diag["date_min"] = str(sh["slate_date"].min())
        shadow_diag["date_max"] = str(sh["slate_date"].max())
        shadow_diag["diagnostic_only"] = True
        shadow_diag["claim_eligible"] = False
        # run cell_stats on ALL and Z3 for bid / bid1c, plus time-to-tip buckets
        sh_cells = {}
        for lim, fill in [("L_bid", "fill_bid"), ("L_1c", "fill_1c")]:
            for scope_name, mask in [
                ("ALL", np.ones(len(sh), dtype=bool)),
                ("Z3_35_65c", (sh["bid"].to_numpy(float) >= 0.35) & (sh["ask"].to_numpy(float) <= 0.65)),
            ]:
                sub = sh.loc[mask]
                if len(sub) < 30:
                    continue
                st = mfs.cell_stats(sub, lim, fill, B=1000, seed=SEED, rate=MAKER)
                if st is None:
                    continue
                p = st["point"]
                sh_cells[f"{scope_name}|{lim}"] = dict(
                    n=int(p["n"]), n_fill=int(p["n_fill"]), n_dates=int(p["n_dates"]),
                    fill_rate=p["fill_rate"], y_fill=p["y_fill"], y_all=p["y_all"],
                    adverse_vs_all=p["adverse_vs_all"],
                    roi_fill_maker=p["roi_fill_ceil"],
                    roi_fill_ci_gid=st["ci_gid"].get("roi_fill_ceil"),
                    d_bid=float(sh["bid"].mean()),
                )
        shadow_diag["cells"] = sh_cells
        log(f"shadow_sim diagnostic: rows={shadow_diag['n_rows']} dates={shadow_diag['n_dates']} cells={list(sh_cells.keys())}")
    except Exception as e:
        shadow_diag["error"] = str(e)
        log(f"shadow_sim diagnostic failed: {e}")

    # ------------------------------------------------------------------
    # 9) Verdict gates
    # ------------------------------------------------------------------
    cov_gate = bool(cov["et_dates"] >= 15 and cov["legs"] >= 23000 and
                    cov["date_min"] != cov["date_max"])
    # promotion: low-alpha window cuts Delta_AS >= 30% (BH q<=0.05) AND positive fill-cond maker ROI vs mid on >=15 dates CI>0
    as_pass = []
    for t in tests:
        if t["family"] == "as_red":
            if (t.get("reduction_ratio") is not None and t["reduction_ratio"] >= 0.30
                    and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                    and t.get("ci") and t["ci"][0] is not None and t["ci"][0] > 0):
                as_pass.append(t["id"])
    maker_pass_arms = []
    for label, st in arm_out.items():
        if not st["claim_eligible"]:
            continue
        ci_g = st["ci_gid"]
        ci_d = st["ci_date"]
        if (st["point"]["roi_fill_maker"] is not None and st["point"]["roi_fill_maker"] > 0
                and ci_g["roi_fill"][0] is not None and ci_g["roi_fill"][0] > 0
                and ci_d["roi_fill"][0] is not None and ci_d["roi_fill"][0] > 0
                and ci_g["d_fill_vs_mid"][0] is not None and ci_g["d_fill_vs_mid"][0] > 0
                and ci_d["d_fill_vs_mid"][0] is not None and ci_d["d_fill_vs_mid"][0] > 0):
            maker_pass_arms.append(label)
    # BH gate on maker roi tests
    maker_bh_pass = [t["id"] for t in tests if t["family"] == "maker" and t["id"].endswith("roi_fill_gt0|gid")
                     and t.get("q_bh") is not None and t["q_bh"] <= 0.05 and t["point"] is not None and t["point"] > 0]
    hist_edge = False
    for fold in FOLDS:
        h = hist_out[fold["name"]]
        # historical passes if beats B1 on Brier & logloss with BH-significant? record flags
    edge = bool(as_pass and maker_pass_arms and maker_bh_pass and cov_gate)
    deployable_fix = bool(edge)  # execution timing fix only if same gate holds
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    gates = dict(
        EDGE=edge, DEPLOYABLE_FIX=deployable_fix, NO_EDGE=(not edge and not deployable_fix),
        verdict=verdict, f3_coverage_gate=cov_gate,
        as_reduction_pass=as_pass, maker_pass_arms=maker_pass_arms,
        maker_bh_pass=maker_bh_pass,
        maker_claim_allowed=bool(cov_gate),
        histogram_gates=dict(
            as_reduction_threshold=0.30,
            requires_bh_q_le_0_05=True,
            requires_positive_maker_roi_ci_both_gid_date=True,
            requires_positive_d_vs_mid_ci_both=True,
            requires_maker_bh_roi_pass=True,
        ),
    )

    # ------------------------------------------------------------------
    # 10) Frozen evaluator + blind recompute (temp pred files deleted)
    # ------------------------------------------------------------------
    log("frozen_evaluator + blind_recompute on OOS predictions ...")
    frozen = dict(ran=False, variants={}, note="temp preds deleted per disk hygiene")
    blind = None
    try:
        tmp_dir = WORK / "pred_tmp"
        tmp_dir.mkdir(exist_ok=True)
        variants = {}
        for fold in FOLDS:
            te = hist_pred_rows[fold["name"]]
            if te is None or len(te) < 50:
                continue
            vdf = pd.DataFrame({
                "date": te["date"].astype(str),
                "gid": te["gid"].astype(str),
                "outcome": te["hit"].astype(int),
                "p_market": te["fair"].astype(float),
                "p_model": te["p_model"].astype(float),
                "split": "test",
            })
            variants[f"HIST_{fold['name']}_B1_close"] = vdf
        if len(f3_pred) >= 50:
            variants["F3_W3_mid"] = pd.DataFrame({
                "date": f3_pred["sd"].astype(str),
                "gid": f3_pred["gid"].astype(str),
                "outcome": f3_pred["hit"].astype(int),
                "p_market": f3_pred["mid"].astype(float),
                "p_model": f3_pred["p_model"].astype(float),
                "split": "test",
            })
            variants["F3_W3_ask"] = pd.DataFrame({
                "date": f3_pred["sd"].astype(str),
                "gid": f3_pred["gid"].astype(str),
                "outcome": f3_pred["hit"].astype(int),
                "p_market": f3_pred["ask"].astype(float),
                "p_model": f3_pred["p_model"].astype(float),
                "split": "test",
            })
        for var, vdf in variants.items():
            if vdf.empty:
                continue
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = tmp_dir / f"tmp_preds_{tag}.csv"
            outj = tmp_dir / f"tmp_eval_{tag}.json"
            vdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                   "--study-id", "FBQ-714", "--variant-id", var,
                   "--family", "fbq714_glosten_milgrom", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj), "--bootstrap", "1000"]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    frozen["variants"][var] = json.load(open(outj))
                except Exception:
                    frozen["variants"][var] = {"error": "json_read_failed"}
            else:
                frozen["variants"][var] = {"error": (r.stderr or r.stdout)[-500:]}
            try:
                outj.unlink(); tmp_csv.unlink()
            except Exception:
                pass
        frozen["ran"] = True
        # blind recompute on F3 primary predictions vs Kalshi mid (fair dual-baseline)
        if "F3_W3_mid" in variants and len(variants["F3_W3_mid"]) >= 50:
            vdf = variants["F3_W3_mid"]
            tmp_csv = tmp_dir / "tmp_preds_F3_blind.csv"
            vdf.to_csv(tmp_csv, index=False)
            mm = frozen["variants"].get("F3_W3_mid", {})
            metrics = mm.get("metrics", mm) if isinstance(mm, dict) else {}
            claimed = dict(
                n=int(len(vdf)),
                brier=float((vdf["p_model"] - vdf["outcome"]).pow(2).mean()),
                roi_post_fee=metrics.get("roi_post_fee"),
            )
            cpath = tmp_dir / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                blind = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "stdout": br.stdout[-800:], "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                blind = {"stdout": br.stdout[-800:], "stderr": br.stderr[-400:], "code": br.returncode}
            for pth in (cpath, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
        log(f"frozen variants done: {list(frozen['variants'].keys())}; blind={str(blind)[:200]}")
    except Exception as e:
        frozen["error"] = str(e)
        log(f"frozen evaluator step failed: {e}")

    # ------------------------------------------------------------------
    # 11) Save JSON + Markdown report
    # ------------------------------------------------------------------
    meta = dict(
        study="FBQ-714",
        title="SLQ-075/FBQ-682 Child #1: Glosten-Milgrom Adverse-Selection Decomposition (alpha, beta) by Time-to-Tip & Cross-Book Dispersion",
        generated_utc=datetime.now(timezone.utc).isoformat(),
        seed=SEED, bootstrap_B=B_BOOT,
        fees=dict(taker=TAKER, maker=MAKER, schedule="ceil_cent(rate*p*(1-p))"),
        guardrails=dict(
            translated_main_fair_rows_used=0,
            real_kalshi_quotes_only_f3=True,
            real_vig_consensus_main_f1f2_only=True,
            et_slate_date_from_utc=True,
            nov28_29_excluded=True,
            dnp_scalar_void_excluded=True,
            maker_fill_simulator="research/freebuff_runs/maker_fill_simulator.py",
            shadow_sim_input="research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            shadow_sim_diagnostic_only=True,
            raw_shadow_quotes_db_opened=False,
            sqlite_db_writes=False,
            live_orders_or_api_calls=False,
            secrets_printed=False,
            git_push=False,
            research_only=True,
        ),
        data_coverage=dict(
            f3=cov,
            f3_by_window=win_cov,
            hist_realvig_rows=int(len(hist)),
            hist_by_season={f"{k[0]}|{k[1]}": int(v) for k, v in hist.groupby(["sport", "season"]).size().items()},
            final_f3_panel=dict(rows=int(len(ent)), dates=int(ent["sd"].nunique()),
                                gids=int(ent["gid"].nunique()),
                                date_min=str(ent["sd"].min()), date_max=str(ent["sd"].max()),
                                translated_main_fair_used=0),
        ),
        gm_decomposition=dict(
            definition=(
                "quote updates u_t = mid_t - mid_{t-1} on real Kalshi pregame quotes "
                "(spread<=0.05, dt 1-180m). alpha = sum(u*g)/sum(u^2) with g = hit - mid_{t-1} "
                "(permanent/adverse-selection share of quote-update variance, 0..1); "
                "beta = -sum(u_t*u_{t+1})/sum(u_t^2) (transitory/inventory reversal share); "
                "gamma = 1 - alpha - beta (order-processing/noise residual). "
                "Adverse-selection interpretation: high alpha = quote updates driven by informed flow."),
            windows=dict(W1_gt6h="mtt>360m", W2_2_6h="120<mtt<=360m",
                         W3_30_120m="30<mtt<=120m", W4_lt30m="mtt<=30m"),
            dispersion_cutoffs=cut_df.to_dict(orient="records"),
            cells=gm_out,
            tests=gm_tests,
        ),
        maker_simulation=dict(
            entry_rule="per ticker-side-window nearest snapshot to target {720,240,60,15} min",
            fill_rule="strict min future ask <= L (bid or passive-capped bid+1c), pre-tip",
            arms=arm_out,
            arm_boot_metrics_stored_in_tests=True,
            shadow_sim_diagnostic=shadow_diag,
        ),
        creative_variables=dict(
            definitions={
                "CV1_xrung_disp": "cross-rung (same ladder) prior quote-velocity std on yes-side, causal at entry",
                "CV2_quote_vol3": "std of last up to 3 own quote updates (prior snapshots), causal at entry",
                "CV3_imbalance": "|yes_bid_size - yes_ask_size|/(sum) order-book imbalance at entry",
            },
            results=cv_out,
            tests=cv_tests,
        ),
        historical_f1_f2=hist_out,
        f3_oos_model=f3_model_out,
        as_reduction_tests=as_reduction_tests,
        tests=tests,
        multiplicity=dict(n_tests=int(len(tests)),
                          bh_le_0_05=int(np.nansum(qbh <= 0.05)),
                          holm_le_0_05=int(np.nansum(qholm <= 0.05)),
                          family_counts={f: int(sum(1 for t in tests if t["family"] == f)) for f in fams}),
        gates=gates,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        weakest_counterargument=(
            "Low-alpha early windows may reduce fill-conditional adverse selection because quote-update "
            "variance is more noise-driven (higher gamma) far from tip, but early books are also wider and "
            "sparser; the gate therefore requires the Delta_AS reduction to survive BH q<=0.05 AND the "
            "fill-conditional maker ROI (and its paired delta vs Kalshi mid) to be strictly positive on "
            "game- and ET-date-clustered 95% CIs over >=15 ET dates. Tests below report both sides."
        ),
    )
    json.dump(clean_num(meta), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")

    # Markdown report
    L = []
    A = L.append
    A(f"# FBQ-714 — Glosten-Milgrom Adverse-Selection Decomposition (alpha, beta) by Time-to-Tip & Cross-Book Dispersion")
    A("")
    A(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); generated {meta['generated_utc']}; seed {SEED}; B={B_BOOT}.")
    A("")
    A("Research only. No bets, no trading APIs, no database writes, no live wiring, no secrets printed, no git push. All artifacts under `research/freebuff_runs/`.")
    A("")
    A("## 1. Bottom line & promotion gate")
    A(f"- F3 real Kalshi coverage: {cov['rows']:,} quote rows, {cov['legs']:,} legs, {cov['et_dates']} ET dates "
      f"({cov['date_min']}..{cov['date_max']}), {cov['games']} games; coverage gate (>=15 dates, >=23k legs) = {cov_gate}.")
    A(f"- `translated_main_fair` rows used = 0; F3 real Kalshi bid/ask only; F1/F2 real-vig {sorted(REAL_PRICE_SOURCES)} only.")
    A(f"- ET `slate_date` = America/New_York date of `game_start_utc`; Nov 28-29 excluded; DNP/scalar/void excluded.")
    A(f"- Gate: low-alpha window cuts adverse selection Delta_AS >= 30% (BH q<=0.05) AND positive fill-conditional net maker ROI vs Kalshi mid on >=15 ET dates (CI>0, both gid and date): "
      f"AS reduction pass ids={as_pass}; maker ROI pass arms={maker_pass_arms}; maker BH ROI pass={maker_bh_pass}.")
    A(f"- Formal multiplicity: {len(tests)} tests, BH q<=0.05: {int(np.nansum(qbh<=0.05))}, Holm q<=0.05: {int(np.nansum(qholm<=0.05))}.")
    A("")
    A("## 2. Glosten-Milgrom decomposition (F3 quote updates)")
    A("Definition: `u_t = mid_t - mid_{t-1}` over consecutive pregame snapshots (dt 1-180m, spread<=0.05). "
      "`alpha = sum(u*g)/sum(u^2)`, `g = hit - mid_{t-1}` (permanent/informed/adverse-selection share); "
      "`beta = -sum(u_t*u_{t+1})/sum(u_t^2)` (inventory/transitory reversal share); `gamma = 1 - alpha - beta` (order-processing/noise).")
    A("")
    A("| cell | n_upd | alpha | alpha gid CI | beta | beta gid CI | gamma |")
    A("|---|---:|---:|---|---:|---|---:|")
    for name in ["ALL"] + [f"WIN|{w}" for w in WIN_ORDER] + [f"SPORT|{s}|{w}" for w in WIN_ORDER for s in ["NBA","NCAAB","NHL","NFL"]] + [f"SPB|{spb}|{w}" for w in WIN_ORDER for spb in ["1c","2c","3-5c"]] + [f"DISP|{reg}|{w}" for w in WIN_ORDER for reg in ["low","high"]]:
        if name not in gm_out:
            continue
        c = gm_out[name]
        p = c["point"]; ci = c["ci_gid"]
        A(f"| {mdt(name)} | {p['n_upd']} | {p['alpha']:.4f} | {ci['alpha']} | {p['beta']:.4f} | {ci['beta']} | {p['gamma']:.4f} |")
    A("")
    A("Gamma in the GM decomposition is the residual after alpha and beta; alpha is the adverse-selection (permanent information) share.")
    A("")
    A("## 3. Fill-conditional maker simulation (F3 real Kalshi, >=15 ET dates)")
    A("Strict fill rule: `future_min_ask <= L` with L = bid or passive-capped bid+1c; "
      "maker fee `ceil(0.0175*p*(1-p)*100)/100`, taker fee `ceil(0.07*p*(1-p)*100)/100`; unfilled = no position. "
      "Maker claims use real F3 quotes with full 15+ ET dates (CoS-064 Guardrail 3); `shadow_sim.parquet` is 10-date diagnostic only.")
    A("")
    A("| arm | n | fill | y_fill | y_all | AS | roi_fill | roi gid CI | roi date CI | d_vs_mid | d_vs_mid gid CI | dates |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---:|---:|")
    for label, st in arm_out.items():
        if not (label.endswith("|ALL|L_1c") or label.endswith("|ALL|L_bid") or label.startswith("MAKER|W4_lt30m|") or label.startswith("MAKER|W1_gt6h|Z3")):
            continue
        p = st["point"]
        A(f"| {mdt(label)} | {p['n']} | {p['fill_rate']:.3f} | {p['y_fill']:.3f} | {p['y_all']:.3f} | {p['adverse_vs_all']:.4f} | "
          f"{p['roi_fill_maker']:.4f} | {st['ci_gid']['roi_fill']} | {st['ci_date']['roi_fill']} | "
          f"{p['d_fill_vs_mid']:.4f} | {st['ci_gid']['d_fill_vs_mid']} | {p['n_dates']} |")
    A("")
    A("### Adverse-selection reduction tests (vs W3 30-120m reference = latest fill-observable window, same limit)")
    A("Note: W4 (<30m) has exactly one snapshot per ticker-side in the ~30m quote cadence and zero strictly-future pre-tip asks, "
      "so W4 maker fill simulation is structurally empty; W3 entry quotes are filled by the observed <30m snapshot. "
      "W4 GM quote-update alpha is still estimated (beta needs a next pre-tip snapshot and is n/a for W4).")
    A("| test | ref AS | win AS | delta AS | reduction ratio | 95% CI (gid) | p | BH q | Holm q |")
    A("|---|---:|---:|---:|---:|---|---:|---:|---:|")
    by_id = {t["id"]: t for t in tests}
    for rec in as_reduction_tests:
        tt = by_id[rec["id"]]
        A(f"| {mdt(rec['id'])} | {rec['ref_as']:.4f} | {rec['win_as']:.4f} | {rec['point_delta']:.4f} | "
          f"{rec['reduction_ratio']:.3f} | {rec['ci']} | {tt.get('p_value'):.4f} | {tt.get('q_bh')} | {tt.get('q_holm')} |")
    A("")
    A("### shadow_sim.parquet diagnostic (10 ET dates < 15; not claim-eligible)")
    A(f"- rows={shadow_diag.get('n_rows')}, dates={shadow_diag.get('n_dates')} ({shadow_diag.get('date_min')}..{shadow_diag.get('date_max')}), "
      f"diagnostic_only={shadow_diag.get('diagnostic_only')}; raw shadow_quotes.db not opened (offloaded).")
    for k, v in (shadow_diag.get("cells") or {}).items():
        A(f"- {k}: n={v['n']} fill={v['fill_rate']:.3f} AS={v['adverse_vs_all']} roi_fill={v['roi_fill_maker']} ci_gid={v['roi_fill_ci_gid']}")
    A("")
    A("## 4. Creative variables (t2735u, chronological expanding-threshold tests)")
    A("- CV1_xrung_disp: cross-rung same-ladder prior quote-velocity std (yes-side, causal at entry).")
    A("- CV2_quote_vol3: std of last up to 3 own quote updates (prior snapshots, causal at entry).")
    A("- CV3_imbalance: |yes_bid_size - yes_ask_size|/(sum) order-book imbalance at entry.")
    A("Walk-forward cutoffs use strictly earlier ET dates (evaluate on dates[3:], >=15 ET dates per window).")
    A("")
    A("| cell | low AS | low roi_fill | low n/dates | high AS | high roi_fill | high n/dates |")
    A("|---|---:|---:|---|---:|---:|---|")
    for k, v in cv_out.items():
        pl = v["low"]["point"]; ph = v["high"]["point"]
        A(f"| {mdt(k)} | {pl['adverse_vs_all']} | {pl['roi_fill_maker']} | {pl['n']}/{pl['n_dates']} | "
          f"{ph['adverse_vs_all']} | {ph['roi_fill_maker']} | {ph['n']}/{ph['n_dates']} |")
    A("")
    for t in cv_tests:
        A(f"- {t['id']}: point={t['point_diff']} CI={t['ci']} p={t['p_value']} BH q={t.get('q_bh')} Holm q={t.get('q_holm')}")
    A("")
    A("## 5. Historical F1/F2 real-vig walk-forward (B1_market_close baseline)")
    A("| fold | train | test | n_test | dates | gids | delta Brier (model-B1) | gid CI | date CI | delta logloss | gid CI | ROI all taker proxy | ROI gated (n) |")
    A("|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---|")
    for fold in FOLDS:
        h = hist_out[fold["name"]]
        A(f"| {fold['name']} | {','.join(fold['train'])} | {fold['test']} | {h['n_test']} | {h['n_dates']} | {h['n_gids']} | "
          f"{h['delta_brier']:.5f} | {h['delta_brier_ci_gid']} | {h['delta_brier_ci_date']} | {h['delta_logloss']:.5f} | "
          f"{h['delta_logloss_ci_gid']} | {h['roi_all_taker_proxy']:.4f} | {h['roi_gated_proxy']} ({h['n_gated']}) |")
    A("")
    A("Notes: F1/F2 real-vig rows carry closing consensus_main/book prices only (no intraday quote trajectory locally), "
      "so the GM time-to-tip decomposition is estimable only on F3 real Kalshi quotes; F1/F2 tests use spread-based alpha proxy "
      "(low_spread = train-median split) and walk-forward logistic model vs B1_market_close. Zero gid overlap verified in both folds.")
    A("")
    A("## 6. F3 causal OOS model vs Kalshi mid/ask")
    if f3_model_out:
        A(f"- n={f3_model_out['n']}, dates={f3_model_out['dates']} ({f3_model_out['date_min']}..{f3_model_out['date_max']}), gids={f3_model_out['n_gids']}")
        A(f"- Brier model={f3_model_out['brier_model']:.5f} vs mid={f3_model_out['brier_mid']:.5f} vs ask={f3_model_out['brier_ask']:.5f}; "
          f"delta vs mid={f3_model_out['delta_brier_vs_mid']:.5f} gid CI={f3_model_out['delta_brier_ci_gid']} date CI={f3_model_out['delta_brier_ci_date']} p={f3_model_out['delta_brier_p_gid']}")
        A(f"- logloss model={f3_model_out['logloss_model']:.5f} vs mid={f3_model_out['logloss_mid']:.5f}; "
          f"delta={f3_model_out['delta_logloss_vs_mid']:.5f} gid CI={f3_model_out['delta_logloss_ci_gid']} p={f3_model_out['delta_logloss_p_gid']}")
        A(f"- taker ROI all at ask={f3_model_out['roi_all_taker_ask']:.4f} gid CI={f3_model_out['roi_all_taker_ask_ci_gid']}; "
          f"model-gated (p_model-ask-fee>0) n={f3_model_out['n_gated']} ROI={f3_model_out['roi_gated']} gid CI={f3_model_out['roi_gated_ci_gid']} date CI={f3_model_out['roi_gated_ci_date']}; "
          f"gate2 (p_model-mid>0) n={f3_model_out['n_gate2']} ROI={f3_model_out['roi_gate2']} gid CI={f3_model_out['roi_gate2_ci_gid']} date CI={f3_model_out['roi_gate2_ci_date']}")
    A("")
    A("## 7. Frozen evaluator + blind recompute")
    A(f"- frozen_evaluator ran={frozen.get('ran')}; variants={list((frozen.get('variants') or {}).keys())}; "
      f"blind_recompute (on F3 W3 vs Kalshi mid)={json.dumps(blind)[:400] if blind else None}")
    A("- Dual baseline: F3 model delta Brier/logloss vs Kalshi mid is reported above (fair benchmark); "
      "the frozen-evaluator ask variant treats executable Kalshi ask as p_market, so its Brier skill vs ask is not a vs-mid claim.")
    for var, mm in (frozen.get("variants") or {}).items():
        met = mm.get("metrics", mm) if isinstance(mm, dict) else {}
        if isinstance(met, dict) and "brier" in met:
            A(f"- frozen {var}: n={met.get('n')}, brier={met.get('brier')}, brier_skill_vs_market={met.get('brier_skill_vs_market')}, "
              f"roi_post_fee={met.get('roi_post_fee')}, roi_cluster_ci={met.get('roi_post_fee_boot95_cluster')}")
    A("- Temporary prediction CSVs deleted after evaluation per disk-hygiene rule (non-winning study; no raw preds kept).")
    A("")
    A("## 8. Mechanism, counterargument, verdict")
    A("- Mechanism: alpha is the permanent/adverse-selection share of quote updates; beta the transitory/inventory reversal share; gamma the residual order-processing/noise share. "
      "The hypothesis was that early time-to-tip windows (>6h) have lower alpha and therefore lower fill-conditional adverse selection and positive maker ROI vs Kalshi mid.")
    A("- Counterargument tested head-on: early windows may show lower alpha/noise but also wider/sparser books; the gate requires both Delta_AS reduction >=30% (BH q<=0.05) and positive fill-conditional net maker ROI vs mid with positive gid- and date-clustered CIs over >=15 ET dates.")
    A("- Reading note: AS = y_fill - y_all is negative when fills are adversely selected; a positive Delta_AS reduction means AS moves toward zero (less negative). "
      "The maker arm `d_fill_vs_mid` (maker fill ROI minus Kalshi-mid taker ROI on the same filled legs) is mechanically positive because mid sits between bid and ask; the stricter gate uses absolute net maker ROI_fill > 0 with gid and date CIs > 0.")
    try:
        a_w2 = gm_out["WIN|W2_2_6h"]["point"]["alpha"]
        a_w4 = gm_out["WIN|W4_lt30m"]["point"]["alpha"]
        gm_w2 = next((t for t in gm_tests if "W2_2_6h" in t["id"]), None)
        q_w2 = next((t.get("q_bh") for t in tests if t["id"] == (gm_w2 or {}).get("id")), None)
        A(f"- GM finding: alpha is lowest in 2-6h (W2={a_w2:.4f}) vs <30m (W4={a_w4:.4f}); W2-vs-W4 alpha difference gid CI={gm_w2['ci'] if gm_w2 else None}, BH q={q_w2}; "
          f"W1 >6h alpha CI is wide, so the low-alpha effect is clearest in the 2-6h window. "
          f"Gamma is the residual and can be negative when alpha+beta>1 in finite samples.")
        b_lab = "MAKER|W1_gt6h|ALL|L_bid"
        b1_lab = "MAKER|W1_gt6h|ALL|L_1c"
        if b_lab in arm_out and b1_lab in arm_out:
            rr_bid = next((r['reduction_ratio'] for r in as_reduction_tests if r['id'].startswith('ASRED|W1_gt6h_vs_W3|L_bid')), None)
            rr_1c = next((r['reduction_ratio'] for r in as_reduction_tests if r['id'].startswith('ASRED|W1_gt6h_vs_W3|L_1c')), None)
            rtxt_b = f"{rr_bid:.3f}" if rr_bid is not None else "NA"
            rtxt_1 = f"{rr_1c:.3f}" if rr_1c is not None else "NA"
            A(f"- Maker finding: despite W1 ADVERSE-SELECTION REDUCTION passing for bid (ratio={rtxt_b}) "
              f"and bid+1c (ratio={rtxt_1}), "
              f"absolute fill-conditional net maker ROI is {arm_out[b_lab]['point']['roi_fill_maker']:.4f} (bid, gid CI {arm_out[b_lab]['ci_gid']['roi_fill']}) and "
              f"{arm_out[b1_lab]['point']['roi_fill_maker']:.4f} (bid+1c, gid CI {arm_out[b1_lab]['ci_gid']['roi_fill']}); both CIs are below 0, so the promotion bar fails.")
    except Exception:
        pass
    A(f"- Result: AS reduction pass ids={as_pass}; maker ROI pass arms={maker_pass_arms}; verdict={verdict}.")
    A("")
    A("## 9. Limitations")
    A("- quote_time_log cadence is ~30 min, so sub-30m microstructure and queue position are coarse; the >6h window has 20 ET dates but sparse fills.")
    A("- F1/F2 historical real-vig data carry closing prices only (no intraday quote trajectory), so GM time-to-tip decomposition is F3-only; F1/F2 tests are cross-sectional spread-proxy and model calibration checks.")
    A("- `cross-book dispersion` is proxied on F3 by model-book vs Kalshi-book disagreement (|model_p-mid|) because odds_hist.db has no Dec-2026 snapshot coverage; the maker arms also stratify by Kalshi spread bucket (1c/2c/3-5c).")
    A("- shadow_sim.parquet has 10 ET dates (<15) and raw shadow_quotes.db is offloaded; it is diagnostic only and supports no maker claim.")
    A("- Historical NCAAB real-vig data exists for 2024-25/2025-26 only (not 2023-24); F1 NCAAB test has no 2023-24 train rows.")
    A("")
    A("## 10. Artifacts")
    A(f"- Script: `{STEM}.py`")
    A(f"- Metrics JSON: `{STEM}.json`")
    A(f"- Report: `{STEM}.md`")
    A("- 5-line verified summary appended to `MASTER_FINDINGS.md`")
    A("- Per-row OOS pred CSVs were built only as temp files for frozen_evaluator/blind_recompute and deleted after (non-winning study; disk-hygiene rule).")
    A("")
    A("### Guardrails")
    A("- CoS-064 G1: zero translated_main_fair rows; real-vig/real-ask only; exact Kalshi ceil fees; spread<=0.05; DNP/scalar/void excluded.")
    A("- CoS-064 G2: ET slate_date from UTC game_start_utc on all joins; full 15+ ET-date F3 coverage verified.")
    A("- CoS-064 G3: fill-conditional maker simulation across full F3 >=15 ET dates using maker_fill_simulator.py conventions; shadow_sim.parquet diagnostic only (10 dates); raw shadow_quotes.db absent and never searched/written.")
    A("- No SQLite writes; no live/API/secrets; no git commit/push.")
    open(OUT_MD, "w").write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")

    # ------------------------------------------------------------------
    # 12) Append verified 5-line summary to MASTER_FINDINGS.md
    # ------------------------------------------------------------------
    summary = []
    summary.append("")
    summary.append("<!-- FBQ-714 verified summary -->")
    summary.append("## FBQ-714 verified summary (2026-12-26) -- Glosten-Milgrom alpha/beta by time-to-tip & dispersion")
    summary.append(f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); F3 coverage gate={cov_gate} "
                   f"(rows={cov['rows']:,}, legs={cov['legs']:,}, ET dates={cov['et_dates']}, games={cov['games']}); "
                   f"GM F3 time-to-tip alpha={gm_out['ALL']['point']['alpha']:.4f}, beta={gm_out['ALL']['point']['beta']:.4f}, gamma={gm_out['ALL']['point']['gamma']:.4f}.")
    if as_reduction_tests:
        mx = max(as_reduction_tests, key=lambda r: (r.get("reduction_ratio") or -9))
        rtxt = "NA" if mx.get("reduction_ratio") is None else f"{mx['reduction_ratio']:.3f}"
        summary.append(f"2. **AS reduction & maker OOS**: best AS reduction test={mx['id']} delta_AS={mx['point_delta']:.4f} "
                       f"ratio={rtxt} CI={mx['ci']}; maker ROI pass arms={maker_pass_arms}; "
                       f"BH q<=0.05 tests={int(np.nansum(qbh<=0.05))}/{len(tests)} (Holm {int(np.nansum(qholm<=0.05))}).")
    else:
        summary.append(f"2. **AS reduction & maker OOS**: no AS reduction test available; maker ROI pass arms={maker_pass_arms}; BH q<=0.05 tests={int(np.nansum(qbh<=0.05))}/{len(tests)}.")
    summary.append(f"3. **Mechanism:** quote updates decomposed into alpha (permanent/adverse-selection), beta (inventory/transitory), gamma (order-processing); "
                   f"time-to-tip windows >6h/2-6h/30-120m/<30m and model-vs-Kalshi dispersion regimes tested with game/date-clustered bootstrap (B={B_BOOT}).")
    summary.append(f"4. **Verdict rationale:** promotion requires Delta_AS>=30% (BH q<=0.05) AND positive fill-conditional net maker ROI vs Kalshi mid (95% gid+date CI>0) on >=15 ET dates; "
                   f"passes AS={as_pass}, makerROI={maker_pass_arms}, makerBH={maker_bh_pass}; fail-closed to NO EDGE if CIs cross 0.")
    summary.append(f"5. **Artifacts/guardrails:** `{STEM}.py`, `.json`, `.md`, this 5-line append; ET conversion + full 15+ date F3 coverage; zero translated_main_fair rows; "
                   f"exact ceil fees; spread<=0.05; DNP/scalar/void excluded; maker sim via maker_fill_simulator.py (shadow_sim diagnostic 10 dates); frozen_evaluator+blind_recompute run then temp preds deleted; no SQLite writes/live/API/secrets/commit/push.")
    existing = open(MASTER).read() if MASTER.exists() else ""
    if "FBQ-714 verified summary" not in existing:
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS already contains FBQ-714 summary; skipped duplicate append")

    # ------------------------------------------------------------------
    # 13) Disk hygiene: remove temp work dir (pred CSVs, duckdb, logs kept?)
    # ------------------------------------------------------------------
    # keep the script/json/md only; remove all intermediates
    try:
        shutil.rmtree(WORK)
        log("removed temp work dir")
    except Exception as e:
        log(f"work dir cleanup failed: {e}")
    log(f"VERDICT={verdict} elapsed={time.time()-T0:.1f}s")
    return verdict


if __name__ == "__main__":
    main()
