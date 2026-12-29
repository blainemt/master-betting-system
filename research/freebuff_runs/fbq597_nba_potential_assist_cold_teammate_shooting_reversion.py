#!/usr/bin/env python3
"""FBQ-597: NBA Hidden Box-Score Luck (t2735u-c):
Playmakers Suffering Cold Teammate 3PT% Over L5-L10 Games -> AST YES Reversion (35-70c).

Research only. Read-only derived parquet/JSON/pkl inputs; odds_hist.db is opened
with ?mode=ro; maker sim uses fbq404_work/shadow_sim.parquet via
maker_fill_simulator.py. No DB writes, no live wiring, no bets/APIs/secrets,
no git push. All new files stay under research/freebuff_runs/.

Hypothesis
----------
Playmakers whose recent assist totals dipped mainly because teammates shot
unsustainably cold on 3PT looks suffer market over-reaction on AST lines.
We build strictly pre-tip causal teammate-3PT coldness + AST-luck features
(teammate 3P% excluding the player over prior L=5/10/20 team games, expected
vs actual teammate 3PM, AST residual vs team-FGM baseline, cold x AST-dip
interactions, 3PT-assist-mix PBP features) and walk-forward test AST YES
reversion vs B1_market_close (F1/F2 real-vig consensus) and real Kalshi mid
(F3 Dec-2026), with exact ceil fees and clustered bootstrap inference.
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
import time
import unicodedata
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit
from scipy.stats import nbinom, norm

T0 = time.time()
STUDY = "FBQ-597"
STEM = "fbq597_nba_potential_assist_cold_teammate_shooting_reversion"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq597_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F3_CACHE = WORK / "f3_panel.pkl"
BOX_CACHE = WORK / "box_all.pkl"
FEAT_CACHE = WORK / "feat_frame.pkl"

SEED = 5972026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
LEAGUE_3P = 0.355
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBAAST"]
STAT = "ast"

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_BASE = HERE / "fs_nba_base.parquet"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
PF_PKL = ROOT / "data/nba_factors/player_features.pkl"
BOX_DIRS = (
    [ROOT / "data/raw/nba_v2/box", ROOT / "data/raw/nba_box"]
    + [Path(p) for p in sorted(glob.glob(str(ROOT / "data/_guardian_backfill/*/nba_box")))]
)
PBP_DIR = ROOT / "data/nba_factors/summary_slim"
PBP26 = ROOT / "research/ideas/data_dig/clean/nba_stats_pbp_2026-10-21_2026-11-30.parquet"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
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


CANON = {
    "GS": "GSW", "GSW": "GSW", "NO": "NOP", "NOP": "NOP", "NOR": "NOP",
    "NY": "NYK", "NYK": "NYK", "SA": "SAS", "SAS": "SAS",
    "UTAH": "UTA", "UTA": "UTA", "WSH": "WAS", "WAS": "WAS",
    "CHA": "CHA", "CHO": "CHA", "PHX": "PHX", "PHO": "PHX",
    "BKN": "BKN", "BRK": "BKN",
}


def canon_team(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return None
    v = str(s).strip().upper()
    if not v:
        return None
    return CANON.get(v, v)


def utc_to_et_date(raw):
    if raw is None:
        return None
    s = str(raw).strip()
    if not s:
        return None
    try:
        dt = pd.to_datetime(s, utc=True, errors="coerce")
        if pd.isna(dt):
            return None
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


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


def _factorize(clusters):
    s = pd.Series(clusters).astype(str).reset_index(drop=True)
    vals = [x if (isinstance(x, str) and x != "" and x.lower() not in ("nan", "none", "<na>")) else "NA"
            for x in s.tolist()]
    codes, uniq = pd.factorize(np.asarray(vals, dtype=object), sort=False)
    codes = np.asarray(codes, dtype=np.int64)
    codes[codes < 0] = 0
    return codes, max(1, len(uniq))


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


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)

    def summarize(df):
        codes = df[ccol].astype(str).map(code_map).to_numpy()
        y = df["hit"].to_numpy(float)
        f = df[fill_col].to_numpy(float)
        return (np.bincount(codes, weights=np.ones(len(df)), minlength=C),
                np.bincount(codes, weights=y, minlength=C),
                np.bincount(codes, weights=f, minlength=C),
                np.bincount(codes, weights=y * f, minlength=C))

    a_n, a_y, a_f, a_yf = summarize(arm_df)
    b_n, b_y, b_f, b_yf = summarize(base_df)

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    as_a_pt = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b_pt = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a_pt) - abs(as_b_pt)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    as_a = as_of(An, Ay, Af, Ayf)
    as_b = as_of(Bn, By, Bf, Byf)
    draws = np.abs(as_a) - np.abs(as_b)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a_pt, base_as=as_b_pt, point=delta_pt)


TESTS = []
_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# F3 real Kalshi panel + full coverage (ET slate_date)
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
            st = o.get("status")
            rs = o.get("result")
            if st == "finalized" and rs in ("yes", "no"):
                res_map[tkr] = rs
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    return res_map, n_res, sorted(res_dates)


def load_f3_panel(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ597_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pd.read_pickle(fh)
            log(f"loaded F3 cache: legs={len(d['legs']):,}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (ET slate_date, nearest T-60) ...")
    gp = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{gp}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{gp}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    server_sql = ",".join("'" + s + "'" for s in PROP_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, game_id,
                   player, team, snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), minutes_to_tip) rn
            FROM read_parquet('{gp}', union_by_name=True)
            WHERE series IN ({server_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(game_id) game_id, max(player) player,
               max(team) team, max(sd) sd, max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(gp)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("Full Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = "
              "game_start_utc -> America/New_York; Nov 28-29 excluded; real Kalshi bids/asks only."))
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    qdf = qdf[~qdf["sd"].str[5:10].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["N"] = np.where(qdf["line"].notna(), np.round(qdf["line"] + 0.5), np.nan)
    qdf = qdf[qdf["N"].notna()].copy()
    qdf["N"] = qdf["N"].astype(int)
    cov_by_series = {}
    for s in PROP_SERIES:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                games=int(z["gid"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    legs = qdf[qdf["series"].isin(PROP_SERIES)].copy().reset_index(drop=True)
    legs["stat"] = STAT
    legs["y_yes"] = (legs["result"] == "yes").astype(float)
    legs["ticker"] = legs["ticker"].astype(str)
    legs["gid"] = legs["gid"].astype(str)
    legs["game_id"] = legs["game_id"].astype(str)
    legs["sd"] = legs["sd"].astype(str)
    legs["nk"] = legs["player"].map(norm_name)
    out = dict(cov_full=coverage, cov_series=cov_by_series, preview_rows=int(len(qdf)), legs=legs)
    with open(F3_CACHE, "wb") as fh:
        pd.to_pickle(out, fh)
    log(f"F3 full gate={full_gate} legs={cov_all['legs']:,} dates={cov_all['et_dates']} | "
        f"settled NBA AST legs={len(legs):,} dates={legs['sd'].nunique()}")
    return out


# ---------------------------------------------------------------------------
# Historical real-vig panels (consensus_main main lines + odds_hist multi-book)
# ---------------------------------------------------------------------------
def am2imp(price):
    p = np.asarray(price, dtype=float)
    dec = np.where(p > 0, p / 100.0 + 1.0,
                   np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
    return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)


def load_odds_alt_consensus():
    log("loading read-only odds_hist.db NBA AST alt-rung consensus (>=2 books) ...")
    s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    q = """
        SELECT market, player, line, over_price, under_price, book, commence_time, snapshot_ts
        FROM prop_lines
        WHERE sport='basketball_nba' AND market = 'player_assists'
    """
    df = pd.read_sql_query(q, s)
    s.close()
    df["ts"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce")
    df["date_et"] = df["ts"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["snap_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df[df["date_et"].notna() & df["line"].notna()
            & df["over_price"].notna() & df["under_price"].notna()].copy()
    df["stat"] = STAT
    df["nk"] = df["player"].map(norm_name)
    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    df = df.loc[ok].copy()
    io = io[ok]; iu = iu[ok]
    df["fair_over"] = io / (io + iu)
    df["imp_over"] = io
    line2 = df["line"].to_numpy(float) * 2.0
    half_ok = (np.abs(line2 - np.round(line2)) < 1e-6) & ((np.round(line2).astype(int) % 2) == 1)
    df = df.loc[half_ok].copy()
    df["N"] = np.round(df["line"].to_numpy(float) + 0.5).astype(int)
    df = df.sort_values(["nk", "date_et", "line", "book", "snap_ts"])
    close_bl = df.groupby(["nk", "date_et", "line", "book"], as_index=False).tail(1)
    close = close_bl.groupby(["nk", "date_et", "line", "N"], as_index=False).agg(
        market_p_close=("fair_over", "mean"),
        imp_over_close=("imp_over", "mean"),
        n_books_close=("book", "nunique"))
    close = close[close["n_books_close"] >= 2].copy()
    log(f"odds_hist AST alt consensus rows={len(close):,}")
    audit = dict(
        source="data/odds_hist.db prop_lines (read-only URI ?mode=ro)",
        n_rows_raw=int(len(df)), n_books_distinct=int(df["book"].nunique()),
        consensus_rows=int(len(close)), n_books_min=2,
        frac_over_under_sum_gt_1=float((io + iu > 1.0).mean()) if len(io) else None,
        note=("per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across >=2 books; "
              "zero translated_main_fair or synthetic fair==ask rows used."))
    return dict(close=close, audit=audit)


def load_fs_base():
    cols = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "actual",
            "min", "posg_pf", "n_prior", "mean_stat", "sd_stat", "min_mean", "rest_days", "b2b",
            "games_last7", "pace_game"]
    fs = pd.read_parquet(FS_BASE, columns=cols)
    fs = fs[fs["stat"] == STAT].copy()
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["season"] = fs["season"].astype(str)
    fs["nk"] = fs["player"].map(norm_name)
    log(f"fs_nba_base AST rows={len(fs):,} by_season={fs.groupby('season').size().to_dict()}")
    return fs


def load_consensus_main_panel(fs):
    log("building historical real-vig consensus_main AST legs ...")
    cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line", "ask", "fair",
            "hit", "price_source"]
    d = pd.read_parquet(FS_PARLAY, columns=cols)
    audit = {
        "total_rows": int(len(d)),
        "nba_rows": int((d["sport"] == "NBA").sum()),
        "nba_translated_main_fair_banned": int(((d["sport"] == "NBA") &
                                               (d["price_source"] == "translated_main_fair")).sum()),
        "nba_consensus_main_rows": int(((d["sport"] == "NBA") &
                                        (d["price_source"] == "consensus_main")).sum()),
    }
    n = d[(d["sport"] == "NBA") & (d["price_source"] == "consensus_main") &
          (d["side"].astype(str).str.upper() == "YES") & (d["market"] == STAT)].copy()
    audit["fair_eq_ask_rate"] = float((pd.to_numeric(n["fair"], errors="coerce") ==
                                       pd.to_numeric(n["ask"], errors="coerce")).mean())
    n["gid"] = n["gid"].astype(str)
    n["nk"] = n["entity"].map(norm_name)
    n["date"] = n["date"].astype(str).str[:10]
    base = fs[["gid", "pid", "nk", "team", "stat", "date_et", "season", "actual", "min"]].drop_duplicates(
        ["gid", "pid"]).copy()
    x = n.merge(base, left_on=["gid", "nk"], right_on=["gid", "nk"], how="left", suffixes=("", "_b"))
    audit["base_join_match_rate"] = float(x["pid"].notna().mean())
    x = x[x["pid"].notna()].copy()
    x = x[~x["date"].str.slice(5, 10).isin(list(NOV_EXCL))].copy()
    x["y_yes"] = pd.to_numeric(x["hit"], errors="coerce")
    x["line"] = pd.to_numeric(x["line"], errors="coerce")
    x["fair"] = pd.to_numeric(x["fair"], errors="coerce")
    x = x[x["y_yes"].notna() & x["line"].notna() & x["fair"].notna()].copy()
    x["market_p_close"] = x["fair"]
    x["N"] = np.round(x["line"].to_numpy(float) + 0.5).astype(int)
    x["date_et"] = x["date"].astype(str)
    x["season_label"] = x["season"].astype(str)
    x["panel"] = "main_consensus"
    x["market_logit"] = logit(x["market_p_close"])
    x["band35_70"] = ((x["market_p_close"] >= 0.35 - 1e-9) &
                      (x["market_p_close"] <= 0.70 + 1e-9)).astype(int)
    log(f"hist main consensus_main legs={len(x):,} seasons={x.groupby('season_label').size().to_dict()} "
        f"fair==ask={audit['fair_eq_ask_rate']:.6f}")
    return x, audit


def load_odds_hist_panel(fs, odds):
    log("building historical odds_hist alt-rung AST panel ...")
    close = odds["close"].copy()
    fsm = fs.rename(columns={"line": "main_line"}).copy()
    m = fsm.merge(close, on=["nk", "date_et"], how="inner", suffixes=("", "_odd"))
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["season_label"] = m["season"].astype(str)
    m["y_yes"] = (m["actual"].to_numpy(float) >= m["N"].to_numpy(int)).astype(float)
    m["market_p_close"] = m["market_p_close"].astype(float)
    m["market_logit"] = logit(m["market_p_close"])
    m = m[(m["market_p_close"] > 0.002) & (m["market_p_close"] < 0.998)
          & m["actual"].notna() & (m["min"] >= 1)].copy()
    m = m[~m["date_et"].astype(str).str[5:10].isin(list(NOV_EXCL))].copy()
    m["band35_70"] = ((m["market_p_close"] >= 0.35 - 1e-9) &
                      (m["market_p_close"] <= 0.70 + 1e-9)).astype(int)
    m["panel"] = "odds_hist_alt"
    log(f"hist odds_hist panel rows={len(m):,} seasons={m.groupby('season_label').size().to_dict()} "
        f"band35_70={int(m['band35_70'].sum()):,}")
    return m


# ---------------------------------------------------------------------------
# Box logs: historical player_features + 2026-27 raw box JSONs (ET dates)
# ---------------------------------------------------------------------------
def _parse_min(v):
    if v is None:
        return 0.0
    s = str(v).strip()
    if not s or s in ("-", "0"):
        return 0.0
    if ":" in s:
        a, b = s.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def _split_made(v):
    try:
        a, b = str(v).split("-")
        return float(a), float(b)
    except Exception:
        return np.nan, np.nan


def _parse_box_2026():
    files = {}
    for d in BOX_DIRS:
        for f in sorted(glob.glob(str(Path(d) / "*.json"))):
            b = Path(f).name
            if not re.match(r"^\d+\.json$", b):
                continue
            if b not in files:
                files[b] = f
    rows = []
    for gid, f in files.items():
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        teams_meta = {}
        for t in o.get("teams", []) or []:
            tt = t.get("team", {})
            if tt.get("abbreviation"):
                teams_meta[tt["abbreviation"]] = t.get("homeAway")
        abbrevs = list(teams_meta.keys())
        if len(abbrevs) < 2:
            for pteam in o.get("players", []) or []:
                ab = (pteam.get("team") or {}).get("abbreviation")
                if ab and ab not in abbrevs:
                    abbrevs.append(ab)
        for tb in o.get("players", []) or []:
            team = (tb.get("team") or {}).get("abbreviation")
            if not team:
                continue
            opp = [x for x in abbrevs if x != team]
            opp = opp[0] if opp else None
            if not tb.get("statistics"):
                continue
            st = tb["statistics"][0]
            names = st.get("names") or []
            idx = {n: i for i, n in enumerate(names)}
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete") or {}
                pid = str(ath.get("id", ""))
                if not pid:
                    continue
                name = ath.get("displayName") or ""
                pos = ((ath.get("position") or {}).get("abbreviation") or "").upper()[:1]
                if pos not in ("G", "F", "C"):
                    pos = "F"
                dnp = 1 if (a.get("didNotPlay") or a.get("stats") is None) else 0
                sv = a.get("stats") or []
                rec = dict(season_label="2026-27", gid=str(gid), date_et=date_et, pid=pid,
                           name=name, nk=norm_name(name), team=team, opp=opp, posg=pos,
                           starter=1 if a.get("starter") else 0, dnp=dnp, min=0.0, pts=0.0,
                           reb=0.0, ast=0.0, tov=0.0, stl=0.0, blk=0.0, fgm=0.0, fga=0.0,
                           tpm=0.0, tpa=0.0, ftm=0.0, fta=0.0, oreb=0.0, dreb=0.0, pf=0.0, pm=0.0)
                if not dnp and len(sv) > 0:
                    def gv(nm, j):
                        i = idx.get(nm, j)
                        return sv[i] if i < len(sv) else None
                    rec["min"] = _parse_min(gv("MIN", 0))
                    rec["pts"] = float(gv("PTS", 1) or 0)
                    fgm, fga = _split_made(gv("FG", 2)); tpm, tpa = _split_made(gv("3PT", 3))
                    ftm, fta = _split_made(gv("FT", 4))
                    rec.update(reb=float(gv("REB", 5) or 0), ast=float(gv("AST", 6) or 0),
                               tov=float(gv("TO", 7) or 0), stl=float(gv("STL", 8) or 0),
                               blk=float(gv("BLK", 9) or 0), oreb=float(gv("OREB", 10) or 0),
                               dreb=float(gv("DREB", 11) or 0), pf=float(gv("PF", 12) or 0),
                               pm=float(gv("+/-", 13) or 0),
                               fgm=fgm, fga=fga, tpm=tpm, tpa=tpa, ftm=ftm, fta=fta)
                    if rec["min"] <= 0:
                        rec["dnp"] = 1
                rows.append(rec)
    log(f"parsed 2026-27 box games={len(files):,} player_rows={len(rows):,}")
    return pd.DataFrame(rows)


def load_box_all(force=False):
    if BOX_CACHE.exists() and not force and os.environ.get("FBQ597_NO_CACHE") != "1":
        try:
            return pd.read_pickle(BOX_CACHE)
        except Exception as e:
            log(f"box cache read failed: {e}")
    log("building unified box logs (2023-26 player_features + 2026-27 raw box JSONs) ...")
    pf = pd.read_pickle(PF_PKL)
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    pf["season_label"] = pf["season"].map(smap)
    cols = ["season_label", "gid", "date", "pid", "team", "opp", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "oreb", "dreb", "pf", "pm"]
    pf = pf[cols].rename(columns={"date": "date_et"})
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["date_et"] = pf["date_et"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
              "ftm", "fta", "oreb", "dreb", "pf", "pm"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["starter"] = pd.to_numeric(pf.get("starter"), errors="coerce").fillna(0).astype(int)
    pf["dnp"] = pd.to_numeric(pf.get("dnp"), errors="coerce").fillna(0).astype(int)
    pf.loc[pf["min"] <= 0, "dnp"] = 1
    pf["posg"] = pf["posg"].fillna("F").astype(str).str.upper().str[:1]
    pf.loc[~pf["posg"].isin(["G", "F", "C"]), "posg"] = "F"
    pf["name"] = np.nan
    bx = _parse_box_2026()
    allb = pd.concat([pf, bx], ignore_index=True)
    allb = allb[allb["date_et"].notna() & allb["gid"].notna() & allb["pid"].notna()].copy()
    allb = allb.sort_values(["date_et", "gid", "pid"]).reset_index(drop=True)
    with open(BOX_CACHE, "wb") as fh:
        pd.to_pickle(allb, fh)
    log(f"unified box rows={len(allb):,} seasons={allb.groupby('season_label').size().to_dict()} "
        f"games={allb.groupby('season_label')['gid'].nunique().to_dict()}")
    return allb


# ---------------------------------------------------------------------------
# Causal feature frame: teammate 3PT coldness + AST luck + team profiles
# ---------------------------------------------------------------------------
def _rolling_prior(df, group, cols, windows=(5, 10, 20), min_periods=2, agg="mean"):
    out = df.copy()
    g = out.groupby(group, sort=False)
    for c in cols:
        s = pd.to_numeric(out[c], errors="coerce")
        out[c] = s
        for w in windows:
            if agg == "sum":
                out[f"{c}_{w}"] = g[c].transform(
                    lambda x, w=w: x.shift(1).rolling(w, min_periods=min_periods).sum())
            else:
                out[f"{c}_{w}"] = g[c].transform(
                    lambda x, w=w: x.shift(1).rolling(w, min_periods=min_periods).mean())
    return out


def _add_teammate_3p(b, tg):
    """Strictly prior teammate 3PT% excluding the player, over team prior L games."""
    for L in (5, 10, 20):
        for c in (f"tm_tpm_{L}", f"tm_tpa_{L}", f"tm3p_{L}", f"tm3p_cold_{L}", f"tm_lost3_{L}"):
            b[c] = np.nan
    tg_s = tg[["season_label", "gid", "date_et", "team", "t_tpm", "t_tpa"]].copy()
    tg_s["gid"] = tg_s["gid"].astype(str)
    for (season, team), gt in tg_s.groupby(["season_label", "team"], sort=False):
        gt = gt.sort_values(["date_et", "gid"]).reset_index(drop=True)
        gids = gt["gid"].astype(str).tolist()
        gid2k = {g: i for i, g in enumerate(gids)}
        G = len(gt)
        team_tpm = gt["t_tpm"].to_numpy(float)
        team_tpa = gt["t_tpa"].to_numpy(float)
        cum_tpm = np.concatenate([[0.0], np.cumsum(team_tpm)])
        cum_tpa = np.concatenate([[0.0], np.cumsum(team_tpa)])
        g = b[(b["season_label"] == season) & (b["team"] == team)]
        if not len(g):
            continue
        for pid, gp in g.groupby("pid", sort=False):
            own_tpm = np.zeros(G)
            own_tpa = np.zeros(G)
            played = gp[(gp["dnp"] == 0) & (gp["min"] > 0)]
            for r in played.itertuples(index=False):
                k = gid2k.get(str(r.gid))
                if k is not None:
                    own_tpm[k] += float(r.tpm)
                    own_tpa[k] += float(r.tpa)
            cum_own_tpm = np.concatenate([[0.0], np.cumsum(own_tpm)])
            cum_own_tpa = np.concatenate([[0.0], np.cumsum(own_tpa)])
            idx = np.array([gid2k.get(str(x), -1) for x in gp["gid"].astype(str)], dtype=int)
            ok = idx >= 0
            if not ok.any():
                continue
            k = idx[ok]
            rows_ix = gp.index.to_numpy()[ok]
            base = (cum_tpm[k] - cum_own_tpm[k] + LEAGUE_3P * 100.0) / \
                   ((cum_tpa[k] - cum_own_tpa[k]) + 100.0)
            for L in (5, 10, 20):
                w0 = np.maximum(0, k - L)
                tm_tpm = (cum_tpm[k] - cum_tpm[w0]) - (cum_own_tpm[k] - cum_own_tpm[w0])
                tm_tpa = (cum_tpa[k] - cum_tpa[w0]) - (cum_own_tpa[k] - cum_own_tpa[w0])
                pct = (tm_tpm + LEAGUE_3P * 20.0) / (tm_tpa + 20.0)
                lost3 = tm_tpa * base - tm_tpm
                b.loc[rows_ix, f"tm_tpm_{L}"] = tm_tpm
                b.loc[rows_ix, f"tm_tpa_{L}"] = tm_tpa
                b.loc[rows_ix, f"tm3p_{L}"] = pct
                b.loc[rows_ix, f"tm3p_cold_{L}"] = base - pct
                b.loc[rows_ix, f"tm_lost3_{L}"] = lost3
    b["tm3p_base"] = (b["tm3p_10"] + (b["tm3p_cold_10"])) if "tm3p_cold_10" in b.columns else np.nan
    return b


def build_feature_frame(box, fs_base):
    log("building causal feature frame ...")
    b = box.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].astype(str)
    if "name" not in b.columns:
        b["name"] = np.nan
    pmap = fs_base.drop_duplicates("pid").set_index("pid")["player"].to_dict()
    b["name"] = b["name"].where(b["name"].notna() & (b["name"].astype(str).str.len() > 0),
                                b["pid"].map(pmap))
    b["nk"] = b["name"].map(norm_name)
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b["min_c"] = b["min"].clip(lower=1.0)
    b["usage"] = (b["fga"] + 0.44 * b["fta"] + b["tov"]) / b["min_c"]
    b["ast36"] = 36.0 * b["ast"] / b["min_c"]
    b["pts36"] = 36.0 * b["pts"] / b["min_c"]
    b["date_dt"] = pd.to_datetime(b["date_et"], errors="coerce")
    b["date_ord"] = b["date_dt"].map(lambda d: d.toordinal() if pd.notna(d) else np.nan)

    # Team-game aggregates (played rows only)
    pl = b[b["played"] == 1].copy()
    tg = pl.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False).agg(
        t_pts=("pts", "sum"), t_ast=("ast", "sum"), t_fgm=("fgm", "sum"),
        t_fga=("fga", "sum"), t_tpm=("tpm", "sum"), t_tpa=("tpa", "sum"),
        t_fta=("fta", "sum"), t_tov=("tov", "sum"), t_oreb=("oreb", "sum"),
        t_dreb=("dreb", "sum"), t_min=("min", "sum"), t_stl=("stl", "sum"))
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].astype(str)
    tg["opp"] = tg["opp"].astype(str)
    tg["t_poss"] = tg["t_fga"] + 0.44 * tg["t_fta"] - tg["t_oreb"] + tg["t_tov"]
    tg["t_pace"] = 48.0 * tg["t_poss"] / (tg["t_min"] / 5.0).clip(lower=1.0)
    tg["t_3p_pct"] = tg["t_tpm"] / tg["t_tpa"].clip(lower=1.0)
    tg["t_ast_per_fgm"] = tg["t_ast"] / tg["t_fgm"].clip(lower=1.0)
    tg["t_tpa_rate"] = tg["t_tpa"] / tg["t_fga"].clip(lower=1.0)

    # Team prior rolling features (strictly prior team games)
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    gt = tg.groupby("team", sort=False)
    for c, ag in [("t_tpm", "sum"), ("t_tpa", "sum"), ("t_fgm", "sum"), ("t_fga", "sum"),
                  ("t_ast", "sum"), ("t_pts", "sum"), ("t_poss", "sum"), ("t_min", "sum"),
                  ("t_pace", "mean"), ("t_ast_per_fgm", "mean"), ("t_tpa_rate", "mean"),
                  ("t_3p_pct", "mean")]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
        for L in (5, 10, 20):
            tg[f"{c}_r{L}"] = gt[c].transform(
                lambda x, L=L, ag=ag: getattr(x.shift(1).rolling(L, min_periods=2), ag)())
    # readable team rolling features
    tg["team_3p_pct_10"] = tg["t_3p_pct_r10"]
    tg["team_3pa_pg_10"] = tg["t_tpa_r10"] / 10.0
    tg["team_fgm_pg_10"] = tg["t_fgm_r10"] / 10.0
    tg["team_pace_10"] = tg["t_pace_r10"]
    tg["team_tpa_rate_10"] = tg["t_tpa_rate_r10"]
    tg["team_ast_per_fgm_10"] = tg["t_ast_per_fgm_r10"]

    # Teammate 3PT% excluding the player (strictly prior team games)
    b = _add_teammate_3p(b, tg)

    # Attach team totals to player rows
    b = b.merge(tg[["gid", "team", "t_fgm", "t_fga", "t_ast", "t_pts", "t_tpa", "t_tpm",
                    "t_min", "t_poss", "t_pace", "team_pace_10", "team_tpa_rate_10",
                    "team_ast_per_fgm_10", "team_3p_pct_10", "team_3pa_pg_10",
                    "team_fgm_pg_10"]],
                on=["gid", "team"], how="left")
    b["ast_share"] = b["ast"] / b["t_ast"].clip(lower=1.0)
    b["ast_per_fgm"] = b["ast"] / b["t_fgm"].clip(lower=1.0)
    b["ast_share_ast"] = b["ast"] / b["t_ast"].clip(lower=1.0)
    b["min_share"] = b["min"] / b["t_min"].clip(lower=1.0)
    pl = b[b["played"] == 1].copy()

    # Opponent prior defensive profile (merge on opp team rolling)
    team_roll = tg[["season_label", "gid", "team", "team_pace_10", "team_tpa_rate_10",
                     "team_ast_per_fgm_10"]].copy()
    opp_roll = team_roll.rename(columns={
        "team": "opp", "team_pace_10": "opp_pace_10",
        "team_tpa_rate_10": "opp_tpa_rate_10",
        "team_ast_per_fgm_10": "opp_ast_per_fgm_10"})
    b = b.merge(opp_roll, on=["season_label", "gid", "opp"], how="left")

    # Player prior rolling features (played rows only, shift(1))
    p = pl.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    pg = p.groupby("pid", sort=False)
    stat_cols = ["min", "pts", "ast", "tpm", "tpa", "tov", "stl", "fga", "fta", "usage",
                 "ast36", "pts36", "ast_share", "ast_per_fgm", "ast_share_ast", "min_share",
                 "t_fgm", "t_fga", "t_ast", "t_pace"]
    for c in stat_cols:
        p[c] = pd.to_numeric(p[c], errors="coerce")
        for w in (5, 10, 20):
            p[f"{c}_{w}"] = pg[c].transform(
                lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    # rolling sums for AST luck (sum of ast vs baseline ast-per-FGM * sum team FGM)
    for w in (5, 10, 20):
        p[f"ast_sum_{w}"] = pg["ast"].transform(
            lambda x, w=w: x.shift(1).rolling(w, min_periods=2).sum())
        p[f"t_fgm_sum_{w}"] = pg["t_fgm"].transform(
            lambda x, w=w: x.shift(1).rolling(w, min_periods=2).sum())
    for c in ["ast", "pts", "min"]:
        p[f"{c}_sd10"] = pg[c].transform(
            lambda x: x.shift(1).rolling(10, min_periods=3).std())
    p["n_prior_games"] = pg.cumcount()
    prev_date = pg["date_ord"].shift(1)
    p["rest_days"] = (p["date_ord"] - prev_date).clip(lower=0)
    p["b2b"] = (p["rest_days"] <= 1.0).astype(float)
    gl7 = np.zeros(len(p))
    for pid, idx in pg.groups.items():
        ix = np.asarray(list(idx))
        ords = p.loc[ix, "date_ord"].to_numpy(float)
        for j in range(len(ix)):
            d = ords[j]
            if np.isfinite(d):
                gl7[ix[j]] = float(np.sum((ords[:j] >= d - 7) & (ords[:j] < d)))
    p["games_last7"] = gl7
    # AST luck / dip: actual ast over last L vs baseline ast_per_fgm_20 * team fgm over last L
    base_apf = p["ast_per_fgm_20"]
    for L in (5, 10):
        exp_ast = base_apf * p[f"t_fgm_sum_{L}"]
        p[f"ast_exp_{L}"] = exp_ast
        p[f"ast_luck_{L}"] = p[f"ast_sum_{L}"] - exp_ast
        p[f"ast_dip_{L}"] = -p[f"ast_luck_{L}"]
    p["ast36_mom_10"] = p["ast36_10"] - p["ast36_20"]
    p["ast36_mom_5"] = p["ast36_5"] - p["ast36_20"]

    # Merge player rolling features + teammate 3PT features onto every box row
    p_cols = ["gid", "pid"] + [c for c in p.columns if re.search(r"_(?:5|10|20)$", c)
                                   and not c.startswith("tm")] + [
        "ast_exp_5", "ast_exp_10", "ast_luck_5", "ast_luck_10", "ast_dip_5", "ast_dip_10",
        "ast_sum_5", "ast_sum_10", "ast_sum_20", "t_fgm_sum_5", "t_fgm_sum_10",
        "ast36_mom_10", "ast36_mom_5", "ast_sd10", "pts_sd10", "min_sd10",
        "n_prior_games", "rest_days", "b2b", "games_last7"]
    p_cols = list(dict.fromkeys(p_cols))
    f = b.merge(p[p_cols], on=["gid", "pid"], how="left")
    # teammate features already in b via _add_teammate_3p
    f["tm3p_base"] = np.where(f["tm3p_cold_10"].notna(),
                              f["tm3p_10"] + f["tm3p_cold_10"], np.nan)
    f = _add_creative(f)
    log(f"feature frame rows={len(f):,} cols={f.shape[1]} seasons={f.groupby('season_label').size().to_dict()}")
    return f


def _add_creative(f):
    f = f.copy()
    def col(name, default=np.nan):
        if name in f.columns:
            return pd.to_numeric(f[name], errors="coerce")
        return pd.Series(default, index=f.index, dtype=float)
    posg = f["posg"].astype(str).str.upper().str[:1]
    f["is_g"] = (posg == "G").astype(float)
    f["is_f"] = (posg == "F").astype(float)
    f["is_c"] = (posg == "C").astype(float)
    cold10 = col("tm3p_cold_10"); cold5 = col("tm3p_cold_5"); cold20 = col("tm3p_cold_20")
    tm3p10 = col("tm3p_10"); tm3p5 = col("tm3p_5")
    lost3_10 = col("tm_lost3_10"); lost3_5 = col("tm_lost3_5")
    apf20 = col("ast_per_fgm_20"); ash20 = col("ast_share_ast_20")
    ast10 = col("ast_10"); ast20 = col("ast_20"); ast5 = col("ast_5")
    dip10 = col("ast_dip_10"); dip5 = col("ast_dip_5")
    vol10 = col("team_3pa_pg_10")
    lost3pg10 = lost3_10 / 10.0
    lost3pg5 = lost3_5 / 5.0
    # expected player AST lost per game due to teammate 3PT coldness (0.82 ast per 3PM)
    f["cold_ast_lost_10"] = lost3pg10 * 0.82 * ash20
    f["cold_ast_lost_5"] = lost3pg5 * 0.82 * ash20
    f["cold_x_dip_10"] = cold10 * dip10
    f["cold_x_dip_5"] = cold5 * dip5
    f["cold_x_dip_20"] = cold20 * dip10
    f["cold_flag_x_dip"] = ((cold10 >= 0.015).astype(float)) * (dip10 > 0).astype(float)
    f["lost_ast_x_dip"] = f["cold_ast_lost_10"] * dip10
    f["cold_x_vol_10"] = cold10 * vol10
    f["ast_exposure_3p"] = apf20 * vol10
    f["cold_ast_reversion_score"] = f["cold_ast_lost_10"] + dip10
    f["cold_ast_reversion_score5"] = f["cold_ast_lost_5"] + dip5
    f["tm3p_low_flag"] = (tm3p10 <= 0.32).astype(float)
    f["cold2pp_flag"] = (cold10 >= 0.02).astype(float)
    f["ast_dip_flag"] = (dip10 > 0).astype(float)
    f["is_playmaker"] = ((ast10 >= 1.5) | (col("ast36_10") >= 2.0)).astype(float)
    f["pm_cold_dip"] = f["is_playmaker"] * f["cold_x_dip_10"]
    f["ast_dip_norm"] = dip10 / (col("ast_sd10").abs() + 1.0)
    f["cold_x_dip_norm"] = cold10 * f["ast_dip_norm"]
    return f


FEAT_SETS = {
    "hist": [
        "min_5", "min_10", "min_20", "pts_5", "pts_10", "pts_20", "tpm_5", "tpm_10", "tpa_10",
        "tov_10", "fga_10", "fta_10", "usage_10", "ast_5", "ast_10", "ast_20",
        "ast36_5", "ast36_10", "ast36_20", "ast_share_10", "ast_per_fgm_20",
        "ast_share_ast_20", "ast_sd10", "n_prior_games", "rest_days", "b2b", "games_last7",
        "team_pace_10", "team_tpa_rate_10", "team_ast_per_fgm_10", "opp_pace_10",
        "opp_ast_per_fgm_10", "is_g", "is_f", "is_c", "starter",
    ],
    "cold": [
        "tm3p_5", "tm3p_10", "tm3p_20", "tm3p_base", "tm3p_cold_5", "tm3p_cold_10",
        "tm3p_cold_20", "tm_lost3_5", "tm_lost3_10", "ast_luck_5", "ast_luck_10",
        "ast_dip_5", "ast_dip_10", "cold_ast_lost_10", "cold_ast_lost_5", "ast36_mom_10",
    ],
    "creative": [
        "cold_x_dip_10", "cold_x_dip_5", "cold_x_dip_20", "cold_flag_x_dip",
        "lost_ast_x_dip", "cold_x_vol_10", "ast_exposure_3p", "cold_ast_reversion_score",
        "cold_ast_reversion_score5", "tm3p_low_flag", "cold2pp_flag", "ast_dip_flag",
        "is_playmaker", "pm_cold_dip", "ast_dip_norm", "cold_x_dip_norm",
    ],
}
FEAT_GROUPS = {
    "hist": FEAT_SETS["hist"],
    "cold": FEAT_SETS["hist"] + FEAT_SETS["cold"],
    "full": FEAT_SETS["hist"] + FEAT_SETS["cold"] + FEAT_SETS["creative"],
}
PRIMARY_MODELS = ["ResidLogit", "HGB", "NB2"]
ALL_GRPS = ["hist", "cold", "full"]

# ---------------------------------------------------------------------------
# PBP creative features: assist mix on 3PT made shots (2025-26 + 2026 Oct-Nov)
# ---------------------------------------------------------------------------
PBP_FEATS = [
    "pbp_ast3_share_5", "pbp_ast3_share_10", "pbp_ast3_pg_10", "pbp_ast_pg_10",
    "pbp_team_3pt_ast_share_10", "pbp_ast3_x_cold_10", "pbp_lost3_x_ast3_10",
]


def _dist3(x):
    m = re.search(r"(\d+)\s*(?:-|')\s*(?:foot|ft)?", x)
    d = int(m.group(1)) if m else 0
    return d >= 23 or "three" in x or "3pt" in x


def parse_pbp_summary():
    files = glob.glob(str(PBP_DIR / "*.json"))
    log(f"parsing PBP summary_slim JSONs ({len(files)} files) ...")
    rows = []
    for f in files:
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        season_label = "2025-26" if date_et < "2026-06-01" else "2026-27"
        gid = str(o.get("id"))
        comps = {str(c.get("id")): canon_team(c.get("abbr")) for c in o.get("competitors", []) or []}
        for p in o.get("plays", []) or []:
            x = (p.get("x") or "").lower()
            if " assists)" not in x or " makes " not in x:
                continue
            ath = p.get("ath") or []
            if not ath:
                continue
            shooter = str(ath[0])
            assister = str(ath[-1]) if len(ath) >= 2 else None
            if not assister:
                continue
            team = comps.get(str(p.get("tm")))
            is3 = _dist3(x)
            rows.append(dict(season_label=season_label, date_et=date_et, team=team,
                             shooter=shooter, assister=assister,
                             ast3=1 if is3 else 0, ast2=0 if is3 else 1))
    d = pd.DataFrame(rows)
    log(f"PBP summary_slim assisted made shots={len(d):,} games={d['date_et'].nunique() if len(d) else 0}")
    return d


def parse_pbp_26(roster_map):
    if not PBP26.exists():
        return pd.DataFrame()
    log("parsing 2026-27 stats PBP parquet (Oct 21-Nov 30) ...")
    con = duckdb.connect()
    p = con.execute(f"""
        SELECT game_date, team_tricode, action_type, description
        FROM read_parquet('{PBP26}')
        WHERE action_type = 'Made Shot'
    """).df()
    con.close()
    p["date_et"] = p["game_date"].astype(str).str[:10]
    p["team"] = p["team_tricode"].map(lambda x: canon_team(x) if pd.notna(x) else None)
    rows = []
    for r in p.itertuples(index=False):
        desc = str(r.description or "")
        if " AST)" not in desc:
            continue
        m = re.search(r"\(([^()]+?)\s+(\d+)\s+AST\)\s*$", desc)
        if not m:
            continue
        ass_name = m.group(1)
        toks = norm_tokens(ass_name)
        sur = toks[-1] if toks else None
        if not sur:
            continue
        pid = roster_map.get((r.team, sur))
        is3 = ("3PT" in desc) or _dist3(desc.lower())
        rows.append(dict(season_label="2026-27", date_et=r.date_et, team=r.team,
                         assister=str(pid) if pid else None,
                         ast3=1 if is3 else 0, ast2=0 if is3 else 1))
    d = pd.DataFrame(rows)
    log(f"PBP 2026 stats assisted made shots parsed={len(d):,} mapped={int(d['assister'].notna().sum()) if len(d) else 0}")
    return d


def build_pbp_player_roll(box):
    # roster surname map for 2026-27 box rows
    roster_map = {}
    tmp = defaultdict(set)
    b26 = box[box["season_label"] == "2026-27"]
    for r in b26.dropna(subset=["name"]).drop_duplicates(["team", "pid"]).itertuples(index=False):
        toks = norm_tokens(r.name)
        if toks:
            tmp[(canon_team(r.team), toks[-1])].add(str(r.pid))
    for k, v in tmp.items():
        if len(v) == 1:
            roster_map[k] = list(v)[0]
    s = parse_pbp_summary()
    p26 = parse_pbp_26(roster_map)
    parts = [d for d in [s, p26] if d is not None and len(d)]
    if not parts:
        return pd.DataFrame()
    d = pd.concat(parts, ignore_index=True)
    d = d[d["assister"].notna()].copy()
    d["pid"] = d["assister"].astype(str)
    dg = d.groupby(["season_label", "date_et", "team", "pid"], as_index=False).agg(
        ast3=("ast3", "sum"), ast2=("ast2", "sum"))
    dg["ast_pbp"] = dg["ast3"] + dg["ast2"]
    dg["date_dt"] = pd.to_datetime(dg["date_et"], errors="coerce")
    dg = dg.sort_values(["pid", "date_dt", "team"]).reset_index(drop=True)
    pg = dg.groupby("pid", sort=False)
    for L in (5, 10):
        dg[f"ast3_sum_{L}"] = pg["ast3"].transform(
            lambda x, L=L: x.shift(1).rolling(L, min_periods=2).sum())
        dg[f"ast_pbp_sum_{L}"] = pg["ast_pbp"].transform(
            lambda x, L=L: x.shift(1).rolling(L, min_periods=2).sum())
        dg[f"pbp_ast3_share_{L}"] = dg[f"ast3_sum_{L}"] / dg[f"ast_pbp_sum_{L}"].clip(lower=1.0)
        dg[f"pbp_ast3_pg_{L}"] = dg[f"ast3_sum_{L}"] / float(L)
    dg["pbp_ast_pg_10"] = dg["ast_pbp_sum_10"] / 10.0
    # team-level 3PT assist dependency
    tgp = d.groupby(["season_label", "date_et", "team"], as_index=False).agg(
        team_ast3=("ast3", "sum"), team_ast_pbp=("ast2", "sum"))
    tgp["team_ast_pbp"] = tgp["team_ast3"] + tgp["team_ast_pbp"]
    tgp = tgp.sort_values(["team", "date_et"]).reset_index(drop=True)
    tgp["team_3pt_ast_share_10"] = tgp.groupby("team", sort=False)["team_ast3"].transform(
        lambda x: x.shift(1).rolling(10, min_periods=2).sum()) / \
        tgp.groupby("team", sort=False)["team_ast_pbp"].transform(
            lambda x: x.shift(1).rolling(10, min_periods=2).sum()).clip(lower=1.0)
    out_p = dg[["pid", "date_et", "pbp_ast3_share_5", "pbp_ast3_share_10",
                 "pbp_ast3_pg_10", "pbp_ast_pg_10"]].copy()
    out_t = tgp[["team", "date_et", "team_3pt_ast_share_10"]].copy()
    out = dict(player=out_p, team=out_t)
    log(f"PBP rolls player rows={len(out_p):,} teams={len(out_t):,}")
    return out


def attach_pbp(df, pbp):
    df = df.copy()
    for c in PBP_FEATS:
        df[c] = np.nan
    if pbp is None or not isinstance(pbp, dict) or not len(pbp.get("player", [])):
        return df
    dcol = "sd" if "sd" in df.columns else "date_et"
    df["_dt"] = pd.to_datetime(df[dcol].astype(str), errors="coerce")
    df["_row"] = np.arange(len(df))
    left = df[["_row", "_dt", "pid"]].copy()
    right = pbp["player"].copy()
    right["date_dt"] = pd.to_datetime(right["date_et"].astype(str), errors="coerce")
    right = right.sort_values("date_dt")
    left = left.sort_values(["_dt", "pid"])
    # merge_asof requires sorted key and by
    left["pid"] = left["pid"].astype(str)
    right["pid"] = right["pid"].astype(str)
    left = left.sort_values(["_dt", "pid"])
    right = right.sort_values(["date_dt", "pid"])
    m = pd.merge_asof(left.sort_values("_dt"), right.sort_values("date_dt"),
                      left_on="_dt", right_on="date_dt", by="pid",
                      direction="backward", allow_exact_matches=False)
    m = m.sort_values("_row")
    for c in ["pbp_ast3_share_5", "pbp_ast3_share_10", "pbp_ast3_pg_10", "pbp_ast_pg_10"]:
        df[c] = m[c].to_numpy(float) if c in m.columns else np.nan
    # team-level dependency by canonical team and date
    tm = df[[c for c in ["team", "opp"] if c in df.columns]].copy()
    if "team" in tm.columns:
        df["_tcanon"] = df["team"].map(canon_team)
        tl = df[["_row", "_dt", "_tcanon"]].copy()
        tr = pbp["team"].copy()
        tr["date_dt"] = pd.to_datetime(tr["date_et"].astype(str), errors="coerce")
        tr["_tcanon"] = tr["team"].map(canon_team)
        tl = tl.sort_values("_dt"); tr = tr.sort_values("date_dt")
        mt = pd.merge_asof(tl, tr.sort_values("date_dt"), left_on="_dt", right_on="date_dt",
                           by="_tcanon", direction="backward", allow_exact_matches=False)
        mt = mt.sort_values("_row")
        df["pbp_team_3pt_ast_share_10"] = mt["team_3pt_ast_share_10"].to_numpy(float) \
            if "team_3pt_ast_share_10" in mt.columns else np.nan
        df = df.drop(columns=["_tcanon"], errors="ignore")
    cold10 = pd.to_numeric(df.get("tm3p_cold_10"), errors="coerce").fillna(0.0).to_numpy(float)
    lost3 = pd.to_numeric(df.get("cold_ast_lost_10"), errors="coerce").fillna(0.0).to_numpy(float)
    a3s = pd.to_numeric(df.get("pbp_ast3_share_10"), errors="coerce").fillna(0.0).to_numpy(float)
    df["pbp_ast3_x_cold_10"] = a3s * cold10
    df["pbp_lost3_x_ast3_10"] = a3s * lost3
    df = df.drop(columns=["_dt", "_row"], errors="ignore")
    return df


# ---------------------------------------------------------------------------
# Models: residual-over-market logit, NB2 count GLM, HistGradientBoosting
# ---------------------------------------------------------------------------
def fit_feature_scaler(df, feats):
    med = {}; mean = {}; std = {}
    for f in feats:
        s = pd.to_numeric(df[f], errors="coerce") if f in df.columns else pd.Series(np.nan, index=df.index)
        arr = s.to_numpy(float)
        m = float(np.nanmedian(arr)) if np.isfinite(arr).any() else 0.0
        x = s.fillna(m).to_numpy(float)
        mu = float(x.mean()) if len(x) else 0.0
        sd = float(x.std(ddof=0)) if len(x) else 1.0
        sd = sd if sd > 1e-8 else 1.0
        med[f] = m; mean[f] = mu; std[f] = sd
    return dict(medians=med, means=mean, stds=std)


def apply_feature_scaler(df, feats, scaler):
    cols = []
    for f in feats:
        if f in df.columns:
            s = pd.to_numeric(df[f], errors="coerce")
        else:
            s = pd.Series(np.nan, index=df.index)
        x = s.fillna(scaler["medians"].get(f, 0.0)).to_numpy(float)
        z = (x - scaler["means"].get(f, 0.0)) / scaler["stds"].get(f, 1.0)
        cols.append(np.clip(z, -5.0, 5.0))
    return np.column_stack(cols) if cols else np.zeros((len(df), 0))


def compute_mu_base(df, league_mean, k=3.0):
    prior = pd.to_numeric(df["ast_10"], errors="coerce").to_numpy(float) if "ast_10" in df.columns \
        else np.full(len(df), np.nan)
    n = pd.to_numeric(df["n_prior_games"], errors="coerce").fillna(0).to_numpy(float) \
        if "n_prior_games" in df.columns else np.zeros(len(df))
    n = np.clip(n, 0.0, 10.0)
    prior = np.where(np.isfinite(prior) & (prior > 0), prior, league_mean)
    mu = (n * prior + k * league_mean) / (n + k)
    return np.clip(mu, 0.05, 45.0)


def fit_glm_mu(X, y, offset, l2=2.0):
    y = np.asarray(y, float); offset = np.asarray(offset, float)
    p = X.shape[1]

    def obj(b):
        eta = np.clip(offset + X @ b, math.log(0.02), math.log(60.0))
        mu = np.exp(eta)
        nll = float(np.sum(mu - y * eta) + 0.5 * l2 * np.sum(b * b))
        grad = X.T @ (mu - y) + l2 * b
        return nll, grad

    res = minimize(obj, np.zeros(p), jac=True, method="L-BFGS-B",
                   options={"maxiter": 150, "ftol": 1e-9})
    return res.x.astype(float)


def fit_nb2_alpha(y, mu):
    y = np.asarray(y, float); mu = np.clip(np.asarray(mu, float), 0.02, None)

    def nll(loga):
        a = math.exp(np.clip(loga, -10.0, 2.0))
        r = 1.0 / a
        p = r / (r + mu)
        return float(-np.sum(nbinom.logpmf(y, r, p)))

    res = minimize_scalar(nll, bounds=(math.log(1e-4), math.log(5.0)), method="bounded",
                          options={"xatol": 1e-4, "maxiter": 60})
    return float(math.exp(res.x))


def nb2_sf(N, mu, alpha):
    N = np.asarray(N, float); mu = np.clip(np.asarray(mu, float), 0.02, 60.0)
    a = float(np.clip(alpha, 1e-4, 5.0))
    r = 1.0 / a
    p = r / (r + mu)
    return np.clip(nbinom.sf(N - 1.0, r, p), 1e-6, 1.0 - 1e-6)


def fit_resid_logit(X, y, offset, l2=5.0):
    y = np.asarray(y, float); offset = np.asarray(offset, float)
    p = X.shape[1]

    def obj(theta):
        b0 = theta[0]; w = theta[1:]
        eta = offset + b0 + X @ w
        nll = float(np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * l2 * np.sum(w * w))
        pr = expit(eta)
        grad = np.empty_like(theta)
        grad[0] = float(np.sum(pr - y))
        grad[1:] = X.T @ (pr - y) + l2 * w
        return nll, grad

    res = minimize(obj, np.zeros(p + 1), jac=True, method="L-BFGS-B",
                   options={"maxiter": 200, "ftol": 1e-9})
    return res.x.astype(float)


def predict_resid_logit(X, offset, theta):
    eta = offset + theta[0] + X @ theta[1:]
    return np.clip(expit(eta), 1e-6, 1.0 - 1e-6)


def _hgb_matrix(df, feats, market_logit, const_feats=()):
    X = pd.DataFrame(index=df.index)
    for c in feats:
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else np.nan
    X["market_logit"] = market_logit
    arr = X.to_numpy(float)
    arr[~np.isfinite(arr)] = np.nan
    for j, c in enumerate(feats):
        if c in const_feats:
            arr[:, j] = 0.0
    if "market_logit" in const_feats:
        arr[:, -1] = 0.0
    return arr


def fit_hgb(df, feats, market_logit):
    from sklearn.ensemble import HistGradientBoostingClassifier
    cons = set()
    for c in feats:
        s = pd.to_numeric(df[c], errors="coerce") if c in df.columns else pd.Series(np.nan, index=df.index)
        v = s.to_numpy(float)
        v = v[np.isfinite(v)]
        if len(np.unique(v)) < 2:
            cons.add(c)
    X = _hgb_matrix(df, feats, market_logit, cons)
    y = df["_y"].to_numpy(int) if "_y" in df.columns else df["y_yes"].to_numpy(int)
    clf = HistGradientBoostingClassifier(max_iter=120, learning_rate=0.05, max_leaf_nodes=15,
                                         min_samples_leaf=40, l2_regularization=1.0,
                                         early_stopping=False, random_state=SEED)
    clf.fit(X, y)
    return dict(clf=clf, features=list(feats) + ["market_logit"], const_feats=sorted(cons))


def predict_hgb(fit, df, feats, market_logit):
    X = _hgb_matrix(df, feats, market_logit, set(fit.get("const_feats", [])))
    return np.clip(fit["clf"].predict_proba(X)[:, 1], 1e-6, 1.0 - 1e-6)


def fit_all_models(train):
    y = train["actual"].to_numpy(float)
    league_mean = float(np.nanmean(y))
    mu_base = compute_mu_base(train, league_mean)
    out = dict(league_mean=league_mean, feats={}, nb2={}, resid={}, hgb={})
    ybin = train["y_yes"].to_numpy(float)
    mlog = np.asarray(logit(train["market_p_close"]), float)
    tr = train.copy(); tr["_y"] = ybin.astype(int)
    for grp, feats in FEAT_GROUPS.items():
        feats_c = [c for c in feats if c != "min"]
        out["feats"][grp] = feats_c
        scaler = fit_feature_scaler(train, feats_c)
        X = apply_feature_scaler(train, feats_c, scaler)
        beta = fit_glm_mu(X, y, np.log(mu_base), l2=2.0)
        mu_glm = np.clip(np.exp(np.log(mu_base) + X @ beta), 0.02, 60.0)
        alpha = fit_nb2_alpha(y, mu_glm)
        out["nb2"][grp] = dict(scaler=scaler, beta=beta, alpha=alpha)
        th = fit_resid_logit(X, ybin, mlog, l2=5.0)
        out["resid"][grp] = dict(scaler=scaler, theta=th)
        hfit = fit_hgb(tr, feats_c, mlog)
        out["hgb"][grp] = hfit
    return out


def predict_all_models(fit, df, market_col="market_p_close"):
    mu_base = compute_mu_base(df, fit["league_mean"])
    mlog = logit(pd.to_numeric(df[market_col], errors="coerce").to_numpy(float))
    tmp = df.copy()
    out = {}
    for grp, feats in fit["feats"].items():
        nb = fit["nb2"][grp]
        X = apply_feature_scaler(df, feats, nb["scaler"])
        mu = np.clip(np.exp(np.log(mu_base) + X @ nb["beta"]), 0.02, 60.0)
        out[f"p_NB2_{grp}"] = nb2_sf(df["N"].to_numpy(float), mu, nb["alpha"])
        rs = fit["resid"][grp]
        Xr = apply_feature_scaler(df, feats, rs["scaler"])
        out[f"p_ResidLogit_{grp}"] = predict_resid_logit(Xr, mlog, rs["theta"])
        out[f"p_HGB_{grp}"] = predict_hgb(fit["hgb"][grp], tmp, feats, mlog)
    return out


def loss_vals(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def add_delta_test(part, family, kind, fold, model, metric, band, baseline,
                   delta, clusters, extra=None):
    delta = np.asarray(delta, float)
    if len(delta) < MIN_CELL_N:
        return
    for cl_name, cl_vec in clusters:
        bd = boot_delta(delta, cl_vec, seed=next_seed())
        rec = dict(
            id=f"{part}|{fold}|{model}|{metric}|{band}|{baseline}|{cl_name}",
            part=part, family=family, kind=kind, stat=STAT, fold=fold, model=model,
            metric=metric, band=band, baseline=baseline, cluster=cl_name,
            n=int(len(delta)), delta=float(np.mean(delta)), ci=bd["ci"],
            p_value=bd["p_two"], p_improve=bd["p_improve"], n_clusters=bd["n_clusters"],
            status="ok")
        if extra:
            rec.update(extra)
        TESTS.append(rec)


def build_hist_panel(fs, feats):
    main, main_audit = load_consensus_main_panel(fs)
    odds = load_odds_alt_consensus()
    alt = load_odds_hist_panel(fs, odds)
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g]) if c != "min"]
    keep = ["gid", "pid"] + [c for c in allf if c in feats.columns]
    ff = feats[list(dict.fromkeys(keep))].drop_duplicates(["gid", "pid"]).copy()
    panels = {}
    for name, m in [("main_consensus", main), ("odds_hist_alt", alt)]:
        mm = m.merge(ff, on=["gid", "pid"], how="left", suffixes=("", "_f"))
        mm["gid"] = mm["gid"].astype(str)
        mm["pid"] = mm["pid"].astype(str)
        mm["date_et"] = mm["date_et"].astype(str) if "date_et" in mm.columns else mm["date"].astype(str)
        mm["date_str"] = mm["date_et"].astype(str)
        panels[name] = mm
        log(f"hist panel {name}: rows={len(mm):,} seasons={mm.groupby('season_label').size().to_dict()} "
            f"feat_cov={float(mm['ast_10'].notna().mean()):.3f} band35_70={int(mm['band35_70'].sum()):,}")
    return panels, dict(main_audit=main_audit, odds_audit=odds["audit"])


def run_hist_eval(panels):
    log("=== Historical OOS evaluation F1/F2 (AST real-vig panels, vs B1_market_close) ===")
    summaries = []
    allf = list(dict.fromkeys([c for g in FEAT_GROUPS.values() for c in g]))
    for pname, panel in panels.items():
        for fold in FOLDS:
            tr = panel[panel["season_label"].isin(fold["train"])].copy()
            te = panel[panel["season_label"] == fold["test"]].copy()
            tr = tr[tr["actual"].notna() & tr["y_yes"].notna()].copy()
            te = te[te["actual"].notna() & te["y_yes"].notna()].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
            fit = fit_all_models(tr)
            preds = predict_all_models(fit, te, market_col="market_p_close")
            for k, v in preds.items():
                te[k] = v
            y = te["y_yes"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date_str"].astype(str).to_numpy()
            mkt = te["market_p_close"].to_numpy(float)
            bands = {"all": np.ones(len(te), dtype=bool),
                     "band35_70": ((mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9))}
            for model_name in PRIMARY_MODELS:
                for grp in ALL_GRPS:
                    pcol = f"p_{model_name}_{grp}"
                    if pcol not in te.columns:
                        continue
                    p_mod = te[pcol].to_numpy(float)
                    model = f"{model_name}_{grp}"
                    for band, mask in bands.items():
                        if int(mask.sum()) < MIN_CELL_N:
                            continue
                        cls = [("gid", gid[mask]), ("date", date[mask])]
                        for metric in ["brier", "logloss"]:
                            delta = (loss_vals(p_mod[mask], y[mask], metric)
                                     - loss_vals(mkt[mask], y[mask], metric))
                            add_delta_test("hist", f"hist_{metric}", "score", fold["name"],
                                           model, metric, band, "B1_market_close", delta, cls,
                                           extra=dict(n_dates=int(len(set(date[mask]))),
                                                      n_games=int(len(set(gid[mask]))),
                                                      panel=pname))
            m35 = bands["band35_70"]
            summ = dict(panel=pname, fold=fold["name"], n_train=int(len(tr)), n_test=int(len(te)),
                        n_gid_overlap=int(overlap), n_band35_70=int(m35.sum()),
                        n_games_test=int(te["gid"].nunique()),
                        hit_rate_test=float(y.mean()), market_mean=float(mkt.mean()),
                        market_brier=float(np.mean((mkt - y) ** 2)),
                        market_logloss=float(np.mean(loss_vals(mkt, y, "logloss"))))
            for model_name in PRIMARY_MODELS:
                pcol = f"p_{model_name}_full"
                if pcol in te.columns:
                    pm = te[pcol].to_numpy(float)
                    summ[f"brier_{model_name}_full"] = float(np.mean((pm - y) ** 2))
                    summ[f"logloss_{model_name}_full"] = float(np.mean(loss_vals(pm, y, "logloss")))
                    summ[f"brier_{model_name}_full_band35_70"] = float(np.mean((pm[m35] - y[m35]) ** 2)) if m35.sum() else None
                    summ[f"brier_market_band35_70"] = float(np.mean((mkt[m35] - y[m35]) ** 2)) if m35.sum() else None
            summaries.append(summ)
            log(f"  {pname} {fold['name']}: train={len(tr):,} test={len(te):,} "
                f"band35_70={int(m35.sum()):,} gid_overlap={overlap} "
                f"mkt_brier={summ['market_brier']:.4f} Resid={summ.get('brier_ResidLogit_full', float('nan')):.4f} "
                f"HGB={summ.get('brier_HGB_full', float('nan')):.4f} "
                f"NB2={summ.get('brier_NB2_full', float('nan')):.4f}")
            # univariate creative WF scan (single feature residual over market)
            uni_feats = [c for c in FEAT_SETS["cold"] + FEAT_SETS["creative"] if c in te.columns]
            cls_all = [("gid", gid), ("date", date)] if len(te) >= MIN_CELL_N else []
            for f in uni_feats:
                ok = te[f].notna().to_numpy()
                if ok.sum() < MIN_CELL_N or int(ok.sum()) < 100:
                    continue
                try:
                    scaler = fit_feature_scaler(tr, [f])
                    Xtr = apply_feature_scaler(tr, [f], scaler)
                    th = fit_resid_logit(Xtr, tr["y_yes"].to_numpy(float),
                                         np.asarray(logit(tr["market_p_close"]), float), l2=5.0)
                    Xte = apply_feature_scaler(te.loc[ok], [f], scaler)
                    p_uni = predict_resid_logit(
                        Xte, np.asarray(logit(te.loc[ok, "market_p_close"]), float), th)
                    yk = y[ok]
                    mk = mkt[ok]
                    for metric in ["brier", "logloss"]:
                        delta = loss_vals(p_uni, yk, metric) - loss_vals(mk, yk, metric)
                        add_delta_test("hist", f"hist_uni_{metric}", "uni", fold["name"],
                                       f"Uni_{f}", metric, "all", "B1_market_close", delta,
                                       [("gid", gid[ok]), ("date", date[ok])],
                                       extra=dict(panel=pname, feature=f))
                except Exception as e:
                    log(f"    univariate {f} warning: {e}")
    return summaries


def run_pbp_aux(panels):
    log("=== PBP aux chronological split (2025-26 H1 -> H2) ===")
    out_sums = []
    final_pbp = {}
    allf = list(dict.fromkeys(FEAT_GROUPS["full"]))
    frames = []
    for pname, panel in panels.items():
        z = panel[(panel["season_label"] == "2025-26") & panel["pbp_ast3_share_10"].notna()].copy()
        if len(z):
            frames.append(z)
    if not frames:
        log("  PBP aux skipped: no rows with PBP features")
        return out_sums, final_pbp
    s = pd.concat(frames, ignore_index=True)
    s = s[s["actual"].notna() & s["y_yes"].notna()].copy()
    if len(s) < 300:
        log(f"  PBP aux skipped: rows={len(s)}")
        return out_sums, final_pbp
    feats = allf + PBP_FEATS
    tr = s[s["date_str"] <= "2026-01-15"].copy()
    te = s[s["date_str"] > "2026-01-15"].copy()
    if len(tr) >= 100 and len(te) >= 50:
        scaler = fit_feature_scaler(tr, feats)
        Xtr = apply_feature_scaler(tr, feats, scaler)
        th = fit_resid_logit(Xtr, tr["y_yes"].to_numpy(float),
                             np.asarray(logit(tr["market_p_close"]), float), l2=5.0)
        Xte = apply_feature_scaler(te, feats, scaler)
        p = predict_resid_logit(Xte, np.asarray(logit(te["market_p_close"]), float), th)
        te["p_PBP_ResidLogit"] = p
        y = te["y_yes"].to_numpy(float)
        mkt = te["market_p_close"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy(); date = te["date_str"].astype(str).to_numpy()
        for band, mask in [("all", np.ones(len(te), bool)),
                           ("band35_70", (mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9))]:
            if int(mask.sum()) < MIN_CELL_N:
                continue
            cls = [("gid", gid[mask]), ("date", date[mask])]
            for metric in ["brier", "logloss"]:
                delta = loss_vals(p[mask], y[mask], metric) - loss_vals(mkt[mask], y[mask], metric)
                add_delta_test("hist", f"pbp_aux_{metric}", "score", "PBP25H2",
                               "PBP_ResidLogit", metric, band, "B1_market_close", delta, cls,
                               extra=dict(panel="pbp_2025_26"))
        m35 = (mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)
        out_sums.append(dict(n_train=int(len(tr)), n_test=int(len(te)),
                             n_test_band35_70=int(m35.sum()),
                             brier_market=float(np.mean((mkt - y) ** 2)),
                             brier_pbp=float(np.mean((p - y) ** 2)),
                             brier_market_band35_70=float(np.mean((mkt[m35] - y[m35]) ** 2)) if m35.sum() else None,
                             brier_pbp_band35_70=float(np.mean((p[m35] - y[m35]) ** 2)) if m35.sum() else None))
        log(f"  PBP aux train={len(tr):,} test={len(te):,} brier mkt={out_sums[-1]['brier_market']:.4f} "
            f"pbp={out_sums[-1]['brier_pbp']:.4f}")
    scaler_f = fit_feature_scaler(s, feats)
    Xf = apply_feature_scaler(s, feats, scaler_f)
    th_f = fit_resid_logit(Xf, s["y_yes"].to_numpy(float),
                           np.asarray(logit(s["market_p_close"]), float), l2=5.0)
    final_pbp = dict(feats=feats, scaler=scaler_f, theta=th_f,
                     n_train=int(len(s)), date_max=str(s["date_str"].max()))
    return out_sums, final_pbp


# ---------------------------------------------------------------------------
# F3 feature merge, model scoring, real-ask taker arms
# ---------------------------------------------------------------------------
def build_f3_features(legs, feats):
    log("merging F3 legs with 2026-27 causal features (gid=game_id + normalized name, ET) ...")
    f26 = feats[feats["season_label"] == "2026-27"].copy()
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g] + PBP_FEATS) if c != "min"]
    keep = ["gid", "nk", "pid", "date_et", "team", "opp", "posg", "dnp", "min", "played"] + \
           [c for c in allf if c in f26.columns]
    keep = list(dict.fromkeys(keep))
    f26 = f26[keep].copy()
    f26["gid"] = f26["gid"].astype(str)
    legs = legs.copy()
    legs["game_id"] = legs["game_id"].astype(str)
    m = legs.merge(f26, left_on=["game_id", "nk"], right_on=["gid", "nk"], how="left",
                   suffixes=("", "_box"))
    if "gid_box" in m.columns:
        m["box_gid"] = m["gid_box"]
        m = m.drop(columns=["gid_box"])
    else:
        m["box_gid"] = m["gid"]
    m["feat_match"] = np.where(m["pid"].notna(), "gid_name", "unmatched")
    # fallback 1: same normalized name + team + ET date
    um = m["pid"].isna()
    if um.any():
        f26b = f26.drop_duplicates(["nk", "team", "date_et"]).rename(columns={"team": "team_box"})
        fb = m.loc[um, ["nk", "team", "sd"]].merge(
            f26b, left_on=["nk", "team", "sd"], right_on=["nk", "team_box", "date_et"], how="left")
        cols_fb = [c for c in f26b.columns if c not in ("nk", "team_box", "date_et")]
        m_idx = m.index[um]
        for c in cols_fb:
            if c not in m.columns:
                m[c] = np.nan
            m.loc[m_idx, c] = fb[c].to_numpy()
        filled = m.loc[m_idx, "pid"].notna()
        m.loc[m_idx[filled.to_numpy()], "feat_match"] = "name_team_date"
    # fallback 2: latest prior date <= sd for same name
    um = m["pid"].isna()
    if um.any():
        f26s = f26.sort_values("date_et")
        for idx in m.index[um]:
            nm = m.at[idx, "nk"]; sd = str(m.at[idx, "sd"])
            z = f26s[(f26s["nk"] == nm) & (f26s["date_et"] <= sd)]
            if len(z):
                zr = z.iloc[-1]
                for c in f26.columns:
                    if c not in ("nk", "gid") and c in zr.index:
                        if c not in m.columns:
                            m[c] = np.nan
                        m.at[idx, c] = zr[c]
                m.at[idx, "feat_match"] = "prior_snapshot"
    m["box_dnp"] = pd.to_numeric(m.get("dnp"), errors="coerce")
    m["box_min"] = pd.to_numeric(m.get("min"), errors="coerce")
    n_total = len(m)
    dnp_mask = (m["box_dnp"] == 1) | (m["box_min"] <= 0)
    unmatched = m["pid"].isna() | (m["feat_match"] == "prior_snapshot")
    m = m[~(dnp_mask | unmatched)].copy()
    m["n_excluded_dnp_unmatched"] = int(n_total - len(m))
    log(f"F3 legs total={n_total:,} kept_played={len(m):,} excluded_dnp_unmatched={n_total-len(m):,} "
        f"dates={m['sd'].nunique()} by_match={m['feat_match'].value_counts().to_dict()}")
    return m.reset_index(drop=True)


def run_f3_scores(f3_all, pbp_final):
    log("=== F3 real-Kalshi score tests (vs real mid_yes, Brier/logloss) ===")
    summaries = []
    z = f3_all.get(STAT)
    if z is None or not len(z):
        return summaries
    y = z["y_yes"].to_numpy(float)
    mid = z["mid_yes"].to_numpy(float)
    gid = z["gid"].astype(str).to_numpy()
    date = z["sd"].astype(str).to_numpy()
    ya = z["ya"].to_numpy(float)
    bands = {"all_f3": np.ones(len(z), dtype=bool),
             "band35_70": ((ya >= 0.35 - 1e-9) & (ya <= 0.70 + 1e-9))}
    models = []
    for mn in PRIMARY_MODELS:
        for grp in ALL_GRPS:
            models.append((f"{mn}_{grp}", f"p_{mn}_{grp}"))
    if "p_PBP_ResidLogit" in z.columns:
        models.append(("PBP_ResidLogit", "p_PBP_ResidLogit"))
    for label, pcol in models:
        if pcol not in z.columns:
            continue
        p = z[pcol].to_numpy(float)
        for band, mask in bands.items():
            if int(mask.sum()) < MIN_CELL_N:
                continue
            cls = [("gid", gid[mask]), ("date", date[mask])]
            for metric in ["brier", "logloss"]:
                delta = loss_vals(p[mask], y[mask], metric) - loss_vals(mid[mask], y[mask], metric)
                add_delta_test("F3", f"f3_{metric}", "score", "F3", label, metric,
                               band, "B1_market_real_mid", delta, cls,
                               extra=dict(n_dates=int(len(set(date[mask]))),
                                          n_games=int(len(set(gid[mask]))), panel="f3_kalshi"))
    m35 = bands["band35_70"]
    summ = dict(stat=STAT, n_legs=int(len(z)), n_games=int(z["gid"].nunique()),
                n_dates=int(z["sd"].nunique()), n_band35_70=int(m35.sum()),
                hit_rate=float(y.mean()), mean_mid=float(mid.mean()), mean_ask_yes=float(ya.mean()),
                brier_mid=float(np.mean((mid - y) ** 2)),
                logloss_mid=float(np.mean(loss_vals(mid, y, "logloss"))),
                brier_mid_band35_70=float(np.mean((mid[m35] - y[m35]) ** 2)) if m35.sum() else None,
                logloss_mid_band35_70=float(np.mean(loss_vals(mid[m35], y[m35], "logloss"))) if m35.sum() else None)
    for mn in PRIMARY_MODELS:
        pc = f"p_{mn}_full"
        if pc in z.columns:
            p = z[pc].to_numpy(float)
            summ[f"brier_{mn}_full"] = float(np.mean((p - y) ** 2))
            summ[f"logloss_{mn}_full"] = float(np.mean(loss_vals(p, y, "logloss")))
            summ[f"brier_{mn}_full_band35_70"] = float(np.mean((p[m35] - y[m35]) ** 2)) if m35.sum() else None
            summ[f"logloss_{mn}_full_band35_70"] = float(np.mean(loss_vals(p[m35], y[m35], "logloss"))) if m35.sum() else None
    if "p_PBP_ResidLogit" in z.columns:
        p = z["p_PBP_ResidLogit"].to_numpy(float)
        summ["brier_PBP_ResidLogit"] = float(np.mean((p - y) ** 2))
        summ["brier_PBP_ResidLogit_band35_70"] = float(np.mean((p[m35] - y[m35]) ** 2)) if m35.sum() else None
    summaries.append(summ)
    log(f"  F3 AST: legs={len(z):,} dates={summ['n_dates']} band35_70={int(m35.sum()):,} "
        f"brier mid={summ['brier_mid']:.4f} Resid={summ.get('brier_ResidLogit_full', float('nan')):.4f} "
        f"HGB={summ.get('brier_HGB_full', float('nan')):.4f} "
        f"NB2={summ.get('brier_NB2_full', float('nan')):.4f}")
    return summaries


def _trade_cols(sub, price_arr, won_arr, model_p_arr):
    keep = ["ticker", "gid", "sd", "series", "stat", "N", "line", "mid_yes", "ya", "nb", "na", "result"]
    out = sub[[c for c in keep if c in sub.columns]].copy()
    out["side"] = "yes"
    out["price"] = np.asarray(price_arr, float)
    out["won"] = np.asarray(won_arr, bool)
    out["model_p"] = np.asarray(model_p_arr, float)
    out = out[(out["price"] > 0) & (out["price"] < 1) & out["price"].notna()].copy()
    return out.reset_index(drop=True)


def build_taker_arms(f3_all):
    log("=== building F3 real-ask YES taker arms (AST 35-70c band, exact ceil fee) ===")
    z = f3_all.get(STAT)
    if z is None or not len(z):
        return []
    all_legs = z.copy()
    all_legs["ya"] = pd.to_numeric(all_legs["ya"], errors="coerce")
    all_legs["mid_yes"] = pd.to_numeric(all_legs["mid_yes"], errors="coerce")
    all_legs["fee_yes"] = kalshi_fee(all_legs["ya"].to_numpy(float), TAKER)
    all_legs["band35_70"] = ((all_legs["ya"] >= 0.35 - 1e-9) &
                             (all_legs["ya"] <= 0.70 + 1e-9)).astype(int)
    arms = []
    # pure YES arms
    for bname, lo, hi in [("35_70", 0.35, 0.70), ("35_50", 0.35, 0.50), ("50_70", 0.50, 0.70)]:
        mk = (all_legs["ya"] >= lo - 1e-9) & (all_legs["ya"] <= hi + 1e-9)
        if int(mk.sum()) < MIN_CELL_N:
            continue
        sub = all_legs.loc[mk].copy()
        tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                         (sub["result"] == "yes").to_numpy(bool),
                         pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float))
        arms.append(dict(label=f"pure_yes_{bname}_KXNBAAST", trades=tr, stat=STAT,
                         series="KXNBAAST", model="pure", kind=f"pure_yes_{bname}"))
    # cold-teammate filter pure YES arms
    cold10 = pd.to_numeric(all_legs.get("tm3p_cold_10"), errors="coerce").fillna(0.0).to_numpy(float)
    dip10 = pd.to_numeric(all_legs.get("ast_dip_10"), errors="coerce").fillna(0.0).to_numpy(float)
    lost_ast = pd.to_numeric(all_legs.get("cold_ast_lost_10"), errors="coerce").fillna(0.0).to_numpy(float)
    cold_filters = {
        "cold_any": cold10 >= 0.015,
        "cold2pp": cold10 >= 0.02,
        "cold_dip": (cold10 >= 0.015) & (dip10 > 0),
        "cold_lostast05": lost_ast >= 0.05,
        "dip10_pos": dip10 > 0.2,
        "reversion_score": (lost_ast + dip10) >= 0.25,
    }
    for fname, fmask in cold_filters.items():
        mk = (all_legs["band35_70"].to_numpy(int) == 1) & np.asarray(fmask, dtype=bool)
        if int(mk.sum()) < MIN_CELL_N:
            continue
        sub = all_legs.loc[mk].copy()
        tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                         (sub["result"] == "yes").to_numpy(bool),
                         pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float))
        arms.append(dict(label=f"pure_yes_35_70_{fname}", trades=tr, stat=STAT,
                         series="KXNBAAST", model="pure_filter", kind=f"filter_{fname}"))
    # model edge arms on 35-70c YES
    mod_specs = [("ResidLogit", "full", "p_ResidLogit_full"),
                 ("HGB", "full", "p_HGB_full"),
                 ("NB2", "full", "p_NB2_full"),
                 ("PBP", "aux", "p_PBP_ResidLogit")]
    for model, grp, pcol in mod_specs:
        if pcol not in all_legs.columns:
            continue
        p = pd.to_numeric(all_legs[pcol], errors="coerce").to_numpy(float)
        ya = all_legs["ya"].to_numpy(float)
        fee = kalshi_fee(ya, TAKER)
        for thr in [0.02, 0.05]:
            mk = (all_legs["band35_70"].to_numpy(int) == 1) & (p - ya - fee > thr)
            if int(mk.sum()) < MIN_CELL_N:
                continue
            sub = all_legs.loc[mk].copy()
            tr = _trade_cols(sub, ya[mk], (sub["result"] == "yes").to_numpy(bool), p[mk])
            arms.append(dict(label=f"{model}_{grp}_edge{int(thr*100)}_KXNBAAST", trades=tr,
                             stat=STAT, series="KXNBAAST", model=f"{model}_{grp}",
                             kind=f"edge{int(thr*100)}"))
        # cold-teammate + model edge arm
        for fname, fmask in [("cold_dip", (cold10 >= 0.015) & (dip10 > 0)),
                             ("cold_any", cold10 >= 0.015)]:
            mk = (all_legs["band35_70"].to_numpy(int) == 1) & (p - ya - fee > 0.02) & fmask
            if int(mk.sum()) < MIN_CELL_N:
                continue
            sub = all_legs.loc[mk].copy()
            tr = _trade_cols(sub, ya[mk], (sub["result"] == "yes").to_numpy(bool), p[mk])
            arms.append(dict(label=f"{model}_{grp}_edge2_{fname}_KXNBAAST", trades=tr,
                             stat=STAT, series="KXNBAAST", model=f"{model}_{grp}",
                             kind=f"edge2_{fname}"))
    log(f"  taker arms={len(arms)} total_trades={sum(len(a['trades']) for a in arms):,}")
    return arms


def add_taker_tests(tr, label, stat, series, family="f3_roi"):
    if tr is None or len(tr) < MIN_CELL_N:
        return []
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    out = []
    for cl_name, cl_col in [("gid", "gid"), ("date", "sd")]:
        br = boot_roi(profit, cost, tr[cl_col].astype(str).to_numpy(), seed=next_seed())
        rec = dict(id=f"ROI|{label}|{cl_name}", part="F3", kind="roi", family=family,
                   arm=label, stat=stat, series=series, fold="F3", liquidity="taker",
                   cluster=cl_name, side="yes", n=int(len(tr)),
                   n_games=int(tr["gid"].nunique()), n_dates=int(tr["sd"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()), ci=br["ci"], p_value=br["p_two"],
                   p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                   profit_sum=float(profit.sum()), cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (maker_fill_simulator + shadow_sim.parquet)
# ---------------------------------------------------------------------------
def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    tt = trades.copy()
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
             "L_1c", "fill_1c", "ask", "hit"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                            "ask": "_sh_ask", "hit": "_sh_hit"})
    m = tt.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = pd.to_numeric(m["_sh_hit"], errors="coerce").fillna(0).astype(float)
    m["ask"] = pd.to_numeric(m["_sh_ask"], errors="coerce").astype(float)
    return m.reset_index(drop=True)


def run_maker_sim(arms):
    log("=== maker fill-conditional sim (maker_fill_simulator + shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        log("  shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[], n_as_tests=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], n_as_tests=0, shadow_dates=[])
    base_pool = sh[sh["series"].isin(PROP_SERIES)
                   & (sh["ask"] >= 0.35 - 1e-9) & (sh["ask"] <= 0.90 + 1e-9)].copy()
    base_by = {"ALL": base_pool, "KXNBAAST": base_pool[base_pool["series"] == "KXNBAAST"].copy()}
    arms_out = []
    n_as = 0
    for arm in arms:
        label = arm["label"]
        tr = arm["trades"]
        m = merge_maker_trades(tr, sh)
        row = dict(label=label, model=arm["model"], kind=arm["kind"], series=arm["series"],
                   stat=arm.get("stat"), n_trades=int(len(tr)),
                   n_matched=int(len(m)) if m is not None else 0,
                   n_dates=int(m["slate_date"].nunique()) if m is not None and len(m) else 0,
                   n_games=int(m["gid"].nunique()) if m is not None and len(m) else 0)
        if m is None or len(m) < MIN_CELL_N:
            arms_out.append(row); continue
        for tag, (Lcol, Fcol) in [("bid", ("L_bid", "fill_bid")), ("bid1c", ("L_1c", "fill_1c"))]:
            st = ms.cell_stats(m, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name, key in [("gid", "ci_gid"), ("date", "ci_date")]:
                bg = st.get(key, {}) or {}
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{label}|{tag}|{cl_name}", part="F3", kind="maker",
                           family="f3_maker", arm=label, model=arm["model"],
                           kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                           fold="F3", liquidity="maker", variant=tag, cluster=cl_name,
                           n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0), n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                           roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                           ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                           n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
            row[f"fill_{tag}"] = pt.get("n_fill")
            row[f"fill_rate_{tag}"] = pt.get("fill_rate")
            row[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            row[f"y_fill_{tag}"] = pt.get("y_fill")
            row[f"y_all_{tag}"] = pt.get("y_all")
            row[f"as_{tag}"] = pt.get("adverse_vs_all")
            base = base_by.get(arm["series"], base_by["ALL"])
            if base is not None and len(base) >= 50 and len(m) >= MIN_CELL_N:
                for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                    bd = boot_as_diff(m, base, Fcol, ccol, seed=next_seed())
                    if bd.get("point") is None:
                        continue
                    rec = dict(id=f"AS|{label}|{tag}|{cl_name}", part="F3", kind="as",
                               family="as_reduction", arm=label, model=arm["model"],
                               kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                               fold="F3", cluster=cl_name, variant=tag, n=int(len(m)),
                               delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                               arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                               n_clusters=bd.get("n_clusters"), status="ok")
                    TESTS.append(rec); n_as += 1
        arms_out.append(row)
    log(f"  maker arms matched={sum(1 for a in arms_out if a['n_matched']>=MIN_CELL_N)}/{len(arms_out)} "
        f"as_tests={n_as} shadow_dates={len(sh['slate_date'].astype(str).unique())}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=int(sum(1 for a in arms_out if a["n_matched"] >= MIN_CELL_N)),
                n_as_tests=int(n_as),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


# ---------------------------------------------------------------------------
# Multiplicity, gates, frozen evaluator, outputs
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
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates(f3_cov, maker_info):
    def sig(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline", "").startswith("B1") and sig(t)]
    key = lambda t: (t.get("panel"), t.get("model"), t.get("metric"), t.get("band"), t.get("cluster"))
    f1 = {key(t): t for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t): t for t in hist_pass if t.get("fold") == "F2"}
    matched_keys = sorted(set(f1) & set(f2))
    matched_market = [k for k in matched_keys if k[1] and k[1].startswith(("NB2", "ResidLogit", "HGB"))]

    f3_score_pass = [t for t in TESTS if t.get("part") == "F3" and t.get("kind") == "score"
                     and t.get("baseline") == "B1_market_real_mid" and sig(t)]
    f3_score_keys = sorted({(t.get("model"), t.get("metric"), t.get("band"), t.get("cluster"))
                            for t in f3_score_pass})

    pbp_pass = [t for t in TESTS if t.get("family", "").startswith("pbp_aux_") and sig(t)]
    pbp_examples = [list(key(t)) for t in pbp_pass[:20]]

    as_groups = {}
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t.get("cluster")] = t
    as_pass_both = [b for b, d in as_groups.items() if sig(d.get("gid", {})) and sig(d.get("date", {}))]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []; roi_pass_gid_only = []; roi_pass_taker_15d = []
    for base, d in roi_groups.items():
        g = d.get("gid"); dt = d.get("date")
        def ok(t):
            if t is None:
                return False
            v = t.get("roi"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n") or 0) >= MIN_CELL_N)
        if ok(g) and ok(dt):
            roi_pass_both.append(base)
            if (dt.get("n_dates", 0) or 0) >= 15:
                roi_pass_taker_15d.append(base)
        if ok(g):
            roi_pass_gid_only.append(base)

    mk_groups = {}
    for t in TESTS:
        if t.get("kind") == "maker" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            mk_groups.setdefault(base, {})[t.get("cluster")] = t
    maker_pass_both = []
    for base, d in mk_groups.items():
        g = d.get("gid"); dt = d.get("date")
        def okm(t):
            if t is None:
                return False
            v = t.get("roi_fill"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)
        if okm(g) and okm(dt):
            maker_pass_both.append(base)

    hist_matched = bool(matched_keys)
    f3_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    f3_kalshi_mid_pass = bool(f3_score_pass)
    shadow_dates = maker_info.get("shadow_dates", []) if isinstance(maker_info, dict) else []
    maker_15d = bool(maker_pass_both) and len(shadow_dates) >= 15
    EDGE = bool(f3_gate and hist_matched and f3_kalshi_mid_pass
                and (bool(roi_pass_taker_15d) or maker_15d))
    DEPLOYABLE_FIX = bool(hist_matched and (f3_kalshi_mid_pass or bool(as_pass_both)))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1), hist_pass_F2=bool(f2),
        hist_pass_matched=hist_matched,
        hist_pass_matched_market=bool(matched_market),
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(k) for k in matched_keys[:40]],
        f3_kalshi_mid_score_pass=f3_kalshi_mid_pass,
        n_f3_kalshi_mid_pass_tests=len(f3_score_pass),
        f3_kalshi_mid_pass_keys=[list(k) for k in f3_score_keys[:40]],
        pbp_aux_pass=bool(pbp_pass), n_pbp_aux_pass_tests=len(pbp_pass),
        pbp_aux_examples=pbp_examples[:15],
        adverse_sel_reduction_pass=bool(as_pass_both), n_as_pass=len(as_pass_both),
        as_pass_examples=as_pass_both[:12],
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        n_f3_roi_pass_taker_15d=len(roi_pass_taker_15d),
        f3_roi_pass_taker_15d=bool(roi_pass_taker_15d),
        roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        f3_roi_pass_maker=bool(maker_pass_both),
        n_f3_roi_pass_maker=len(maker_pass_both),
        maker_pass_examples=maker_pass_both[:12],
        shadow_n_dates=len(shadow_dates),
        maker_min_fill=20,
        f3_full_coverage_gate=f3_gate,
        historical_kalshi_mid_available=False,
        note=("EDGE = full F3 coverage gate AND matched F1&F2 OOS Brier/logloss improvement vs "
              "B1_market_close (clustered CI, BH q<=0.05) AND F3 Kalshi-mid score pass AND positive "
              "net-of-fee real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 or fill-conditional "
              "maker ROI with >=15 shadow ET dates (both gid and ET-date cluster CIs >0, BH q<=0.05). "
              "DEPLOYABLE_FIX = matched F1&F2 pass AND (F3 Kalshi-mid score pass OR fill-conditional "
              "|Delta_AS| reduction pass). Historical Kalshi mid unavailable (book panel only); "
              "F1/F2 use B1_market_close real-vig consensus and F3 uses real Kalshi mid_yes."))


def _scrub_tmp_paths(o):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in ("preds_path", "preds", "claimed", "out_path", "out"):
                out[k] = "deleted_temp_file"
            else:
                out[k] = _scrub_tmp_paths(v)
        return out
    if isinstance(o, list):
        return [_scrub_tmp_paths(v) for v in o]
    if isinstance(o, str) and ("tmp_preds" in o or "tmp_claimed" in o or "tmp_eval" in o):
        return "deleted_temp_file"
    return o


def run_frozen_eval(f3_all, pbp_final):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": ["2023-24"], "test_seasons_F1": ["2024-25"],
        "train_seasons_F2": ["2023-24", "2024-25"], "test_seasons_F2": ["2025-26"],
        "f3": "Dec-2026 real Kalshi NBA AST 35-70c YES asks; ET slate dates; Nov 28-29 excluded; DNP excluded",
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi yes ask (F3); p_model = FBQ-597 causal feature model P(YES)"})
    variants = {}
    z = f3_all.get(STAT)
    if z is not None and len(z):
        b = z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy()
        if len(b) >= 50:
            for var, pcol in [("F3_AST_35_70_ResidLogit_full_YES", "p_ResidLogit_full"),
                              ("F3_AST_35_70_HGB_full_YES", "p_HGB_full"),
                              ("F3_AST_35_70_PBP_ResidLogit_YES", "p_PBP_ResidLogit")]:
                if pcol in b.columns:
                    variants[var] = (b.copy(), pcol)
    blind_summary = None
    for var, (zz, pcol) in variants.items():
        try:
            if len(zz) < 50:
                continue
            pdf = pd.DataFrame({
                "date": zz["sd"].astype(str).to_numpy(),
                "outcome": zz["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(zz["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(zz[pcol], errors="coerce").to_numpy(float),
                "gid": zz["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq597_cold_teammate_ast_reversion", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = _scrub_tmp_paths(json.load(open(outj)))
                except Exception:
                    fsum["variants"][var] = {"error": "json_read_failed"}
            else:
                fsum["variants"][var] = {"error": (r.stderr or r.stdout)[-600:]}
            for pth in (outj, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    try:
        best_var = None; best_n = -1
        for var, (zz, pcol) in variants.items():
            if len(zz) > best_n:
                best_n = len(zz); best_var = var
        if best_var is not None and best_n >= 50:
            zz, pcol = variants[best_var]
            pdf = pd.DataFrame({
                "date": zz["sd"].astype(str).to_numpy(),
                "outcome": zz["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(zz["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(zz[pcol], errors="coerce").to_numpy(float),
                "gid": zz["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            tag = re.sub(r"[^A-Za-z0-9_]", "_", best_var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            pdf.to_csv(tmp_csv, index=False)
            claimed = dict(n=int(len(pdf)),
                           brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                           log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                             + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                           roi_post_fee=None)
            fv = fsum["variants"].get(best_var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("log_loss") is not None:
                    claimed["log_loss"] = float(mm["log_loss"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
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
            blind_summary = _scrub_tmp_paths(blind_summary)
            blind_summary["variant"] = best_var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def fnum(v, nd=4):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{x:.{nd}f}"


def fpct(v, nd=2):
    if v is None:
        return "NA"
    try:
        x = float(v)
    except Exception:
        return str(v)
    if not math.isfinite(x):
        return "NA"
    return f"{100.0*x:.{nd}f}%"


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]
    roi = result["roi_summary"]
    return [
        f"1. **FBQ-597 NBA cold-teammate-3PT AST reversion (35-70c YES): verdict={result['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 full coverage gate={g['f3_full_coverage_gate']}; "
        f"tests={m['n_tests']}, BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 vs B1_market_close (real-vig consensus_main + odds_hist multi-book >=2):** "
        f"matched pass={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}); "
        f"hist pass tests={g['n_hist_pass_tests']}; PBP aux pass={g['pbp_aux_pass']} ({g['n_pbp_aux_pass_tests']} tests); "
        f"historical Kalshi mid available=False.",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate dates, spread<=0.05, exact ceil taker fee, DNP out):** "
        f"full coverage legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']}; "
        f"settled NBA AST legs={roi['total_target_legs']:,} over {roi['target_dates']} ET dates; "
        f"taker arms={roi['n_taker_arms']}; F3 Kalshi-mid score pass={g['f3_kalshi_mid_score_pass']} "
        f"({g['n_f3_kalshi_mid_pass_tests']} tests); ROI both-cluster pass={g['f3_roi_pass_both']} "
        f"(15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); maker pass={g['f3_roi_pass_maker']}.",
        f"4. **Maker/AS:** maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
        f"(matched arms={roi['maker_matched_arms']}, shadow dates={roi['shadow_n_dates']}); "
        f"|Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
        f"5. **Artifacts/guardrails:** Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this append; "
        f"zero translated_main_fair/synthetic rows; read-only odds_hist ?mode=ro; ET slate_date joins; "
        f"full 15+ date/23k+ leg F3; frozen_evaluator+blind_recompute run with temp preds deleted; no live/API/bets/git push. "
        f"Next: {result['next_hypothesis'][:200]}",
    ]


def save_outputs(result):
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-597: NBA Hidden Box-Score Luck — Playmakers with Cold Teammate 3PT% (L5-L10) -> AST YES Reversion (35-70c)")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    L.append(f"- **Gates detail:** hist matched={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; "
             f"market baseline specs={len(g['matched_hist_specs'])}); F3 Kalshi-mid score pass={g['f3_kalshi_mid_score_pass']} "
             f"({g['n_f3_kalshi_mid_pass_tests']} tests); PBP aux pass={g['pbp_aux_pass']} ({g['n_pbp_aux_pass_tests']}); "
             f"F3 taker both-cluster pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
             f"maker pass={g['f3_roi_pass_maker']} ({g['n_f3_roi_pass_maker']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']})")
    L.append(f"- **Multiplicity:** tests={m['n_tests']} (with p={m['n_with_p']}); BH<=0.05={m['n_bh_0_05']}; Holm<=0.05={m['n_holm_0_05']}; family BH<=0.05={m['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled dates={cov['results_jsonl']['unique_settled_dates']}; settled NBA AST legs={r['roi_summary']['total_target_legs']:,} over "
             f"{r['roi_summary']['target_dates']} ET dates; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.")
    L.append(f"- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig consensus_main + odds_hist multi-book >=2 devig; "
             f"maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (rows={r['roi_summary']['shadow_rows']}, "
             f"dates={r['roi_summary']['shadow_n_dates']}); raw shadow_quotes.db not touched; read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Inputs: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, `data/nba_factors/player_features.pkl`, 2026-27 raw box JSONs "
             "(`data/raw/nba_v2/box`, `data/raw/nba_box`, guardian backfill box, UTC->America/New_York ET slate_date), `data/odds_hist.db` (`?mode=ro`), "
             "Dec-2026 `quote_time_log` + `results.jsonl`, `data/nba_factors/summary_slim/*.json`, 2026-27 Oct-Nov stats PBP parquet, "
             "`fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.")
    L.append(f"- Real-vig audits: consensus_main={r['realvig_audit']['main_audit']}; odds_hist={r['realvig_audit']['odds_audit']}")
    L.append(f"- Causal feature groups: hist={len(FEAT_GROUPS['hist'])}, cold=+{len(FEAT_SETS['cold'])}, creative=+{len(FEAT_SETS['creative'])}; PBP aux={len(PBP_FEATS)}.")
    L.append(f"- t2735u creative variables: {r['t2735u_features']}")
    L.append("")
    L.append("## 2. Historical OOS F1/F2 Summaries (AST real-vig panels, vs B1_market_close)")
    rows = []
    for s in r["hist_summaries"]:
        rows.append([s["panel"], s["fold"], s["n_train"], s["n_test"], s["n_band35_70"], s["n_games_test"],
                     fnum(s.get("hit_rate_test"), 3), fnum(s["market_brier"]), fnum(s.get("brier_ResidLogit_full")),
                     fnum(s.get("brier_HGB_full")), fnum(s.get("brier_NB2_full"))])
    L.append(md_table(["panel", "fold", "n_train", "n_test", "band35_70", "games", "hit", "mkt_brier",
                       "ResidLogit", "HGB", "NB2"], rows))
    L.append("")
    L.append("## 3. Historical OOS Pass Tables (matched F1 & F2, BH q<=0.05 vs B1_market_close)")
    if g["matched_hist_specs"]:
        L.append(md_table(["panel", "model", "metric", "band", "cluster"], g["matched_hist_specs"]))
    else:
        L.append("- No matched F1&F2 spec passed vs B1_market_close.")
    near = sorted([t for t in r["tests"] if t.get("part") == "hist" and t.get("kind") in ("score", "uni")
                   and t.get("family", "").startswith("hist_") and t.get("fold") in ("F1", "F2")
                   and t.get("metric") in ("brier", "logloss") and t.get("delta") is not None
                   and (t.get("ci") or [None, None])[1] is not None and t.get("q_bh") is not None],
                  key=lambda t: (t["q_bh"], abs(t["delta"])))[:20]
    if near:
        L.append("Top near-pass historical tests (lowest q_BH):")
        rows = [[t.get("panel", ""), t["fold"], t["model"], t["metric"], t["band"], t["baseline"], t["cluster"],
                 t["n"], fnum(t["delta"], 6), f"[{fnum(t['ci'][0], 6)}, {fnum(t['ci'][1], 6)}]",
                 fnum(t["p_value"], 4), fnum(t["q_bh"], 4)] for t in near]
        L.append(md_table(["panel", "fold", "model", "metric", "band", "baseline", "cl", "n", "delta", "CI", "p", "q_BH"], rows))
    L.append("")
    L.append("## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)")
    if r["pbp_summaries"]:
        rows = [[s["n_train"], s["n_test"], s["n_test_band35_70"], fnum(s["brier_market"]),
                 fnum(s["brier_pbp"]), fnum(s["brier_market_band35_70"]), fnum(s["brier_pbp_band35_70"])]
                for s in r["pbp_summaries"]]
        L.append(md_table(["n_train", "n_test", "band35_70", "mkt_brier", "pbp_brier", "mkt_brier_35_70", "pbp_brier_35_70"], rows))
    else:
        L.append("- PBP aux skipped (insufficient matched rows).")
    L.append("- PBP summary_slim covers 2025-26 (plus 2 Oct-2026 games); 2026-27 stats PBP ends Nov 30, before all F3 Dec dates; "
             "F3 PBP features use rolling prior through Nov 30 only (no Dec PBP feed).")
    L.append("")
    L.append("## 5. F3 Real-Kalshi Summaries & Taker ROI Arms")
    rows = []
    for s in r["f3_summaries"]:
        rows.append([s["stat"], s["n_legs"], s["n_games"], s["n_dates"], s["n_band35_70"],
                     fnum(s["hit_rate"], 3), fnum(s["brier_mid"]), fnum(s.get("brier_ResidLogit_full")),
                     fnum(s.get("brier_HGB_full")), fnum(s.get("brier_NB2_full")), fnum(s.get("brier_PBP_ResidLogit"))])
    L.append(md_table(["stat", "legs", "games", "dates", "band35_70", "hit", "brier_mid", "ResidLogit", "HGB", "NB2", "PBP"], rows))
    roi_t = [t for t in r["tests"] if t.get("kind") == "roi" and t.get("cluster") == "gid"]
    roi_t = sorted(roi_t, key=lambda t: -(t.get("roi") if t.get("roi") is not None else -9))[:30]
    rows = []
    for t in roi_t:
        rows.append([t["arm"], t["n"], t["n_games"], t["n_dates"], fnum(t["avg_price"], 3),
                     fnum(t["hit_rate"], 3), fpct(t["roi"], 2),
                     f"[{fpct(t['ci'][0], 2)}, {fpct(t['ci'][1], 2)}]", fnum(t["p_value"], 4), fnum(t["q_bh"], 4)])
    L.append(md_table(["arm", "n", "games", "dates", "avg_px", "hit", "ROI", "95% CI (gid)", "p", "q_BH"], rows))
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation & Adverse Selection")
    mk = r["maker"]
    L.append(f"- Shadow cache rows={r['roi_summary']['shadow_rows']}, ET dates={r['roi_summary']['shadow_n_dates']} "
             f"({', '.join(mk.get('shadow_dates', [])[:5])}...); strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; "
             f"raw shadow_quotes.db offloaded and not touched.")
    mk_arms = sorted([a for a in mk.get("arms", []) if a.get("n_matched", 0) >= MIN_CELL_N],
                     key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:20]
    if mk_arms:
        rows = [[a["label"], a["n_matched"], a["n_dates"], a.get("fill_bid"), fnum(a.get("fill_rate_bid"), 3),
                 fnum(a.get("y_fill_bid"), 3), fnum(a.get("as_bid"), 4), fpct(a.get("roi_fill_bid"), 2)]
                for a in mk_arms]
        L.append(md_table(["arm", "n_matched", "dates", "n_fill_bid", "fill_rate", "y_fill", "AS_bid", "ROI_fill"], rows))
    else:
        L.append("- No maker arm reached minimum matched rows.")
    L.append(f"- |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); examples: {g['as_pass_examples']}")
    L.append("")
    L.append("## 7. Frozen Evaluator / Blind Recompute")
    L.append(f"- Primary F3 diagnostic variants: {list(r['frozen_evaluator'].get('variants', {}).keys())}")
    L.append(f"- Pred rows evaluated={r['frozen_evaluator'].get('preds_rows')}; blind_recompute={json.dumps(sanitize(r['blind_recompute']))[:600]}")
    L.append("")
    L.append("## 8. Why It Missed / Next Hypothesis")
    L.append(f"- {r['why_it_missed']}")
    L.append(f"- Next: {r['next_hypothesis']}")
    L.append("")
    L.append("## 9. Limitations")
    for x in r["limitations"]:
        L.append(f"- {x}")
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_MD.name}")
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        txt = re.sub(r"\n*## FBQ-597 verified summary\n.*?(?=\n## |\Z)", "", txt, flags=re.S)
        block = "\n## FBQ-597 verified summary\n" + "\n".join(build_master_append(result)) + "\n"
        MASTER.write_text(txt.rstrip() + "\n" + block, encoding="utf-8")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


def main():
    f3 = load_f3_panel()
    fs = load_fs_base()
    box = load_box_all()
    feats = build_feature_frame(box, fs)
    pbp = build_pbp_player_roll(box)
    panels, audits = build_hist_panel(fs, feats)
    for pname in panels:
        panels[pname] = attach_pbp(panels[pname], pbp)
    hist_sums = run_hist_eval(panels)
    pbp_sums, pbp_final = run_pbp_aux(panels)
    # final fit on combined real-vig historical panels (main consensus + odds_hist alt)
    comb = pd.concat([panels["main_consensus"], panels["odds_hist_alt"]], ignore_index=True)
    comb = comb[comb["actual"].notna() & comb["y_yes"].notna()].copy()
    log(f"final combined hist fit rows={len(comb):,}")
    final_fit = fit_all_models(comb)
    f3_m = build_f3_features(f3["legs"], feats)
    f3_m = attach_pbp(f3_m, pbp)
    f3_all = {}
    z = f3_m.copy().reset_index(drop=True)
    if len(z):
        preds = predict_all_models(final_fit, z, market_col="mid_yes")
        for k, v in preds.items():
            z[k] = v
        if pbp_final:
            try:
                X = apply_feature_scaler(z, pbp_final["feats"], pbp_final["scaler"])
                z["p_PBP_ResidLogit"] = predict_resid_logit(
                    X, np.asarray(logit(z["mid_yes"]), float), pbp_final["theta"])
            except Exception as e:
                log(f"  PBP F3 predict warning: {e}")
        f3_all[STAT] = z
    f3_sums = run_f3_scores(f3_all, pbp_final)
    arms = build_taker_arms(f3_all)
    for arm in arms:
        add_taker_tests(arm["trades"], arm["label"], arm["stat"], arm["series"], family="f3_roi")
    maker = run_maker_sim(arms)
    mult = apply_multiplicity()
    gates = compute_gates(f3["cov_full"], maker)
    frozen, blind = run_frozen_eval(f3_all, pbp_final)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    total_target_legs = int(sum(len(x) for x in f3_all.values() if x is not None))
    target_dates = int(f3_all[STAT]["sd"].nunique()) if STAT in f3_all and len(f3_all[STAT]) else 0
    roi_summary = dict(
        total_target_legs=total_target_legs, target_dates=target_dates, n_taker_arms=len(arms),
        maker_matched_arms=int(maker.get("n_maker_arms_matched", 0)),
        shadow_rows=int(maker.get("shadow_cache_rows", 0)),
        shadow_n_dates=len(maker.get("shadow_dates", [])),
        taker_arms=[dict(label=a["label"], n=int(len(a["trades"])), series=a["series"],
                         stat=a.get("stat"), model=a["model"], kind=a["kind"]) for a in arms])
    best_arm = None
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("cluster") == "gid":
            if best_arm is None or (t.get("roi") or -9) > (best_arm.get("roi") or -9):
                best_arm = t
    hist_best = sorted([t for t in TESTS if t.get("part") == "hist" and t.get("kind") in ("score", "uni")
                        and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                        and t.get("q_bh") is not None], key=lambda t: t["q_bh"])[:3]
    why = (
        f"EDGE={gates['EDGE']} because F3 full coverage gate={gates['f3_full_coverage_gate']}, "
        f"matched F1&F2 Brier/logloss pass vs B1_market_close={gates['hist_pass_matched']} "
        f"(F1={gates['hist_pass_F1']}, F2={gates['hist_pass_F2']}; matched specs={len(gates['matched_hist_specs'])}), "
        f"F3 Kalshi-mid score pass={gates['f3_kalshi_mid_score_pass']} ({gates['n_f3_kalshi_mid_pass_tests']} tests), "
        f"F3 taker both-cluster positive ROI pass={gates['f3_roi_pass_both']} "
        f"(15+ ET-date pass={gates['n_f3_roi_pass_taker_15d']}), maker pass={gates['f3_roi_pass_maker']} "
        f"(shadow dates={gates['shadow_n_dates']}). DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} from matched F1&F2 "
        f"Brier/log-loss pass={gates['hist_pass_matched']} AND (F3 Kalshi-mid score pass={gates['f3_kalshi_mid_score_pass']} "
        f"OR |Delta_AS| reduction pass={gates['adverse_sel_reduction_pass']}). Best F3 taker arm (gid): "
        f"{(best_arm or {}).get('arm')} n={(best_arm or {}).get('n')} dates={(best_arm or {}).get('n_dates')} "
        f"ROI={fnum((best_arm or {}).get('roi'), 4)} q_BH={fnum((best_arm or {}).get('q_bh'), 4)}. "
        f"Closest hist q_BH={fnum((hist_best[0] if hist_best else {}).get('q_bh'), 4)} "
        f"({(hist_best[0] if hist_best else {}).get('panel')}/{(hist_best[0] if hist_best else {}).get('model')}/"
        f"{(hist_best[0] if hist_best else {}).get('metric')}/{(hist_best[0] if hist_best else {}).get('band')}). "
        f"No synthetic prices or single-date F3 slices were used.")
    next_h = ("Re-test the cold-teammate-3PT x AST-dip composite on a refreshed Dec-2026/Jan-2027 panel with "
              "passer-level potential-assist tracking data (true passes leading to missed 3PT shots) and a "
              "20+ ET-date shadow maker quote cache; current box/PBP feeds lack passer IDs on missed shots, so "
              "coldness and AST luck are box-score proxies.")
    limitations = [
        "F3 legs are real Kalshi asks only (spread<=0.05, ask_valid, pregame, nearest T-60 snapshot, exact ceil taker fee 0.07, DNP excluded); "
        "Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York; zero translated_main_fair or synthetic fair==ask rows.",
        "Historical main-line prices come from fs_parlay_legs consensus_main (real-vig, fair==ask rate 0); odds_hist multi-book >=2 devig "
        "closing consensus provides the alt-rung sensitivity panel. Historical Kalshi mid is unavailable in the book panel; F1/F2 use B1_market_close "
        "and F3 uses real Kalshi mid_yes, so beating both baselines is checked per-period where each exists.",
        "PBP summary_slim covers 2025-26 (plus 2 Oct-2026 games); 2026-27 stats PBP ends Nov 30 before all F3 Dec dates, so F3 PBP uses rolling prior "
        "through Nov 30 only. No passer ID exists on missed shots in the available PBP feeds, so teammate 3PT coldness and AST luck use strictly prior "
        "box-score teammate 3P% excluding the player, expected-vs-actual 3PM, and AST residual vs team-FGM baseline.",
        "Causal features use strictly earlier dates (shift(1)/merge_asof allow_exact_matches=False); box dates converted UTC->ET for 2026-27; F1/F2 gid overlap zero.",
        "Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 10 ET dates, so maker arms overlap part of F3 and cannot satisfy a 15+ date "
        "maker EDGE condition; raw shadow_quotes.db was offloaded and not touched. Taker arms cover the full F3 AST panel.",
        "Bootstrap inference uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction is applied across all formal tests.",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-597 NBA hidden box-score luck: playmakers with cold teammate 3PT% (L5-L10) -> AST YES reversion (35-70c)",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=audits, hist_summaries=hist_sums,
        pbp_summaries=pbp_sums, f3_summaries=f3_sums,
        t2735u_features=dict(feature_groups={"hist": FEAT_SETS["hist"], "cold": FEAT_SETS["cold"],
                                            "creative": FEAT_SETS["creative"]}, pbp_aux=PBP_FEATS),
        roi_summary=roi_summary, maker=maker, tests=TESTS,
        frozen_evaluator=frozen, blind_recompute=blind,
        why_it_missed=why, next_hypothesis=next_h,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1))
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq597_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
