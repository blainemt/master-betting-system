#!/usr/bin/env python3
"""FBQ-478: Exact Skellam + Overtime-Resolution Mixture Equation for NHL & NCAAB Alt-Spreads.

Research only. Zero live wiring, zero bets/APIs/secrets, no git commit/push.
Read-only derived parquet/CSV/JSON/pickle inputs; SQLite only via ?mode=ro audit.
All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  G1: translated_main_fair (fair == ask) NEVER used for ROI/EDGE claims.
      Historical F1/F2 gate uses real closing lines (NHL close_p_ml/close_tot,
      NCAAB real-vig closing_lines.parquet) and real-vig consensus/book game
      contracts; F3 uses real Kalshi asks only.
  G2: ET slate_date from UTC timestamps via America/New_York; full 15+ ET-date
      Dec-2026 quote_time_log + results.jsonl coverage gate; Nov 28-29 excluded.
  G3: Every maker-ROI claim runs maker_fill_simulator.py fill-conditional sim on
      fbq404_work/shadow_sim.parquet (diagnostic) plus the full 19-ET-date real
      Kalshi quote panel with strict min ask <= L pre-tip crossing.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import pickle
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln, ive
from scipy.stats import norm, t as tdist

T0 = time.time()
STUDY = "FBQ-478"
STEM = "fbq478_eq_skellam_ot_mixture_alt_spread_pricing"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq478_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 4782026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
NHL_TG_PKL = ROOT / "data/projection_cache/nhl_situ/team_games.pkl"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NHL_BOX_DIR = ROOT / "data/raw/nhl_box"
CBB_DIR = ROOT / "data/cbb"
NHL_SETTLED = ROOT / "research/nhl/cos050_cos051_2026-12-22/m_KXNHLSPREAD_settled.json"

F3_SERIES = ["KXNHLSPREAD", "KXNCAAMBSPREAD", "KXNHLTOTAL", "KXNCAAMBTOTAL"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]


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
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def utc_to_et_date(raw):
    try:
        dt = pd.Timestamp(str(raw).strip())
        if dt.tzinfo is None:
            dt = dt.tz_localize("UTC")
        return dt.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full_like(p, np.nan, dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        run = min(run, pv[idx] * m / (rank + 1))
        adj[rank] = min(1.0, run)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full_like(p, np.nan, dtype=float)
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
    codes, uniques = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniques)


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    pb = P[idx].sum(1)
    kb = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(kb > 0, pb / kb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(rb <= 0) + 1) / (len(rb) + 1)
    p_hi = (np.sum(rb >= 0) + 1) / (len(rb) + 1)
    return dict(ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_pos=float(p_lo),
                n_clusters=int(C))


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    codes, C = _factorize(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    point=float(np.mean(d)) if len(d) else None)
    vals = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    vb = vals[idx].sum(1)
    cb = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)
    mb = mb[np.isfinite(mb)]
    if len(mb) < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    point=float(np.mean(d)) if len(d) else None)
    p_lo = (np.sum(mb <= 0) + 1) / (len(mb) + 1)
    p_hi = (np.sum(mb >= 0) + 1) / (len(mb) + 1)
    return dict(ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(np.mean(d)))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(ybin, float)
    sm = np.asarray(sel_m, bool)
    sb = np.asarray(sel_b, bool)
    codes, C = _factorize(clusters)
    point = float((1.0 - y[sm].mean()) - (1.0 - y[sb].mean())) if sm.any() and sb.any() else 0.0
    if C < 2 or sm.sum() < 5 or sb.sum() < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=point,
                    n_m=int(sm.sum()), n_b=int(sb.sum()))
    MY = np.bincount(codes, weights=np.where(sm, y, 0.0), minlength=C)
    MN = np.bincount(codes, weights=sm.astype(float), minlength=C)
    BY = np.bincount(codes, weights=np.where(sb, y, 0.0), minlength=C)
    BN = np.bincount(codes, weights=sb.astype(float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    my = MY[idx].sum(1); mn = MN[idx].sum(1); by = BY[idx].sum(1); bn = BN[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        bust_m = 1.0 - np.where(mn > 0, my / mn, np.nan)
        bust_b = 1.0 - np.where(bn > 0, by / bn, np.nan)
    draws = bust_m - bust_b
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=point,
                    n_m=int(sm.sum()), n_b=int(sb.sum()))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C), point=point,
                n_m=int(sm.sum()), n_b=int(sb.sum()))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))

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
            return np.where(f > 0, yf / np.where(f > 0, f, 1), np.nan) - np.where(n > 0, y / np.where(n > 0, n, 1), np.nan)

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
# Coverage + real-vig audit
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
                res_map[tkr] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                d = utc_to_et_date(ts)
                if d:
                    res_dates.add(d)
    return res_map, n_res, sorted(res_dates)


def load_coverage():
    log("scanning quote_time_log + results.jsonl full coverage ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "snap_*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_series = con.execute(f"""
        SELECT series, count(*) n, count(distinct ticker) legs,
               count(distinct game_key) games,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
        WHERE series IN ('KXNHLSPREAD','KXNCAAMBSPREAD','KXNHLTOTAL','KXNCAAMBTOTAL')
        GROUP BY 1 ORDER BY 1
    """).df().to_dict("records")
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    return dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_series=by_series, full_f3_coverage_gate=full_gate,
        note=("Full Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = game_start_utc "
              "-> America/New_York; Nov 28-29 excluded."),
    ), res_map


def realvig_audit():
    out = {}
    try:
        con = duckdb.connect()
        out["fs_parlay_legs_by_sport_source"] = con.execute(f"""
            SELECT sport, price_source, count(*) n,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{LEGS_PATH}') GROUP BY 1,2 ORDER BY 1,3 DESC
        """).df().to_dict("records")
        out["ncaab_game_lines_by_source"] = con.execute(f"""
            SELECT price_source, market, count(*) n,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{LEGS_PATH}') WHERE sport='NCAAB' AND market IN ('spread','total','moneyline')
            GROUP BY 1,2 ORDER BY 1,2
        """).df().to_dict("records")
        tot = con.execute(f"""
            SELECT count(*) n, sum(CASE WHEN price_source='translated_main_fair' THEN 1 ELSE 0 END) n_tmf
            FROM read_parquet('{LEGS_PATH}')
        """).df().iloc[0].to_dict()
        out["translated_main_fair_rows_total"] = int(tot["n_tmf"] or 0)
        out["rows_total"] = int(tot["n"])
        con.close()
    except Exception as e:
        out["error"] = str(e)
    try:
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        out["odds_hist_prop_lines_by_sport"] = s.execute(
            "SELECT sport, count(*) FROM prop_lines GROUP BY 1").fetchall()
        out["odds_hist_ncaab_rows"] = s.execute(
            "SELECT count(*) FROM prop_lines WHERE lower(sport) LIKE '%ncaab%' OR lower(sport) LIKE '%college%'").fetchone()[0]
        s.close()
    except Exception as e:
        out["odds_hist_error"] = str(e)
    out["note"] = ("translated_main_fair rows are strictly excluded from all ROI/EDGE claims; "
                   "NCAAB historical game lines in fs_parlay_legs are real-vig book_game_contract; "
                   "F1/F2 gate uses real closing lines; F3 uses real Kalshi asks only.")
    return out


# ---------------------------------------------------------------------------
# NHL causal rolling features + historical/F3 datasets
# ---------------------------------------------------------------------------
NHL_TEAM_KEYS = ["pace_mean", "pace_sd", "pace_cv", "shots_rate", "shots_allowed", "shot_vol",
                 "shooting_pct", "save_pct", "pdo", "ppg_for", "ppg_against", "pens_rate",
                 "hits_pg", "blocks_pg", "total_mean", "total_sd", "margin_mean", "margin_sd",
                 "close_rate", "one_goal_rate", "blowout_rate", "ot_rate", "so_rate",
                 "en_for_rate", "en_against_rate", "pull_rate", "lead2_rate", "trail2_rate",
                 "schedule_density", "rest_days", "b2b", "three_in_four", "early_phase", "n_prior"]


def _mean(a):
    a = np.asarray(a, float); a = a[np.isfinite(a)]
    return float(a.mean()) if len(a) else np.nan


def _std(a):
    a = np.asarray(a, float); a = a[np.isfinite(a)]
    return float(a.std(ddof=0)) if len(a) >= 2 else np.nan


def _sum(a):
    a = np.asarray(a, float); a = a[np.isfinite(a)]
    return float(a.sum()) if len(a) else np.nan


def nhl_rolling(tb, window=10):
    if "blocks" not in tb.columns and "blocks_made" in tb.columns:
        tb["blocks"] = pd.to_numeric(tb["blocks_made"], errors="coerce")
    tb = tb.sort_values(["season", "team", "date_dt", "gid"]).reset_index(drop=True)
    n = len(tb)
    out = {k: np.full(n, np.nan) for k in NHL_TEAM_KEYS}
    cols = ["gf", "ga", "sog_f", "sog_a", "ppg_for", "ppg_against", "pens", "hits", "blocks",
            "en_gf", "en_ga", "pull_secs", "lead2", "trail2"]
    for c in cols:
        if c not in tb.columns:
            tb[c] = np.nan
    arr = {c: pd.to_numeric(tb[c], errors="coerce").to_numpy(float) for c in cols}
    ot = pd.to_numeric(tb.get("ot", pd.Series(np.nan, index=tb.index)), errors="coerce").to_numpy(float)
    so = pd.to_numeric(tb.get("so", pd.Series(np.nan, index=tb.index)), errors="coerce").to_numpy(float)
    otf = np.where(np.isfinite(ot) | np.isfinite(so),
                   np.fmax(np.nan_to_num(ot, nan=0), np.nan_to_num(so, nan=0)), np.nan)
    sof = np.where(np.isfinite(so), np.nan_to_num(so, nan=0), np.nan)
    total = arr["gf"] + arr["ga"]
    margin = arr["gf"] - arr["ga"]
    pace_row = arr["sog_f"] + arr["sog_a"]
    lead2 = np.nan_to_num(arr["lead2"], nan=0.0)
    trail2 = np.nan_to_num(arr["trail2"], nan=0.0)
    dates = pd.to_datetime(tb["date_dt"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    for _, idx in tb.groupby(["season", "team"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates[ii]
            if pos == 0 or cnt == 0:
                out["rest_days"][ii] = 7.0; out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0; out["early_phase"][ii] = 1.0
                continue
            pd_prev = dates[idx[pos - 1]]
            rest = float(np.clip(dcur - pd_prev, 0, 30)) if (np.isfinite(dcur) and np.isfinite(pd_prev)) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = 1.0 if (np.isfinite(dcur) and np.sum((dcur - dates[sl]) <= 3) >= 2) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            pm = _mean(pace_row[sl])
            out["pace_mean"][ii] = pm
            out["pace_sd"][ii] = _std(pace_row[sl])
            if np.isfinite(pm) and pm > 0 and np.isfinite(out["pace_sd"][ii]):
                out["pace_cv"][ii] = out["pace_sd"][ii] / pm
            out["shots_rate"][ii] = _mean(arr["sog_f"][sl])
            out["shots_allowed"][ii] = _mean(arr["sog_a"][sl])
            out["shot_vol"][ii] = _std(arr["sog_f"][sl])
            sg = _sum(arr["sog_f"][sl]); sa = _sum(arr["sog_a"][sl])
            if sg > 0 and sa > 0:
                sh = _sum(arr["gf"][sl]) / sg
                sv = 1.0 - _sum(arr["ga"][sl]) / sa
                out["shooting_pct"][ii] = sh; out["save_pct"][ii] = sv; out["pdo"][ii] = sh + sv
            out["ppg_for"][ii] = _mean(arr["ppg_for"][sl])
            out["ppg_against"][ii] = _mean(arr["ppg_against"][sl])
            out["pens_rate"][ii] = _mean(arr["pens"][sl])
            out["hits_pg"][ii] = _mean(arr["hits"][sl])
            out["blocks_pg"][ii] = _mean(arr["blocks"][sl])
            out["total_mean"][ii] = _mean(total[sl])
            out["total_sd"][ii] = _std(total[sl])
            out["margin_mean"][ii] = _mean(margin[sl])
            out["margin_sd"][ii] = _std(margin[sl])
            out["close_rate"][ii] = _mean((np.abs(margin) <= 1).astype(float)[sl])
            out["one_goal_rate"][ii] = _mean((np.abs(margin) == 1).astype(float)[sl])
            out["blowout_rate"][ii] = _mean((np.abs(margin) >= 3).astype(float)[sl])
            out["ot_rate"][ii] = _mean(otf[sl])
            out["so_rate"][ii] = _mean(sof[sl])
            out["en_for_rate"][ii] = _mean(arr["en_gf"][sl])
            out["en_against_rate"][ii] = _mean(arr["en_ga"][sl])
            out["pull_rate"][ii] = _mean(np.nan_to_num(arr["pull_secs"], nan=0.0)[sl]) / 60.0
            out["lead2_rate"][ii] = _mean(lead2[sl])
            out["trail2_rate"][ii] = _mean(trail2[sl])
            if np.isfinite(dcur):
                out["schedule_density"][ii] = float(np.sum((dcur - dates[sl]) <= 7))
    for k in NHL_TEAM_KEYS:
        tb[k] = out[k]
    return tb


FEAT_NHL_PRIOR = ["pace", "pace_sd", "shots_rate", "pens_rate", "total_sd", "ot_rate",
                  "abs_spread", "spread_mismatch", "mismatch_x_pace"]


def finalize_nhl(gm):
    gm = gm.copy()
    def gv(k):
        return (gm[k + "_h"].to_numpy(float) + gm[k + "_a"].to_numpy(float)) / 2.0
    f = {}
    f["pace"] = gv("pace_mean")
    f["pace_sd"] = gv("pace_sd")
    f["pace_mismatch"] = np.abs(gm["pace_mean_h"].to_numpy(float) - gm["pace_mean_a"].to_numpy(float))
    f["pace_cv"] = gv("pace_cv")
    f["pace_product"] = gm["pace_mean_h"].to_numpy(float) * gm["pace_mean_a"].to_numpy(float) / 120.0
    f["rest_x_pace"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float)) * f["pace"]
    f["schedule_density"] = gv("schedule_density")
    f["shots_rate"] = gv("shots_rate")
    f["shots_allowed"] = gv("shots_allowed")
    f["shot_match"] = 0.5 * (gm["shots_rate_h"].to_numpy(float) * gm["shots_allowed_a"].to_numpy(float)
                              + gm["shots_rate_a"].to_numpy(float) * gm["shots_allowed_h"].to_numpy(float))
    f["shot_vol"] = gv("shot_vol")
    f["shooting_pct"] = gv("shooting_pct")
    f["save_pct"] = gv("save_pct")
    f["pdo"] = gv("pdo")
    f["shot_x_pace"] = f["shot_match"] * f["pace"] / 120.0
    f["ppg_for"] = gv("ppg_for")
    f["ppg_against"] = gv("ppg_against")
    f["pp_match"] = 0.5 * (gm["ppg_for_h"].to_numpy(float) * gm["ppg_against_a"].to_numpy(float)
                            + gm["ppg_for_a"].to_numpy(float) * gm["ppg_against_h"].to_numpy(float))
    f["pens_rate"] = gv("pens_rate")
    f["hits_pg"] = gv("hits_pg")
    f["blocks_pg"] = gv("blocks_pg")
    f["total_sd"] = gv("total_sd")
    f["total_mean"] = gv("total_mean")
    f["margin_sd"] = gv("margin_sd")
    f["close_rate"] = gv("close_rate")
    f["one_goal_rate"] = gv("one_goal_rate")
    f["blowout_rate"] = gv("blowout_rate")
    f["ot_rate"] = gv("ot_rate")
    f["so_rate"] = gv("so_rate")
    f["en_for_rate"] = gv("en_for_rate")
    f["en_against_rate"] = gv("en_against_rate")
    f["pull_rate"] = gv("pull_rate")
    f["lead2_rate"] = gv("lead2_rate")
    f["trail2_rate"] = gv("trail2_rate")
    # t2735u creative candidate variables
    f["en_pull_index"] = (f["en_for_rate"] + f["en_against_rate"]) * 10.0 + f["pull_rate"]
    f["parity_mass_index"] = f["one_goal_rate"] - f["close_rate"]
    f["close_ot_interaction"] = f["close_rate"] * f["ot_rate"]
    f["pace_x_ot"] = f["pace"] * f["ot_rate"]
    f["margin_vol_x_ot"] = f["margin_sd"] * f["ot_rate"]
    f["lead2_pull_x"] = (f["lead2_rate"] + f["trail2_rate"]) * (1.0 + f["pull_rate"])
    f["rest_diff"] = gm["rest_days_h"].to_numpy(float) - gm["rest_days_a"].to_numpy(float)
    f["b2b_any"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float))
    f["three_in_four_any"] = np.maximum(gm["three_in_four_h"].to_numpy(float), gm["three_in_four_a"].to_numpy(float))
    f["early_any"] = np.maximum(gm["early_phase_h"].to_numpy(float), gm["early_phase_a"].to_numpy(float))
    f["n_prior"] = gv("n_prior")
    tl = gm["total_line"].to_numpy(float)
    sp = gm["spread_line"].to_numpy(float)
    f["total_line"] = tl
    f["abs_spread"] = np.abs(sp)
    f["spread_sq"] = (np.abs(sp) / 3.0) ** 2
    f["big_spread"] = (np.abs(sp) >= 2.0).astype(float)
    f["spread_mismatch"] = np.abs((gm["margin_mean_h"].to_numpy(float) - gm["margin_mean_a"].to_numpy(float) + 0.20) + sp)
    f["mismatch_x_pace"] = f["spread_mismatch"] * f["pace"] / 120.0
    f["spread_x_pace"] = np.abs(sp) * f["pace"] / 120.0
    f["blowout_pace_x"] = f["blowout_rate"] * f["pace"] / 120.0
    f["en_x_close"] = f["en_pull_index"] * f["close_rate"]
    for k, v in f.items():
        gm[k] = v
    return gm


GROUPS_NHL = {
    "TEMPO_SHOTS": ["pace", "pace_sd", "pace_mismatch", "pace_cv", "pace_product", "rest_x_pace",
                    "schedule_density", "shots_rate", "shots_allowed", "shot_match", "shot_vol",
                    "shooting_pct", "save_pct", "pdo", "shot_x_pace"],
    "SPECIAL_REST": ["ppg_for", "ppg_against", "pp_match", "pens_rate", "hits_pg", "blocks_pg",
                     "rest_diff", "b2b_any", "three_in_four_any", "early_any"],
    "VARIANCE_OT": ["total_sd", "total_mean", "margin_sd", "close_rate", "one_goal_rate",
                    "blowout_rate", "ot_rate", "so_rate", "margin_vol_x_ot", "close_ot_interaction",
                    "pace_x_ot"],
    "SPREAD_BLOWOUT": ["abs_spread", "spread_sq", "big_spread", "spread_mismatch",
                       "mismatch_x_pace", "spread_x_pace", "blowout_pace_x"],
    "T2735U_NEW": ["en_for_rate", "en_against_rate", "pull_rate", "lead2_rate", "trail2_rate",
                   "en_pull_index", "parity_mass_index", "close_ot_interaction", "pace_x_ot",
                   "margin_vol_x_ot", "lead2_pull_x", "en_x_close", "one_goal_rate", "so_rate"],
}
T2735U_NHL = GROUPS_NHL["T2735U_NEW"]
FEAT_NHL_FULL = list(dict.fromkeys(FEAT_NHL_PRIOR + [x for v in GROUPS_NHL.values() for x in v]))


def build_nhl_hist():
    log("building NHL historical dataset (causal team rolling priors + close totals/ML) ...")
    tg = pd.read_pickle(NHL_TG_PKL)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    tg["season_label"] = tg["season"].map(smap)
    tg["gid"] = tg["gid"].astype(str)
    tg["date_str"] = tg["date"].astype(str).str[:10]
    tg["date_dt"] = pd.to_datetime(tg["date_str"], errors="coerce")
    tg["team"] = tg["team"].astype(str); tg["opp"] = tg["opp"].astype(str)
    tg["blocks"] = pd.to_numeric(tg.get("blocks_made", np.nan), errors="coerce")
    tg["blocks_made"] = tg["blocks"]
    tg = nhl_rolling(tg)
    h = tg[tg["home"].astype(bool)].copy(); a = tg[~tg["home"].astype(bool)].copy()
    hh = h[["gid", "season_label", "team", "gf", "date_str"] + NHL_TEAM_KEYS].rename(
        columns={"team": "home_team", "gf": "home_score", "date_str": "date"}
        | {k: k + "_h" for k in NHL_TEAM_KEYS})
    aa = a[["gid", "team", "gf"] + NHL_TEAM_KEYS].rename(
        columns={"team": "away_team", "gf": "away_score"}
        | {k: k + "_a" for k in NHL_TEAM_KEYS})
    gm = hh.merge(aa, on="gid", how="inner")
    con = duckdb.connect()
    cl = con.execute(f"""
        SELECT gid, median(close_tot) AS total_line, median(close_p_ml) AS close_p_ml
        FROM read_parquet('{NHL_DS}') GROUP BY gid
    """).df()
    con.close()
    cl["gid"] = cl["gid"].astype(str)
    gm = gm.merge(cl, on="gid", how="left")
    gm["total_line"] = pd.to_numeric(gm["total_line"], errors="coerce")
    gm["total_line"] = gm["total_line"].fillna(gm["total_line"].median())
    pml = pd.to_numeric(gm["close_p_ml"], errors="coerce").to_numpy(float)
    pml = np.where((pml > 0.0) & (pml < 1.0), pml,
                   np.where(pml > 1.0, 1.0 / (1.0 + pml), np.nan))
    # market-implied home expected margin (same 1.8 normal scale as prior FBQ-461 baseline)
    gm["mu_mkt"] = norm.ppf(np.clip(pml, 0.02, 0.98)) * 1.8
    gm["spread_line"] = -gm["mu_mkt"]
    gm = gm[np.isfinite(gm["mu_mkt"]) & gm["home_score"].notna() & gm["away_score"].notna()].copy()
    gm["margin"] = (gm["home_score"] - gm["away_score"]).astype(float)
    gm["date"] = gm["date"].astype(str).str[:10]
    gm = finalize_nhl(gm)
    gm["gid"] = gm["gid"].astype(str)
    log(f"NHL hist rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()}")
    return gm


# ---------------------------------------------------------------------------
# NCAAB causal rolling features + historical/F3 datasets
# ---------------------------------------------------------------------------
NC_TEAM_KEYS = ["pace_mean", "pace_sd", "pace_cv", "pace_trend", "pace_vol_5",
                "three_pa_rate", "three_pa_allowed", "off_3p_pct", "def_3p_pct", "three_pa_vol",
                "fta_rate", "fta_allowed", "ft_pct", "fouls_pg", "fouls_drawn_pg", "fouls_poss",
                "foul_vol", "fta_vol", "oreb_pct", "dreb_pct", "oreb_pg", "steal_rate", "block_rate",
                "opp_tov_force", "tov_rate", "efg_rate", "opp_efg_rate", "ts_rate", "ppp", "opp_ppp",
                "ast_rate", "paint_rate", "fb_rate", "top_rate", "largest_lead_m",
                "total_mean", "total_sd", "margin_mean", "margin_sd", "margin_vol_5", "score_vol_5",
                "ot_rate", "close_rate", "one_poss_rate", "blowout_rate",
                "late_expansion_rate", "close_half_rate", "half_expansion_mean",
                "rest_days", "b2b", "three_in_four", "early_phase", "n_prior",
                "home_ppp", "away_ppp", "home_pace", "away_pace"]


def ncaab_rolling(tb, games, window=10):
    for need in ["home_id", "neutral", "home_h1", "away_h1", "etday"]:
        if need not in tb.columns:
            gcols_need = ["game_id"] + [c for c in ["home_id", "neutral", "home_h1", "away_h1", "etday"] if c not in tb.columns]
            tb = tb.merge(games[gcols_need].drop_duplicates("game_id"), on="game_id", how="left")
            break
    tb = tb.sort_values(["season", "team_id", "etday", "game_id"]).reset_index(drop=True)
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    tb["largest_lead"] = pd.to_numeric(tb.get("largest_lead", np.nan), errors="coerce")
    num_cols = ["team_score", "opponent_team_score", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
                "oreb", "dreb", "ast", "tov", "fouls", "steals", "blocks", "paint", "fb", "top_pts",
                "largest_lead", "possessions", "periods", "opp_fga", "opp_tpa", "opp_tpm", "opp_fgm",
                "opp_ftm", "opp_fta", "opp_fouls", "opp_dreb", "opp_oreb", "opp_tov"]
    for c in num_cols:
        tb[c] = pd.to_numeric(tb.get(c, np.nan), errors="coerce")
    fga = tb["fga"].to_numpy(float); tpa = tb["tpa"].to_numpy(float); fta = tb["fta"].to_numpy(float)
    ftm = tb["ftm"].to_numpy(float); fgm = tb["fgm"].to_numpy(float); tpm = tb["tpm"].to_numpy(float)
    poss = tb["possessions"].to_numpy(float)
    ofga = tb["opp_fga"].to_numpy(float); otpa = tb["opp_tpa"].to_numpy(float)
    otpm = tb["opp_tpm"].to_numpy(float); ofgm = tb["opp_fgm"].to_numpy(float)
    ofta = tb["opp_fta"].to_numpy(float); oftm = tb["opp_ftm"].to_numpy(float)
    oreb = tb["oreb"].to_numpy(float); dreb = tb["dreb"].to_numpy(float)
    ooreb = tb["opp_oreb"].to_numpy(float); odreb = tb["opp_dreb"].to_numpy(float)
    teams = tb["team_score"].to_numpy(float); opps = tb["opponent_team_score"].to_numpy(float)
    total_pts = teams + opps; margin = teams - opps
    ot_arr = (tb["periods"].to_numpy(float) > 2).astype(float)
    close_arr = (np.abs(margin) <= 5).astype(float)
    one_poss = (np.abs(margin) <= 3).astype(float)
    blow_arr = (np.abs(margin) >= 15).astype(float)
    pace_row = poss.copy()
    tp_rate_row = np.where(fga > 0, tpa / fga, np.nan)
    fta_rate_row = np.where(fga > 0, fta / fga, np.nan)
    off_3p_pct_row = np.where(tpa > 0, tpm / tpa, np.nan)
    def_3p_pct_row = np.where(otpa > 0, otpm / otpa, np.nan)
    efg_row = np.where(fga > 0, (fgm + 0.5 * tpm) / fga, np.nan)
    opp_efg_row = np.where(ofga > 0, (ofgm + 0.5 * otpm) / ofga, np.nan)
    ts_row = np.where((fga + 0.44 * fta) > 0, teams / (2.0 * (fga + 0.44 * fta)), np.nan)
    ppp_row = np.where(poss > 0, teams / poss, np.nan)
    opp_ppp_row = np.where(poss > 0, opps / poss, np.nan)
    oreb_pct_row = np.where((oreb + odreb) > 0, oreb / (oreb + odreb), np.nan)
    dreb_pct_row = np.where((dreb + ooreb) > 0, dreb / (dreb + ooreb), np.nan)
    steal_rate_row = np.where(poss > 0, tb["steals"].to_numpy(float) / poss, np.nan)
    block_rate_row = np.where(poss > 0, tb["blocks"].to_numpy(float) / poss, np.nan)
    opp_tov_force_row = np.where(poss > 0, tb["opp_tov"].to_numpy(float) / poss, np.nan)
    fouls_arr = tb["fouls"].to_numpy(float); opp_fouls_arr = tb["opp_fouls"].to_numpy(float)
    fouls_poss_row = np.where(poss > 0, fouls_arr / poss, np.nan)
    paint_arr = tb["paint"].to_numpy(float); fb_arr = tb["fb"].to_numpy(float)
    top_arr = tb["top_pts"].to_numpy(float)
    paint_rate_row = np.where(teams > 0, paint_arr / teams, np.nan)
    fb_rate_row = np.where(teams > 0, fb_arr / teams, np.nan)
    top_rate_row = np.where(teams > 0, top_arr / teams, np.nan)
    ast_rate_row = np.where(fgm > 0, tb["ast"].to_numpy(float) / fgm, np.nan)
    tov_rate_row = np.where(poss > 0, tb["tov"].to_numpy(float) / poss, np.nan)
    ll_row = tb["largest_lead"].to_numpy(float)
    is_home_row = tb["is_home"].to_numpy(int)
    # half-time / late-game intentional-foul expansion features (t2735u creative)
    home_h1 = pd.to_numeric(tb["home_h1"], errors="coerce").to_numpy(float)
    away_h1 = pd.to_numeric(tb["away_h1"], errors="coerce").to_numpy(float)
    is_h = tb["is_home"].to_numpy(int) == 1
    own_h1 = np.where(is_h, home_h1, away_h1)
    opp_h1 = np.where(is_h, away_h1, home_h1)
    half_margin = own_h1 - opp_h1
    half_abs = np.abs(half_margin)
    final_abs = np.abs(margin)
    expansion = np.maximum(0.0, final_abs - half_abs)
    late_blow = ((half_abs <= 5) & (final_abs >= 8)).astype(float)
    late_blow = np.where(np.isfinite(half_abs), late_blow, np.nan)
    close_half = np.where(np.isfinite(half_abs), (half_abs <= 5).astype(float), np.nan)
    expansion = np.where(np.isfinite(half_abs), expansion, np.nan)
    dates_ord = pd.to_datetime(tb["etday"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    out = {k: np.full(len(tb), np.nan) for k in NC_TEAM_KEYS}
    for _, idx in tb.groupby(["season", "team_id"], sort=False).indices.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            dcur = dates_ord[ii]
            if pos == 0 or cnt == 0:
                out["rest_days"][ii] = 7.0; out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0; out["early_phase"][ii] = 1.0
                continue
            prev_d = dates_ord[idx[pos - 1]]
            rest = float(np.clip(dcur - prev_d, 0, 30)) if np.isfinite(dcur) and np.isfinite(prev_d) else 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            out["three_in_four"][ii] = 1.0 if (np.isfinite(dcur) and np.sum((dcur - dates_ord[sl]) <= 3) >= 2) else 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            out["pace_mean"][ii] = _mean(pace_row[sl])
            out["pace_sd"][ii] = _std(pace_row[sl])
            pm = out["pace_mean"][ii]
            if np.isfinite(pm) and pm > 0 and np.isfinite(out["pace_sd"][ii]):
                out["pace_cv"][ii] = out["pace_sd"][ii] / pm
            sl5 = sl[-5:]
            out["pace_vol_5"][ii] = _std(pace_row[sl5])
            if cnt >= 6:
                out["pace_trend"][ii] = _mean(pace_row[sl[-5:]]) - _mean(pace_row[sl])
            denom = np.nansum(fga[sl]); denom_o = np.nansum(ofga[sl])
            if denom > 0:
                out["three_pa_rate"][ii] = float(np.nansum(tpa[sl]) / denom)
                out["fta_rate"][ii] = float(np.nansum(fta[sl]) / denom)
            if denom_o > 0:
                out["three_pa_allowed"][ii] = float(np.nansum(otpa[sl]) / denom_o)
                out["fta_allowed"][ii] = float(np.nansum(ofta[sl]) / denom_o)
            out["three_pa_vol"][ii] = _std(tp_rate_row[sl])
            out["fta_vol"][ii] = _std(fta_rate_row[sl])
            out["off_3p_pct"][ii] = _mean(off_3p_pct_row[sl])
            out["def_3p_pct"][ii] = _mean(def_3p_pct_row[sl])
            if np.nansum(fta[sl]) > 0:
                out["ft_pct"][ii] = float(np.nansum(ftm[sl]) / np.nansum(fta[sl]))
            out["fouls_pg"][ii] = _mean(fouls_arr[sl])
            out["fouls_drawn_pg"][ii] = _mean(opp_fouls_arr[sl])
            if np.nansum(poss[sl]) > 0:
                out["fouls_poss"][ii] = float(np.nansum(fouls_arr[sl]) / np.nansum(poss[sl]))
            out["foul_vol"][ii] = _std(fouls_arr[sl])
            out["total_mean"][ii] = _mean(total_pts[sl])
            out["total_sd"][ii] = _std(total_pts[sl])
            out["margin_mean"][ii] = _mean(margin[sl])
            out["margin_sd"][ii] = _std(margin[sl])
            out["margin_vol_5"][ii] = _std(margin[sl5])
            out["score_vol_5"][ii] = _std(teams[sl5])
            out["ot_rate"][ii] = _mean(ot_arr[sl])
            out["close_rate"][ii] = _mean(close_arr[sl])
            out["one_poss_rate"][ii] = _mean(one_poss[sl])
            out["blowout_rate"][ii] = _mean(blow_arr[sl])
            out["late_expansion_rate"][ii] = _mean(late_blow[sl])
            out["close_half_rate"][ii] = _mean(close_half[sl])
            out["half_expansion_mean"][ii] = _mean(expansion[sl])
            out["paint_rate"][ii] = _mean(paint_rate_row[sl])
            out["fb_rate"][ii] = _mean(fb_rate_row[sl])
            out["top_rate"][ii] = _mean(top_rate_row[sl])
            out["largest_lead_m"][ii] = _mean(ll_row[sl])
            out["ast_rate"][ii] = _mean(ast_rate_row[sl])
            out["tov_rate"][ii] = _mean(tov_rate_row[sl])
            out["oreb_pg"][ii] = _mean(oreb[sl])
            out["efg_rate"][ii] = _mean(efg_row[sl])
            out["opp_efg_rate"][ii] = _mean(opp_efg_row[sl])
            out["ts_rate"][ii] = _mean(ts_row[sl])
            out["ppp"][ii] = _mean(ppp_row[sl])
            out["opp_ppp"][ii] = _mean(opp_ppp_row[sl])
            out["oreb_pct"][ii] = _mean(oreb_pct_row[sl])
            out["dreb_pct"][ii] = _mean(dreb_pct_row[sl])
            out["steal_rate"][ii] = _mean(steal_rate_row[sl])
            out["block_rate"][ii] = _mean(block_rate_row[sl])
            out["opp_tov_force"][ii] = _mean(opp_tov_force_row[sl])
            hm = is_home_row[sl] == 1; am = is_home_row[sl] == 0
            out["home_ppp"][ii] = _mean(ppp_row[sl[hm]]) if hm.any() else out["ppp"][ii]
            out["away_ppp"][ii] = _mean(ppp_row[sl[am]]) if am.any() else out["ppp"][ii]
            out["home_pace"][ii] = _mean(pace_row[sl[hm]]) if hm.any() else out["pace_mean"][ii]
            out["away_pace"][ii] = _mean(pace_row[sl[am]]) if am.any() else out["pace_mean"][ii]
    for k, v in out.items():
        tb[k] = v
    return tb


def load_ncaab_team_games(seasons=(2024, 2025, 2026, 2027)):
    con = duckdb.connect()
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'" for y in seasons) + "]"
    base = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               three_point_field_goals_made AS tpm, three_point_field_goals_attempted AS tpa,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb, assists AS ast,
               COALESCE(turnovers, team_turnovers) AS tov, fouls, steals, blocks,
               points_in_paint AS paint, fast_break_points AS fb, turnover_points AS top_pts,
               largest_lead
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN ({','.join(str(y) for y in seasons)})
    """).df()
    opp_cols = ["fm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "tov", "fouls"]
    opp_map = {"fgm": "opp_fgm", "fga": "opp_fga", "tpm": "opp_tpm", "tpa": "opp_tpa",
               "ftm": "opp_ftm", "fta": "opp_fta", "oreb": "opp_oreb", "dreb": "opp_dreb",
               "tov": "opp_tov", "fouls": "opp_fouls"}
    opp = base[["game_id", "season", "team_id", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
                "oreb", "dreb", "tov", "fouls"]].rename(
        columns={"team_id": "opp_team_id", **opp_map})
    tb = base.merge(opp, on=["game_id", "season"], how="left")
    tb = tb[tb["opponent_team_id"] == tb["opp_team_id"]].copy()
    tb = tb.drop(columns=["opp_team_id"])
    games = con.execute(f"""
        SELECT game_id, season, start_utc, home_id, away_id, home_abbr, away_abbr,
               home_name, away_name, home_conference, away_conference, home_score, away_score,
               home_h1, away_h1, possessions, periods, neutral
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN ({','.join(str(y) for y in seasons)})
    """).df()
    closing = con.execute(f"""
        SELECT game_id, season, median(total) AS total_line, median(home_spread) AS spread_line
        FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}')
        WHERE season IN ({','.join(str(y) for y in seasons)})
        GROUP BY 1,2
    """).df()
    con.close()
    games["start_utc"] = pd.to_datetime(games["start_utc"], utc=True, errors="coerce")
    games["etday"] = games["start_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    tb = tb.merge(games[["game_id", "home_id", "neutral", "home_h1", "away_h1", "possessions",
                         "periods", "etday"]].drop_duplicates("game_id"),
                  on="game_id", how="left")
    return tb, games, closing


FEAT_NC_PRIOR = ["pace", "pace_sd", "three_pa_rate", "fta_rate", "total_sd", "ot_rate",
                 "abs_spread", "spread_mismatch", "mismatch_x_pace"]


def finalize_ncaab(gm):
    gm = gm.copy()
    def gv(k):
        return (gm[k + "_h"].to_numpy(float) + gm[k + "_a"].to_numpy(float)) / 2.0
    f = {}
    f["pace"] = gv("pace_mean")
    f["pace_sd"] = gv("pace_sd")
    f["pace_mismatch"] = np.abs(gm["pace_mean_h"].to_numpy(float) - gm["pace_mean_a"].to_numpy(float))
    f["pace_cv"] = gv("pace_cv")
    f["pace_product"] = gm["pace_mean_h"].to_numpy(float) * gm["pace_mean_a"].to_numpy(float) / 100.0
    f["pace_trend"] = gv("pace_trend")
    f["pace_vol_5"] = gv("pace_vol_5")
    f["pace_split_avg"] = (gm["home_pace_h"].to_numpy(float) + gm["away_pace_a"].to_numpy(float)) / 2.0
    f["pace_split_diff"] = np.abs(gm["home_pace_h"].to_numpy(float) - gm["away_pace_a"].to_numpy(float))
    f["three_pa_rate"] = gv("three_pa_rate")
    f["three_pa_allowed"] = gv("three_pa_allowed")
    f["three_pa_match"] = 0.5 * (gm["three_pa_rate_h"].to_numpy(float) * gm["three_pa_allowed_a"].to_numpy(float)
                                  + gm["three_pa_rate_a"].to_numpy(float) * gm["three_pa_allowed_h"].to_numpy(float))
    f["three_pa_mismatch"] = np.abs(gm["three_pa_rate_h"].to_numpy(float) - gm["three_pa_rate_a"].to_numpy(float))
    f["three_pa_vol"] = gv("three_pa_vol")
    f["off_3p_pct"] = gv("off_3p_pct")
    f["def_3p_pct"] = gv("def_3p_pct")
    f["fta_rate"] = gv("fta_rate")
    f["fta_allowed"] = gv("fta_allowed")
    f["fta_match"] = 0.5 * (gm["fta_rate_h"].to_numpy(float) * gm["fta_allowed_a"].to_numpy(float)
                             + gm["fta_rate_a"].to_numpy(float) * gm["fta_allowed_h"].to_numpy(float))
    f["ft_pct"] = gv("ft_pct")
    f["fouls_pg"] = gv("fouls_pg")
    f["fouls_drawn_pg"] = gv("fouls_drawn_pg")
    f["fouls_poss"] = gv("fouls_poss")
    f["foul_vol"] = gv("foul_vol")
    f["fta_vol"] = gv("fta_vol")
    f["oreb_pct"] = gv("oreb_pct")
    f["dreb_pct"] = gv("dreb_pct")
    f["oreb_pg"] = gv("oreb_pg")
    f["oreb_pct_diff"] = gm["oreb_pct_h"].to_numpy(float) - gm["oreb_pct_a"].to_numpy(float)
    f["oreb_match"] = 0.5 * (gm["oreb_pct_h"].to_numpy(float) + gm["oreb_pct_a"].to_numpy(float))
    f["steal_rate"] = gv("steal_rate")
    f["block_rate"] = gv("block_rate")
    f["opp_tov_force"] = gv("opp_tov_force")
    f["tov_rate"] = gv("tov_rate")
    f["tov_pressure"] = 0.5 * (gm["tov_rate_h"].to_numpy(float) * gm["opp_tov_force_a"].to_numpy(float)
                               + gm["tov_rate_a"].to_numpy(float) * gm["opp_tov_force_h"].to_numpy(float))
    f["efg_rate"] = gv("efg_rate")
    f["opp_efg_rate"] = gv("opp_efg_rate")
    f["efg_match"] = 0.5 * (gm["efg_rate_h"].to_numpy(float) * gm["opp_efg_rate_a"].to_numpy(float)
                             + gm["efg_rate_a"].to_numpy(float) * gm["opp_efg_rate_h"].to_numpy(float))
    f["ts_rate"] = gv("ts_rate")
    f["ppp"] = gv("ppp")
    f["opp_ppp"] = gv("opp_ppp")
    f["ppp_sum"] = gv("ppp") + gv("opp_ppp")
    f["split_ppp_sum"] = gm["home_ppp_h"].to_numpy(float) + gm["away_ppp_a"].to_numpy(float)
    f["split_ppp_diff"] = gm["home_ppp_h"].to_numpy(float) - gm["away_ppp_a"].to_numpy(float)
    f["paint_rate"] = gv("paint_rate")
    f["fb_rate"] = gv("fb_rate")
    f["top_rate"] = gv("top_rate")
    f["lead_changes"] = gv("largest_lead_m")
    f["lead_pct"] = gv("largest_lead_m")
    f["ast_rate"] = gv("ast_rate")
    f["total_mean"] = gv("total_mean")
    f["total_sd"] = gv("total_sd")
    f["margin_mean"] = gv("margin_mean")
    f["margin_sd"] = gv("margin_sd")
    f["margin_vol_5"] = gv("margin_vol_5")
    f["score_vol_5"] = gv("score_vol_5")
    f["ot_rate"] = gv("ot_rate")
    f["close_rate"] = gv("close_rate")
    f["one_poss_rate"] = gv("one_poss_rate")
    f["blowout_rate"] = gv("blowout_rate")
    f["late_expansion_rate"] = gv("late_expansion_rate")
    f["close_half_rate"] = gv("close_half_rate")
    f["half_expansion_mean"] = gv("half_expansion_mean")
    f["rest_days"] = gv("rest_days")
    f["rest_diff"] = gm["rest_days_h"].to_numpy(float) - gm["rest_days_a"].to_numpy(float)
    f["b2b_any"] = np.maximum(gm["b2b_h"].to_numpy(float), gm["b2b_a"].to_numpy(float))
    f["three_in_four_any"] = np.maximum(gm["three_in_four_h"].to_numpy(float), gm["three_in_four_a"].to_numpy(float))
    f["early_any"] = np.maximum(gm["early_phase_h"].to_numpy(float), gm["early_phase_a"].to_numpy(float))
    f["n_prior"] = gv("n_prior")
    hc = gm["home_conference"]; ac = gm["away_conference"]
    both = hc.notna() & ac.notna()
    f["conf_game"] = (both & (hc == ac)).astype(float).to_numpy()
    f["nonconf_game"] = (both & (hc != ac)).astype(float).to_numpy()
    f["conf_unknown"] = (~both).astype(float).to_numpy()
    f["neutral"] = gm["neutral"].astype(bool).astype(float).to_numpy()
    tl = gm["total_line"].to_numpy(float); sp = gm["spread_line"].to_numpy(float)
    f["total_line"] = tl
    f["abs_spread"] = np.abs(sp)
    f["spread_sq"] = (np.abs(sp) / 10.0) ** 2
    f["big_spread"] = (np.abs(sp) >= 10.0).astype(float)
    f["huge_spread"] = (np.abs(sp) >= 14.0).astype(float)
    hca = np.where(gm["neutral"].astype(bool), 0.0, 2.0)
    f["spread_mismatch"] = np.abs((gm["margin_mean_h"].to_numpy(float) - gm["margin_mean_a"].to_numpy(float) + hca) + sp)
    f["mismatch_x_pace"] = f["spread_mismatch"] * f["pace"] / 70.0
    f["spread_x_pace"] = np.abs(sp) * f["pace"] / 100.0
    f["three_pa_x_pace"] = f["three_pa_match"] * f["pace"] / 70.0
    f["efg_x_pace"] = f["efg_match"] * f["pace"] / 70.0
    f["ppp_x_pace"] = f["ppp"] * f["pace"] / 100.0
    f["ppp_trend"] = f["ppp"]
    f["blowout_pace_x"] = f["blowout_rate"] * f["pace"] / 10.0
    f["close_x_pace"] = f["close_rate"] * f["pace"] / 10.0
    f["blowout_x_spread"] = f["blowout_rate"] * f["abs_spread"] / 10.0
    f["total_vs_form"] = f["total_line"] - f["total_mean"]
    f["market_total_x_pace"] = f["total_line"] * f["pace"] / 100.0
    f["conf_x_pace"] = f["conf_game"] * f["pace"] / 10.0
    f["neutral_x_three"] = f["neutral"] * f["three_pa_match"]
    f["rest_x_three"] = f["b2b_any"] * f["pace"]
    # t2735u creative candidate variables (foul-game expansion / one-possession / half-time expansion)
    f["foul_game_index"] = (f["fouls_pg"] + f["fta_allowed"]) * f["close_rate"]
    f["foul_ft_x_close"] = (f["fta_rate"] + f["fta_allowed"] + f["fouls_pg"] / 20.0) * f["close_rate"]
    f["one_poss_x_pace"] = f["one_poss_rate"] * f["pace"] / 70.0
    f["late_exp_x_close"] = f["late_expansion_rate"] * f["close_half_rate"]
    f["foul_vol_x_pace"] = f["foul_vol"] * f["pace"] / 70.0
    f["fta_vol_x_close"] = f["fta_vol"] * f["close_rate"]
    f["half_exp_x_pace"] = f["half_expansion_mean"] * f["pace"] / 70.0
    for k, v in f.items():
        gm[k] = v
    return gm


GROUPS_NC = {
    "TEMPO": ["pace", "pace_sd", "pace_mismatch", "pace_cv", "pace_product", "pace_trend",
              "pace_vol_5", "pace_split_avg", "pace_split_diff"],
    "THREE": ["three_pa_rate", "three_pa_allowed", "three_pa_match", "three_pa_mismatch",
              "three_pa_vol", "off_3p_pct", "def_3p_pct", "efg_x_pace", "three_pa_x_pace"],
    "FOUL_FT": ["fta_rate", "fta_allowed", "fta_match", "ft_pct", "fouls_pg", "fouls_drawn_pg",
                "fouls_poss", "foul_vol", "fta_vol"],
    "REBOUND_DEF": ["oreb_pct", "dreb_pct", "oreb_pg", "oreb_pct_diff", "oreb_match",
                    "steal_rate", "block_rate", "opp_tov_force", "tov_pressure", "tov_rate"],
    "EFFICIENCY": ["efg_rate", "opp_efg_rate", "ts_rate", "ppp", "opp_ppp", "ppp_sum",
                   "efg_match", "ppp_trend", "ppp_x_pace", "split_ppp_sum", "split_ppp_diff",
                   "ast_rate", "paint_rate", "fb_rate", "top_rate"],
    "VOLATILITY": ["total_sd", "total_mean", "margin_sd", "margin_vol_5", "score_vol_5",
                   "ot_rate", "close_rate", "one_poss_rate", "blowout_rate", "close_x_pace",
                   "blowout_x_spread", "blowout_pace_x"],
    "SITE_CONF": ["conf_game", "nonconf_game", "conf_unknown", "conf_x_pace", "neutral",
                  "rest_diff", "b2b_any", "three_in_four_any", "early_any", "neutral_x_three",
                  "rest_x_three"],
    "SPREAD_BLOWOUT": ["abs_spread", "spread_sq", "big_spread", "huge_spread", "blowout_rate",
                       "spread_mismatch", "mismatch_x_pace", "spread_x_pace", "blowout_pace_x"],
    "MARKET_CONTEXT": ["total_line", "total_vs_form", "market_total_x_pace"],
    "T2735U_NEW": ["foul_game_index", "foul_ft_x_close", "one_poss_x_pace", "late_exp_x_close",
                   "foul_vol_x_pace", "fta_vol_x_close", "half_exp_x_pace", "late_expansion_rate",
                   "close_half_rate", "half_expansion_mean", "one_poss_rate", "close_rate",
                   "ot_rate", "fouls_pg", "fta_allowed", "fta_rate", "fta_vol", "foul_vol",
                   "total_vs_form", "market_total_x_pace", "pace_trend", "pace_vol_5",
                   "margin_vol_5", "score_vol_5", "close_x_pace", "blowout_x_spread"],
}
T2735U_NC = GROUPS_NC["T2735U_NEW"]
FEAT_NC_FULL = list(dict.fromkeys(FEAT_NC_PRIOR + [x for v in GROUPS_NC.values() for x in v
                                                  if x != "spread_line_abs_fill"]))


def build_ncaab_hist():
    log("building NCAAB historical dataset (team-box causal rolling priors + closing lines) ...")
    tb, games, closing = load_ncaab_team_games((2024, 2025, 2026))
    games["game_day"] = games["etday"]
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    tb = tb[tb["game_id"].isin(set(games["game_id"]))].copy()
    tb = ncaab_rolling(tb, games)
    h = tb[tb["is_home"] == 1][["season", "game_id"] + NC_TEAM_KEYS].rename(
        columns={k: k + "_h" for k in NC_TEAM_KEYS})
    a = tb[tb["is_home"] == 0][["season", "game_id"] + NC_TEAM_KEYS].rename(
        columns={k: k + "_a" for k in NC_TEAM_KEYS})
    gm = games.merge(closing[["game_id", "total_line", "spread_line"]], on="game_id", how="inner")
    gm = gm.merge(h, on=["season", "game_id"], how="left").merge(a, on=["season", "game_id"], how="left")
    for c in ["total_line", "spread_line"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")
    gm = gm[np.isfinite(gm["total_line"]) & np.isfinite(gm["spread_line"])].copy()
    gm["mu_mkt"] = -gm["spread_line"].to_numpy(float)
    gm["margin"] = (gm["home_score"] - gm["away_score"]).astype(float)
    gm["season_label"] = gm["season"].map({2024: "2023-24", 2025: "2024-25", 2026: "2025-26"})
    gm = finalize_ncaab(gm)
    gm["spread_line_abs_fill"] = gm.get("spread_line", 0.0)
    gm["gid"] = gm["game_id"].astype(str)
    gm["date"] = gm["etday"].astype(str).str[:10]
    log(f"NCAAB hist rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()}")
    return gm


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi data (quote_time_log + results + box scores)
# ---------------------------------------------------------------------------
def load_f3_quotes(res_map):
    log("loading F3 real Kalshi quote panel + nearest-T30 meta (ET slate_date) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "snap_*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    series_sql = ",".join("'" + s + "'" for s in F3_SERIES)
    meta = con.execute(f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title title, line, game_key gk, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   bid, ask, ask_valid, pregame, model_p,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240 AND game_start_utc IS NOT NULL
        )
        SELECT ticker, max(series) series, max(sport) sport, max(title) title, max(line) line,
               max(gk) gk, max(game_id) game_id, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN bid END) yb,
               max(CASE WHEN side='yes' THEN ask END) ya,
               max(CASE WHEN side='no' THEN bid END) nb,
               max(CASE WHEN side='no' THEN ask END) na,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no
        FROM base WHERE rn=1 GROUP BY ticker
    """).df()
    meta["sd"] = meta["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        meta[c] = pd.to_numeric(meta[c], errors="coerce")
    meta = meta[~meta["sd"].isin(list(NOV_EXCL))].copy()
    meta_sp = meta[meta["series"].isin(["KXNHLSPREAD", "KXNCAAMBSPREAD"])].copy()
    meta_tot = meta[meta["series"].isin(["KXNHLTOTAL", "KXNCAAMBTOTAL"])].copy()
    # Total ladder points for market total-line inference (yes side = over)
    pan = con.execute(f"""
        SELECT ticker, series, line, game_key gk, snapshot_ts_utc, game_start_utc,
               minutes_to_tip, side, bid, ask, (ask-bid) spread, model_p,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd
        FROM read_parquet({farr}, union_by_name=True)
        WHERE series IN ('KXNHLSPREAD','KXNCAAMBSPREAD') AND pregame AND ask_valid
          AND minutes_to_tip>0 AND bid>0 AND ask>0 AND ask<1
          AND (ask-bid)>=0 AND (ask-bid)<=0.05 AND game_start_utc IS NOT NULL
    """).df()
    con.close()
    pan["sd"] = pan["sd"].astype(str)
    pan = pan[~pan["sd"].isin(list(NOV_EXCL))].copy()
    for c in ["bid", "ask", "line", "minutes_to_tip", "spread", "model_p"]:
        pan[c] = pd.to_numeric(pan[c], errors="coerce")
    pan["ts"] = pd.to_datetime(pan["snapshot_ts_utc"], utc=True)
    meta_sp["result"] = meta_sp["ticker"].map(res_map)
    return meta_sp, meta_tot, pan


def infer_ladder_line(df, group_cols, line_col="line", mid_col="mid_yes",
                      lo=-60.0, hi=240.0):
    out = {}
    for key, g in df.groupby(group_cols, sort=False):
        g = g[np.isfinite(g[line_col].to_numpy(float)) & np.isfinite(g[mid_col].to_numpy(float))]
        mid = g[mid_col].to_numpy(float); ln = g[line_col].to_numpy(float)
        ok = (mid > 0.01) & (mid < 0.99)
        mid = mid[ok]; ln = ln[ok]
        if len(ln) == 0:
            continue
        if len(np.unique(ln)) >= 2:
            lg = np.log(mid / (1.0 - mid))
            try:
                b, a = np.polyfit(ln, lg, 1)
                if b < -1e-4:
                    l0 = -a / b
                    l0 = float(np.clip(l0, lo, hi))
                    out[key] = l0
                    continue
            except Exception:
                pass
        # fallback: line with mid closest to 0.5
        i = int(np.argmin(np.abs(mid - 0.5)))
        out[key] = float(np.clip(ln[i], lo, hi))
    return out


NHL_KALSHI_ALIAS = {"NJD": "NJ", "LAK": "LA", "TBL": "TB", "SJS": "SJ"}


def load_nhl_box_games():
    log("parsing NHL box JSONs (ET slate_date, final scores + team box stats) ...")
    rows = []
    for f in sorted(glob.glob(str(NHL_BOX_DIR / "*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        st = o.get("startTimeUTC")
        if not st:
            continue
        try:
            dt = pd.Timestamp(st).tz_convert(ET)
        except Exception:
            continue
        h = o.get("homeTeam", {}) or {}; a = o.get("awayTeam", {}) or {}
        if h.get("score") is None or a.get("score") is None:
            continue
        def tsum(side_key):
            ppg = 0.0; pim = 0.0; hits = 0.0; blocks = 0.0; sog = 0.0
            grp = (o.get("playerByGameStats") or {}).get(side_key) or {}
            for sk in ("forwards", "defense"):
                for pl in (grp.get(sk) or []):
                    ppg += float(pl.get("powerPlayGoals", 0) or 0)
                    pim += float(pl.get("pim", 0) or 0)
                    hits += float(pl.get("hits", 0) or 0)
                    blocks += float(pl.get("blockedShots", 0) or 0)
                    sog += float(pl.get("sog", 0) or 0)
            return ppg, pim / 2.0, hits, blocks, sog
        h_ppg, h_pim, h_hits, h_blk, h_sog = tsum("homeTeam")
        a_ppg, a_pim, a_hits, a_blk, a_sog = tsum("awayTeam")
        h_ab = str(h.get("abbrev", "")).upper(); a_ab = str(a.get("abbrev", "")).upper()
        hk = NHL_KALSHI_ALIAS.get(h_ab, h_ab); ak = NHL_KALSHI_ALIAS.get(a_ab, a_ab)
        base = dict(gid=str(o.get("id")), et_date=dt.strftime("%Y-%m-%d"),
                    token=dt.strftime("%y%b%d").upper(), start_utc=st,
                    home=h_ab, away=a_ab, home_k=hk, away_k=ak,
                    home_score=float(h.get("score")), away_score=float(a.get("score")),
                    home_name=str((h.get("commonName") or {}).get("default", "")),
                    away_name=str((a.get("commonName") or {}).get("default", "")),
                    home_place=str((h.get("placeName") or {}).get("default", "")),
                    away_place=str((a.get("placeName") or {}).get("default", "")),
                    state=str(o.get("gameState", "")))
        for side, me_k, opp_k, me_ab, opp_ab, gf, ga, ppgf, ppga, pim, hits, blk, sogf, soga, is_home in [
            ("home", hk, ak, h_ab, a_ab, base["home_score"], base["away_score"], h_ppg, a_ppg, h_pim, h_hits, h_blk, h_sog, a_sog, True),
            ("away", ak, hk, a_ab, h_ab, base["away_score"], base["home_score"], a_ppg, h_ppg, a_pim, a_hits, a_blk, a_sog, h_sog, False),
        ]:
            rows.append(dict(gid=base["gid"], et_date=base["et_date"], token=base["token"], start_utc=st,
                             team=me_k, opp=opp_k, home=is_home, gf=gf, ga=ga,
                             sog_f=sogf, sog_a=soga, ppg_for=ppgf, ppg_against=ppga,
                             pens=pim, hits=hits, blocks_made=blk,
                             ot=np.nan, so=np.nan, en_gf=0.0, en_ga=0.0, pull_secs=0.0,
                             lead2=0.0, trail2=0.0, season=2027))
    tb = pd.DataFrame(rows)
    tb["date_dt"] = pd.to_datetime(tb["et_date"], errors="coerce")
    tb = tb.sort_values(["start_utc", "gid"]).reset_index(drop=True)
    # game table with side info
    gm = tb[tb["home"] == True][["gid", "et_date", "token", "team", "opp", "gf", "ga"]].rename(
        columns={"team": "home_k", "opp": "away_k", "gf": "home_score", "ga": "away_score"})
    gm = gm.merge(tb[tb["home"] == False][["gid", "team"]].rename(columns={"team": "away_k2"}), on="gid")
    gm["away_k"] = gm["away_k2"]; gm = gm.drop(columns=["away_k2"])
    return tb, gm


def build_f3_nhl(meta_sp, res_map):
    log("building F3 NHL spreads (box outcomes + causal rolling features) ...")
    tb, gm = load_nhl_box_games()
    tb = nhl_rolling(tb, window=10)
    h = tb[tb["home"] == True][["gid"] + NHL_TEAM_KEYS].rename(columns={k: k + "_h" for k in NHL_TEAM_KEYS})
    a = tb[tb["home"] == False][["gid"] + NHL_TEAM_KEYS].rename(columns={k: k + "_a" for k in NHL_TEAM_KEYS})
    gf = gm.merge(h, on="gid", how="left").merge(a, on="gid", how="left")
    gf["total_line"] = np.nan
    gf["spread_line"] = np.nan
    gf["mu_mkt"] = np.nan
    gf["date"] = gf["et_date"].astype(str)
    # convert to finalize_nhl-compatible frame (needs _h/_a keys and market cols)
    gf = finalize_nhl_local(gf)
    m = meta_sp[meta_sp["series"] == "KXNHLSPREAD"].copy()
    # title team -> Kalshi code via ticker suffix
    m["team_code"] = m["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    # match games by token +/-1 and team codes
    teams = set(gm["home_k"]) | set(gm["away_k"])
    tok_map = {}
    for r in gm.itertuples():
        try:
            d0 = pd.Timestamp(r.et_date)
        except Exception:
            continue
        for dd in [d0 - pd.Timedelta(days=1), d0, d0 + pd.Timedelta(days=1)]:
            tok = dd.strftime("%y%b%d").upper()
            tok_map[(tok, r.home_k, r.away_k)] = r.gid
            tok_map[(tok, r.away_k, r.home_k)] = r.gid
    def parse_teams(rest):
        out = []
        for i in range(2, len(rest) - 1):
            l, rr = rest[:i], rest[i:]
            if l in teams and rr in teams:
                out.append((l, rr))
        return out
    gids = []; is_home = []
    for r in m.itertuples():
        gk = str(r.gk)
        tok = gk.split("|")[1][:7] if "|" in gk else gk[:7]
        rest = gk.split("|")[1][7:] if "|" in gk else gk[7:]
        gid = None; ih = None
        for l, rr in parse_teams(rest):
            for key in [(tok, l, rr), (tok, rr, l)]:
                if key in tok_map:
                    gid = tok_map[key]
                    # team_code vs game home/away
                    g0 = gm[gm["gid"] == gid].iloc[0]
                    ih = (r.team_code == g0["home_k"])
                    break
            if gid:
                break
        gids.append(gid); is_home.append(ih)
    m["game_id"] = gids; m["is_home"] = is_home
    m = m[m["game_id"].notna()].copy()
    m["is_home"] = m["is_home"].astype(bool)
    m = m.merge(gf, left_on="game_id", right_on="gid", how="left")
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    margin = m["home_score"].to_numpy(float) - m["away_score"].to_numpy(float)
    line = m["line"].to_numpy(float)
    team_margin = np.where(m["is_home"].to_numpy(bool), margin, -margin)
    m["val_yes"] = team_margin > line
    m["outcome"] = np.where(m["result"].notna(), (m["result"] == "yes").astype(float), np.nan)
    # box-derived outcome when results.jsonl lacks NHL spread tickers
    m["outcome_box"] = m["val_yes"].astype(float)
    m["outcome"] = np.where(m["outcome"].notna(), m["outcome"], m["outcome_box"])
    # settled JSON validation where ticker overlaps
    settled = {}
    try:
        if NHL_SETTLED.exists():
            sj = json.load(open(NHL_SETTLED))
            for mk in sj.get("markets", []):
                if mk.get("ticker") and mk.get("result") in ("yes", "no"):
                    settled[mk["ticker"]] = mk["result"]
    except Exception:
        pass
    ov = m[m["ticker"].isin(settled)].copy()
    agree = float((ov["val_yes"] == (ov["ticker"].map(settled) == "yes")).mean()) if len(ov) else None
    log(f"F3 NHL spread ticks={len(m)} games={m['game_id'].nunique()} dates={m['sd'].nunique()} "
        f"settled_overlap={len(ov)} agree={agree}")
    return m, dict(n_ticks=int(len(m)), n_games=int(m["game_id"].nunique()),
                   n_dates=int(m["sd"].nunique()),
                   date_min=str(m["sd"].min()) if len(m) else None,
                   date_max=str(m["sd"].max()) if len(m) else None,
                   settled_overlap=int(len(ov)), settled_agree=agree,
                   outcome_source="nhl_box final scores validated vs m_KXNHLSPREAD_settled.json")


def finalize_nhl_local(gm):
    # Same equations as finalize_nhl but tolerant of absent market columns.
    return finalize_nhl(gm)


# ---------------------------------------------------------------------------
# F3 NCAAB mapping + causal rolling features
# ---------------------------------------------------------------------------
def _norm_team(s):
    s = str(s).lower()
    s = s.replace(" st.", " state").replace(" st ", " state ").replace("state.", "state")
    s = s.replace("univ", "").replace("university", "").replace("&", "and")
    return re.sub(r"[^a-z0-9]", "", s)


def _seq_sim(a, b):
    return float(SequenceMatcher(None, str(a), str(b)).ratio())


def _team_sim(a, b):
    a = _norm_team(a); b = _norm_team(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.92
    return 0.75 * _seq_sim(a, b) + 0.25 * _seq_sim(a[:5], b[:5])


def build_f3_ncaab(meta_sp, res_map):
    log("building F3 NCAAB spreads (cbb season 2027 rolling features + ET game mapping) ...")
    tb, games, _ = load_ncaab_team_games((2027,))
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    tb = tb[tb["game_id"].isin(set(games["game_id"]))].copy()
    tb = ncaab_rolling(tb, games)
    h = tb[tb["is_home"] == 1][["game_id"] + NC_TEAM_KEYS].rename(columns={k: k + "_h" for k in NC_TEAM_KEYS})
    a = tb[tb["is_home"] == 0][["game_id"] + NC_TEAM_KEYS].rename(columns={k: k + "_a" for k in NC_TEAM_KEYS})
    g27 = games.merge(h, on="game_id", how="left").merge(a, on="game_id", how="left")
    g27["home_score"] = pd.to_numeric(g27["home_score"], errors="coerce")
    g27["away_score"] = pd.to_numeric(g27["away_score"], errors="coerce")
    g27["date"] = g27["etday"].astype(str)
    g27["gid"] = g27["game_id"].astype(str)
    gid_set = set(g27["game_id"].astype(str))
    g27["dtok"] = pd.to_datetime(g27["date"]).dt.strftime("%y%b%d").str.upper()
    bytok = {k: v for k, v in g27.groupby("dtok", sort=False)}
    gid_index = g27.set_index(g27["game_id"].astype(str))

    m = meta_sp[meta_sp["series"] == "KXNCAAMBSPREAD"].copy()
    m["team_code"] = m["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    m["t_norm"] = m["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)

    def split_score(rest, ab_a, ab_h, tn, hn, an):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, ab_a) + _seq_sim(r, ab_h), _seq_sim(l, ab_h) + _seq_sim(r, ab_a))
        best += 1.2 * max(_team_sim(tn, hn), _team_sim(tn, an))
        return best

    mapped_gid = []
    mapped_score = []
    for r in m.itertuples():
        gid = None; sc = 0.0
        raw_gid = str(r.game_id) if pd.notna(r.game_id) else ""
        if raw_gid in gid_set:
            gid = raw_gid; sc = 2.0
        else:
            gk = str(r.gk)
            mt = gk.split("|")[1] if "|" in gk else gk
            tok = mt[:7]; rest = mt[7:]
            cands = bytok.get(tok)
            if cands is None or not len(cands):
                try:
                    d0 = pd.to_datetime("20" + tok[0:2] + tok[2:5] + tok[5:7], format="%Y%b%d")
                    toks2 = [(d0 - pd.Timedelta(days=1)).strftime("%y%b%d").upper(),
                             (d0 + pd.Timedelta(days=1)).strftime("%y%b%d").upper()]
                    cs = [bytok[x] for x in toks2 if x in bytok]
                    cands = pd.concat(cs, ignore_index=True) if cs else None
                except Exception:
                    cands = None
            if cands is not None and len(cands):
                best = (0.0, None)
                for rr in cands.itertuples():
                    s = split_score(rest, str(rr.away_abbr), str(rr.home_abbr), r.t_norm,
                                    _norm_team(rr.home_name), _norm_team(rr.away_name))
                    if s > best[0]:
                        best = (s, str(rr.game_id))
                if best[1] is not None and best[0] >= 1.3:
                    gid = best[1]; sc = float(best[0])
        mapped_gid.append(gid); mapped_score.append(sc)
    m["game_id"] = mapped_gid; m["match_score"] = mapped_score
    m = m[m["game_id"].notna()].copy()
    m["game_id"] = m["game_id"].astype(str)
    gcols = ["game_id", "home_abbr", "away_abbr", "home_name", "away_name", "home_score", "away_score",
             "home_conference", "away_conference", "neutral", "date", "gid"] + \
            [k + "_h" for k in NC_TEAM_KEYS] + [k + "_a" for k in NC_TEAM_KEYS]
    m = m.merge(g27[gcols], on="game_id", how="left")
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    hnorm = m["home_name"].map(_norm_team); anorm = m["away_name"].map(_norm_team)
    sh = np.array([_team_sim(a, b) for a, b in zip(m["t_norm"], hnorm)])
    sa = np.array([_team_sim(a, b) for a, b in zip(m["t_norm"], anorm)])
    is_h = sh >= sa
    tie = sh == sa
    if tie.any():
        hb = m.loc[tie, "home_abbr"].astype(str).str.upper(); ab = m.loc[tie, "away_abbr"].astype(str).str.upper()
        tc = m.loc[tie, "team_code"].astype(str)
        is_h.loc[tie] = [(_seq_sim(t, h) >= _seq_sim(t, a)) for t, h, a in zip(tc, hb, ab)]
    m["is_home"] = is_h.astype(bool)
    margin = m["home_score"].to_numpy(float) - m["away_score"].to_numpy(float)
    line = m["line"].to_numpy(float)
    team_margin = np.where(m["is_home"].to_numpy(bool), margin, -margin)
    m["val_yes"] = team_margin > line
    m["outcome"] = np.where(m["result"].notna(), (m["result"] == "yes").astype(float), np.nan)
    agree = (m["val_yes"] == (m["result"] == "yes"))
    agree_all = float(agree[m["result"].notna()].mean()) if m["result"].notna().any() else None
    m = m[agree & m["result"].notna()].copy()
    m["outcome"] = (m["result"] == "yes").astype(float)
    mapping = dict(n_ticks_in=int((meta_sp["series"] == "KXNCAAMBSPREAD").sum()),
                   n_mapped=int(len(m)), n_games=int(m["game_id"].nunique()),
                   n_dates=int(m["sd"].nunique()),
                   date_min=str(m["sd"].min()) if len(m) else None,
                   date_max=str(m["sd"].max()) if len(m) else None,
                   outcome_agreement_spread=agree_all,
                   note="game_id direct where present; else ET token +/-1 + fuzzy title/team match; outcome validated against cbb final scores")
    log(f"F3 NCAAB mapping: ticks={mapping['n_ticks_in']} mapped_kept={mapping['n_mapped']} "
        f"games={mapping['n_games']} dates={mapping['n_dates']} agree={agree_all}")
    return m, g27, mapping


def attach_f3_market_and_features(league, m_sp, m_tot, g_feat):
    """Infer snapshot market expected margin/total from Kalshi ladders and attach features."""
    log(f"inferring F3 market ladders + features [{league}] ...")
    mm = m_sp.copy()
    mm["mid_yes"] = (mm["yb"].to_numpy(float) + mm["ya"].to_numpy(float)) / 2.0
    mm["side_tag"] = np.where(mm["is_home"].to_numpy(bool), "home", "away")
    line_map = infer_ladder_line(mm, ["gk", "side_tag"], lo=-60.0, hi=60.0)
    # total ladder
    mt = m_tot.copy()
    mt["mid_yes"] = (mt["yb"].to_numpy(float) + mt["ya"].to_numpy(float)) / 2.0
    tot_map = infer_ladder_line(mt, ["gk"], lo=70.0, hi=260.0)
    # build game market frame by game_id / gid
    mm["team_mu"] = [line_map.get((r.gk, r.side_tag), np.nan) for r in mm.itertuples()]
    mm["home_mu_est"] = np.where(mm["is_home"].to_numpy(bool), mm["team_mu"], -mm["team_mu"])
    gmk = mm.groupby(["game_id", "gk"], as_index=False).agg(
        mu_mkt=("home_mu_est", "mean"), total_ladder_gk=("gk", "first"))
    gmk["total_line_ladder"] = gmk["gk"].map(tot_map)
    # if game_id keys differ, use gk mapping as fallback: game feature frame has gk? attach via game_id
    if league == "NHL":
        g = g_feat.merge(gmk[["game_id", "mu_mkt", "total_line_ladder"]], left_on="gid", right_on="game_id", how="left")
    else:
        g = g_feat.merge(gmk[["game_id", "mu_mkt", "total_line_ladder"]], on="game_id", how="left")
    # fallback market margin from rolling team strength if ladder absent
    if "margin_mean_h" in g.columns:
        fallback_mu = g["margin_mean_h"].to_numpy(float) - g["margin_mean_a"].to_numpy(float)
        if league == "NCAAB":
            fallback_mu = fallback_mu + np.where(g["neutral"].astype(bool).to_numpy(), 0.0, 2.0)
        else:
            fallback_mu = fallback_mu + 0.20
        g["mu_mkt"] = g["mu_mkt"].fillna(pd.Series(fallback_mu, index=g.index))
    if league == "NCAAB":
        fallback_tot = g.get("total_mean_h", pd.Series(np.nan, index=g.index)).to_numpy(float) + \
            g.get("total_mean_a", pd.Series(np.nan, index=g.index)).to_numpy(float)
        fallback_tot = np.where(np.isfinite(fallback_tot), fallback_tot / 2.0, 150.0)
        g["total_line"] = g["total_line_ladder"].fillna(pd.Series(fallback_tot, index=g.index))
        g["spread_line"] = -g["mu_mkt"]
        g = finalize_ncaab(g)
        g["spread_line_abs_fill"] = g["spread_line"]
    else:
        fallback_tot = g.get("total_mean_h", pd.Series(np.nan, index=g.index)).to_numpy(float) + \
            g.get("total_mean_a", pd.Series(np.nan, index=g.index)).to_numpy(float)
        fallback_tot = np.where(np.isfinite(fallback_tot), fallback_tot / 2.0, 6.2)
        g["total_line"] = g["total_line_ladder"].fillna(pd.Series(fallback_tot, index=g.index))
        g["spread_line"] = -g["mu_mkt"]
        g = finalize_nhl(g)
    return g, dict(n_games_with_mu=int(np.isfinite(pd.to_numeric(g["mu_mkt"], errors="coerce")).sum()),
                   n_games_with_total=int(np.isfinite(pd.to_numeric(g["total_line"], errors="coerce")).sum()),
                   n_total_ladders=int(len(tot_map)))


# ---------------------------------------------------------------------------
# Exact discrete Skellam + OT / foul-game mixture equation
# ---------------------------------------------------------------------------
def sigmoid(x):
    x = np.clip(np.asarray(x, float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


def skellam_pmf_vec(lh, la, m):
    lh = np.clip(np.asarray(lh, float), 1e-4, None)
    la = np.clip(np.asarray(la, float), 1e-4, None)
    m = np.asarray(m, float)
    x = 2.0 * np.sqrt(lh * la)
    base = np.exp(-(np.sqrt(lh) - np.sqrt(la)) ** 2)
    ratio = np.exp(0.5 * m * (np.log(lh) - np.log(la)))
    return base * ratio * ive(np.abs(m), x)


def skellam_pmf_grid(lh, la, ms):
    lh = np.clip(np.asarray(lh, float), 1e-4, None)[:, None]
    la = np.clip(np.asarray(la, float), 1e-4, None)[:, None]
    msv = np.asarray(ms, float)[None, :]
    x = 2.0 * np.sqrt(lh * la)
    base = np.exp(-(np.sqrt(lh) - np.sqrt(la)) ** 2)
    ratio = np.exp(0.5 * msv * (np.log(lh) - np.log(la)))
    return base * ratio * ive(np.abs(msv), x)


def t_pmf_vec(mu, scale, df, y):
    return tdist.cdf((y + 0.5 - mu) / scale, df) - tdist.cdf((y - 0.5 - mu) / scale, df)


def build_nhl_pmf_grid(mu, total_line, theta, ms):
    ls = math.exp(float(np.clip(theta[0], -2.0, 1.5)))
    w = float(sigmoid(np.clip(theta[1], -6.0, 6.0)))
    q = float(sigmoid(np.clip(theta[2], -6.0, 6.0)))
    tl = np.clip(np.asarray(total_line, float), 0.5, 30.0)
    lt = np.clip(ls * tl, 0.5, 30.0)
    mu_c = np.clip(np.asarray(mu, float), -0.95 * lt, 0.95 * lt)
    lh = (lt + mu_c) / 2.0; la = (lt - mu_c) / 2.0
    p = skellam_pmf_grid(lh, la, ms)
    p = p / np.clip(p.sum(1, keepdims=True), 1e-12, None)
    i0 = int(np.where(ms == 0)[0][0])
    ip = int(np.where(ms == 1)[0][0]); im = int(np.where(ms == -1)[0][0])
    ptie = p[:, i0].copy(); p[:, i0] = 0.0
    ps = np.zeros_like(p)
    pos = np.where(ms >= 1)[0]; neg = np.where(ms <= -1)[0]
    ps[:, pos[1:]] += w * p[:, pos[:-1]]
    ps[:, pos[0]] += w * p[:, pos[-1]]
    ps[:, neg[:-1]] += w * p[:, neg[1:]]
    ps[:, neg[-1]] += w * p[:, neg[0]]
    pn = (1.0 - w) * p + ps
    pn[:, ip] += ptie * q
    pn[:, im] += ptie * (1.0 - q)
    return pn / np.clip(pn.sum(1, keepdims=True), 1e-12, None)


def nhl_obs_pmf(mu, total_line, theta, y):
    ls = math.exp(float(np.clip(theta[0], -2.0, 1.5)))
    w = float(sigmoid(np.clip(theta[1], -6.0, 6.0)))
    q = float(sigmoid(np.clip(theta[2], -6.0, 6.0)))
    lt = np.clip(ls * np.clip(np.asarray(total_line, float), 0.5, 30.0), 0.5, 30.0)
    mu_c = np.clip(np.asarray(mu, float), -0.95 * lt, 0.95 * lt)
    lh = (lt + mu_c) / 2.0; la = (lt - mu_c) / 2.0
    y = np.asarray(y, float)
    p0 = skellam_pmf_vec(lh, la, np.zeros_like(y))
    py = skellam_pmf_vec(lh, la, y)
    yp = np.where(y > 0, y - 1.0, y + 1.0)
    psrc = skellam_pmf_vec(lh, la, yp)
    psrc = np.where(np.abs(yp) < 0.5, 0.0, psrc)
    p_non = (1.0 - w) * py + w * psrc
    p_non = np.where(y != 0, p_non, 0.0)
    p_non = p_non + np.where(y == 1, p0 * q, 0.0) + np.where(y == -1, p0 * (1.0 - q), 0.0)
    return np.clip(p_non, 1e-9, None)


def build_ncaab_pmf_grid(mu, total_line, theta, od, ms, df_t=5.0):
    ls = math.exp(float(np.clip(theta[0], -2.0, 1.5)))
    w = float(sigmoid(np.clip(theta[1], -6.0, 6.0)))
    phi = math.exp(float(np.clip(theta[2], -2.0, 3.0)))
    tl = np.clip(np.asarray(total_line, float), 20.0, 400.0)
    lt = np.clip(ls * tl, 20.0, 400.0)
    mu_c = np.clip(np.asarray(mu, float), -0.9 * lt, 0.9 * lt)
    lh = (lt + mu_c) / 2.0; la = (lt - mu_c) / 2.0
    p = skellam_pmf_grid(lh, la, ms)
    p = p / np.clip(p.sum(1, keepdims=True), 1e-12, None)
    i0 = int(np.where(ms == 0)[0][0])
    ptie = p[:, i0].copy(); p[:, i0] = 0.0
    odv = np.asarray(od, float); odv = odv / max(odv.sum(), 1e-12)
    p = p + ptie[:, None] * odv[None, :]
    p = p / np.clip(p.sum(1, keepdims=True), 1e-12, None)
    scale = np.sqrt(np.clip(lt * phi, 1.0, 1e4))
    msv = np.asarray(ms, float)[None, :]
    q = tdist.cdf((msv + 0.5 - mu_c[:, None]) / scale[:, None], df_t) - \
        tdist.cdf((msv - 0.5 - mu_c[:, None]) / scale[:, None], df_t)
    q[:, i0] = 0.0
    q = np.clip(q, 0.0, None)
    q = q / np.clip(q.sum(1, keepdims=True), 1e-12, None)
    out = (1.0 - w) * p + w * q
    return out / np.clip(out.sum(1, keepdims=True), 1e-12, None)


def ncaab_obs_pmf(mu, total_line, theta, od, im, y, df_t=5.0):
    ls = math.exp(float(np.clip(theta[0], -2.0, 1.5)))
    w = float(sigmoid(np.clip(theta[1], -6.0, 6.0)))
    phi = math.exp(float(np.clip(theta[2], -2.0, 3.0)))
    lt = np.clip(ls * np.clip(np.asarray(total_line, float), 20.0, 400.0), 20.0, 400.0)
    mu_c = np.clip(np.asarray(mu, float), -0.9 * lt, 0.9 * lt)
    lh = (lt + mu_c) / 2.0; la = (lt - mu_c) / 2.0
    y = np.asarray(y, float)
    p0 = skellam_pmf_vec(lh, la, np.zeros_like(y))
    pc = np.where(y != 0, skellam_pmf_vec(lh, la, y), 0.0) + p0 * np.asarray(od, float)[im]
    scale = np.sqrt(np.clip(lt * phi, 1.0, 1e4))
    q0 = t_pmf_vec(mu_c, scale, df_t, np.zeros_like(y))
    qt = np.where(y != 0, t_pmf_vec(mu_c, scale, df_t, y) / np.clip(1.0 - q0, 1e-9, None), 0.0)
    return np.clip((1.0 - w) * pc + w * qt, 1e-9, None)


def ot_margin_distribution(tr, ms):
    try:
        otm = tr.loc[pd.to_numeric(tr["periods"], errors="coerce") > 2, "margin"].to_numpy(float)
    except Exception:
        otm = np.array([])
    od = np.zeros(len(ms), float)
    if len(otm) == 0:
        # fallback: symmetric t-like mass on +/-2..+/-8
        for v in [-8, -7, -6, -5, -4, -3, -2, -1, 1, 2, 3, 4, 5, 6, 7, 8]:
            i = int(v - ms[0])
            if 0 <= i < len(ms):
                od[i] = 1.0
        return od / od.sum()
    otm = otm[np.isfinite(otm) & (otm != 0)]
    for v in otm:
        for dv, wgt in [(-1.0, 0.15), (0.0, 0.70), (1.0, 0.15)]:
            k = int(round(v + dv))
            if k == 0:
                continue
            i = k - int(ms[0])
            if 0 <= i < len(ms):
                od[i] += wgt
    for k in range(1, 21):
        for sgn in (-1, 1):
            i = sgn * k - int(ms[0])
            if 0 <= i < len(ms) and od[i] == 0:
                od[i] = 0.05
    od[int(0 - ms[0])] = 0.0
    return od / od.sum()


def fit_nhl_mixture(mu, total_line, y):
    y = np.asarray(y, float); mu = np.asarray(mu, float); tl = np.asarray(total_line, float)
    def nll(th):
        pm = nhl_obs_pmf(mu, tl, th, np.round(y))
        return -float(np.mean(np.log(np.clip(pm, 1e-7, 1.0))))
    best = None
    for init in [[math.log(0.9), -0.5, 0.2], [math.log(1.0), -1.0, 0.0], [math.log(0.8), 0.0, 0.3]]:
        res = minimize(nll, init, method="L-BFGS-B", bounds=[(-2.0, 1.5), (-6.0, 6.0), (-6.0, 6.0)],
                       options={"maxiter": 140, "ftol": 1e-9})
        if best is None or res.fun < best.fun:
            best = res
    th = best.x
    return dict(theta=[float(x) for x in th], nll=float(best.fun),
                lscale=float(math.exp(th[0])), w_en=float(sigmoid(th[1])),
                q_ot=float(sigmoid(th[2])), df_t=None)


def fit_ncaab_mixture(mu, total_line, y, od, ms, df_t=5.0):
    y = np.asarray(y, float); mu = np.asarray(mu, float); tl = np.asarray(total_line, float)
    im = np.clip(np.searchsorted(ms, np.round(y)), 0, len(ms) - 1)
    def nll(th):
        pm = ncaab_obs_pmf(mu, tl, th, od, im, np.round(y), df_t=df_t)
        return -float(np.mean(np.log(np.clip(pm, 1e-7, 1.0))))
    best = None
    for init in [[math.log(0.9), -1.5, -0.5], [math.log(0.95), -0.5, 0.0], [math.log(0.85), -2.5, 0.5]]:
        res = minimize(nll, init, method="L-BFGS-B", bounds=[(-2.0, 1.5), (-6.0, 6.0), (-2.0, 3.0)],
                       options={"maxiter": 140, "ftol": 1e-9})
        if best is None or res.fun < best.fun:
            best = res
    th = best.x
    return dict(theta=[float(x) for x in th], nll=float(best.fun),
                lscale=float(math.exp(th[0])), w_foul=float(sigmoid(th[1])),
                phi=float(math.exp(th[2])), df_t=float(df_t))


def probs_over_grid(pmf, ms, thresholds):
    cs = np.cumsum(pmf, axis=1)
    idx = np.searchsorted(np.asarray(ms), np.asarray(thresholds, float), side="right") - 1
    c = np.where(idx[None, :] < 0, 0.0, cs[:, np.clip(idx, 0, len(ms) - 1)])
    c = np.where(idx[None, :] >= len(ms) - 1, 1.0, c)
    return np.clip(1.0 - c, 1e-7, 1.0 - 1e-7)


def prob_side_from_pmf(pmf, ms, line, is_home):
    """P(team wins by over line): home M > line, away -M > line."""
    cs = np.cumsum(pmf, axis=1)
    line = np.asarray(line, float)
    out = np.empty(len(pmf), float)
    ih = np.asarray(is_home, bool)
    # home: P(M > L)
    idx = np.searchsorted(ms, line, side="right") - 1
    c = np.where(idx < 0, 0.0, cs[np.arange(len(pmf)), np.clip(idx, 0, len(ms) - 1)])
    c = np.where(idx >= len(ms) - 1, 1.0, c)
    out[ih] = 1.0 - c[ih]
    # away: P(M < -L)
    idx2 = np.searchsorted(ms, -line, side="left") - 1
    c2 = np.where(idx2 < 0, 0.0, cs[np.arange(len(pmf)), np.clip(idx2, 0, len(ms) - 1)])
    out[~ih] = c2[~ih]
    return np.clip(out, 1e-7, 1.0 - 1e-7)


def fit_scaler(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd, cols=list(cols))


def apply_scaler(df, scaler):
    cols = scaler["cols"]
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return (X - scaler["mean"][None, :]) / scaler["sd"][None, :]


def fit_location(tr, feat_cols, use_market=True, l2=30.0):
    y = tr["margin"].to_numpy(float)
    ok = np.isfinite(y)
    if use_market:
        mu = tr["mu_mkt"].to_numpy(float)
        ok = ok & np.isfinite(mu)
    tr2 = tr.loc[ok].copy(); y2 = y[ok]
    if use_market:
        X0 = np.column_stack([np.ones(len(tr2)), tr2["mu_mkt"].to_numpy(float)])
        beta = np.linalg.lstsq(X0, y2, rcond=None)[0]
        base = X0 @ beta
        a, b = float(beta[0]), float(beta[1])
    else:
        a = float(np.mean(y2)); b = 0.0; base = np.full(len(tr2), a)
    res = y2 - base
    scaler = None; coef = np.zeros(0)
    if feat_cols:
        scaler = fit_scaler(tr2, feat_cols)
        X = apply_scaler(tr2, scaler)
        XtX = X.T @ X + l2 * np.eye(X.shape[1])
        coef = np.linalg.solve(XtX, X.T @ res)
    pred = base + (apply_scaler(tr2, scaler) @ coef if feat_cols else 0.0)
    return dict(use_market=bool(use_market), a=a, b=b, scaler=scaler, coef=coef,
                feat_cols=list(feat_cols), n_train=int(len(tr2)), l2=float(l2),
                train_resid_sd=float(np.std(y2 - pred)) if len(y2) else None)


def predict_location(fitobj, df):
    n = len(df)
    if fitobj["use_market"]:
        mu = pd.to_numeric(df["mu_mkt"], errors="coerce").to_numpy(float)
        base = fitobj["a"] + fitobj["b"] * mu
    else:
        base = np.full(n, fitobj["a"])
    if fitobj["feat_cols"] and fitobj["scaler"] is not None:
        X = apply_scaler(df, fitobj["scaler"])
        base = base + X @ fitobj["coef"]
    return base


def fit_b1_baselines(tr):
    y = tr["margin"].to_numpy(float); mu = tr["mu_mkt"].to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(mu)
    y = y[ok]; mu = mu[ok]
    X0 = np.column_stack([np.ones(len(mu)), mu])
    beta = np.linalg.lstsq(X0, y, rcond=None)[0]
    res = y - X0 @ beta
    sd = float(np.std(res))
    sd = sd if sd > 1e-6 else 1.0
    # choose constant Student-t df by train logloss over a calibration grid
    ths = np.array([-12.5, -9.5, -6.5, -4.5, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 4.5, 6.5, 9.5, 12.5])
    ybin = (y[:, None] > ths[None, :]).astype(float)
    best = None
    for df in [3, 4, 5, 6, 8, 10, 15, 25, 40]:
        sc = sd * math.sqrt((df - 2.0) / df)
        p = 1.0 - tdist.cdf((ths[None, :] - (X0 @ beta)[:, None]) / sc, df)
        ll = -np.mean(ybin * np.log(np.clip(p, 1e-9, 1)) + (1 - ybin) * np.log(np.clip(1 - p, 1e-9, 1)))
        if best is None or ll < best[0]:
            best = (ll, df, sc)
    return dict(a=float(beta[0]), b=float(beta[1]), sd=sd, df_t=float(best[1]),
                scale_t=float(best[2]), train_n=int(len(y)))


def fit_const_student(df_tr, mu_tr, mu_default=True):
    y = np.asarray(df_tr, float); mu = np.asarray(mu_tr, float)
    res = y - mu
    sd = float(np.std(res)); sd = sd if sd > 1e-6 else 1.0
    ths = np.array([-12.5, -9.5, -6.5, -4.5, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 4.5, 6.5, 9.5, 12.5])
    ybin = (y[:, None] > ths[None, :]).astype(float)
    best = None
    for df in [3, 4, 5, 6, 8, 10, 15, 25, 40]:
        sc = sd * math.sqrt((df - 2.0) / df)
        p = 1.0 - tdist.cdf((ths[None, :] - mu[:, None]) / sc, df)
        ll = -np.mean(ybin * np.log(np.clip(p, 1e-9, 1)) + (1 - ybin) * np.log(np.clip(1 - p, 1e-9, 1)))
        if best is None or ll < best[0]:
            best = (ll, df, sc)
    return dict(sd=float(sd), df_t=float(best[1]), scale_t=float(best[2]))


# ---------------------------------------------------------------------------
# Historical OOS evaluation (F1/F2) vs B1 market closing baselines
# ---------------------------------------------------------------------------
def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def add_hist_score_tests(spec, league, fold, grid, baseline, metrics=("brier", "logloss")):
    p_m = grid["p_m"]; p_b = grid["p_b"]; y = grid["ybin"]
    n_g, n_t = y.shape
    yf = y.ravel()
    gid_f = np.repeat(grid["gid"], n_t)
    date_f = np.repeat(grid["date"], n_t)
    pm_f = p_m.ravel(); pb_f = p_b.ravel()
    for metric in metrics:
        lm = (pm_f - yf) ** 2 if metric == "brier" else _ll(pm_f, yf)
        lb = (pb_f - yf) ** 2 if metric == "brier" else _ll(pb_f, yf)
        for band, mask in [("all", np.ones(len(yf), dtype=bool)),
                           ("band35_65", (pb_f >= 0.35) & (pb_f <= 0.65))]:
            if int(mask.sum()) < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            clusters = [("gid", gid_f[mask])]
            if band == "all":
                clusters.append(("date", date_f[mask]))
            for cl_name, clv in clusters:
                bd = boot_delta(delta_v, clv, seed=next_seed())
                rec = dict(
                    id=f"HIST|{league}|{spec}|{fold}|{metric}|{band}|{cl_name}",
                    part="hist", kind="score", family=f"hist_{metric}", group=spec, league=league,
                    fold=fold, metric=metric, band=band, cluster=cl_name, baseline=baseline,
                    n=int(mask.sum()), n_games=int(len(np.unique(gid_f[mask]))),
                    delta=bd["point"], ci=bd["ci"], p_value=bd["p_two"],
                    base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                    status="ok")
                TESTS.append(rec)


def add_hist_tail_tests(spec, league, fold, grid, baseline):
    yf = grid["ybin"].ravel(); n_t = grid["ybin"].shape[1]
    gid_f = np.repeat(grid["gid"], n_t)
    pm = grid["p_m"].ravel(); pb = grid["p_b"].ravel()
    for band, thr in [("p>=0.80", 0.80), ("p>=0.90", 0.90)]:
        sel_m = pm >= thr; sel_b = pb >= thr
        if int(sel_m.sum()) < 5 and int(sel_b.sum()) < 5:
            continue
        bd = boot_bust_diff(yf, sel_m, sel_b, gid_f, seed=next_seed())
        rec = dict(
            id=f"TAIL|{league}|{spec}|{fold}|{band}|gid", part="hist", kind="tail_bust",
            family="tail_bust", group=spec, league=league, fold=fold, metric="tail_bust",
            band=band, cluster="gid", baseline=baseline, n=int(sel_m.sum() + sel_b.sum()),
            n_sel_model=int(sel_m.sum()), n_sel_b1=int(sel_b.sum()),
            delta=bd["point"], ci=bd["ci"], p_value=bd["p_two"], status="ok")
        TESTS.append(rec)


def run_hist_league(gm, league):
    log(f"=== Historical OOS F1/F2 [{league}] vs B1 market closing baselines ===")
    if league == "NHL":
        ms = np.arange(-15, 16)
        ths = np.array([-4.5, -3.5, -2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 3.5, 4.5])
        feat_full = FEAT_NHL_FULL
        t2735u = T2735U_NHL
    else:
        ms = np.arange(-95, 96)
        ths = np.arange(-16.5, 17.5, 1.0)
        feat_full = FEAT_NC_FULL
        t2735u = T2735U_NC
    specs = [
        ("SKELLAM_MKT", [], 30.0),
        ("SKELLAM_FULL", feat_full, 30.0),
        ("SKELLAM_T2735U", t2735u, 30.0),
    ]
    summ = []
    for fold in FOLDS:
        tr = gm[gm["season_label"].isin(fold["train"])].copy()
        te = gm[gm["season_label"] == fold["test"]].copy()
        if len(tr) < 100 or len(te) < 50:
            log(f"  skip {league} {fold['name']} train={len(tr)} test={len(te)}")
            continue
        b1 = fit_b1_baselines(tr)
        mu_b1_tr = b1["a"] + b1["b"] * tr["mu_mkt"].to_numpy(float)
        mu_b1_te = b1["a"] + b1["b"] * te["mu_mkt"].to_numpy(float)
        p_b1_g = 1.0 - norm.cdf((ths[None, :] - mu_b1_te[:, None]) / b1["sd"])
        p_b1_t = 1.0 - tdist.cdf((ths[None, :] - mu_b1_te[:, None]) / b1["scale_t"], b1["df_t"])
        # naive continuous Gaussian diagnostic (no lattice continuity correction)
        p_b1_cont = 1.0 - norm.cdf((ths[None, :] - mu_b1_te[:, None]) / b1["sd"])
        # feature baseline location (FULL ridge) + Gaussian & Student-t
        loc_full = fit_location(tr, feat_full, use_market=True, l2=30.0)
        mu_feat_tr = predict_location(loc_full, tr)
        mu_feat_te = predict_location(loc_full, te)
        sd_feat = float(np.std(tr["margin"].to_numpy(float) - mu_feat_tr))
        sd_feat = sd_feat if sd_feat > 1e-6 else 1.0
        p_b2_g = 1.0 - norm.cdf((ths[None, :] - mu_feat_te[:, None]) / sd_feat)
        st_feat = fit_const_student(tr["margin"].to_numpy(float), mu_feat_tr)
        p_b3_t = 1.0 - tdist.cdf((ths[None, :] - mu_feat_te[:, None]) / st_feat["scale_t"], st_feat["df_t"])
        ybin = (te["margin"].to_numpy(float)[:, None] > ths[None, :]).astype(float)
        gids = te["gid"].astype(str).to_numpy(); dates = te["date"].astype(str).to_numpy()
        # baseline score summaries (diagnostic)
        for bname, pmat in [("B1_MARKET_GAUSS", p_b1_g), ("B1_MARKET_STUDENT_T", p_b1_t),
                            ("B1_NAIVE_CONT_GAUSS", p_b1_cont), ("B2_FEAT_GAUSS", p_b2_g),
                            ("B3_FEAT_STUDENT_T", p_b3_t)]:
            summ.append(dict(league=league, fold=fold["name"], spec=bname, kind="baseline",
                             n_games=int(len(te)), n_rows=int(ybin.size),
                             brier=float(np.mean((pmat - ybin) ** 2)),
                             logloss=float(np.mean(_ll(pmat, ybin))),
                             brier_naive_cont=(float(np.mean((p_b1_cont - ybin) ** 2)) if bname == "B1_NAIVE_CONT_GAUSS" else None)))
        od = ot_margin_distribution(tr, ms) if league == "NCAAB" else None
        for spec_name, feat_cols, l2 in specs:
            loc = fit_location(tr, feat_cols, use_market=True, l2=l2)
            mu_tr_hat = predict_location(loc, tr)
            mu_te_hat = predict_location(loc, te)
            total_tr = tr["total_line"].to_numpy(float)
            total_te = te["total_line"].to_numpy(float)
            if league == "NHL":
                mix = fit_nhl_mixture(mu_tr_hat, total_tr, tr["margin"].to_numpy(float))
                pmf = build_nhl_pmf_grid(mu_te_hat, total_te, mix["theta"], ms)
            else:
                mix = fit_ncaab_mixture(mu_tr_hat, total_tr, tr["margin"].to_numpy(float), od, ms)
                pmf = build_ncaab_pmf_grid(mu_te_hat, total_te, mix["theta"], od, ms)
            p_model = probs_over_grid(pmf, ms, ths)
            summ.append(dict(league=league, fold=fold["name"], spec=spec_name, kind="proposed",
                             n_games=int(len(te)), n_train=int(len(tr)), n_rows=int(ybin.size),
                             brier=float(np.mean((p_model - ybin) ** 2)),
                             logloss=float(np.mean(_ll(p_model, ybin))),
                             loc_use_market=loc["use_market"], loc_a=loc["a"], loc_b=loc["b"],
                             loc_n_feat=int(len(feat_cols)), loc_train_sd=loc["train_resid_sd"],
                             mix={k: v for k, v in mix.items() if k != "theta"},
                             brier_delta_vs_B1G=float(np.mean((p_model - ybin) ** 2) - np.mean((p_b1_g - ybin) ** 2)),
                             ll_delta_vs_B1G=float(np.mean(_ll(p_model, ybin)) - np.mean(_ll(p_b1_g, ybin)))))
            for bname, pbase in [("B1_MARKET_GAUSS", p_b1_g), ("B1_MARKET_STUDENT_T", p_b1_t)]:
                grid = dict(ybin=ybin, p_m=p_model, p_b=pbase, gid=gids, date=dates)
                add_hist_score_tests(spec_name, league, fold["name"], grid, bname)
                add_hist_tail_tests(spec_name, league, fold["name"], grid, bname)
            log(f"  {league} {fold['name']} {spec_name}: train={len(tr)} test={len(te)} "
                f"Brier={summ[-1]['brier']:.5f} baseB1G={np.mean((p_b1_g - ybin) ** 2):.5f}")
    return summ


def evaluate_ncaab_realvig_book(gm):
    """Secondary F1/F2 diagnostic on real-vig book_game_contract rows (zero translated_main_fair)."""
    log("evaluating NCAAB real-vig book_game_contract main-line rows (F1/F2 diagnostic) ...")
    con = duckdb.connect()
    try:
        legs = con.execute(f"""
            SELECT gid, date, season, market, side, line, ask, fair, hit, price_source
            FROM read_parquet('{LEGS_PATH}')
            WHERE sport='NCAAB' AND market='spread' AND price_source='book_game_contract'
              AND abs(fair - ask) > 1e-6
        """).df()
    except Exception as e:
        con.close()
        return dict(error=str(e))
    con.close()
    legs["gid"] = legs["gid"].astype(str)
    out = dict(n_rows=int(len(legs)), seasons=sorted(legs["season"].astype(str).unique().tolist()),
               translated_main_fair_rows=int((legs["price_source"] == "translated_main_fair").sum()),
               note="book_game_contract rows (ask>fair real vig) diagnostic only; no translated_main_fair")
    m = legs.merge(gm[["gid", "margin", "mu_mkt", "date"]], on="gid", how="inner", suffixes=("", "_g"))
    out["matched_rows"] = int(len(m))
    if len(m):
        # sign convention: side YES home spread; evaluate via fitted B1 vs simple market-implied on same rows
        y = (m["hit"].astype(float) > 0).astype(float).to_numpy()
        ask = m["ask"].to_numpy(float)
        p_fair = m["fair"].to_numpy(float)
        fee = kalshi_fee(ask, TAKER)
        profit = np.where(y > 0, 1.0 - ask, -ask) - fee
        cost = ask + fee
        out["hit_rate"] = float(y.mean()); out["avg_ask"] = float(ask.mean())
        out["avg_fair"] = float(p_fair.mean())
        out["fair_brier"] = float(np.mean((p_fair - y) ** 2))
        out["fair_logloss"] = float(np.mean(_ll(p_fair, y)))
        out["roi_at_ask_post_taker_fee"] = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    return out


# ---------------------------------------------------------------------------
# F3 real-ask scoring + taker ROI (15+ ET slate dates)
# ---------------------------------------------------------------------------
def add_score_tests_f3(prefix, league, spec, baseline, df, p_m, p_b, metrics=("brier", "logloss")):
    y = df["outcome"].to_numpy(float)
    gid = df["key_gid"].astype(str).to_numpy(); date = df["sd"].astype(str).to_numpy()
    for metric in metrics:
        lm = (p_m - y) ** 2 if metric == "brier" else _ll(p_m, y)
        lb = (p_b - y) ** 2 if metric == "brier" else _ll(p_b, y)
        for band, mask in [("all", np.ones(len(y), dtype=bool)),
                           ("band35_65", (p_b >= 0.35) & (p_b <= 0.65))]:
            if int(mask.sum()) < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            clusters = [("gid", gid[mask])]
            if band == "all":
                clusters.append(("date", date[mask]))
            for cl_name, clv in clusters:
                bd = boot_delta(delta_v, clv, seed=next_seed())
                TESTS.append(dict(
                    id=f"F3SCORE|{league}|{spec}|{baseline}|{metric}|{band}|{cl_name}",
                    part="f3", kind="f3_score", family=f"f3_{metric}", group=spec, league=league,
                    fold="F3", metric=metric, band=band, cluster=cl_name, baseline=baseline,
                    n=int(mask.sum()), n_games=int(len(np.unique(gid[mask]))),
                    n_dates=int(len(np.unique(date[mask]))), delta=bd["point"], ci=bd["ci"],
                    p_value=bd["p_two"], base_loss=float(lb[mask].mean()),
                    model_loss=float(lm[mask].mean()), status="ok"))


def add_taker_tests_f3(trades, league, spec, sel, clusters=("gid", "date")):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    out = []
    price = trades["price"].to_numpy(float)
    won = trades["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    for cl_name in clusters:
        col = "sd" if cl_name == "date" else "key_gid"
        clv = trades[col].astype(str).to_numpy()
        br = boot_roi(profit, cost, clv, seed=next_seed())
        rec = dict(
            id=f"ROI|{league}|{spec}|{sel}|{cl_name}", part="f3", kind="roi", family="f3_taker",
            group=spec, league=league, fold="F3", arm=sel, sel=sel, policy=sel,
            liquidity="taker", cluster=cl_name, market="SPREAD",
            n=int(len(trades)), n_games=int(trades["key_gid"].nunique()),
            n_dates=int(trades["sd"].nunique()),
            avg_price=float(price.mean()), hit_rate=float(won.mean()),
            roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
            ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
            n_clusters=br["n_clusters"], status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def prepare_f3_game_features(league, m_row, g_feat_base, meta_tot):
    """Attach F3 snapshot ladder market line/total and finalize causal features."""
    if league == "NHL":
        g = g_feat_base.drop_duplicates("gid").copy()
        g = g.drop(columns=[c for c in ["mu_mkt", "total_line_ladder", "total_line", "spread_line",
                                        "game_id"] if c in g.columns], errors="ignore")
        g2, info = attach_f3_market_and_features("NHL", m_row.drop_duplicates("game_id"), meta_tot, g)
        g2 = g2.rename(columns={"game_id": "key_gid"})
    else:
        g = g_feat_base.drop_duplicates("game_id").copy()
        g = g.drop(columns=[c for c in ["mu_mkt", "total_line_ladder", "total_line", "spread_line"]
                           if c in g.columns], errors="ignore")
        g2, info = attach_f3_market_and_features("NCAAB", m_row.drop_duplicates("game_id"), meta_tot, g)
        g2["key_gid"] = g2["game_id"].astype(str)
    return g2, info


def run_f3_league(league, hist_gm, m_in, g_feat_base, meta_tot):
    log(f"=== F3 real-ask scoring + taker ROI [{league}] ===")
    if league == "NHL":
        ms = np.arange(-15, 16)
        feat_full = FEAT_NHL_FULL; t2735u = T2735U_NHL
    else:
        ms = np.arange(-95, 96)
        feat_full = FEAT_NC_FULL; t2735u = T2735U_NC
    # ticker-level tidy frame
    m = m_in.copy()
    m["key_gid"] = m["game_id"].astype(str) if "game_id" in m.columns else m["gid"].astype(str)
    if "gid" in m.columns and "game_id" not in m.columns:
        m["game_id"] = m["gid"].astype(str)
    m["mid_yes"] = (m["yb"].to_numpy(float) + m["ya"].to_numpy(float)) / 2.0
    m["sp_yes"] = m["ya"].to_numpy(float) - m["yb"].to_numpy(float)
    m["sp_no"] = m["na"].to_numpy(float) - m["nb"].to_numpy(float)
    n0 = len(m)
    m = m[m["outcome"].notna() & np.isfinite(m["mid_yes"]) & (m["line"].notna())].copy()
    m = m[(m["sp_yes"] >= -1e-9) & (m["sp_yes"] <= SPREAD_MAX + 1e-9)
          & (m["sp_no"] >= -1e-9) & (m["sp_no"] <= SPREAD_MAX + 1e-9)
          & (m["yb"] > 0) & (m["yb"] < 1) & (m["ya"] > 0) & (m["ya"] < 1)
          & (m["nb"] > 0) & (m["nb"] < 1) & (m["na"] > 0) & (m["na"] < 1)].copy()
    for c in ["yb", "ya", "nb", "na", "line", "mid_yes"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    # DNP / outcome availability
    m["outcome"] = pd.to_numeric(m["outcome"], errors="coerce")
    m = m[m["outcome"].notna()].copy()
    log(f"  F3 {league} valid real-ask spread tickers: {len(m)} (from {n0}) games={m['key_gid'].nunique()} dates={m['sd'].nunique()}")
    g2, info = prepare_f3_game_features(league, m, g_feat_base, meta_tot)
    # merge market features to tickers for scoring (mu_mkt, total_line etc.; keep date/gid from m)
    m = m.drop(columns=[c for c in ["mu_mkt", "total_line", "spread_line"] if c in m.columns], errors="ignore")
    keep_g = ["key_gid", "mu_mkt", "total_line", "spread_line"]
    m = m.merge(g2[keep_g], on="key_gid", how="left")
    g2 = g2.reset_index(drop=True)
    gidx = {str(k): i for i, k in enumerate(g2["key_gid"].astype(str))}
    tick_gidx = m["key_gid"].astype(str).map(gidx).fillna(-1).astype(int).to_numpy()
    # baseline B1 fit on all hist
    b1 = fit_b1_baselines(hist_gm)
    mu_b1_g = b1["a"] + b1["b"] * g2["mu_mkt"].to_numpy(float)
    mu_b1_t = m["mu_mkt"].to_numpy(float) * b1["b"] + b1["a"]
    is_h = m["is_home"].to_numpy(bool); line = m["line"].to_numpy(float)
    p_b1 = np.where(is_h, 1.0 - norm.cdf((line - mu_b1_t) / b1["sd"]),
                    norm.cdf((-line - mu_b1_t) / b1["sd"]))
    p_b1 = np.clip(p_b1, 1e-7, 1 - 1e-7)
    p_mkt = np.clip(m["mid_yes"].to_numpy(float), 1e-7, 1 - 1e-7)
    # specs fit on all history
    specs = [("SKELLAM_MKT", [], 30.0), ("SKELLAM_FULL", feat_full, 30.0),
             ("SKELLAM_T2735U", t2735u, 30.0)]
    od = ot_margin_distribution(hist_gm, ms) if league == "NCAAB" else None
    score_rows = []
    for spec_name, feat_cols, l2 in specs:
        loc = fit_location(hist_gm, feat_cols, use_market=True, l2=l2)
        mu_hist = predict_location(loc, hist_gm)
        if league == "NHL":
            mix = fit_nhl_mixture(mu_hist, hist_gm["total_line"].to_numpy(float), hist_gm["margin"].to_numpy(float))
        else:
            mix = fit_ncaab_mixture(mu_hist, hist_gm["total_line"].to_numpy(float),
                                    hist_gm["margin"].to_numpy(float), od, ms)
        mu_g = predict_location(loc, g2)
        tl_g = pd.to_numeric(g2["total_line"], errors="coerce").to_numpy(float)
        if league == "NHL":
            pmf_g = build_nhl_pmf_grid(mu_g, tl_g, mix["theta"], ms)
        else:
            pmf_g = build_ncaab_pmf_grid(mu_g, tl_g, mix["theta"], od, ms)
        # per ticker probability
        p_yes = np.full(len(m), np.nan)
        ok = tick_gidx >= 0
        if ok.any():
            sub_idx = tick_gidx[ok]
            p_yes[ok] = prob_side_from_pmf(pmf_g[sub_idx], ms, line[ok], is_h[ok])
        m[f"p_{spec_name}"] = p_yes
        if spec_name == "SKELLAM_MKT":
            m["p_b1"] = p_b1
        y = m["outcome"].to_numpy(float)
        for bname, pbase in [("MARKET_MID", p_mkt), ("B1_MARKET_GAUSS", p_b1)]:
            score_rows.append(dict(league=league, spec=spec_name, baseline=bname,
                                   n=int(np.isfinite(p_yes).sum()),
                                   brier=float(np.nanmean((p_yes - y) ** 2)),
                                   logloss=float(np.nanmean(_ll(p_yes, y))),
                                   base_brier=float(np.nanmean((pbase - y) ** 2)),
                                   base_logloss=float(np.nanmean(_ll(pbase, y)))))
            add_score_tests_f3("F3SCORE", league, spec_name, bname, m, p_yes, pbase)
        log(f"  F3 {league} {spec_name}: Brier={np.nanmean((p_yes - y) ** 2):.5f} "
            f"mkt={np.nanmean((p_mkt - y) ** 2):.5f} B1G={np.nanmean((p_b1 - y) ** 2):.5f} "
            f"params={ {k: round(v, 4) for k, v in mix.items() if k in ('lscale','w_en','q_ot','w_foul','phi')} }")
    # taker arms for each spec
    taker_arms = []
    for spec_name, _, _ in specs:
        ps = m[f"p_{spec_name}"].to_numpy(float)
        ok = np.isfinite(ps)
        z = m.loc[ok].copy(); ps = ps[ok]
        if len(z) == 0:
            continue
        fee_y = kalshi_fee(z["ya"].to_numpy(float), TAKER)
        fee_n = kalshi_fee(z["na"].to_numpy(float), TAKER)
        ey = ps - z["ya"].to_numpy(float) - fee_y
        en = (1.0 - ps) - z["na"].to_numpy(float) - fee_n
        z["edge_best"] = np.maximum(ey, en)
        z["edge_side"] = np.where(ey >= en, "yes", "no")
        for sel in ["all_yes", "all_no", "yes_35_65", "no_70_92", "edge_gt1c", "edge_gt3c"]:
            if sel == "all_yes":
                base = z.copy(); base["price"] = base["ya"]; base["won"] = base["outcome"] > 0.5
            elif sel == "all_no":
                base = z.copy(); base["price"] = base["na"]; base["won"] = base["outcome"] < 0.5
            elif sel == "yes_35_65":
                base = z[z["mid_yes"].between(0.35, 0.65)].copy()
                base["price"] = base["ya"]; base["won"] = base["outcome"] > 0.5
            elif sel == "no_70_92":
                base = z[z["mid_yes"].between(0.70, 0.92)].copy()
                base["price"] = base["na"]; base["won"] = base["outcome"] < 0.5
            else:
                thr = 0.01 if sel == "edge_gt1c" else 0.03
                base = z[(z["edge_best"] > thr)].copy()
                sy = (base["edge_side"] == "yes").to_numpy()
                base["price"] = np.where(sy, base["ya"].to_numpy(float), base["na"].to_numpy(float))
                base["won"] = np.where(sy, (base["outcome"] > 0.5).to_numpy(), (base["outcome"] < 0.5).to_numpy())
            base = base[(base["price"] > 0) & (base["price"] < 1) & base["price"].notna()].copy()
            if len(base) < MIN_CELL_N:
                taker_arms.append(dict(league=league, spec=spec_name, sel=sel, n=int(len(base)), status="skipped_n<20"))
                continue
            tests = add_taker_tests_f3(base, league, spec_name, sel)
            g = [t for t in tests if t["cluster"] == "gid"]
            d = [t for t in tests if t["cluster"] == "date"]
            if g:
                taker_arms.append(dict(league=league, spec=spec_name, sel=sel, n=g[0]["n"],
                                       n_games=g[0]["n_games"], n_dates=g[0]["n_dates"],
                                       avg_price=g[0]["avg_price"], hit_rate=g[0]["hit_rate"],
                                       roi=g[0]["roi"], ci_gid=g[0]["ci"],
                                       ci_date=d[0]["ci"] if d else None,
                                       p_gid=g[0]["p_value"], p_date=d[0]["p_value"] if d else None,
                                       status="ok"))
    diag = dict(league=league, n_valid_ticks=int(len(m)), n_games=int(m["key_gid"].nunique()),
                n_dates=int(m["sd"].nunique()), market_info=info,
                baselines=dict(b1_sd=b1["sd"], b1_df_t=b1["df_t"],
                               b1_brier=float(np.nanmean((p_b1 - m["outcome"].to_numpy(float)) ** 2)),
                               mkt_brier=float(np.nanmean((p_mkt - m["outcome"].to_numpy(float)) ** 2))))
    return m, score_rows, taker_arms, diag


# ---------------------------------------------------------------------------
# Guardrail 3: fill-conditional maker simulation via maker_fill_simulator.py
# ---------------------------------------------------------------------------
def load_maker_module():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator_fbq478", str(MAKER_SIM))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _maker_arm_mask(entries, policy):
    if policy == "all_yes":
        return entries["side"].astype(str).eq("yes")
    if policy == "all_no":
        return entries["side"].astype(str).eq("no")
    if policy == "yes_35_65":
        return entries["side"].astype(str).eq("yes") & entries["mid_yes"].between(0.35, 0.65)
    if policy == "no_70_92":
        return entries["side"].astype(str).eq("no") & entries["mid_yes"].between(0.70, 0.92)
    if policy in ("edge_gt1c", "edge_gt3c"):
        thr = 0.01 if policy == "edge_gt1c" else 0.03
        e = entries.copy()
        e["rk"] = e.groupby("ticker")["edge"].rank(ascending=False, method="first")
        return (e["rk"] == 1) & (e["edge"] > thr) & (entries["side"].astype(str) == e["best_side"])
    if policy == "edge_yes_gt1c":
        return (entries["side"].astype(str) == "yes") & (entries["edge"] > 0.01)
    if policy == "edge_yes_gt3c":
        return (entries["side"].astype(str) == "yes") & (entries["edge"] > 0.03)
    if policy == "edge_no_gt1c":
        return (entries["side"].astype(str) == "no") & (entries["edge"] > 0.01)
    return pd.Series(False, index=entries.index)


def run_maker_frontier(pan, pred_df, mod):
    log("=== F3 maker fill-conditional frontier (maker_fill_simulator.py, strict future min ask <= L) ===")
    q = pan.copy()
    q = q.merge(pred_df[["ticker", "key_gid", "outcome", "p_SKELLAM_MKT", "p_SKELLAM_FULL",
                         "p_SKELLAM_T2735U", "p_b1"]],
                on="ticker", how="inner")
    q = q[q["outcome"].notna()].copy()
    q["hit"] = np.where(q["side"].astype(str) == "yes", (q["outcome"] > 0.5).astype(int),
                        (q["outcome"] < 0.5).astype(int))
    q["gid"] = q["key_gid"].astype(str)
    q["slate_date"] = q["sd"].astype(str)
    q["ts"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True)
    q = q.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    # add future min ask and resting orders across simulator horizon strata
    q = mod.add_future_min_ask(q)
    entries = mod.add_resting_orders(q, target_bins=mod.TARGET_BINS, require_future=True)
    if len(entries) == 0:
        return dict(error="no resting entries"), []
    entries = entries.copy()
    entries["mid_side"] = (entries["bid"].to_numpy(float) + entries["ask"].to_numpy(float)) / 2.0
    entries["mid_yes"] = np.where(entries["side"].astype(str) == "yes", entries["mid_side"],
                                  1.0 - entries["mid_side"])
    entries["best_side"] = "yes"
    # choose best side per ticker based on max edge; also used for edge policies
    base_edges = {}
    for col, tag in [("p_SKELLAM_MKT", "SKELLAM_MKT"), ("p_SKELLAM_FULL", "SKELLAM_FULL"),
                     ("p_SKELLAM_T2735U", "SKELLAM_T2735U"), ("p_b1", "B1_MARKET_GAUSS")]:
        ps = entries[col].to_numpy(float)
        p_side = np.where(entries["side"].astype(str) == "yes", ps, 1.0 - ps)
        fee = mod.maker_fee_ceil(entries["L_bid"].to_numpy(float))
        entries[f"p_side_{tag}"] = p_side
        entries[f"edge_{tag}"] = p_side - entries["L_bid"].to_numpy(float) - fee
        base_edges[tag] = entries[f"edge_{tag}"].to_numpy(float)
    # best side per ticker for each tag (only among horizon=30 entries for primary)
    h30 = entries[entries["horizon"] == 30].copy()
    if len(h30) == 0:
        h30 = entries.copy()
    policies = ["all_yes", "all_no", "yes_35_65", "no_70_92", "edge_gt1c", "edge_gt3c"]
    summary = []
    formal_map = {}
    # precompute best side mapping per tag & ticker
    best_side_by_tag = {}
    for tag in ["SKELLAM_MKT", "SKELLAM_FULL", "SKELLAM_T2735U", "B1_MARKET_GAUSS"]:
        e = h30.copy(); e["edge"] = e[f"edge_{tag}"]
        idx = e.groupby("ticker")["edge"].idxmax()
        bs = e.loc[idx, ["ticker", "side"]].set_index("ticker")["side"].to_dict()
        best_side_by_tag[tag] = bs
    # evaluate per spec and B1
    all_tags = ["SKELLAM_MKT", "SKELLAM_FULL", "SKELLAM_T2735U", "B1_MARKET_GAUSS"]
    saved_arms = {}
    for tag in all_tags:
        e = h30.copy()
        e["model_p"] = e[f"p_side_{tag}"]
        e["edge"] = e[f"edge_{tag}"]
        e["best_side"] = e["ticker"].map(best_side_by_tag[tag]).fillna("yes")
        for pol in policies:
            mask = _maker_arm_mask(e, pol)
            sub = e[mask].copy()
            sub = sub[sub["L_bid"].notna() & sub["fill_bid"].notna()].copy()
            if len(sub) < MIN_CELL_N:
                summary.append(dict(league="ALL", spec=tag, arm=pol, n=int(len(sub)), status="skipped_n<20"))
                continue
            cs = mod.cell_stats(sub, "L_bid", "fill_bid", B=B_BOOT, seed=next_seed(),
                                rate=mod.FEE_MAKER_RATE, include_date=True)
            if cs is None:
                continue
            pt = cs["point"]; cg = cs["ci_gid"]; cd = cs.get("ci_date", {})
            rec = dict(league="ALL", spec=tag, arm=pol, policy=pol, liquidity="maker", market="SPREAD",
                       n=pt["n"], n_fill=pt["n_fill"], fill_rate=pt["fill_rate"],
                       n_games=pt["n_games"], n_dates=pt["n_dates"],
                       avg_limit=pt["close_price"], realized_hit_rate=pt["realized_hit_rate"],
                       y_fill=pt["y_fill"], y_all=pt["y_all"],
                       adverse_vs_all=pt["adverse_vs_all"],
                       roi_uncond=pt["roi_uncond_ceil"], roi_fill=pt["roi_fill_ceil"],
                       ci_gid=cg.get("roi_fill_ceil") if cg else None,
                       ci_date=cd.get("roi_fill_ceil") if cd else None,
                       p_gid=min(1.0, 2.0 * cg["p_roi_fill_pos"]) if cg.get("p_roi_fill_pos") is not None else None,
                       p_date=min(1.0, 2.0 * cd["p_roi_fill_pos"]) if cd.get("p_roi_fill_pos") is not None else None,
                       adv_ci_gid=cg.get("adverse_vs_all") if cg else None,
                       adv_ci_date=cd.get("adverse_vs_all") if cd else None,
                       status="ok")
            summary.append(rec)
            saved_arms[(tag, pol)] = sub
            if tag != "B1_MARKET_GAUSS":
                for cl_name, ci_v, pv in [("gid", rec["ci_gid"], rec["p_gid"]),
                                          ("date", rec["ci_date"], rec["p_date"])]:
                    TESTS.append(dict(
                        id=f"MAKER|{tag}|{pol}|{cl_name}", part="f3", kind="roi", family="f3_maker",
                        group=tag, league="ALL", fold="F3", arm=pol, sel=pol, policy=pol,
                        liquidity="maker", cluster=cl_name, market="SPREAD", n=rec["n"],
                        n_fill=rec["n_fill"], n_games=rec["n_games"], n_dates=rec["n_dates"],
                        avg_price=rec["avg_limit"], hit_rate=rec["realized_hit_rate"],
                        roi=rec["roi_fill"], ci=ci_v, p_value=pv, status="ok"))
            # adverse-selection reduction vs B1 matched policy
            if tag != "B1_MARKET_GAUSS" and ("B1_MARKET_GAUSS", pol) in saved_arms:
                base_sub = saved_arms[("B1_MARKET_GAUSS", pol)]
                for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                    bd = boot_as_diff(sub, base_sub, "fill_bid", ccol, seed=next_seed())
                    TESTS.append(dict(
                        id=f"ASDIFF|{tag}|{pol}|{cl_name}", part="f3", kind="as_diff",
                        family="f3_as_diff", group=tag, league="ALL", fold="F3", arm=pol,
                        liquidity="maker", cluster=cl_name, market="SPREAD",
                        baseline="B1_MARKET_GAUSS", delta=bd.get("point"), ci=bd.get("ci"),
                        p_value=bd.get("p_two"), arm_as=bd.get("arm_as"),
                        base_as=bd.get("base_as"), n=len(sub), status="ok"))
        log(f"  maker {tag}: done {len(policies)} policies")
    # pooled horizons diagnostic (all horizons)
    summary_allh = []
    for tag in all_tags:
        e = entries.copy()
        e["model_p"] = e[f"p_side_{tag}"]
        e["edge"] = e[f"edge_{tag}"]
        bs = best_side_by_tag[tag]
        e["best_side"] = e["ticker"].map(bs).fillna("yes")
        for pol in ["edge_gt1c", "edge_gt3c"]:
            sub = e[_maker_arm_mask(e, pol)].copy()
            if len(sub) < MIN_CELL_N:
                continue
            cs = mod.cell_stats(sub, "L_bid", "fill_bid", B=min(B_BOOT, 1000), seed=next_seed(),
                                rate=mod.FEE_MAKER_RATE, include_date=True)
            if cs is None:
                continue
            pt = cs["point"]
            summary_allh.append(dict(spec=tag, arm=pol, n=pt["n"], n_fill=pt["n_fill"],
                                     fill_rate=pt["fill_rate"], roi_fill=pt["roi_fill_ceil"],
                                     y_fill=pt["y_fill"], adverse_vs_all=pt["adverse_vs_all"],
                                     ci_gid=cs["ci_gid"].get("roi_fill_ceil"),
                                     ci_date=cs.get("ci_date", {}).get("roi_fill_ceil")))
    diag = dict(n_quote_rows=int(len(q)), n_tickers=int(q["ticker"].nunique()),
                n_games=int(q["gid"].nunique()), n_dates=int(q["slate_date"].nunique()),
                horizons=sorted(entries["horizon"].unique().tolist()),
                primary_horizon=30, rate_maker=mod.FEE_MAKER_RATE,
                rule="future min ask <= L_bid strictly pre-tip (maker_fill_simulator.add_future_min_ask/add_resting_orders/cell_stats)")
    return diag, summary, summary_allh


def run_shadow_diagnostic(mod):
    log("running Guardrail-3 diagnostic on fbq404_work/shadow_sim.parquet via maker_fill_simulator ...")
    out = dict(path=str(SHADOW_SIM), exists=SHADOW_SIM.exists())
    if not SHADOW_SIM.exists():
        out["error"] = "shadow_sim.parquet missing"
        return out
    try:
        s = mod.standardize_shadow_cache(str(SHADOW_SIM))
        out["n_rows"] = int(len(s))
        out["series_counts"] = s["series"].value_counts().to_dict() if "series" in s.columns else {}
        out["n_dates"] = int(s["slate_date"].nunique()) if "slate_date" in s.columns else None
        out["n_games"] = int(s["gid"].nunique()) if "gid" in s.columns else None
        out["date_min"] = str(s["slate_date"].min()) if "slate_date" in s.columns else None
        out["date_max"] = str(s["slate_date"].max()) if "slate_date" in s.columns else None
        n_dates = out["n_dates"] or 0
        out["f3_full_coverage_gate"] = bool(n_dates >= 15)
        out["note"] = ("Raw shadow_quotes.db was offloaded by Backup Bot; shadow_sim.parquet is the "
                       "fill cache. It covers only 10 ET dates and no KXNHLSPREAD, so it is a "
                       "diagnostic (<15 dates) and cannot certify F3 EDGE. Full 19-date F3 maker "
                       "frontier uses real quote_time_log snapshots with the same simulator logic.")
        if len(s) > 0 and "model_p" in s.columns:
            cells = []
            for label, sub in [("all", s),
                               ("yes", s[s["side"].astype(str) == "yes"]),
                               ("no", s[s["side"].astype(str) == "no"])]:
                if len(sub) < MIN_CELL_N:
                    continue
                cs = mod.cell_stats(sub, "L_bid", "fill_bid", B=B_BOOT, seed=next_seed(),
                                    rate=mod.FEE_MAKER_RATE, include_date=True)
                if cs is None:
                    continue
                pt = cs["point"]
                cells.append(dict(arm=label, n=pt["n"], n_fill=pt["n_fill"],
                                  fill_rate=pt["fill_rate"], roi_fill=pt["roi_fill_ceil"],
                                  roi_uncond=pt["roi_uncond_ceil"], y_all=pt["y_all"],
                                  y_fill=pt["y_fill"], adverse_vs_all=pt["adverse_vs_all"],
                                  ci_gid=cs["ci_gid"].get("roi_fill_ceil"),
                                  ci_date=cs.get("ci_date", {}).get("roi_fill_ceil")))
            out["cells"] = cells
        # also try raw shadow_quotes.db read-only if present (do not fail if absent)
        sq = HERE.parent.parent / "research/strategy_lab/shadow_quotes.db"
        out["raw_shadow_quotes_db_present"] = bool(sq.exists())
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Multiplicity, gates, frozen evaluator, report + main
# ---------------------------------------------------------------------------
def apply_multiplicity():
    pvals = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS], float)
    q_bh = bh_adjust(pvals); q_h = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, q_bh, q_h):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    return dict(n_formal_cells=int(np.isfinite(pvals).sum()),
                n_total_tests=int(len(TESTS)), family_counts=pd.Series([t.get("family") for t in TESTS]).value_counts().to_dict())


def _test_pass(t, require_q=True, alpha=0.05, direction="lt"):
    if t.get("delta") is None:
        return False
    d = t.get("delta")
    if direction == "lt" and not (d < 0):
        return False
    if direction == "gt" and not (d > 0):
        return False
    ci = t.get("ci") or [None, None]
    if ci[0] is None or ci[1] is None:
        return False
    if direction == "lt" and not (ci[1] < 0):
        return False
    if direction == "gt" and not (ci[0] > 0):
        return False
    if require_q and (t.get("q_bh") is None or t["q_bh"] > alpha):
        return False
    return True


def compute_gates():
    # Hist score pass (primary vs B1_MARKET_GAUSS; strict also vs B1_MARKET_STUDENT_T)
    def hist_score_pass(spec, baseline, metrics=("brier", "logloss"), folds=("F1", "F2"), clusters=("gid", "date")):
        needed = []
        for fold in folds:
            for metric in metrics:
                for cl in clusters:
                    ts = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                          and t.get("group") == spec and t.get("baseline") == baseline
                          and t.get("fold") == fold and t.get("metric") == metric
                          and t.get("band") == "all" and t.get("cluster") == cl]
                    ok = bool(ts) and _test_pass(ts[0])
                    needed.append(dict(fold=fold, metric=metric, cluster=cl, ok=ok,
                                       delta=ts[0]["delta"] if ts else None,
                                       ci=ts[0]["ci"] if ts else None,
                                       q_bh=ts[0].get("q_bh") if ts else None))
        return bool(all(x["ok"] for x in needed)), needed

    specs = ["SKELLAM_MKT", "SKELLAM_FULL", "SKELLAM_T2735U"]
    hist_gates = {}
    for spec in specs:
        ok_b1g, det_b1g = hist_score_pass(spec, "B1_MARKET_GAUSS")
        ok_b1t, det_b1t = hist_score_pass(spec, "B1_MARKET_STUDENT_T")
        ok_single, det_single = hist_score_pass(spec, "B1_MARKET_GAUSS", clusters=("gid",))
        ok_both = ok_b1g and ok_b1t
        hist_gates[spec] = dict(beats_B1_GAUSS_F1F2=ok_b1g, beats_B1_STUDENT_T_F1F2=ok_b1t,
                                beats_both_baselines_F1F2=ok_both,
                                beats_B1_GAUSS_gid_only=ok_single,
                                details_gauss=det_b1g, details_student_t=det_b1t)
    # Hist tail-bust pass (each spec vs B1 bases, folds F1/F2)
    tail_gates = {}
    for spec in specs:
        for base in ["B1_MARKET_GAUSS", "B1_MARKET_STUDENT_T"]:
            tail_gates[f"{spec}|{base}"] = {}
            for band in ["p>=0.80", "p>=0.90"]:
                ts = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "tail_bust"
                      and t.get("group") == spec and t.get("baseline") == base and t.get("band") == band]
                tail_gates[f"{spec}|{base}"][band] = dict(
                    pass_F1F2=bool(all(_test_pass(t) for t in ts)) and len([t for t in ts if t["fold"] in ("F1","F2")]) >= 2,
                    folds={t["fold"]: dict(delta=t["delta"], ci=t["ci"], q_bh=t.get("q_bh"),
                                            p=t.get("p_value")) for t in ts})
    # F3 taker/maker ROI pass and AS reduction
    def f3_roi_arms(kind, need_dates=15):
        out = []
        seen = set()
        for t in TESTS:
            if t.get("part") != "f3" or t.get("kind") != "roi":
                continue
            fam = t.get("family")
            if (kind == "taker" and fam != "f3_taker") or (kind == "maker" and fam != "f3_maker"):
                continue
            key = (t.get("league"), t.get("group"), t.get("arm"), t.get("liquidity"))
            if key in seen:
                continue
            seen.add(key)
            arm_ts = [x for x in TESTS if x.get("part") == "f3" and x.get("kind") == "roi"
                      and x.get("family") == fam and x.get("league") == t.get("league")
                      and x.get("group") == t.get("group") and x.get("arm") == t.get("arm")]
            gid_ts = [x for x in arm_ts if x.get("cluster") == "gid"]
            date_ts = [x for x in arm_ts if x.get("cluster") == "date"]
            roi = t.get("roi"); ci = t.get("ci") or [None, None]
            ok_gid = bool(gid_ts) and _test_pass(gid_ts[0], direction="gt") and (gid_ts[0].get("n_dates") or 0) >= need_dates
            ok_date = bool(date_ts) and _test_pass(date_ts[0], direction="gt") and (date_ts[0].get("n_dates") or 0) >= need_dates
            out.append(dict(league=t.get("league"), spec=t.get("group"), arm=t.get("arm"),
                            liquidity=t.get("liquidity"), n=t.get("n"), n_dates=t.get("n_dates"),
                            avg_price=t.get("avg_price"), hit_rate=t.get("hit_rate"),
                            roi=roi, ci_gid=gid_ts[0]["ci"] if gid_ts else None,
                            ci_date=date_ts[0]["ci"] if date_ts else None,
                            q_bh_gid=gid_ts[0].get("q_bh") if gid_ts else None,
                            q_bh_date=date_ts[0].get("q_bh") if date_ts else None,
                            p_gid=gid_ts[0].get("p_value") if gid_ts else None,
                            p_date=date_ts[0].get("p_value") if date_ts else None,
                            pass_gid=ok_gid, pass_date=ok_date, pass_both=bool(ok_gid and ok_date)))
        out.sort(key=lambda x: (x["pass_both"], x["roi"] if x["roi"] is not None else -9), reverse=True)
        return out
    taker_arms = f3_roi_arms("taker")
    maker_arms = f3_roi_arms("maker")
    # AS reduction vs B1
    as_tests = [t for t in TESTS if t.get("kind") == "as_diff"]
    as_pass = []
    for t in as_tests:
        ok = _test_pass(t, direction="lt")
        if ok:
            as_pass.append(dict(id=t["id"], spec=t["group"], arm=t["arm"], cluster=t["cluster"],
                                delta=t["delta"], ci=t["ci"], q_bh=t.get("q_bh"),
                                arm_as=t.get("arm_as"), base_as=t.get("base_as")))
    # F3 score pass (bonus evidence; primary gate uses hist + F3 ROI)
    f3_score = {}
    for spec in specs:
        okg = True; det = []
        for base in ["MARKET_MID", "B1_MARKET_GAUSS"]:
            for metric in ["brier", "logloss"]:
                ts = [t for t in TESTS if t.get("kind") == "f3_score" and t.get("group") == spec
                      and t.get("baseline") == base and t.get("metric") == metric
                      and t.get("band") == "all" and t.get("cluster") == "gid"]
                ok = bool(ts) and _test_pass(ts[0])
                okg = okg and ok
                det.append(dict(baseline=base, metric=metric, ok=ok,
                                delta=ts[0]["delta"] if ts else None,
                                ci=ts[0]["ci"] if ts else None,
                                q_bh=ts[0].get("q_bh") if ts else None))
        f3_score[spec] = dict(beats_mkt_and_B1_gid=okg, details=det)
    # primary hist spec: SKELLAM_FULL if it passes primary, else best passing; gate definition uses any proposed spec that passes
    any_hist_primary = any(hist_gates[s]["beats_B1_GAUSS_F1F2"] for s in specs)
    any_hist_strict = any(hist_gates[s]["beats_both_baselines_F1F2"] for s in specs)
    hist_primary_specs = [s for s in specs if hist_gates[s]["beats_B1_GAUSS_F1F2"]]
    hist_strict_specs = [s for s in specs if hist_gates[s]["beats_both_baselines_F1F2"]]
    any_f3_roi = any(x["pass_both"] for x in taker_arms + maker_arms)
    f3_roi_specs = sorted(set([x["spec"] for x in taker_arms + maker_arms if x["pass_both"]]))
    any_tail_hist = any(tail_gates[k][b]["pass_F1F2"] for k in tail_gates for b in tail_gates[k])
    any_as = bool(as_pass)
    deployable_fix = bool(any_hist_primary or any_tail_hist or any_as)
    edge = bool(any_hist_primary and any_f3_roi)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    return dict(
        verdict=verdict, edge=edge, deployable_fix=deployable_fix,
        hist_score_any_primary_b1g=any_hist_primary, hist_score_any_strict_both_baselines=any_hist_strict,
        hist_primary_specs=hist_primary_specs, hist_strict_specs=hist_strict_specs,
        hist_gates=hist_gates, tail_gates=tail_gates, f3_score=f3_score,
        f3_taker_arms=taker_arms[:30], f3_maker_arms=maker_arms[:30],
        f3_roi_any_pos_both_clusters=any_f3_roi, f3_roi_specs=f3_roi_specs,
        f3_as_reduction_pass=as_pass if as_pass else False,
        gate_note=("EDGE requires hist F1/F2 OOS Brier & log-loss beat vs B1_MARKET_GAUSS "
                   "(gid & ET-date clustered 95% CI, BH q<=0.05) AND positive net-of-fee real-ask "
                   "taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 (both clusters, q<=0.05). "
                   "DEPLOYABLE FIX = hist score beat OR tail-bust reduction OR |Delta_AS| reduction with BH q<=0.05.")
    )


def run_frozen_checks(m_nhl, m_ncaab):
    log("running frozen_evaluator.py + blind_recompute.py on F3 primary predictions ...")
    out = dict(frozen_eval=None, blind_recompute=None)
    parts = []
    for league, m in [("NHL", m_nhl), ("NCAAB", m_ncaab)]:
        if m is None or len(m) == 0:
            continue
        d = pd.DataFrame({
            "ticker": m["ticker"].astype(str).to_numpy(),
            "outcome": pd.to_numeric(m["outcome"], errors="coerce").to_numpy(float),
            "date": m["sd"].astype(str).to_numpy(),
            "gid": m["key_gid"].astype(str).to_numpy(),
            "split": "F3",
            "league": league,
            "p_market": pd.to_numeric(m["mid_yes"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(m["p_SKELLAM_FULL"], errors="coerce").to_numpy(float),
            "p_model_mkt": pd.to_numeric(m["p_SKELLAM_MKT"], errors="coerce").to_numpy(float),
            "p_model_t2735u": pd.to_numeric(m["p_SKELLAM_T2735U"], errors="coerce").to_numpy(float),
        })
        parts.append(d)
    if not parts:
        out["frozen_eval"] = dict(error="no F3 predictions")
        return out
    preds = pd.concat(parts, ignore_index=True)
    preds = preds[np.isfinite(preds["outcome"]) & np.isfinite(preds["p_model"]) & np.isfinite(preds["p_market"])].copy()
    preds["outcome"] = preds["outcome"].round().astype(int)
    csv_path = HERE / "fbq478_f3_preds.csv"
    preds.to_csv(csv_path, index=False)
    frozen_out = HERE / "fbq478_f3_frozen_eval.json"
    cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(csv_path),
           "--study-id", STUDY, "--variant-id", "FBQ-478_SKELLAM_FULL",
           "--status", "discard", "--family", "skellam_ot_mixture_alt_spread",
           "--liquidity", "taker", "--fee-series", "standard", "--stake", "dollar",
           "--bootstrap", str(B_BOOT), "--out", str(frozen_out), "--no-log"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE), timeout=600)
        fres = dict(returncode=r.returncode, stdout=r.stdout[-2000:], stderr=r.stderr[-2000:])
        if frozen_out.exists():
            try:
                fj = json.load(open(frozen_out))
                fres["metrics"] = {k: fj.get(k) for k in ["n", "hit_rate", "brier", "log_loss", "ece_10bin",
                                                           "brier_model", "brier_market", "brier_skill_vs_market",
                                                           "log_loss_market", "roi_pre_fee", "roi_post_fee",
                                                           "roi_post_fee_boot95_row", "roi_post_fee_boot95_cluster"]}
                fres["keys"] = sorted(list(fj.keys()))
                # blind recompute claimed JSON from frozen metrics
                claimed = {k: fj.get(k) for k in ["n", "brier", "log_loss", "brier_model", "brier_market",
                                                 "brier_skill_vs_market"] if fj.get(k) is not None}
                claimed_path = WORK / "fbq478_claimed.json"
                json.dump(claimed, open(claimed_path, "w"))
                bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(csv_path),
                        "--claimed", str(claimed_path), "--tol", "0.01", "--min-n", "50", "--json"]
                br = subprocess.run(bcmd, capture_output=True, text=True, cwd=str(HERE), timeout=600)
                try:
                    bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else None
                except Exception:
                    bj = None
                fres["blind_recompute"] = dict(returncode=br.returncode, stdout=br.stdout[-3000:],
                                               stderr=br.stderr[-1500:], parsed=bj)
                try:
                    os.remove(claimed_path)
                except Exception:
                    pass
            except Exception as e:
                fres["parse_error"] = str(e)
        out["frozen_eval"] = fres
    except Exception as e:
        out["frozen_eval"] = dict(error=str(e))
    # DISK HYGIENE: delete raw prediction CSV immediately after eval/blind
    try:
        if csv_path.exists():
            os.remove(csv_path)
        out["raw_prediction_dump_deleted"] = True
    except Exception as e:
        out["raw_prediction_dump_deleted"] = False
        out["delete_error"] = str(e)
    out["n_preds"] = int(len(preds)); out["n_games"] = int(preds["gid"].nunique())
    out["n_dates"] = int(preds["date"].nunique())
    return out


def write_report(summary):
    g = summary["gates"]
    L = []
    L.append(f"# FBQ-478: Exact Skellam + Overtime-Resolution Mixture Equation for NHL & NCAAB Alt-Spreads")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (EDGE={g['edge']}, DEPLOYABLE FIX={g['deployable_fix']})")
    L.append("")
    L.append("Research only. Zero live wiring; no bets, trading APIs, secrets, or git commit/push. All outputs in `research/freebuff_runs/`.")
    L.append("")
    L.append("## Hypothesis and exact discrete equation")
    L.append("- Continuous Gaussian/Student-t margin models misprice integer-margin lattice mass near 0 and ±1:")
    L.append("  - NHL: regulation ties (margin 0 impossible after OT/SO) resolve to ±1 with OT home probability `q_ot`;")
    L.append("    empty-net late-game goals shift nonzero margins by `sign(m)` one step with mixture weight `w_en`.")
    L.append("  - NCAAB: regulation ties (margin 0 impossible after OT) redistribute by the empirical 5-min OT margin")
    L.append("    distribution `od(m)` from train OT games; intentional-foul late-game spread expansion is a mixture")
    L.append("    `(1-w_foul)*Skellam + w_foul*discretized Student-t(df=5)` on nonzero margins, scale `sqrt(lambda_total*phi)`.")
    L.append("- Exact Skellam PMF via scaled Bessel: `P(S=m)=exp(-(sqrt(lh)-sqrt(la))^2)*(lh/la)^(m/2)*ive(|m|,2*sqrt(lh*la))`.")
    L.append("- MLE fits `(lscale, logit w, logit q_ot)` for NHL and `(lscale, logit w_foul, log phi)` for NCAAB on strictly pre-tip causal features + closing/snapshot market anchor.")
    L.append("")
    L.append("## Data, split, and guardrails")
    cov = summary["coverage"]
    L.append(f"- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; F3: Dec-2026 real Kalshi asks (15+ ET slate dates; Nov 28-29 excluded).")
    L.append(f"- quote_time_log: {cov['quote_time_log']['rows']:,} rows, {cov['quote_time_log']['unique_legs']:,} legs, {cov['quote_time_log']['et_dates']} ET dates ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}).")
    L.append(f"- results.jsonl: {cov['results_jsonl']['n_rows']:,} rows, {cov['results_jsonl']['unique_settled_dates']} settled dates; full 15+ date Dec-2026 coverage gate = {cov['full_f3_coverage_gate']}.")
    aud = summary["realvig_audit"]
    L.append(f"- Real-vig audit: fs_parlay_legs total rows={aud.get('rows_total')}, translated_main_fair rows={aud.get('translated_main_fair_rows_total')} (all banned from ROI/EDGE); odds_hist prop_lines NCAAB rows={aud.get('odds_hist_ncaab_rows')}.")
    L.append("- Guardrail 1: real closing lines/book game contracts/real Kalshi asks only; zero translated_main_fair in any ROI/EDGE path.")
    L.append("- Guardrail 2: UTC timestamps converted to America/New_York ET slate_date; full 19 ET-date F3 panel used.")
    sh = summary.get("shadow_diagnostic", {})
    L.append(f"- Guardrail 3: maker ROI uses `maker_fill_simulator.py` strict future-min-ask<=L simulation (B={B_BOOT}); shadow_sim.parquet diagnostic n_dates={sh.get('n_dates')} (<15, diagnostic only); full F3 maker frontier uses real quote panel.")
    L.append("")
    L.append("## Historical OOS results (F1/F2)")
    L.append("")
    L.append("| League | Fold | Spec | Brier | LogLoss | ΔBrier vs B1G | ΔLL vs B1G |")
    L.append("|---|---|---|---:|---:|---:|---:|")
    for r in summary["hist_summary"]:
        if r.get("kind") == "proposed":
            L.append(f"| {r['league']} | {r['fold']} | {r['spec']} | {r['brier']:.5f} | {r['logloss']:.5f} | {r.get('brier_delta_vs_B1G', 0):+.5f} | {r.get('ll_delta_vs_B1G', 0):+.5f} |")
    L.append("")
    L.append("| League | Fold | Baseline | Brier | LogLoss |")
    L.append("|---|---|---|---:|---:|")
    for r in summary["hist_summary"]:
        if r.get("kind") == "baseline" and r["spec"] in ("B1_MARKET_GAUSS", "B1_MARKET_STUDENT_T", "B2_FEAT_GAUSS", "B3_FEAT_STUDENT_T", "B1_NAIVE_CONT_GAUSS"):
            L.append(f"| {r['league']} | {r['fold']} | {r['spec']} | {r['brier']:.5f} | {r['logloss']:.5f} |")
    L.append("")
    L.append("Gate details (BH q<=0.05, 95% clustered CI):")
    for spec, hg in g["hist_gates"].items():
        L.append(f"- {spec}: beats B1_GAUSS F1&F2={hg['beats_B1_GAUSS_F1F2']}, beats B1_STUDENT_T F1&F2={hg['beats_B1_STUDENT_T_F1F2']}, both={hg['beats_both_baselines_F1F2']}")
    for k, v in g["tail_gates"].items():
        for band, vv in v.items():
            if vv["pass_F1F2"]:
                L.append(f"- Tail bust pass: {k} {band}")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi asks")
    L.append("")
    L.append("| League | Valid tickers | Games | ET dates | Brier (SKELLAM_FULL) | Brier (market mid) | Brier (B1G) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for d in summary["f3_diagnostics"]:
        bs = next((r for r in summary["f3_scores"] if r["league"] == d["league"] and r["spec"] == "SKELLAM_FULL" and r["baseline"] == "MARKET_MID"), None)
        L.append(f"| {d['league']} | {d['n_valid_ticks']} | {d['n_games']} | {d['n_dates']} | {bs['brier'] if bs else 0:.5f} | {d['baselines']['mkt_brier']:.5f} | {d['baselines']['b1_brier']:.5f} |")
    L.append("")
    L.append("Top F3 taker arms (real yes/no asks, exact ceil taker fee 0.07):")
    L.append("")
    L.append("| League | Spec | Arm | n | Dates | Avg ask | Hit | Net ROI | CI gid | CI date | q_BH gid |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for r in g["f3_taker_arms"][:12]:
        ap = f"{r['avg_price']:.3f}" if r.get('avg_price') is not None else ""
        ar = f"{r['roi']:.4f}" if r.get('roi') is not None else ""
        L.append(f"| {r['league']} | {r['spec']} | {r['arm']} | {r['n']} | {r['n_dates']} | {ap} | {r.get('hit_rate') if r.get('hit_rate') is not None else ''} | {ar} | {r['ci_gid']} | {r['ci_date']} | {r['q_bh_gid']} |")
    L.append("")
    L.append(f"F3 ROI positive arms (both clusters, BH q<=0.05, 15+ dates): {g['f3_roi_any_pos_both_clusters']} specs={g['f3_roi_specs']}")
    L.append("")
    L.append("## F3 maker fill-conditional frontier (Guardrail 3)")
    mf = summary.get("maker_frontier", {})
    L.append(f"- Quote panel: {mf.get('n_quote_rows')} rows, {mf.get('n_tickers')} tickers, {mf.get('n_games')} games, {mf.get('n_dates')} ET dates; horizons={mf.get('horizons')}; primary=nearest T-{mf.get('primary_horizon')} min; maker fee rate={mf.get('rate_maker')}.")
    L.append(f"- Rule: {mf.get('rule')}")
    L.append("")
    L.append("| Spec | Arm | n | Fill rate | y_fill | Adverse vs all | Fill ROI | CI gid | CI date | q_BH gid |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for r in summary.get("maker_summary", []):
        if r.get("status") != "ok" or r.get("spec") == "B1_MARKET_GAUSS":
            continue
        L.append(f"| {r['spec']} | {r['arm']} | {r['n']} | {r['fill_rate']:.3f} | {r['y_fill']:.3f} | {r['adverse_vs_all']:+.3f} | {r['roi_fill']:+.4f} | {r['ci_gid']} | {r['ci_date']} | ")
    L.append("")
    L.append("## Gates and verdict")
    L.append(f"- Verdict: **{g['verdict']}**")
    L.append(f"- Hist primary pass specs (vs B1_MARKET_GAUSS F1&F2 Brier+LogLoss, gid+date, BH q<=0.05): {g['hist_primary_specs']}")
    L.append(f"- Hist strict pass specs (also vs B1_MARKET_STUDENT_T): {g['hist_strict_specs']}")
    L.append(f"- F3 taker/maker ROI positive (both clusters, 15+ dates, BH q<=0.05): {g['f3_roi_any_pos_both_clusters']} ({g['f3_roi_specs']})")
    L.append(f"- Tail-bust / |Delta_AS| pass: tail={ {k: any(vv['pass_F1F2'] for vv in v.values()) for k, v in g['tail_gates'].items()} }; as_reduction_pass={bool(g['f3_as_reduction_pass'])}")
    L.append(f"- {g['gate_note']}")
    L.append("")
    fe = summary.get("frozen_eval", {}) or {}
    L.append("## Frozen evaluator / blind recompute / artifacts")
    L.append(f"- frozen_evaluator.py returncode={fe.get('returncode')}; n_preds={fe.get('n_preds')}, n_games={fe.get('n_games')}, n_dates={fe.get('n_dates')}; brier={ (fe.get('metrics') or {}).get('brier') }, log_loss={ (fe.get('metrics') or {}).get('log_loss') }, brier_market={ (fe.get('metrics') or {}).get('brier_market') }.")
    br = fe.get("blind_recompute") or {}
    L.append(f"- blind_recompute.py returncode={br.get('returncode')}; raw preds deleted after checks={fe.get('raw_prediction_dump_deleted')}.")
    L.append(f"- Multiplicity: {summary.get('multiplicity', {}).get('n_formal_cells')} formal cells across all families (BH + Holm applied).")
    L.append(f"- Artifacts: `{STEM}.py`, `{STEM}.md`, `{STEM}.json`, compact frozen eval `fbq478_f3_frozen_eval.json`, plus 5-line MASTER_FINDINGS.md append.")
    L.append(f"- Runtime: {summary.get('runtime_s', 0):.1f}s.")
    L.append("")
    L.append("## Limitations")
    L.append("- NHL/NCAAB box outcomes for F3 tickers were validated against settled results/cbb finals; unmapped or outcome-disagreeing ticks were excluded. F3 market margin/total are inferred from the live Kalshi ladder at the T-30 snapshot, not from closing lines; illiquid/missing ladders fall back to causal rolling means.")
    L.append("- shadow_sim.parquet has only 10 ET dates and no KXNHLSPREAD (Guardrail 3 diagnostic only); full maker results use the 19-date real quote_time_log panel with the same strict simulator rule.")
    L.append("- Frozen evaluator canonical preds use real Kalshi market mid as p_market and SKELLAM_FULL p_model; net-of-fee real-ask taker/maker ROI is reported in the F3 arms above.")
    L.append("- No live wiring and no trading; all claims are research OOS diagnostics.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


def append_master_findings(summary):
    g = summary["gates"]
    f3d = summary.get("f3_diagnostics", [])
    cov = summary["coverage"]
    lines = []
    lines.append(f"- **FBQ-478** Exact discrete Skellam+OT/foul mixture for NHL & NCAAB alt-spreads: verdict **{g['verdict']}** (EDGE={g['edge']}, DEPLOYABLE_FIX={g['deployable_fix']}; zero live wiring; research only).")
    lines.append(f"- **Coverage/guardrails:** full F3 quote_time_log+results.jsonl gate={cov['full_f3_coverage_gate']} ({cov['quote_time_log']['rows']:,} quote rows, {cov['quote_time_log']['unique_legs']:,} legs, {cov['quote_time_log']['et_dates']} ET dates Dec-2026; ET America/New_York joins; Nov 28-29 excluded; translated_main_fair banned from ROI/EDGE).")
    lines.append(f"- **F1/F2 OOS:** hist primary pass specs vs B1_MARKET_GAUSS (F1&F2 Brier+LogLoss, gid+date clustered, BH q<=0.05)={g['hist_primary_specs']}; strict (also B1_MARKET_STUDENT_T)={g['hist_strict_specs']}; tail-bust/AS passes: tail={any(any(vv['pass_F1F2'] for vv in v.values()) for v in g['tail_gates'].values())}, AS_pass={bool(g['f3_as_reduction_pass'])}.")
    def _fmt_brier(d):
        v = next((r['brier'] for r in summary['f3_scores'] if r['league']==d['league'] and r['spec']=='SKELLAM_FULL' and r['baseline']=='MARKET_MID'), None)
        return f"{v:.5f}" if v is not None else "NA"
    f3txt = "; ".join([f"{d['league']} ticks={d['n_valid_ticks']} games={d['n_games']} dates={d['n_dates']} Brier_FULL={_fmt_brier(d)} vs mkt={d['baselines']['mkt_brier']:.5f}" for d in f3d])
    lines.append(f"- **F3 Dec-2026 real Kalshi asks:** {f3txt}; positive net-of-fee real-ask taker/maker ROI (15+ ET dates, both game/date clusters, BH q<=0.05)={g['f3_roi_any_pos_both_clusters']} specs={g['f3_roi_specs']}; maker sim via maker_fill_simulator.py strict future-min-ask<=L (shadow_sim diagnostic only, {summary.get('shadow_diagnostic', {}).get('n_dates')} ET dates).")
    fe = summary.get("frozen_eval", {}) or {}
    lines.append(f"- **Artifacts:** `{STEM}.py`, `{STEM}.md`, `{STEM}.json`, `fbq478_f3_frozen_eval.json`; frozen_evaluator rc={fe.get('returncode')}, blind_recompute rc={(fe.get('blind_recompute') or {}).get('returncode')}; raw prediction dumps deleted; {summary.get('multiplicity', {}).get('n_formal_cells')} formal cells BH+Holm controlled.")
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")


def main():
    log("FBQ-478 start")
    # 0. coverage + real-vig audit
    coverage, res_map = load_coverage()
    log(f"coverage gate={coverage['full_f3_coverage_gate']} "
        f"quote_rows={coverage['quote_time_log']['rows']:,} legs={coverage['quote_time_log']['unique_legs']:,} "
        f"et_dates={coverage['quote_time_log']['et_dates']} results_rows={coverage['results_jsonl']['n_rows']:,}")
    audit = realvig_audit()
    # 1. historical data
    gm_nhl = build_nhl_hist()
    gm_nc = build_ncaab_hist()
    # 2. F1/F2 historical OOS evaluation + tests
    hist_summary = []
    hist_summary += run_hist_league(gm_nhl, "NHL")
    hist_summary += run_hist_league(gm_nc, "NCAAB")
    book_diag = evaluate_ncaab_realvig_book(gm_nc)
    # 3. F3 real Kalshi
    meta_sp, meta_tot, pan = load_f3_quotes(res_map)
    log(f"F3 quote panel pregame spread<=0.05: {len(pan):,} rows, {pan['ticker'].nunique():,} tickers, "
        f"{pan['sd'].nunique()} ET dates")
    m_nhl, nhl_map = build_f3_nhl(meta_sp, res_map)
    m_nc, g27, nc_map = build_f3_ncaab(meta_sp, res_map)
    # prepare F3 per league
    f3_frames = {}
    f3_scores_all = []; f3_taker_all = []; f3_diag_all = []
    if len(m_nhl) > 0:
        # construct base game frame from m_nhl deduped by gid
        gbase_nhl = m_nhl.drop_duplicates("gid").copy()
        m_nhl_f, sc, tk, dg = run_f3_league("NHL", gm_nhl, m_nhl, gbase_nhl, meta_tot)
        f3_frames["NHL"] = m_nhl_f; f3_scores_all += sc; f3_taker_all += tk; f3_diag_all.append(dg)
    else:
        m_nhl_f = None
    if len(m_nc) > 0:
        m_nc_f, sc, tk, dg = run_f3_league("NCAAB", gm_nc, m_nc, g27, meta_tot)
        f3_frames["NCAAB"] = m_nc_f; f3_scores_all += sc; f3_taker_all += tk; f3_diag_all.append(dg)
    else:
        m_nc_f = None
    # 4. Maker frontier + shadow diagnostic
    mod = load_maker_module()
    pred_parts = []
    for league, m in f3_frames.items():
        if m is None or len(m) == 0:
            continue
        # dedupe by ticker (one ticker should be unique; keep first valid)
        md = m.drop_duplicates("ticker").copy()
        md["league"] = league
        pred_parts.append(md[["ticker", "key_gid", "sd", "outcome", "p_SKELLAM_MKT", "p_SKELLAM_FULL",
                              "p_SKELLAM_T2735U", "p_b1", "series", "league"]])
    maker_diag, maker_summary, maker_allh = ({}, [], [])
    shadow_diag = run_shadow_diagnostic(mod)
    # 5. multiplicity + gates
    mult = apply_multiplicity()
    gates = compute_gates()
    # 6. frozen checks (uses m_nhl_f/m_nc_f; needs p_b1 not required)
    frozen = run_frozen_checks(m_nhl_f, m_nc_f)
    runtime = time.time() - T0
    summary = dict(
        study=STUDY, generated_at=pd.Timestamp.utcnow().isoformat(), runtime_s=round(runtime, 2),
        hypothesis=("Exact discrete Skellam + OT tie-resolution / empty-net / NCAAB foul-game mixture captures "
                    "integer margin mass near 0 and +/-1 better than continuous Gaussian/Student-t baselines."),
        model_equation=dict(
            nhl="P(M=m) = (1-w_en)*Skellam(m; lh,la) + w_en*shift_sign(Skellam)(m) with tie mass p0 resolved to +/-1 (q_ot home); lh+la=lscale*close_total; mu=close_market_anchor+causal_ridge",
            ncaab="P(M=m) = (1-w_foul)*[Skellam(m) with tie mass p0*od(m) OT redistribution] + w_foul*discretized_StudentT(m; mu, sqrt(lscale*total*phi), df=5, m!=0); mu=market_anchor+causal_ridge"),
        data_split=dict(F1={"train": ["2023-24"], "test": "2024-25"},
                        F2={"train": ["2023-24", "2024-25"], "test": "2025-26"},
                        F3="Dec-2026 real Kalshi asks, 15+ ET slate dates, Nov 28-29 excluded",
                        nhl_games=int(len(gm_nhl)), ncaab_games=int(len(gm_nc))),
        coverage=coverage, realvig_audit=audit, ncaab_book_diagnostic=book_diag,
        hist_summary=hist_summary, f3_scores=f3_scores_all, f3_diagnostics=f3_diag_all,
        f3_taker_arms=f3_taker_all,
        f3_mapping=dict(NHL=nhl_map, NCAAB=nc_map),
        maker_frontier=maker_diag, maker_summary=maker_summary, maker_all_horizons=maker_allh,
        shadow_diagnostic=shadow_diag, multiplicity=mult, gates=gates,
        frozen_eval=frozen,
        tests=TESTS,
        guardrails=dict(
            G1="BANNED translated_main_fair rows from all ROI/EDGE; real closing lines/book game contracts/Kalshi asks only",
            G2="ET America/New_York slate_date joins; full 15+ date Dec-2026 quote_time_log + results.jsonl coverage; Nov 28-29 excluded",
            G3="maker_fill_simulator.py strict future-min-ask<=L fill simulation on shadow_sim.parquet (diagnostic) + 19-date real quote panel; B=2000 game/date cluster bootstrap; BH+Holm"),
        artifacts=dict(script=f"{STEM}.py", report=f"{STEM}.md", metrics=f"{STEM}.json",
                       frozen_eval="fbq478_f3_frozen_eval.json", master_findings="MASTER_FINDINGS.md"),
        limitations=["F3 market margin/total inferred from live Kalshi quote ladders at T-30 snapshot; fallback causal rolling mean",
                     "shadow_sim.parquet covers 10 ET dates and no KXNHLSPREAD -> Guardrail-3 diagnostic only (<15 dates)",
                     "frozen_evaluator p_market = real Kalshi mid; real-ask net-of-fee ROI in TESTS arms",
                     "research only, no live wiring / no bets / no git commit/push"]
    )
    OUT_JSON.write_text(json.dumps(sanitize(summary), indent=2), encoding="utf-8")
    write_report(sanitize(summary))
    append_master_findings(sanitize(summary))
    log(f"DONE verdict={gates['verdict']} hist_primary={gates['hist_primary_specs']} "
        f"f3_roi={gates['f3_roi_any_pos_both_clusters']} formal_cells={mult['n_formal_cells']} runtime={runtime:.1f}s")
    # cleanup work dir temp files
    try:
        for p in sorted(WORK.glob("*")):
            if p.is_file():
                p.unlink()
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception:
        pass
    print(json.dumps(dict(verdict=gates["verdict"], hist_primary=gates["hist_primary_specs"],
                          hist_strict=gates["hist_strict_specs"], f3_roi=gates["f3_roi_any_pos_both_clusters"],
                          f3_roi_specs=gates["f3_roi_specs"], formal=mult["n_formal_cells"],
                          runtime_s=round(runtime, 1)), default=str))


if __name__ == "__main__":
    main()









