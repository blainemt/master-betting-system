#!/usr/bin/env python3
"""FBQ-471: NCAAB Early Non-Conference Blowout Variance vs Mid-Season
Conference Familiarity Regime Cliff.

Research only. No live wiring, no bets/APIs/secrets, no git commit/push.
Read-only derived parquet inputs and read-only SQLite (?mode=ro) only for
data/odds_hist.db. All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  G1: translated_main_fair (fair == ask, zero-vig synthetic) NEVER used for
      ROI/EDGE claims. NCAAB historical real-vig source is audited separately
      (book_game_contract has ask > fair; zero translated/consensus synthetic
      rows exist for NCAAB). F3 ROI uses real Kalshi asks only.
  G2: ET slate_date joins from game_start_utc -> America/New_York; full
      Dec-2026 quote_time_log + results.jsonl coverage gate (15+ ET dates,
      23k+ legs); Nov 28-29 excluded.
  G3: Every maker-ROI claim runs maker_fill_simulator.py fill-conditional
      simulation on fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not
      touched).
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
from scipy.special import digamma, gammaln
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-471"
STEM = "fbq471_env_ncaab_conf_vs_nonconf_variance_cliff"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq471_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
F3_CACHE = WORK / "f3_ncaab.pkl"

SEED = 4712026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {"2022-23": 2023, "2023-24": 2024, "2024-25": 2025, "2025-26": 2026, "2026-27": 2027}
INV_SEASON = {v: k for k, v in SEASON_MAP.items()}
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
ODDS_HIST = ROOT / "data/odds_hist.db"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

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


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0*v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0*ci[0]:+.{nd}f}%, {100.0*ci[1]:+.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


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
    order = np.argsort(pv, kind="mergesort")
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
    order = np.argsort(pv, kind="mergesort")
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
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _factorize(clusters)
    if C < 3 or len(profit) < 10 or cost.sum() <= 0:
        return dict(ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    Cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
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
    """Cluster bootstrap of mean(delta). Negative delta = model loss lower."""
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
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_improve=float(p_hi), n_clusters=int(C))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    """Paired cluster bootstrap of bust_rate(S_m) - bust_rate(S_b); ybin=1 means YES hit."""
    bust = 1.0 - np.asarray(ybin, float)
    sm = np.asarray(sel_m, bool)
    sb = np.asarray(sel_b, bool)
    keep = sm | sb
    if keep.sum() < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, n_m=0, n_b=0)
    bust = bust[keep]; sm = sm[keep]; sb = sb[keep]
    cl = pd.Series(clusters).astype(str).to_numpy()[keep]
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), n_m=0, n_b=0)
    m_bust = np.bincount(codes, weights=bust * sm, minlength=C)
    m_n = np.bincount(codes, weights=sm.astype(float), minlength=C)
    b_bust = np.bincount(codes, weights=bust * sb, minlength=C)
    b_n = np.bincount(codes, weights=sb.astype(float), minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Mb = m_bust[idx].sum(1); Mn = m_n[idx].sum(1)
    Bb = b_bust[idx].sum(1); Bn = b_n[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rm = np.where(Mn > 0, Mb / Mn, np.nan)
        rb = np.where(Bn > 0, Bb / Bn, np.nan)
        draws = rm - rb
    draws = draws[np.isfinite(draws)]
    point = (m_bust.sum() / max(m_n.sum(), 1.0)) - (b_bust.sum() / max(b_n.sum(), 1.0))
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    n_m=int(sm.sum()), n_b=int(sb.sum()), point=float(point))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                n_clusters=int(C), n_m=int(sm.sum()), n_b=int(sb.sum()), point=float(point))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of AS_arm - AS_base, AS = E[y|fill] - E[y|posted]."""
    if arm_df is None or base_df is None or len(arm_df) < 5 or len(base_df) < 5:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    ccol = cluster_col if cluster_col in arm_df.columns and cluster_col in base_df.columns else "gid"
    gids = sorted(set(arm_df[ccol].astype(str)) | set(base_df[ccol].astype(str)))
    code_map = {g: i for i, g in enumerate(gids)}
    C = len(gids)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)

    def stats(df):
        code = df[ccol].astype(str).map(code_map).to_numpy(int)
        f = df[fill_col].to_numpy(float)
        y = df["hit"].to_numpy(float)
        n = np.bincount(code, minlength=C).astype(float)
        nf = np.bincount(code, weights=f, minlength=C)
        y_all = np.bincount(code, weights=y, minlength=C)
        y_f = np.bincount(code, weights=f * y, minlength=C)
        return n, nf, y_all, y_f

    a_n, a_nf, a_y, a_yf = stats(arm_df)
    b_n, b_nf, b_y, b_yf = stats(base_df)
    point_arm = a_yf.sum() / max(a_nf.sum(), 1.0) - a_y.sum() / max(a_n.sum(), 1.0)
    point_base = b_yf.sum() / max(b_nf.sum(), 1.0) - b_y.sum() / max(b_n.sum(), 1.0)
    point = float(point_arm - point_base)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    draws = []
    for arr in [a_n, a_nf, a_y, a_yf, b_n, b_nf, b_y, b_yf]:
        arr = arr[idx].sum(1)
        draws.append(arr)
    an, anf, ay, ayf, bn, bnf, by, byf = draws
    with np.errstate(divide="ignore", invalid="ignore"):
        arm_as = np.where(anf > 0, ayf / anf, np.nan) - np.where(an > 0, ay / an, np.nan)
        base_as = np.where(bnf > 0, byf / bnf, np.nan) - np.where(bn > 0, by / bn, np.nan)
        dd = arm_as - base_as
    dd = dd[np.isfinite(dd)]
    if len(dd) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C),
                    arm_as=float(point_arm), base_as=float(point_base), point=point)
    p_lo = (np.sum(dd <= 0) + 1) / (len(dd) + 1)
    p_hi = (np.sum(dd >= 0) + 1) / (len(dd) + 1)
    return dict(ci=[float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                n_clusters=int(C), arm_as=float(point_arm), base_as=float(point_base),
                point=point)


def boot_log_var_ratio(v_a, v_b, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of log(var_a / var_b) for regime dispersion tests."""
    va = np.asarray(v_a, float); vb = np.asarray(v_b, float)
    if len(va) < 10 or len(vb) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None)
    cl = np.concatenate([pd.Series(clusters).astype(str).to_numpy()[:len(va)],
                         pd.Series(clusters).astype(str).to_numpy()[len(va):len(va) + len(vb)]])
    # simpler: caller passes cluster array aligned with concatenated values
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)
    aa = np.concatenate([va, np.zeros(len(vb))])
    bb = np.concatenate([np.zeros(len(va)), vb])
    mask_a = np.concatenate([np.ones(len(va)), np.zeros(len(vb))])
    mask_b = 1.0 - mask_a
    sa = np.bincount(codes, weights=aa * aa, minlength=C)
    na = np.bincount(codes, weights=mask_a, minlength=C)
    sb = np.bincount(codes, weights=bb * bb, minlength=C)
    nb = np.bincount(codes, weights=mask_b, minlength=C)
    with np.errstate(divide="ignore", invalid="ignore"):
        point = math.log((sa.sum() / max(na.sum(), 1)) / (sb.sum() / max(nb.sum(), 1)))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Sa = sa[idx].sum(1); Na = na[idx].sum(1)
    Sb = sb[idx].sum(1); Nb = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        lv = np.log((Sa / np.where(Na > 0, Na, np.nan)) / (Sb / np.where(Nb > 0, Nb, np.nan)))
    lv = lv[np.isfinite(lv)]
    if len(lv) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(point))
    p_lo = (np.sum(lv <= 0) + 1) / (len(lv) + 1)
    p_hi = (np.sum(lv >= 0) + 1) / (len(lv) + 1)
    return dict(ci=[float(np.percentile(lv, 2.5)), float(np.percentile(lv, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(point))


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ---------------------------------------------------------------------------
# F3 real Kalshi NCAAB panel (quote_time_log + results.jsonl, ET slate_date)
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
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def load_f3_ncaab(force=False):
    if F3_CACHE.exists() and not force and os.environ.get("FBQ471_NO_CACHE") != "1":
        try:
            with open(F3_CACHE, "rb") as fh:
                d = pickle.load(fh)
            log(f"loaded F3 cache: ncaab={len(d['ncaab']):,} dates={d['ncaab']['sd'].nunique()}")
            return d
        except Exception as e:
            log(f"F3 cache read failed: {e}")
    log("scanning quote_time_log + results.jsonl (all series coverage + NCAAB panel) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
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
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note="Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded.")
    log(f"coverage legs={cov_all['legs']:,} dates={cov_all['et_dates']} results={n_res:,}/{len(res_dates)} dates gate={full_gate}")
    series_sql = ",".join("'" + s + "'" for s in NCAAB_SERIES)
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key, player, team,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, model_status, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ({series_sql}) AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(yes_sub_title) sub,
               max(line) line, max(game_key) gid, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()
    qdf = qdf[~qdf["sd"].isin(list(NOV_EXCL))].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["N"] = np.where(qdf["line"].notna(), np.round(qdf["line"] + 0.5), np.nan)
    qdf["team_code"] = qdf["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    cov_by_series = {}
    for s in NCAAB_SERIES:
        z = qdf[qdf["series"] == s]
        cov_by_series[s] = dict(settled_rows=int(len(z)), tickers=int(z["ticker"].nunique()),
                                games=int(z["gid"].nunique()), et_dates=int(z["sd"].nunique()),
                                date_min=str(z["sd"].min()) if len(z) else None,
                                date_max=str(z["sd"].max()) if len(z) else None)
    out = dict(cov_full=coverage, cov_series=cov_by_series, ncaab=qdf)
    with open(F3_CACHE, "wb") as fh:
        pickle.dump(out, fh)
    log(f"F3 NCAAB panel raw={len(qdf):,} games={qdf['gid'].nunique()} dates={qdf['sd'].nunique()}")
    return out


# ---------------------------------------------------------------------------
# Driver feature groups (strictly pregame causal)
# ---------------------------------------------------------------------------
FEAT_PRIOR = ["pace", "pace_sd", "three_pa_rate", "fta_rate", "total_sd", "ot_rate",
              "abs_spread", "spread_mismatch", "mismatch_x_pace"]
GROUPS = {
    "REGIME_CLIFF": ["conf_game", "nonconf_game", "conf_unknown", "early_novdec", "conf_early",
                     "nonconf_early", "phase_day_mean", "game_no_mean", "game_no_min",
                     "conf_x_gameno", "early_x_spread", "spread_x_conf", "line_x_conf"],
    "DYNAMIC_PHASE": ["conf_game", "nonconf_game", "early_novdec", "phase_day_mean", "game_no_mean",
                      "total_sd", "sigma_drift", "total_mean", "total_line_norm", "pace_x_phase",
                      "total_sd_x_conf"],
    "TEMPO": ["pace", "pace_sd", "pace_mismatch", "pace_cv", "pace_product", "pace_x_gameno"],
    "THREE": ["three_pa_rate", "three_pa_allowed", "three_pa_match", "three_pa_mismatch", "three_pa_vol"],
    "FOUL_FT": ["fta_rate", "fta_allowed", "fta_match", "ft_pct", "fouls_pg", "fouls_drawn_pg",
                "fouls_poss", "foul_vol", "fta_vol"],
    "SITE": ["neutral", "rest_diff", "b2b_any", "three_in_four_any", "early_any", "neutral_x_three"],
    "SPREAD_BLOWOUT": ["abs_spread", "spread_sq", "big_spread", "huge_spread", "blowout_rate",
                       "spread_mismatch", "mismatch_x_pace", "spread_x_pace", "blowout_pace_x"],
    "T2735U_CREATIVE": ["h1_total_mean", "h1_total_sd", "h1_share", "largest_lead", "steals_pg",
                        "blocks_pg", "dreb_pg", "close_rate", "paint_rate", "fb_rate", "top_rate",
                        "lead_changes", "lead_pct", "tov_rate", "ast_rate", "oreb_pg",
                        "three_pa_x_pace", "rest_x_three"],
    "MARKET_CONTROL": ["total_line", "total_line_norm", "abs_spread"],
}
_ordered = []
for _lst in list(GROUPS.values()):
    for _f in _lst:
        if _f not in _ordered:
            _ordered.append(_f)
FEAT_ALL = _ordered
EXTRA_HIST_FEATS = ["total_sd", "ot_rate", "total_mean", "margin_sd"]
FEAT_KEEP = list(dict.fromkeys(list(FEAT_ALL) + list(FEAT_PRIOR) + list(EXTRA_HIST_FEATS)))
FEAT_FULL = list(FEAT_ALL)
MODEL_SPECS = [("PRIOR_FBQ457", FEAT_PRIOR)] + list(GROUPS.items()) + [("FULL", FEAT_FULL)]
T2735U_FEATURES = ["early_novdec", "conf_early", "nonconf_early", "phase_day_mean", "game_no_mean",
                   "game_no_min", "conf_x_gameno", "early_x_spread", "spread_x_conf", "line_x_conf",
                   "pace_x_phase", "total_sd_x_conf", "sigma_drift", "h1_total_mean", "h1_total_sd",
                   "h1_share", "largest_lead", "steals_pg", "blocks_pg", "dreb_pg", "total_line_norm",
                   "pace_x_gameno", "three_pa_match", "three_pa_mismatch", "fouls_poss", "lead_changes",
                   "lead_pct", "paint_rate", "fb_rate", "top_rate", "lead_changes", "rest_x_three"]


# ---------------------------------------------------------------------------
# Historical NCAAB causal dataset: games, team box rolling priors, closing lines
# ---------------------------------------------------------------------------
def _num(s):
    return pd.to_numeric(s, errors="coerce").astype(float)


def build_ncaab_dataset():
    log("building NCAAB dataset (causal pregame team-box priors + closing lines) ...")
    con = duckdb.connect()
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'" for y in [2023, 2024, 2025, 2026, 2027]) + "]"
    tb = con.execute(f"""
        SELECT game_id, season, team_id, opponent_team_id, team_score, opponent_team_score,
               field_goals_made AS fgm, field_goals_attempted AS fga,
               three_point_field_goals_made AS tpm, three_point_field_goals_attempted AS tpa,
               free_throws_made AS ftm, free_throws_attempted AS fta,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb, assists AS ast,
               turnovers AS tov, fouls, steals, blocks, points_in_paint AS paint,
               fast_break_points AS fb, turnover_points AS top_pts,
               lead_changes, lead_percentage, largest_lead
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT game_id, season, game_day, start_utc, home_id, away_id, home_abbr, away_abbr,
               home_name, away_name, home_conference, away_conference, home_score, away_score,
               home_h1, away_h1, possessions, periods, neutral
        FROM read_parquet('{CBB_DIR / 'games.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    closing = con.execute(f"""
        SELECT game_id, season, total AS total_line, home_spread AS spread_line
        FROM read_parquet('{CBB_DIR / 'closing_lines.parquet'}')
        WHERE season IN (2024, 2025, 2026, 2027)
    """).df()
    feat_conf = con.execute(f"""
        SELECT game_id, is_conf, predicted_tempo
        FROM read_parquet('{HERE / 'fs_ncaab_features.parquet'}')
    """).df()
    # Real-vig audit of NCAAB historical leg file (no translated_main_fair / consensus_main)
    ps = con.execute(f"""
        SELECT price_source, count(*) n, avg(fair) fair, avg(ask) ask,
               avg(ask - fair) vig, sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
        FROM read_parquet('{LEGS_PATH}') WHERE sport='NCAAB'
        GROUP BY 1 ORDER BY n DESC
    """).df().to_dict("records")
    rv_main = con.execute(f"""
        SELECT season, market, count(*) n, avg(fair) fair, avg(ask) ask,
               avg(ask - fair) vig, avg(hit) hit_rate
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NCAAB' AND side='YES' AND market IN ('total','spread')
          AND season IN ('2024-25','2025-26')
        GROUP BY 1,2 ORDER BY 1,2
    """).df().to_dict("records")
    rv_rows = con.execute(f"""
        SELECT season, date, gid, market, line, fair, ask, hit
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NCAAB' AND side='YES' AND market IN ('total','spread')
          AND season IN ('2024-25','2025-26') AND ask > 0 AND ask < 1
    """).df()
    con.close()
    games["game_day"] = games["game_day"].astype(str).str[:10]
    games = games[games["home_score"].notna() & games["away_score"].notna()].copy()
    closing = closing.drop_duplicates("game_id", keep="first")
    rv_audit = dict(
        legs_price_source_rows=ps,
        price_source_counts={str(r["price_source"]): int(r["n"]) for r in ps},
        ncaab_consensus_main_rows=int(sum(r["n"] for r in ps if r["price_source"] == "consensus_main")),
        ncaab_translated_main_fair_rows=int(sum(r["n"] for r in ps if r["price_source"] == "translated_main_fair")),
        ncaab_book_game_contract_rows=int(sum(r["n"] for r in ps if r["price_source"] == "book_game_contract")),
        ncaab_translated_fair_eq_ask_rows=int(sum(r["fair_eq_ask"] for r in ps if r["price_source"] == "translated_main_fair")),
        rv_main_by_season_market=rv_main,
        note="NCAAB historical real-vig legs are book_game_contract with ask > fair (vig present); zero consensus_main / translated_main_fair NCAAB rows. ROI/EDGE claims use F3 real Kalshi asks only; F1/F2 gate uses closing-line-centered Student-t B1 on alt-rung grids.",
    )
    if len(rv_rows):
        rv_rows["date"] = rv_rows["date"].astype(str).str[:10]
        rv_rows["hit"] = pd.to_numeric(rv_rows["hit"], errors="coerce")
        rv_rows["ask"] = pd.to_numeric(rv_rows["ask"], errors="coerce")
        rv_rows = rv_rows[rv_rows["hit"].notna() & rv_rows["ask"].notna()].copy()
        fee = kalshi_fee(rv_rows["ask"].to_numpy(float), TAKER)
        prof = rv_rows["hit"].to_numpy(float) - rv_rows["ask"].to_numpy(float) - fee
        cost = rv_rows["ask"].to_numpy(float) + fee
        diag = []
        for (season, market), idx in rv_rows.groupby(["season", "market"]).groups.items():
            ii = np.asarray(list(idx))
            br = boot_roi(prof[ii], cost[ii], rv_rows.loc[ii, "gid"].astype(str), seed=next_seed())
            diag.append(dict(season=str(season), market=str(market), n=int(len(ii)),
                             avg_ask=float(rv_rows.loc[ii, "ask"].mean()),
                             hit_rate=float(rv_rows.loc[ii, "hit"].mean()),
                             roi_post_fee=float(prof[ii].sum() / cost[ii].sum()) if cost[ii].sum() > 0 else None,
                             ci=br["ci"], p_two=br["p_two"],
                             note="real-vig book_game_contract main-line YES diagnostic only"))
        rv_audit["realvig_main_roi_diagnostic"] = diag
    try:
        s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        n_oh = s.execute("SELECT count(*) FROM prop_lines WHERE lower(sport) LIKE '%ncaab%' OR lower(sport) LIKE '%college%'").fetchone()[0]
        s.close()
        rv_audit["odds_hist_ncaab_rows"] = int(n_oh)
    except Exception as e:
        rv_audit["odds_hist_ncaab_rows"] = None
        rv_audit["odds_hist_note"] = str(e)

    tb = tb.merge(games[["game_id", "game_day", "possessions", "periods", "neutral", "home_id", "away_id",
                         "home_h1", "away_h1"]],
                  on="game_id", how="inner")
    tb = tb[tb["team_score"].notna() & tb["possessions"].notna()].copy()
    opp = tb[["game_id", "team_id", "fga", "tpa", "ftm", "fta", "fouls", "dreb", "tov"]].rename(
        columns={c: "opp_" + c for c in ["fga", "tpa", "ftm", "fta", "fouls", "dreb", "tov"]})
    opp = opp.rename(columns={"team_id": "opp_id"})
    tb = tb.merge(opp, left_on=["game_id", "opponent_team_id"], right_on=["game_id", "opp_id"], how="left")
    tb = tb.drop(columns=["opp_id"])
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    num_cols = ["team_score", "opponent_team_score", "fgm", "fga", "tpm", "tpa", "ftm", "fta",
                "oreb", "dreb", "ast", "tov", "fouls", "steals", "blocks", "paint", "fb", "top_pts",
                "lead_changes", "lead_percentage", "largest_lead", "possessions", "periods",
                "opp_fga", "opp_tpa", "opp_ftm", "opp_fta", "opp_fouls", "opp_dreb", "opp_tov",
                "home_h1", "away_h1"]
    for c in num_cols:
        tb[c] = _num(tb[c])
    tb["game_day"] = tb["game_day"].astype(str).str[:10]
    tb = tb.sort_values(["season", "team_id", "game_day", "game_id"]).reset_index(drop=True)
    team_h1 = np.where(tb["is_home"].to_numpy() == 1, tb["home_h1"].to_numpy(float),
                       tb["away_h1"].to_numpy(float))
    opp_h1 = np.where(tb["is_home"].to_numpy() == 1, tb["away_h1"].to_numpy(float),
                      tb["home_h1"].to_numpy(float))
    tb["team_h1"] = team_h1
    tb["h1_total"] = team_h1 + opp_h1
    tb["h1_share_row"] = np.where((tb["team_score"] + tb["opponent_team_score"]) > 0,
                                  tb["h1_total"] / (tb["team_score"] + tb["opponent_team_score"]), np.nan)

    fga = tb["fga"].to_numpy(float); tpa = tb["tpa"].to_numpy(float); fta = tb["fta"].to_numpy(float)
    ftm = tb["ftm"].to_numpy(float); poss = tb["possessions"].to_numpy(float)
    ofga = tb["opp_fga"].to_numpy(float); otpa = tb["opp_tpa"].to_numpy(float)
    ofta = tb["opp_fta"].to_numpy(float)
    teams = tb["team_score"].to_numpy(float); opps = tb["opponent_team_score"].to_numpy(float)
    total_pts = teams + opps; margin = teams - opps
    periods_arr = tb["periods"].to_numpy(float)
    ot_arr = (periods_arr > 4).astype(float)
    close_arr = (np.abs(margin) <= 5).astype(float)
    blow_arr = (np.abs(margin) >= 15).astype(float)
    tp_rate_row = np.where(fga > 0, tpa / fga, np.nan)
    fta_rate_row = np.where(fga > 0, fta / fga, np.nan)
    fouls_arr = tb["fouls"].to_numpy(float); opp_fouls_arr = tb["opp_fouls"].to_numpy(float)
    paint_arr = tb["paint"].to_numpy(float); fb_arr = tb["fb"].to_numpy(float)
    top_arr = tb["top_pts"].to_numpy(float)
    paint_rate_row = np.where(teams > 0, paint_arr / teams, np.nan)
    fb_rate_row = np.where(teams > 0, fb_arr / teams, np.nan)
    top_rate_row = np.where(teams > 0, top_arr / teams, np.nan)
    ast_row = tb["ast"].to_numpy(float); fgm_arr = tb["fgm"].to_numpy(float)
    ast_rate_row = np.where(fgm_arr > 0, ast_row / fgm_arr, np.nan)
    tov_row = tb["tov"].to_numpy(float)
    tov_rate_row = np.where(poss > 0, tov_row / poss, np.nan)
    oreb_row = tb["oreb"].to_numpy(float)
    lead_changes_row = tb["lead_changes"].to_numpy(float)
    lead_pct_row = tb["lead_percentage"].to_numpy(float)
    largest_lead_row = tb["largest_lead"].to_numpy(float)
    steals_row = tb["steals"].to_numpy(float)
    blocks_row = tb["blocks"].to_numpy(float)
    dreb_row = tb["dreb"].to_numpy(float)
    h1_total_row = tb["h1_total"].to_numpy(float)
    h1_share_row = tb["h1_share_row"].to_numpy(float)
    pace_row = poss.copy()
    dates_ord = pd.to_datetime(tb["game_day"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    first_ord = pd.Series(dates_ord).groupby([tb["season"].to_numpy(), tb["team_id"].to_numpy()]).transform("min").to_numpy(float)

    team_keys = ["pace_mean", "pace_sd", "pace_cv", "three_pa_rate", "three_pa_allowed", "three_pa_vol",
                 "fta_rate", "fta_allowed", "fta_vol", "ft_pct", "fouls_pg", "fouls_drawn_pg",
                 "fouls_poss", "foul_vol", "total_mean", "total_sd", "margin_mean", "margin_sd",
                 "ot_rate", "close_rate", "blowout_rate", "paint_rate", "fb_rate", "top_rate",
                 "lead_changes_m", "lead_pct_m", "largest_lead_m", "ast_rate", "tov_rate", "oreb_pg",
                 "steals_pg", "blocks_pg", "dreb_pg", "h1_total_mean", "h1_total_sd", "h1_share",
                 "rest_days", "b2b", "three_in_four", "early_phase", "games_played", "days_from_first",
                 "n_prior"]
    out = {k: np.full(len(tb), np.nan) for k in team_keys}
    window = 10
    group_iter = tb.groupby(["season", "team_id"], sort=False).indices
    for _, idx in group_iter.items():
        idx = np.asarray(idx)
        for pos, ii in enumerate(idx):
            if pos == 0:
                out["rest_days"][ii] = 7.0
                out["b2b"][ii] = 0.0
                out["three_in_four"][ii] = 0.0
                out["early_phase"][ii] = 1.0
                out["n_prior"][ii] = 0.0
                out["games_played"][ii] = 0.0
                out["days_from_first"][ii] = 0.0
                continue
            sl = idx[max(0, pos - window):pos]
            cnt = len(sl)
            out["n_prior"][ii] = float(cnt)
            out["games_played"][ii] = float(pos)
            dcur = dates_ord[ii]
            prev_d = dates_ord[idx[pos - 1]]
            if np.isfinite(dcur) and np.isfinite(prev_d):
                rest = float(np.clip(dcur - prev_d, 0, 30))
            else:
                rest = 7.0
            out["rest_days"][ii] = rest
            out["b2b"][ii] = 1.0 if rest <= 1 else 0.0
            if np.isfinite(dcur):
                out["three_in_four"][ii] = 1.0 if np.sum((dcur - dates_ord[sl]) <= 3) >= 2 else 0.0
                if np.isfinite(first_ord[ii]):
                    out["days_from_first"][ii] = float(max(0.0, dcur - first_ord[ii]))
            else:
                out["three_in_four"][ii] = 0.0
            out["early_phase"][ii] = 1.0 if cnt < 5 else 0.0
            v = pace_row[sl]; v = v[np.isfinite(v)]
            if len(v):
                out["pace_mean"][ii] = float(v.mean())
                if len(v) >= 2:
                    sd = float(v.std(ddof=0)); out["pace_sd"][ii] = sd
                    if v.mean() > 0:
                        out["pace_cv"][ii] = sd / float(v.mean())
            fg = fga[sl]; tp = tpa[sl]
            denom = np.nansum(fg)
            if denom > 0:
                out["three_pa_rate"][ii] = float(np.nansum(tp) / denom)
            ofg = ofga[sl]; otp = otpa[sl]
            denom_o = np.nansum(ofg)
            if denom_o > 0:
                out["three_pa_allowed"][ii] = float(np.nansum(otp) / denom_o)
            vr = tp_rate_row[sl]; vr = vr[np.isfinite(vr)]
            if len(vr) >= 2:
                out["three_pa_vol"][ii] = float(vr.std(ddof=0))
            ft_a = fta[sl]
            if denom > 0:
                out["fta_rate"][ii] = float(np.nansum(ft_a) / denom)
            ofta_s = ofta[sl]
            if denom_o > 0:
                out["fta_allowed"][ii] = float(np.nansum(ofta_s) / denom_o)
            vr = fta_rate_row[sl]; vr = vr[np.isfinite(vr)]
            if len(vr) >= 2:
                out["fta_vol"][ii] = float(vr.std(ddof=0))
            fma = ftm[sl]
            if np.nansum(ft_a) > 0:
                out["ft_pct"][ii] = float(np.nansum(fma) / np.nansum(ft_a))
            fl = fouls_arr[sl]; fln = fl[np.isfinite(fl)]
            if len(fln):
                out["fouls_pg"][ii] = float(fln.mean())
            ofl = opp_fouls_arr[sl]; ofln = ofl[np.isfinite(ofl)]
            if len(ofln):
                out["fouls_drawn_pg"][ii] = float(ofln.mean())
            pp = poss[sl]
            if np.nansum(pp) > 0:
                out["fouls_poss"][ii] = float(np.nansum(fl) / np.nansum(pp))
            if len(fln) >= 2:
                out["foul_vol"][ii] = float(fln.std(ddof=0))
            tt = total_pts[sl]; tt = tt[np.isfinite(tt)]
            if len(tt):
                out["total_mean"][ii] = float(tt.mean())
                if len(tt) >= 2:
                    out["total_sd"][ii] = float(tt.std(ddof=0))
            mm = margin[sl]; mm = mm[np.isfinite(mm)]
            if len(mm):
                out["margin_mean"][ii] = float(mm.mean())
                if len(mm) >= 2:
                    out["margin_sd"][ii] = float(mm.std(ddof=0))
            for nm_arr, key in [(ot_arr, "ot_rate"), (close_arr, "close_rate"),
                                (blow_arr, "blowout_rate"), (paint_rate_row, "paint_rate"),
                                (fb_rate_row, "fb_rate"), (top_rate_row, "top_rate"),
                                (lead_changes_row, "lead_changes_m"), (lead_pct_row, "lead_pct_m"),
                                (largest_lead_row, "largest_lead_m"), (ast_rate_row, "ast_rate"),
                                (tov_rate_row, "tov_rate"), (oreb_row, "oreb_pg"),
                                (steals_row, "steals_pg"), (blocks_row, "blocks_pg"),
                                (dreb_row, "dreb_pg"), (h1_total_row, "h1_total_mean"),
                                (h1_share_row, "h1_share")]:
                va = nm_arr[sl]; va = va[np.isfinite(va)]
                if len(va):
                    out[key][ii] = float(va.mean())
            va = h1_total_row[sl]; va = va[np.isfinite(va)]
            if len(va) >= 2:
                out["h1_total_sd"][ii] = float(va.std(ddof=0))
    for k, v in out.items():
        tb[k] = v
    tb["is_home"] = (tb["team_id"] == tb["home_id"]).astype(int)
    h = tb[tb["is_home"] == 1][["season", "game_id"] + team_keys].copy()
    a = tb[tb["is_home"] == 0][["season", "game_id"] + team_keys].copy()
    h = h.rename(columns={k: k + "_h" for k in team_keys})
    a = a.rename(columns={k: k + "_a" for k in team_keys})
    gm = games.merge(closing[["game_id", "total_line", "spread_line"]], on="game_id", how="left")
    gm = gm.merge(h, on=["season", "game_id"], how="left").merge(a, on=["season", "game_id"], how="left")
    gm = gm[gm["total_line"].notna() & gm["spread_line"].notna()].copy()
    hc = gm["home_conference"]; ac = gm["away_conference"]
    both_conf = hc.notna() & ac.notna()
    gm["conf_game"] = (both_conf & (hc == ac)).astype(float)
    gm["nonconf_game"] = (both_conf & (hc != ac)).astype(float)
    gm["conf_unknown"] = (~both_conf).astype(float)
    gm["neutral"] = gm["neutral"].astype(bool).astype(float)
    gm["pace"] = (gm["pace_mean_h"] + gm["pace_mean_a"]) / 2.0
    gm["pace_sd"] = (gm["pace_sd_h"] + gm["pace_sd_a"]) / 2.0
    gm["pace_mismatch"] = (gm["pace_mean_h"] - gm["pace_mean_a"]).abs()
    gm["pace_cv"] = (gm["pace_cv_h"] + gm["pace_cv_a"]) / 2.0
    gm["pace_product"] = gm["pace_mean_h"] * gm["pace_mean_a"] / 100.0
    gm["three_pa_rate"] = (gm["three_pa_rate_h"] + gm["three_pa_rate_a"]) / 2.0
    gm["three_pa_allowed"] = (gm["three_pa_allowed_h"] + gm["three_pa_allowed_a"]) / 2.0
    gm["three_pa_match"] = 0.5 * (gm["three_pa_rate_h"] * gm["three_pa_allowed_a"]
                                  + gm["three_pa_rate_a"] * gm["three_pa_allowed_h"])
    gm["three_pa_mismatch"] = (gm["three_pa_rate_h"] - gm["three_pa_rate_a"]).abs()
    gm["three_pa_vol"] = (gm["three_pa_vol_h"] + gm["three_pa_vol_a"]) / 2.0
    gm["fta_rate"] = (gm["fta_rate_h"] + gm["fta_rate_a"]) / 2.0
    gm["fta_allowed"] = (gm["fta_allowed_h"] + gm["fta_allowed_a"]) / 2.0
    gm["fta_match"] = 0.5 * (gm["fta_rate_h"] * gm["fta_allowed_a"] + gm["fta_rate_a"] * gm["fta_allowed_h"])
    gm["fta_vol"] = (gm["fta_vol_h"] + gm["fta_vol_a"]) / 2.0
    gm["ft_pct"] = (gm["ft_pct_h"] + gm["ft_pct_a"]) / 2.0
    gm["fouls_pg"] = (gm["fouls_pg_h"] + gm["fouls_pg_a"]) / 2.0
    gm["fouls_drawn_pg"] = (gm["fouls_drawn_pg_h"] + gm["fouls_drawn_pg_a"]) / 2.0
    gm["fouls_poss"] = (gm["fouls_poss_h"] + gm["fouls_poss_a"]) / 2.0
    gm["foul_vol"] = (gm["foul_vol_h"] + gm["foul_vol_a"]) / 2.0
    gm["total_sd"] = (gm["total_sd_h"] + gm["total_sd_a"]) / 2.0
    gm["total_mean"] = (gm["total_mean_h"] + gm["total_mean_a"]) / 2.0
    gm["margin_sd"] = (gm["margin_sd_h"] + gm["margin_sd_a"]) / 2.0
    gm["ot_rate"] = (gm["ot_rate_h"] + gm["ot_rate_a"]) / 2.0
    gm["close_rate"] = (gm["close_rate_h"] + gm["close_rate_a"]) / 2.0
    gm["blowout_rate"] = (gm["blowout_rate_h"] + gm["blowout_rate_a"]) / 2.0
    gm["paint_rate"] = (gm["paint_rate_h"] + gm["paint_rate_a"]) / 2.0
    gm["fb_rate"] = (gm["fb_rate_h"] + gm["fb_rate_a"]) / 2.0
    gm["top_rate"] = (gm["top_rate_h"] + gm["top_rate_a"]) / 2.0
    gm["lead_changes"] = (gm["lead_changes_m_h"] + gm["lead_changes_m_a"]) / 2.0
    gm["lead_pct"] = (gm["lead_pct_m_h"] + gm["lead_pct_m_a"]) / 2.0
    gm["largest_lead"] = (gm["largest_lead_m_h"] + gm["largest_lead_m_a"]) / 2.0
    gm["ast_rate"] = (gm["ast_rate_h"] + gm["ast_rate_a"]) / 2.0
    gm["tov_rate"] = (gm["tov_rate_h"] + gm["tov_rate_a"]) / 2.0
    gm["oreb_pg"] = (gm["oreb_pg_h"] + gm["oreb_pg_a"]) / 2.0
    gm["steals_pg"] = (gm["steals_pg_h"] + gm["steals_pg_a"]) / 2.0
    gm["blocks_pg"] = (gm["blocks_pg_h"] + gm["blocks_pg_a"]) / 2.0
    gm["dreb_pg"] = (gm["dreb_pg_h"] + gm["dreb_pg_a"]) / 2.0
    gm["h1_total_mean"] = (gm["h1_total_mean_h"] + gm["h1_total_mean_a"]) / 2.0
    gm["h1_total_sd"] = (gm["h1_total_sd_h"] + gm["h1_total_sd_a"]) / 2.0
    gm["h1_share"] = (gm["h1_share_h"] + gm["h1_share_a"]) / 2.0
    gm["abs_spread"] = gm["spread_line"].abs()
    gm["spread_sq"] = (gm["abs_spread"] / 10.0) ** 2
    gm["big_spread"] = (gm["abs_spread"] >= 10.0).astype(float)
    gm["huge_spread"] = (gm["abs_spread"] >= 14.0).astype(float)
    hca = np.where(gm["neutral"].astype(bool), 0.0, 2.0)
    gm["spread_mismatch"] = ((gm["margin_mean_h"] - gm["margin_mean_a"] + hca) + gm["spread_line"]).abs()
    gm["mismatch_x_pace"] = gm["spread_mismatch"] * gm["pace"] / 70.0
    gm["spread_x_pace"] = gm["abs_spread"] * gm["pace"] / 100.0
    gm["three_pa_x_pace"] = gm["three_pa_match"] * gm["pace"] / 70.0
    gm["blowout_pace_x"] = gm["blowout_rate"] * gm["pace"] / 10.0
    gm["rest_diff"] = gm["rest_days_h"] - gm["rest_days_a"]
    gm["b2b_any"] = np.maximum(gm["b2b_h"], gm["b2b_a"])
    gm["three_in_four_any"] = np.maximum(gm["three_in_four_h"], gm["three_in_four_a"])
    gm["early_any"] = np.maximum(gm["early_phase_h"], gm["early_phase_a"])
    gm["conf_x_pace"] = gm["conf_game"] * gm["pace"] / 10.0
    gm["neutral_x_three"] = gm["neutral"] * gm["three_pa_match"]
    gm["rest_x_three"] = gm["b2b_any"] * gm["pace"]
    # --- FBQ-471 regime / season-phase features (strictly causal) ---
    gm["date"] = gm["game_day"].astype(str).str[:10]
    dt = pd.to_datetime(gm["date"], errors="coerce")
    gm["month"] = dt.dt.month
    gm["early_novdec"] = dt.dt.month.isin([11, 12]).astype(float)
    gm["dec_flag"] = (dt.dt.month == 12).astype(float)
    gm["jan_mar"] = dt.dt.month.isin([1, 2, 3]).astype(float)
    gm["phase_day_mean"] = (gm["days_from_first_h"].fillna(0) + gm["days_from_first_a"].fillna(0)) / 2.0 / 120.0
    gm["game_no_mean"] = (gm["games_played_h"].fillna(0) + gm["games_played_a"].fillna(0)) / 2.0 / 30.0
    gm["game_no_min"] = np.minimum(gm["games_played_h"].fillna(0), gm["games_played_a"].fillna(0)) / 30.0
    gm["conf_early"] = gm["conf_game"] * gm["early_novdec"]
    gm["nonconf_early"] = gm["nonconf_game"] * gm["early_novdec"]
    gm["conf_x_gameno"] = gm["conf_game"] * gm["game_no_mean"]
    gm["early_x_spread"] = gm["early_novdec"] * gm["abs_spread"] / 10.0
    gm["spread_x_conf"] = gm["abs_spread"] * gm["conf_game"] / 10.0
    gm["total_line_norm"] = gm["total_line"] / 145.0
    gm["line_x_conf"] = gm["total_line_norm"] * gm["conf_game"]
    gm["pace_x_phase"] = gm["pace"] * gm["phase_day_mean"] / 70.0
    gm["total_sd_x_conf"] = gm["total_sd"] * gm["conf_game"] / 15.0
    gm["sigma_drift"] = gm["total_sd"] / np.maximum(gm["total_mean"], 1.0)
    gm["pace_x_gameno"] = gm["pace"] * gm["game_no_mean"] / 70.0
    gm["y_tot"] = gm["home_score"] + gm["away_score"] - gm["total_line"]
    gm["y_mar"] = (gm["home_score"] - gm["away_score"]) + gm["spread_line"]
    gm["season_label"] = gm["season"].map(INV_SEASON)
    gm["gid"] = gm["game_id"].astype(str)
    try:
        fc = feat_conf.copy()
        fc["game_id"] = fc["game_id"].astype(str)
        fc["is_conf_n"] = pd.to_numeric(fc["is_conf"], errors="coerce")
        gm["game_id_s"] = gm["game_id"].astype(str)
        mm = gm.merge(fc[["game_id", "is_conf_n"]].rename(columns={"game_id": "game_id_s"}),
                      on="game_id_s", how="left")
        valid = mm["is_conf_n"].notna() & ((mm["conf_game"] == 1) | (mm["nonconf_game"] == 1))
        conf_agree = float((mm.loc[valid, "conf_game"].astype(bool) == mm.loc[valid, "is_conf_n"].astype(bool)).mean()) if valid.any() else None
        gm = gm.drop(columns=["game_id_s"])
    except Exception:
        conf_agree = None
    keep_cols = list(dict.fromkeys(["gid", "game_id", "date", "month", "season_label", "home_id", "away_id",
                                    "home_abbr", "away_abbr", "home_name", "away_name", "home_score",
                                    "away_score", "total_line", "spread_line", "y_tot", "y_mar",
                                    "home_conference", "away_conference", "dec_flag", "jan_mar"] + FEAT_KEEP))
    gm = gm[keep_cols].copy()
    log(f"NCAAB games rows={len(gm):,} seasons={gm['season_label'].value_counts().to_dict()} "
        f"conf_agree={conf_agree}")
    rv_audit["conf_flag_agreement_vs_fs_ncaab_features"] = conf_agree
    return gm, rv_audit


def build_raw_2022_23():
    """Descriptive raw total variance by regime for 2022-23 (no closing lines)."""
    log("descriptive 2022-23 raw totals variance drift (no closing line) ...")
    con = duckdb.connect()
    g = con.execute(f"""
        SELECT game_id, game_day, home_conference, away_conference, home_score, away_score
        FROM read_parquet('{CBB_DIR / 'games.parquet'}' ) WHERE season=2023 AND home_score IS NOT NULL
    """).df()
    con.close()
    g["date"] = g["game_day"].astype(str).str[:10]
    dt = pd.to_datetime(g["date"], errors="coerce")
    g["month"] = dt.dt.month
    both = g["home_conference"].notna() & g["away_conference"].notna()
    g["conf"] = np.where(both & (g["home_conference"] == g["away_conference"]), True,
                         np.where(both & (g["home_conference"] != g["away_conference"]), False, np.nan))
    g["tot"] = g["home_score"] + g["away_score"]
    g["gid"] = g["game_id"].astype(str)
    out = []
    for lab, mask in [("all", np.ones(len(g), dtype=bool)),
                      ("nonconf", (g["conf"] == False).to_numpy()),
                      ("conf", (g["conf"] == True).to_numpy()),
                      ("nonconf_novdec", ((g["conf"] == False) & g["month"].isin([11, 12])).to_numpy()),
                      ("conf_janmar", ((g["conf"] == True) & g["month"].isin([1, 2, 3])).to_numpy())]:
        q = g.loc[mask]
        if len(q) == 0:
            continue
        out.append(dict(season="2022-23", regime=lab, n=int(len(q)),
                        mean=float(q["tot"].mean()), sd=float(q["tot"].std(ddof=0))))
    for m in sorted(g["month"].dropna().unique()):
        q = g[g["month"] == m]
        out.append(dict(season="2022-23", regime=f"month_{int(m):02d}", n=int(len(q)),
                        mean=float(q["tot"].mean()), sd=float(q["tot"].std(ddof=0))))
    # cluster bootstrap log variance ratio nonconf vs conf
    a = g.loc[(g["conf"] == False), "tot"].to_numpy(float)
    b = g.loc[(g["conf"] == True), "tot"].to_numpy(float)
    ca = g.loc[(g["conf"] == False), "gid"].astype(str).to_numpy()
    cb = g.loc[(g["conf"] == True), "gid"].astype(str).to_numpy()
    if len(a) >= 10 and len(b) >= 10:
        cl = np.concatenate([ca, cb])
        # boot_log_var_ratio expects cluster vector for concatenated va/vb
        lvr = boot_log_var_ratio(a, b, cl, seed=next_seed())
        rec = dict(id="DISP|2022-23|raw_total|nonconf_vs_conf|gid", part="hist",
                   family="regime_dispersion", kind="dispersion", group="RAW_2022_23",
                   market="total", fold="2022-23", metric="log_var_ratio",
                   band="nonconf_vs_conf", cluster="gid", baseline="RAW_VARIANCE",
                   n=int(len(a) + len(b)), delta=lvr.get("point"), ci=lvr.get("ci"),
                   p_value=lvr.get("p_two"), status="ok")
        TESTS.append(rec)
    return out


# ---------------------------------------------------------------------------
# Student-t heteroscedastic variance model
# ---------------------------------------------------------------------------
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


def _student_t_fit(Xb, y, mu=0.0, l2=1e-3, maxiter=200):
    n = len(y)
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    k = X1.shape[1]
    sd0 = float(np.std(y - mu))
    sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.zeros(k + 1)
    theta0[0] = math.log(sd0)
    theta0[-1] = math.log(8.0 - 2.0)
    bounds = [(math.log(0.1), math.log(100.0))] + [(-3.0, 3.0)] * (k - 1) + [(-1.0, 4.0)]

    def obj(theta):
        b0 = theta[0]
        b = theta[1:k]
        log_dfm2 = theta[-1]
        df = 2.0 + math.exp(np.clip(log_dfm2, -3.0, 6.0))
        log_sig = np.clip(b0 + X1[:, 1:] @ b, -7.0, 4.5)
        sig = np.exp(log_sig)
        z = (y - mu) / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(log_sig + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        nll += 0.5 * l2 * np.sum(b * b)
        dls = 1.0 - (df + 1.0) * z2 / denom
        grad = np.empty(k + 1)
        grad[0] = np.sum(dls)
        if k > 1:
            grad[1:k] = X1[:, 1:].T @ dls + l2 * b
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        grad[-1] = ddf * (df - 2.0)
        return float(nll), grad

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-8, "gtol": 1e-4})
    theta = res.x
    return dict(b0=float(theta[0]), b=theta[1:k], log_dfm2=float(theta[-1]),
                df=float(2.0 + math.exp(theta[-1])), k=k, converged=bool(res.success))


def predict_sigma(theta, Xb):
    n = Xb.shape[0] if Xb is not None else 1
    X1 = np.column_stack([np.ones(n), Xb]) if Xb is not None and Xb.shape[1] > 0 else np.ones((n, 1))
    b = theta["b"]
    log_sig = np.clip(theta["b0"] + (X1[:, 1:] @ b if len(b) else 0.0), -7.0, 4.5)
    return np.atleast_1d(np.exp(log_sig))


def fit_spec_train(tr, spec_name, feat_cols, ycol):
    y = tr[ycol].to_numpy(float)
    ok = np.isfinite(y)
    tr2 = tr.loc[ok].copy()
    y2 = y[ok]
    if feat_cols:
        scaler = fit_scaler(tr2, feat_cols)
        X = apply_scaler(tr2, scaler)
        mod = _student_t_fit(X, y2)
    else:
        scaler = None
        mod = _student_t_fit(None, y2)
    sig_at_mean = float(np.exp(mod["b0"])) if feat_cols else float(predict_sigma(mod, None)[0])
    return dict(name=spec_name, feat_cols=list(feat_cols), scaler=scaler, model=mod,
                n_train=int(len(y2)), sigma_const=sig_at_mean,
                df=float(mod["df"]))


def predict_sig(fitobj, df):
    if fitobj["feat_cols"]:
        X = apply_scaler(df, fitobj["scaler"])
        return predict_sigma(fitobj["model"], X)
    return np.full(len(df), fitobj["sigma_const"], dtype=float)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def expand_grid(te, ycol, deltas, sig_model, sig_b1, df_model, df_b1):
    n_te = len(te)
    da = np.asarray(deltas, float)
    dl = np.tile(da, n_te)
    yrep = np.repeat(te[ycol].to_numpy(float), len(da))
    sm = np.repeat(sig_model, len(da))
    sb = np.repeat(sig_b1, len(da))
    gid = np.repeat(te["gid"].astype(str).to_numpy(), len(da))
    date = np.repeat(te["date"].astype(str).to_numpy(), len(da))
    conf = np.repeat(te["conf_game"].astype(float).to_numpy(), len(da))
    nonconf = np.repeat(te["nonconf_game"].astype(float).to_numpy(), len(da))
    early = np.repeat(te["early_novdec"].astype(float).to_numpy(), len(da))
    ybin = (yrep > dl).astype(float)
    p_m = tdist.sf(dl / sm, df_model)
    p_b = tdist.sf(dl / sb, df_b1)
    return dict(dl=dl, ybin=ybin, p_m=p_m, p_b=p_b, gid=gid, date=date, yrep=yrep,
                conf=conf, nonconf=nonconf, early=early)


def add_score_tests(prefix, part, family, spec, market, fold, grid, metrics=("brier", "logloss"),
                    baseline="B1_CLOSING_CONST_T", n_games=None, date_only_all=True):
    out = []
    p_m = grid["p_m"]; p_b = grid["p_b"]; y = grid["ybin"]
    conf = grid["conf"]; nonconf = grid["nonconf"]; early = grid["early"]
    regime_masks = [
        ("all", np.ones(len(y), dtype=bool)),
        ("nonconf_early", (nonconf >= 1) & (early >= 1)),
        ("conf_play", (conf >= 1) & (early < 1)),
        ("conf_early", (conf >= 1) & (early >= 1)),
    ]
    for metric in metrics:
        if metric == "brier":
            lm = (p_m - y) ** 2; lb = (p_b - y) ** 2
        else:
            lm = _ll(p_m, y); lb = _ll(p_b, y)
        masks = list(regime_masks) + [
            ("band35_65", (p_b >= 0.35) & (p_b <= 0.65)),
            ("band70_92", (p_b >= 0.70) & (p_b <= 0.92)),
        ]
        for band, mask in masks:
            mask = np.asarray(mask, bool)
            if mask.sum() < MIN_CELL_N:
                continue
            delta_v = (lm - lb)[mask]
            clusters = [("gid", grid["gid"])]
            if (not date_only_all or band == "all") or band in ("nonconf_early", "conf_play"):
                clusters.append(("date", grid["date"]))
            for cl_name, clv in clusters:
                bd = boot_delta(delta_v, clv[mask], seed=next_seed())
                rec = dict(id=f"{prefix}|{spec}|{market}|{fold}|{metric}|{band}|{cl_name}",
                           part=part, family=f"{family}_{metric}", kind="score",
                           group=spec, market=market, fold=fold, metric=metric, band=band,
                           cluster=cl_name, baseline=baseline,
                           n=int(mask.sum()),
                           n_games=int(n_games) if n_games is not None else int(pd.Series(grid["gid"][mask]).nunique()),
                           delta=float(np.mean(delta_v)), ci=bd["ci"], p_value=bd["p_two"],
                           base_loss=float(lb[mask].mean()), model_loss=float(lm[mask].mean()),
                           status="ok")
                TESTS.append(rec); out.append(rec)
    return out


def run_hist_decomp(games):
    log("=== Historical OOS driver decomposition (F1/F2, vs closing-line B1 const Student-t) ===")
    specs = [("PRIOR_FBQ457", FEAT_PRIOR)] + list(GROUPS.items()) + [("FULL", FEAT_FULL)]
    hist_summaries = []
    hist_tail = []
    drift_rows = []
    for market, ycol, deltas in [("total", "y_tot", np.arange(-20, 20.01, 2.0)),
                                 ("spread", "y_mar", np.arange(-16, 16.01, 2.0))]:
        for fold in FOLDS:
            fname = fold["name"]
            tr = games[games["season_label"].isin(fold["train"])].copy()
            te = games[games["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                log(f"  skip {market} {fname}: train={len(tr)} test={len(te)}")
                continue
            b1 = fit_spec_train(tr, "B1_CONST", [], ycol)
            sig_b1 = predict_sig(b1, te)
            df_b1 = b1["df"]
            # OOS regime dispersion drift (realized vs B1/static sigma)
            te_e = te[ycol].to_numpy(float)
            te_mask_nc = ((te["nonconf_game"] >= 1) & (te["early_novdec"] >= 1)).to_numpy()
            te_mask_cp = ((te["conf_game"] >= 1) & (te["early_novdec"] < 1)).to_numpy()
            te_mask_ce = ((te["conf_game"] >= 1) & (te["early_novdec"] >= 1)).to_numpy()
            for lab, msk in [("all", np.ones(len(te), bool)), ("nonconf_early", te_mask_nc),
                             ("conf_play", te_mask_cp), ("conf_early", te_mask_ce)]:
                if msk.sum() < MIN_CELL_N:
                    continue
                sd_real = float(np.std(te_e[msk], ddof=0))
                t_sd_b1 = float(b1["sigma_const"] * math.sqrt(df_b1 / max(df_b1 - 2.0, 1e-6)))
                across = float(np.sqrt(np.mean(te_e[msk] ** 2)))
                drift_rows.append(dict(market=market, fold=fname, season=fold["test"], regime=lab,
                                       n=int(msk.sum()), realized_sd=sd_real, realized_rms=across,
                                       sigma_B1_scale=float(b1["sigma_const"]),
                                       sigma_B1_t_sd=t_sd_b1,
                                       ratio_rms_over_B1_tsd=float(across / max(t_sd_b1, 1e-9))))
            base_grid = expand_grid(te, ycol, deltas, sig_b1, sig_b1, df_b1, df_b1)  # noqa: F841
            for spec_name, feat_cols in specs:
                fitobj = fit_spec_train(tr, spec_name, feat_cols, ycol)
                sig_m = predict_sig(fitobj, te)
                grid = expand_grid(te, ycol, deltas, sig_m, sig_b1, fitobj["df"], df_b1)
                add_score_tests("HIST", "hist", "hist", spec_name, market, fname, grid,
                                metrics=("brier", "logloss"), baseline="B1_CLOSING_CONST_T",
                                n_games=int(te["gid"].nunique()), date_only_all=True)
                if spec_name in ("REGIME_CLIFF", "DYNAMIC_PHASE", "FULL"):
                    for lab, msk in [("all", np.ones(len(te), bool)), ("nonconf_early", te_mask_nc),
                                     ("conf_play", te_mask_cp), ("conf_early", te_mask_ce)]:
                        if msk.sum() < MIN_CELL_N:
                            continue
                        sm = sig_m[msk]
                        t_sd_m = float(np.mean(sm * math.sqrt(fitobj["df"] / max(fitobj["df"] - 2.0, 1e-6))))
                        across = float(np.sqrt(np.mean(te_e[msk] ** 2)))
                        drift_rows.append(dict(market=market, fold=fname, season=fold["test"],
                                               regime=lab, spec=spec_name, n=int(msk.sum()),
                                               realized_sd=float(np.std(te_e[msk], ddof=0)),
                                               sigma_model_t_sd_mean=t_sd_m,
                                               ratio_rms_over_model_tsd=float(across / max(t_sd_m, 1e-9))))
                summ = dict(spec=spec_name, market=market, fold=fname, n_train=int(fitobj["n_train"]),
                            n_test=int(len(te)), train_seasons=fold["train"], test_season=fold["test"],
                            sigma_const=float(fitobj["sigma_const"]), df_const_const=float(b1["df"]),
                            df_model=float(fitobj["df"]),
                            sigma_model_mean=float(np.mean(sig_m)),
                            sigma_model_p10=float(np.percentile(sig_m, 10)),
                            sigma_model_p50=float(np.percentile(sig_m, 50)),
                            sigma_model_p90=float(np.percentile(sig_m, 90)),
                            sigma_ratio_med=float(np.median(sig_m) / fitobj["sigma_const"]),
                            realized_sd=float(np.std(te[ycol].to_numpy(float))),
                            model_params=dict(b0=float(fitobj["model"]["b0"]),
                                              b=[float(x) for x in fitobj["model"]["b"]],
                                              df=float(fitobj["model"]["df"]),
                                              features=list(feat_cols)))
                hist_summaries.append(summ)
                sel_m = grid["p_m"] >= 0.80
                sel_b = grid["p_b"] >= 0.80
                if sel_m.sum() >= MIN_CELL_N or sel_b.sum() >= MIN_CELL_N:
                    clv = grid["gid"]
                    bd = boot_bust_diff(grid["ybin"], sel_m, sel_b, clv, seed=next_seed())
                    rec = dict(id=f"TAIL|{spec_name}|{market}|{fname}|bust|p>=0.80|gid",
                               part="hist", family="tail_bust", kind="tail_bust", group=spec_name,
                               market=market, fold=fname, metric="tail_bust", band="p>=0.80",
                               cluster="gid", baseline="B1_CLOSING_CONST_T",
                               n=int(sel_m.sum() + sel_b.sum()), n_sel_model=int(sel_m.sum()),
                               n_sel_b1=int(sel_b.sum()),
                               delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                               status="ok")
                    TESTS.append(rec); hist_tail.append(rec)
            log(f"  hist {market} {fname}: n_train={len(tr)} n_test={len(te)} tests={len(TESTS)}")
    # Formal regime dispersion tests: nonconf_early vs conf_play variance ratio by season/test fold
    for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
        for season in ["2024-25", "2025-26", "2026-27"]:
            te = games[games["season_label"] == season].copy()
            if len(te) < 100:
                continue
            a = te.loc[(te["nonconf_game"] >= 1) & (te["early_novdec"] >= 1), ycol].dropna().to_numpy(float)
            b = te.loc[(te["conf_game"] >= 1) & (te["early_novdec"] < 1), ycol].dropna().to_numpy(float)
            ca = te.loc[(te["nonconf_game"] >= 1) & (te["early_novdec"] >= 1) & te[ycol].notna(), "gid"].astype(str).to_numpy()
            cb = te.loc[(te["conf_game"] >= 1) & (te["early_novdec"] < 1) & te[ycol].notna(), "gid"].astype(str).to_numpy()
            if len(a) >= MIN_CELL_N and len(b) >= MIN_CELL_N:
                lvr = boot_log_var_ratio(a, b, np.concatenate([ca, cb]), seed=next_seed())
                rec = dict(id=f"DISP|{season}|{market}|nonconf_early_vs_conf_play|gid",
                           part="hist", family="regime_dispersion", kind="dispersion",
                           group="REGIME_CLIFF_DISP", market=market, fold=season,
                           metric="log_var_ratio", band="nonconf_early_vs_conf_play",
                           cluster="gid", baseline="RAW_VARIANCE", n=int(len(a) + len(b)),
                           delta=lvr.get("point"), ci=lvr.get("ci"), p_value=lvr.get("p_two"),
                           status="ok")
                TESTS.append(rec)
    log(f"  hist decomposition done; tests={len(TESTS)}")
    return dict(hist_summaries=hist_summaries, hist_tail=hist_tail, regime_drift=drift_rows)


# ---------------------------------------------------------------------------
# F3 mapping + features
# ---------------------------------------------------------------------------
def _seq_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.75


def _norm_team(s):
    s = str(s).lower().replace(" st.", " state").replace(" st ", " state")
    return re.sub(r"[^a-z0-9]", "", s)


def _team_sim(a, b):
    if not a or not b:
        return 0.0
    a = str(a).upper(); b = str(b).upper()
    if a == b:
        return 1.0
    if a.startswith(b) or b.startswith(a):
        return 0.9
    return SequenceMatcher(None, a, b).ratio() * 0.8


def build_f3_mapped(nc_raw, games_all):
    log("mapping F3 Kalshi NCAAB game keys to cbb games (ET slate date + fuzzy pair + title) ...")
    cg = games_all[games_all["season_label"] == "2026-27"].copy()
    cg["game_id"] = cg["game_id"].astype(str)
    cg["date"] = cg["date"].astype(str).str[:10]
    cg["dt"] = pd.to_datetime(cg["date"], errors="coerce")
    cg["dtok"] = "26" + cg["dt"].dt.strftime("%b").str.upper() + cg["dt"].dt.strftime("%d")
    cg["h_n"] = cg["home_name"].map(_norm_team)
    cg["a_n"] = cg["away_name"].map(_norm_team)
    bytok = {k: v for k, v in cg.groupby("dtok", sort=False)}

    def split_score(rest, a, h):
        best = 0.0
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            best = max(best, _seq_sim(l, a) + _seq_sim(r, h), _seq_sim(l, h) + _seq_sim(r, a))
        return best

    rows = []
    for gid, z in nc_raw.groupby("gid", sort=False):
        mt = gid.split("|")[1] if "|" in gid else gid
        tok = mt[:7]; rest = mt[7:]
        titles = [str(t).split(" wins by over")[0] for t in z["title"].dropna().unique()
                  if " wins by over" in str(t)]
        t_toks = [_norm_team(t) for t in titles]
        cands = bytok.get(tok)
        if cands is None or not len(cands):
            try:
                dt0 = pd.to_datetime("20" + tok[0:2] + tok[2:5] + tok[5:7], format="%Y%b%d")
                toks2 = [(dt0 - pd.Timedelta(days=1)).strftime("26%b%d").upper(),
                         (dt0 + pd.Timedelta(days=1)).strftime("26%b%d").upper()]
                cands = pd.concat([bytok[x] for x in toks2 if x in bytok], ignore_index=True)
            except Exception:
                cands = None
        if cands is None or not len(cands):
            rows.append(dict(gid=gid, game_id=None, match_score=0.0)); continue
        best = (0.0, None)
        for r in cands.itertuples():
            sc = split_score(rest, str(r.away_abbr), str(r.home_abbr))
            for tt in t_toks:
                sc += 1.2 * max(_team_sim(tt, str(r.h_n)), _team_sim(tt, str(r.a_n)))
            if sc > best[0]:
                best = (sc, r)
        rows.append(dict(gid=gid, game_id=best[1].game_id if best[1] is not None else None,
                         match_score=float(best[0])))
    mp = pd.DataFrame(rows)
    z = nc_raw.merge(mp, on="gid", how="left")
    z = z[z["game_id"].notna() & (z["match_score"] >= 1.3)].copy()
    gcols = list(dict.fromkeys(["game_id", "home_abbr", "away_abbr", "home_name", "away_name",
                                "home_score", "away_score", "total_line", "spread_line",
                                "home_id", "away_id"] + FEAT_KEEP))
    z = z.merge(cg[gcols], on="game_id", how="left", suffixes=("", "_cbb"))
    z = z[z["home_score"].notna() & z["total_line"].notna()].copy()
    z["h_n"] = z["home_name"].map(_norm_team); z["a_n"] = z["away_name"].map(_norm_team)
    z["t_n"] = z["title"].astype(str).str.split(" wins by over").str[0].map(_norm_team)
    sh = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["h_n"])])
    sa = np.array([_team_sim(a, b) for a, b in zip(z["t_n"], z["a_n"])])
    z["sh"] = sh; z["sa"] = sa
    z["is_home"] = np.where(z["series"] == "KXNCAAMBSPREAD", np.where(sh >= sa, True, False), False)
    tie = (z["series"] == "KXNCAAMBSPREAD") & (z["sh"] == z["sa"])
    if tie.any():
        tc = z.loc[tie, "team_code"].astype(str)
        hb = z.loc[tie, "home_abbr"].astype(str); ab = z.loc[tie, "away_abbr"].astype(str)
        z.loc[tie, "is_home"] = [(_seq_sim(t, h) >= _seq_sim(t, a)) for t, h, a in zip(tc, hb, ab)]
    z["is_total"] = z["series"] == "KXNCAAMBTOTAL"
    z["market"] = np.where(z["is_total"], "total", "spread")
    z["delta"] = np.where(z["is_total"], z["line"] - z["total_line"],
                          np.where(z["is_home"], z["line"] + z["spread_line"],
                                   z["line"] - z["spread_line"]))
    z["alt"] = z["delta"].abs() > 1.5
    val_yes = np.where(z["is_total"],
                       (z["home_score"] + z["away_score"]) > z["line"],
                       np.where(z["is_home"],
                                (z["home_score"] - z["away_score"]) > z["line"],
                                (z["away_score"] - z["home_score"]) > z["line"]))
    agree = (val_yes == (z["result"] == "yes"))
    agree_all = float(agree.mean()) if len(z) else None
    agree_tot = float(agree[z["is_total"]].mean()) if z["is_total"].any() else None
    agree_spr = float(agree[~z["is_total"]].mean()) if (~z["is_total"]).any() else None
    z = z[agree].copy()
    z["y_yes"] = (z["result"] == "yes").astype(float)
    mapping = dict(n_gids=int(mp["gid"].nunique()), n_mapped=int(mp["game_id"].notna().sum()),
                   match_score_min_kept=1.3, outcome_agreement_all=agree_all,
                   outcome_agreement_total=agree_tot, outcome_agreement_spread=agree_spr,
                   n_legs_kept=int(len(z)))
    log(f"F3 mapping: {mapping}")
    return z, mapping


def fit_final_specs(games):
    log("fitting final NCAAB models on all historical seasons (2023-24..2025-26) ...")
    tr = games[games["season_label"].isin(ALL_HIST)].copy()
    fits = {}
    for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
        b1 = fit_spec_train(tr, "B1_CONST", [], ycol)
        d = {"B1_CONST": b1}
        for spec_name, feat_cols in [("PRIOR_FBQ457", FEAT_PRIOR)] + list(GROUPS.items()) + [("FULL", FEAT_FULL)]:
            d[spec_name] = fit_spec_train(tr, spec_name, feat_cols, ycol)
        fits[market] = d
        log(f"  final {market}: B1 sigma={b1['sigma_const']:.3f} df={b1['df']:.2f}; "
            f"FULL df={d['FULL']['df']:.2f}")
    return fits


def attach_f3_predictions(z, fits):
    p_specs = {name: np.full(len(z), np.nan) for name in ["B1_CONST"] + [n for n, _ in MODEL_SPECS]}
    sigma_specs = {name: np.full(len(z), np.nan) for name in
                   ["B1_CONST", "PRIOR_FBQ457", "REGIME_CLIFF", "DYNAMIC_PHASE", "FULL"]}
    for market in ["total", "spread"]:
        mask = (z["market"] == market).to_numpy()
        if not mask.any():
            continue
        zm = z.loc[mask].copy()
        uniq = zm.drop_duplicates("game_id").copy()
        for spec_name in ["B1_CONST"] + [n for n, _ in MODEL_SPECS]:
            fitobj = fits[market][spec_name]
            sig_u = predict_sig(fitobj, uniq)
            sig_map = pd.Series(sig_u, index=uniq["game_id"].astype(str).to_numpy())
            sig = zm["game_id"].astype(str).map(sig_map).to_numpy(float)
            p = tdist.sf(zm["delta"].to_numpy(float) / sig, fitobj["df"])
            p_specs[spec_name][mask] = np.clip(p, 1e-6, 1 - 1e-6)
            if spec_name in sigma_specs:
                sigma_specs[spec_name][mask] = sig
    for k, v in p_specs.items():
        z[f"p_{k}"] = v
    for k, v in sigma_specs.items():
        z[f"sig_{k}"] = v
    z["p_b1"] = p_specs["B1_CONST"]
    z["p_model"] = p_specs["FULL"]
    return z


def f3_series_summary(z, mapping):
    rows = []
    for market, flag in [("total", True), ("spread", False)]:
        gg = z[z["is_total"] == flag].copy()
        if len(gg) == 0:
            continue
        e = gg["delta"].to_numpy(float) * 0 + (gg["home_score"] + gg["away_score"] - gg["total_line"] if flag
                                                else (gg["home_score"] - gg["away_score"]) + gg["spread_line"]).to_numpy(float)
        b1 = [t for t in gg["sig_B1_CONST"].dropna()]
        mod = [t for t in gg["sig_FULL"].dropna()]
        df_b1 = [t for t in gg["df_B1"].dropna()] if "df_B1" in gg.columns else []
        df_m = [t for t in gg["df_FULL"].dropna()] if "df_FULL" in gg.columns else []
        rows.append(dict(market=market, legs=int(len(gg)), games=int(gg["game_id"].nunique()),
                         dates=int(gg["sd"].nunique()), alt_legs=int(gg["alt"].sum()),
                         sigma_model_scale=float(np.median(mod)) if mod else None,
                         sigma_model_t_sd=(float(np.median(mod) * math.sqrt(df_m[0] / max(df_m[0] - 2, 1e-6)))
                                           if mod and df_m else None),
                         sigma_B1_scale=float(np.median(b1)) if b1 else None,
                         sigma_B1_t_sd=(float(np.median(b1) * math.sqrt(df_b1[0] / max(df_b1[0] - 2, 1e-6)))
                                        if b1 and df_b1 else None),
                         realized_residual_sd=float(np.std(e, ddof=0)) if len(e) else None,
                         mean_mid_yes=float(gg["mid_yes"].mean()),
                         mean_model_p=float(gg["p_FULL"].mean()),
                         realized_yes=float(gg["y_yes"].mean())))
    return rows


# ---------------------------------------------------------------------------
# F3 dispersion: market-implied sigma from real Kalshi alt rungs vs realized
# ---------------------------------------------------------------------------
def _fit_implied_sigma(delta, mid, df=7.5):
    delta = np.asarray(delta, float); mid = np.asarray(mid, float)
    ok = np.isfinite(delta) & np.isfinite(mid) & (mid > 0.01) & (mid < 0.99)
    delta = delta[ok]; mid = mid[ok]
    if len(delta) < 3 or len(np.unique(np.round(delta, 3))) < 3 or np.ptp(delta) < 1.0:
        return None
    grid = np.geomspace(3.0, 45.0, 90)
    sse = np.array([np.sum((tdist.sf(delta / s, df) - mid) ** 2) for s in grid])
    s0 = float(grid[int(np.argmin(sse))])
    try:
        res = minimize(lambda x: float(np.sum((tdist.sf(delta / np.clip(x[0], 1.0, 60.0), df) - mid) ** 2)),
                       np.array([s0]), method="Nelder-Mead",
                       options={"xatol": 1e-3, "fatol": 1e-8, "maxiter": 200})
        if np.isfinite(res.x[0]) and 2.0 <= res.x[0] <= 60.0:
            return float(res.x[0])
    except Exception:
        pass
    return s0


def f3_dispersion(z, fits):
    log("=== F3 dispersion: real Kalshi alt-rung implied sigma vs realized residual ===")
    df_use = {"total": float(fits["total"]["FULL"]["df"]), "spread": float(fits["spread"]["FULL"]["df"])}
    recs = []
    for (gid, market), g in z.groupby(["gid", "market"], sort=False):
        gg = g.drop_duplicates("ticker")
        if len(gg) < 3:
            continue
        # implied sigma uses yes-side probabilities from real bid/ask mids
        imp = _fit_implied_sigma(gg["delta"].to_numpy(float), gg["mid_yes"].to_numpy(float),
                                 df=df_use.get(market, 7.5))
        if imp is None:
            continue
        r0 = gg.iloc[0]
        e = (float(r0["home_score"] + r0["away_score"] - r0["total_line"]) if market == "total"
             else float(r0["home_score"] - r0["away_score"] + r0["spread_line"]))
        recs.append(dict(gid=str(gid), market=market, game_id=str(r0["game_id"]),
                         conf_game=float(r0["conf_game"]), nonconf_game=float(r0["nonconf_game"]),
                         early_novdec=float(r0["early_novdec"]), abs_spread=float(r0["abs_spread"]),
                         sd_date=str(r0["sd"]), n_rungs=int(len(gg)))
        )
        recs[-1]["implied_sigma_scale"] = float(imp)
        recs[-1]["implied_sigma_t_sd"] = float(imp * math.sqrt(df_use.get(market, 7.5) / max(df_use.get(market, 7.5) - 2.0, 1e-6)))
        recs[-1]["residual"] = e
        recs[-1]["y_yes"] = float(r0["y_yes"])
    disp = pd.DataFrame(recs)
    out = []
    if len(disp) == 0:
        return dict(games=0, rows=[], tests=[], note="no games with >=3 tight rungs")
    for market in ["total", "spread"]:
        dm = disp[disp["market"] == market]
        if len(dm) == 0:
            continue
        regimes = [("all", np.ones(len(dm), bool)),
                   ("nonconf_early", ((dm["nonconf_game"] >= 1) & (dm["early_novdec"] >= 1)).to_numpy()),
                   ("conf_game", (dm["conf_game"] >= 1).to_numpy()),
                   ("nonconf", (dm["nonconf_game"] >= 1).to_numpy())]
        for lab, msk in regimes:
            q = dm.loc[msk]
            if len(q) < MIN_CELL_N:
                continue
            e = q["residual"].to_numpy(float)
            imp_t = q["implied_sigma_t_sd"].to_numpy(float)
            realized_sd = float(np.std(e, ddof=0))
            mean_imp = float(np.mean(imp_t))
            med_imp = float(np.median(imp_t))
            rms_std = float(np.sqrt(np.mean((e / np.maximum(imp_t, 1e-6)) ** 2)))
            out.append(dict(market=market, regime=lab, n_games=int(len(q)),
                            n_dates=int(q["sd_date"].nunique()),
                            implied_t_sd_mean=mean_imp, implied_t_sd_median=med_imp,
                            realized_sd=realized_sd,
                            ratio_realized_over_implied=float(realized_sd / max(mean_imp, 1e-9)),
                            rms_std_resid_vs_implied=rms_std,
                            underdispersion_flag=bool(rms_std > 1.0)))
            if lab == "all":
                # bootstrap game-level ratio of squared standardized residual mean vs 1
                z2 = (e / np.maximum(imp_t, 1e-6)) ** 2
                gids = q["gid"].astype(str).to_numpy()
                codes, C = _factorize(gids)
                if C >= 3:
                    S = np.bincount(codes, weights=z2, minlength=C)
                    N = np.bincount(codes, minlength=C).astype(float)
                    rng = np.random.default_rng(next_seed())
                    idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
                    draw = np.sqrt(S[idx].sum(1) / np.maximum(N[idx].sum(1), 1.0))
                    p_lo = (np.sum(draw <= 1.0) + 1) / (len(draw) + 1)
                    p_hi = (np.sum(draw >= 1.0) + 1) / (len(draw) + 1)
                    rec = dict(id=f"F3DISP|{market}|all|rms_std_vs_1|gid", part="f3",
                               family="f3_dispersion", kind="dispersion", group="F3_IMPLIED_SIGMA",
                               market=market, fold="F3", metric="rms_std_vs_1", band="all",
                               cluster="gid", baseline="IMPLIED_SIGMA_1",
                               n=int(len(q)), delta=float(rms_std - 1.0),
                               ci=[float(np.percentile(draw, 2.5) - 1.0), float(np.percentile(draw, 97.5) - 1.0)],
                               p_value=float(min(1.0, 2 * min(p_lo, p_hi))), status="ok")
                    TESTS.append(rec)
    disp_tbl = disp.groupby(["market", "conf_game"]).agg(n_games=("gid", "nunique"),
                                                         implied_t_sd=("implied_sigma_t_sd", "median"),
                                                         realized_sd=("residual", lambda x: float(np.std(x, ddof=0)))
                                                         ).reset_index().to_dict("records") if len(disp) else []
    return dict(games=int(disp["gid"].nunique()), rows=out, by_market_conf=disp_tbl,
                note="Implied sigma fitted per game from tight (spread<=0.05) real Kalshi bid/ask mid rung prices using Student-t df from FULL model; realized residual centered on closing line.")


# ---------------------------------------------------------------------------
# F3 scoring + real-ask taker ROI arms + maker sim
# ---------------------------------------------------------------------------
def trade_table(z, mask, pcol="p_FULL", policy="yes", edge_min=0.01):
    mask = np.asarray(mask, bool)
    sub = z.loc[mask].copy()
    if len(sub) < MIN_CELL_N:
        return None
    if policy == "yes":
        sub["side"] = "yes"
        sub["price"] = pd.to_numeric(sub["ya"], errors="coerce")
        sub["won"] = (sub["result"] == "yes").to_numpy(bool)
        sub["model_p"] = pd.to_numeric(sub[pcol], errors="coerce")
    elif policy == "no":
        sub["side"] = "no"
        sub["price"] = pd.to_numeric(sub["na"], errors="coerce")
        sub["won"] = (sub["result"] == "no").to_numpy(bool)
        sub["model_p"] = 1.0 - pd.to_numeric(sub[pcol], errors="coerce")
    else:
        p = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
        ya = pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float)
        na = pd.to_numeric(sub["na"], errors="coerce").to_numpy(float)
        ey = p - ya - kalshi_fee(ya, TAKER)
        en = (1.0 - p) - na - kalshi_fee(na, TAKER)
        s_yes = ey >= en
        best = np.where(s_yes, ey, en)
        keep = best > edge_min
        if keep.sum() < MIN_CELL_N:
            return None
        sub = sub.loc[keep].copy()
        s_yes_k = s_yes[keep]
        sub["side"] = np.where(s_yes_k, "yes", "no")
        sub["price"] = np.where(s_yes_k, ya[keep], na[keep])
        sub["won"] = np.where(s_yes_k, (sub["result"] == "yes").to_numpy(bool),
                              (sub["result"] == "no").to_numpy(bool))
        sub["model_p"] = np.where(s_yes_k, p[keep], 1.0 - p[keep])
    sub["price"] = pd.to_numeric(sub["price"], errors="coerce")
    sub = sub[(sub["price"] > 0) & (sub["price"] < 1) & sub["price"].notna()].copy()
    if len(sub) < MIN_CELL_N:
        return None
    sub["date"] = sub["sd"].astype(str) if "sd" in sub.columns else ""
    keep_cols = [c for c in ["ticker", "gid", "game_id", "sd", "date", "series", "market", "side",
                             "price", "won", "model_p", "mid_yes", "ya", "na", "result", "alt"] if c in sub.columns]
    return sub[keep_cols].reset_index(drop=True)


def add_taker_tests(trades, arm_label, regime, band, policy, clusters=("gid", "date")):
    if trades is None or len(trades) < MIN_CELL_N:
        return []
    out = []
    price = trades["price"].to_numpy(float)
    won = trades["won"].to_numpy(bool)
    fee = kalshi_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    for cl_name in clusters:
        col = "date" if (cl_name == "date" and "date" in trades.columns) else cl_name
        if col not in trades.columns:
            continue
        clv = trades[col].astype(str).to_numpy()
        br = boot_roi(profit, cost, clv, seed=next_seed())
        rec = dict(id=f"ROI|{arm_label}|taker|{cl_name}", part="f3", kind="roi", family="f3_roi",
                   arm=arm_label, regime=regime, band=band, policy=policy, series="ALL",
                   fold="F3", liquidity="taker", cluster=cl_name,
                   n=int(len(trades)), n_games=int(trades["gid"].nunique()),
                   n_dates=int(trades["sd"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
                   ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                   n_clusters=br["n_clusters"], profit_sum=float(profit.sum()),
                   cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    tt = trades.copy()
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid", "L_1c", "fill_1c", "ask"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd", "ask": "_sh_ask"})
    m = tt.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = m["won"].astype(float)
    m["ask"] = m["_sh_ask"].astype(float)
    return m


def run_maker_sim(arm_trades):
    log("=== maker fill-conditional sim (FBQ-404 shadow_sim via maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        log("  shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0)
    arms_out = []
    matched_store = {}
    band_base = {}
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        m = merge_maker_trades(tr, sh)
        n_match = int(len(m)) if m is not None else 0
        arms_out.append(dict(arm=arm["label"], regime=arm["regime"], band=arm["band"],
                             policy=arm["policy"], n_trades=int(len(tr)), n_matched=n_match,
                             cov=float(n_match / max(len(tr), 1))))
        if m is None or len(m) < MIN_CELL_N:
            continue
        matched_store[arm["label"]] = m
        if arm["regime"] == "all" and ((arm["band"] == "35-65" and arm["policy"] == "yes")
                                       or (arm["band"] == "70-92" and arm["policy"] == "no")):
            band_base[arm["band"]] = m
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name in ["gid", "date"]:
                bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{arm['label']}|{tag}|{cl_name}", part="f3", kind="maker",
                           family="f3_maker", arm=arm["label"], regime=arm["regime"], band=arm["band"],
                           policy=arm["policy"], series="ALL", fold="F3", liquidity="maker",
                           variant=tag, cluster=cl_name,
                           n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0),
                           n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                           roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                           ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                           n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
        log(f"  maker {arm['label']}: matched={n_match}/{len(tr)}")
    as_tests = []
    for arm in arm_trades:
        m = matched_store.get(arm["label"])
        base = band_base.get(arm["band"])
        if m is None or base is None or len(m) < MIN_CELL_N or len(base) < 50:
            continue
        if arm["regime"] == "all" and ((arm["band"] == "35-65" and arm["policy"] == "yes")
                                       or (arm["band"] == "70-92" and arm["policy"] == "no")):
            continue
        for cl_name, cl_col in [("gid", "gid"), ("date", "slate_date")]:
            bd = boot_as_diff(m, base, "fill_bid", cl_col, seed=next_seed())
            rec = dict(id=f"AS|{arm['label']}|{cl_name}", part="f3", kind="as",
                       family="as_reduction", arm=arm["label"], regime=arm["regime"],
                       band=arm["band"], policy=arm["policy"], fold="F3", cluster=cl_name,
                       variant="bid", n=int(len(m)), n_fill=int(m["fill_bid"].sum()),
                       delta=bd.get("point"), ci=bd.get("ci"),
                       p_value=bd.get("p_two"), arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                       n_clusters=bd.get("n_clusters"), status="ok")
            TESTS.append(rec); as_tests.append(rec)
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=len(matched_store),
                n_as_tests=len(as_tests),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


def build_regime_thresholds(games):
    cont_cols = ["pace", "pace_mismatch", "three_pa_match", "three_pa_mismatch", "fouls_poss",
                 "fta_rate", "close_rate", "blowout_rate", "paint_rate", "fb_rate", "top_rate",
                 "lead_changes", "three_pa_vol", "fta_vol", "pace_cv", "h1_total_mean"]
    th = {}
    for c in cont_cols:
        v = pd.to_numeric(games[c], errors="coerce").dropna()
        th[c] = dict(q33=float(v.quantile(0.33)), q50=float(v.quantile(0.50)),
                     q67=float(v.quantile(0.67)))
    return th


def build_regimes(z, th):
    regs = []
    regs.append(("all", "all legs", np.ones(len(z), dtype=bool)))
    regs.append(("nonconf_early", "non-conference Nov-Dec", ((z["nonconf_game"] >= 1) & (z["early_novdec"] >= 1)).to_numpy()))
    regs.append(("conf_game", "conference game", (z["conf_game"] >= 1).to_numpy()))
    regs.append(("big_spread", "|spread| >= 10", (z["abs_spread"] >= 10).to_numpy()))
    regs.append(("neutral", "neutral site", (z["neutral"] >= 1).to_numpy()))
    regs.append(("pace_high", f"pace > {th['pace']['q50']:.2f}", (z["pace"] > th["pace"]["q50"]).to_numpy()))
    regs.append(("early_phase", "early phase (<5 prior)", (z["early_any"] >= 1).to_numpy()))
    return regs


def run_f3_scoring(z, fits):
    log("=== F3 real-ask scoring vs B1 const Student-t and vs real Kalshi mid ===")
    for spec_name, _ in MODEL_SPECS:
        p = z[f"p_{spec_name}"].to_numpy(float)
        y = z["y_yes"].to_numpy(float)
        mid = z["mid_yes"].to_numpy(float)
        p_b1 = z["p_b1"].to_numpy(float)
        for base_name, pb in [("B1_CLOSING_CONST_T", p_b1), ("B1_MARKET_MID", mid)]:
            if base_name == "B1_MARKET_MID" and spec_name not in ("PRIOR_FBQ457", "REGIME_CLIFF", "DYNAMIC_PHASE", "FULL"):
                continue
            for metric in ["brier", "logloss"]:
                if metric == "brier":
                    lm = (p - y) ** 2; lb = (pb - y) ** 2
                else:
                    lm = _ll(p, y); lb = _ll(pb, y)
                bands = [("all", np.ones(len(z), dtype=bool)),
                         ("band35_65", (mid >= 0.35) & (mid <= 0.65)),
                         ("band70_92", (mid >= 0.70) & (mid <= 0.92)),
                         ("alt", z["alt"].to_numpy(bool))]
                for band, mask in bands:
                    mask = np.asarray(mask, bool)
                    if mask.sum() < MIN_CELL_N:
                        continue
                    dv = (lm - lb)[mask]
                    clusters = [("gid", z["gid"].to_numpy())]
                    if band == "all":
                        clusters.append(("date", z["sd"].to_numpy()))
                    for cl_name, clv in clusters:
                        bd = boot_delta(dv, clv[mask], seed=next_seed())
                        rec = dict(id=f"F3SCORE|{spec_name}|{base_name}|{metric}|{band}|{cl_name}",
                                   part="f3", family="f3_score", kind="score", group=spec_name,
                                   market="ALL", fold="F3", metric=metric, band=band,
                                   cluster=cl_name, baseline=base_name, n=int(mask.sum()),
                                   n_games=int(z.loc[mask, "gid"].nunique()),
                                   delta=float(np.mean(dv)), ci=bd["ci"], p_value=bd["p_two"],
                                   base_loss=float(lb[mask].mean()),
                                   model_loss=float(lm[mask].mean()), status="ok")
                        TESTS.append(rec)
    log(f"  F3 scoring tests added; total tests={len(TESTS)}")


def run_f3_roi(z, th):
    log("=== F3 real-ask taker ROI arms (35-65c vs 70-92c rungs; exact ceil fees; spread<=0.05) ===")
    regs = build_regimes(z, th)
    bands = [("35-65", (z["mid_yes"] >= 0.35) & (z["mid_yes"] <= 0.65)),
             ("70-92", (z["mid_yes"] >= 0.70) & (z["mid_yes"] <= 0.92))]
    arm_trades = []
    arm_rows = []
    for rkey, rdesc, rmask in regs:
        rmask = np.asarray(rmask, bool)
        for bkey, bmask in bands:
            bmask = np.asarray(bmask, bool)
            mask = rmask & bmask
            for policy in ["yes", "no", "edge"]:
                label = f"{rkey}|{bkey}|{policy}"
                tr = trade_table(z, mask, pcol="p_FULL", policy=policy, edge_min=0.01)
                if tr is None:
                    arm_rows.append(dict(arm=label, regime=rkey, regime_desc=rdesc, band=bkey,
                                         policy=policy, n=int(mask.sum()), status="skipped_n<20"))
                    continue
                tests = add_taker_tests(tr, label, rkey, bkey, policy)
                arm_trades.append(dict(label=label, trades=tr, regime=rkey, band=bkey, policy=policy))
                g = [t for t in tests if t["cluster"] == "gid"]
                d = [t for t in tests if t["cluster"] == "date"]
                arm_rows.append(dict(arm=label, regime=rkey, regime_desc=rdesc, band=bkey, policy=policy,
                                     n=tests[0]["n"], n_games=tests[0]["n_games"],
                                     n_dates=tests[0]["n_dates"], avg_price=tests[0]["avg_price"],
                                     hit_rate=tests[0]["hit_rate"], roi=tests[0]["roi"],
                                     ci_gid=g[0]["ci"] if g else None,
                                     ci_date=d[0]["ci"] if d else None,
                                     p_gid=g[0]["p_value"] if g else None,
                                     p_date=d[0]["p_value"] if d else None,
                                     status="ok"))
    log(f"  ROI arms={len(arm_trades)} (formal tests={len(TESTS)})")
    return arm_trades, arm_rows


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval(z):
    log("=== frozen_evaluator + blind_recompute on primary F3 FULL model diagnostic ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="F3 all mapped real Kalshi NCAAB total/spread legs; p_market=real yes ask; taker fee")
    blind_summary = None
    try:
        if z is None or len(z) < 50:
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": z["y_yes"].astype(int).to_numpy(),
            "p_market": z["ya"].to_numpy(float),
            "p_model": z["p_FULL"].to_numpy(float),
            "date": z["sd"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_NCAAB_FULL_YES_all",
               "--family", "fbq471_ncaab_conf_vs_nonconf_variance_cliff", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F3_NCAAB_FULL_YES_all"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq471_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"), "comparisons": bj.get("comparisons")}
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Multiplicity & gates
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
                n_bh_0_05=int(np.nansum(qbh <= 0.05)), n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH also stored")


def compute_gates():
    def is_sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2") and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_CLOSING_CONST_T" and is_sig_improve(t)]
    key = lambda t: (t.get("group"), t.get("market"), t.get("metric"), t.get("band"), t.get("cluster"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)

    tail_pass = [t for t in TESTS if t.get("family") == "tail_bust"
                 and t.get("fold") in ("F1", "F2") and is_sig_improve(t)]
    tkey = lambda t: (t.get("group"), t.get("market"), t.get("band"), t.get("cluster"))
    tf1 = {tkey(t) for t in tail_pass if t.get("fold") == "F1"}
    tf2 = {tkey(t) for t in tail_pass if t.get("fold") == "F2"}
    matched_tail = sorted(tf1 & tf2)

    as_pass = [t for t in TESTS if t.get("family") == "as_reduction" and t.get("fold") == "F3"
               and is_sig_improve(t) and int(t.get("n_fill") or 0) >= MIN_CELL_N]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []
    roi_pass_gid_only = []
    for base, d in roi_groups.items():
        val_key = "roi" if "roi" in d.get("gid", {}) else "roi_fill"
        def ok(t):
            if t is None:
                return False
            v = t.get(val_key)
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
            if t.get("kind") == "maker" and int(t.get("n_fill") or 0) < MIN_CELL_N:
                return False
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05)
        if ok(d.get("gid")) and ok(d.get("date")):
            roi_pass_both.append(base)
        if ok(d.get("gid")):
            roi_pass_gid_only.append(base)

    hist_pass_matched = bool(matched_hist)
    hist_pass_f1 = bool(f1_keys)
    hist_pass_f2 = bool(f2_keys)
    tail_pass_matched = bool(matched_tail)
    as_pass_any = bool(as_pass)
    EDGE = bool(hist_pass_matched and bool(roi_pass_both))
    DEPLOYABLE_FIX = bool(hist_pass_matched or tail_pass_matched or as_pass_any)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=hist_pass_f1, hist_pass_F2=hist_pass_f2,
        hist_pass_matched=hist_pass_matched,
        n_hist_pass_tests=len(hist_pass), matched_hist_specs=[list(x) for x in matched_hist[:20]],
        tail_bust_pass=tail_pass_matched, matched_tail_specs=[list(x) for x in matched_tail[:20]],
        adverse_sel_reduction_pass=as_pass_any, n_as_pass=len(as_pass),
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both), n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        f3_roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        maker_min_fill=int(MIN_CELL_N),
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs closing-line B1 const Student-t "
              "with BH q<=0.05 (including early non-conference / conference regime bands) AND positive "
              "real-ask taker or fill-conditional maker ROI on F3 (both gid and ET-date cluster CIs >0, "
              "BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 hist improvement OR matched F1&F2 tail-bust "
              "reduction OR |Delta_AS| reduction (F3, q<=0.05)."))


# ---------------------------------------------------------------------------
# Output writing
# ---------------------------------------------------------------------------
def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def save_outputs(result):
    g = result["gates"]; cov = result["f3_coverage"]
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    L = []
    L.append("# FBQ-471: NCAAB Early Non-Conference Blowout Variance vs Mid-Season Conference Familiarity Regime Cliff")
    L.append("")
    L.append(f"- **Verdict:** `{result['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); tail bust matched={g['tail_bust_pass']} ({len(g['matched_tail_specs'])} specs); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}); F3 ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); maker/AS pass requires n_fill>={g['maker_min_fill']}")
    L.append(f"- **Multiplicity:** tests={result['multiplicity']['n_tests']} (with p={result['multiplicity']['n_with_p']}); BH<=0.05={result['multiplicity']['n_bh_0_05']}; Holm<=0.05={result['multiplicity']['n_holm_0_05']}; family BH<=0.05={result['multiplicity']['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results rows={cov['results_jsonl']['n_rows']:,}, settled dates={cov['results_jsonl']['unique_settled_dates']}; mapped NCAAB F3 legs={result['f3_mapping']['n_legs_kept']:,}, games={result['f3_mapping'].get('n_games', '-')}, ET dates={result['f3_mapping'].get('n_dates', '-')}; Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05.")
    L.append(f"- **Guardrails:** NCAAB fs_parlay_legs price sources={result['realvig_audit']['price_source_counts']}; price_source counts ncaab translated rows={result['realvig_audit']['ncaab_translated_main_fair_rows']}, consensus_main rows={result['realvig_audit']['ncaab_consensus_main_rows']}, book_game_contract rows={result['realvig_audit']['ncaab_book_game_contract_rows']}; maker sim run via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (cache rows={result['maker']['shadow_cache_rows']:,}, dates={result['maker'].get('shadow_dates')}); raw shadow_quotes.db not touched; read-only SQLite only; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append("- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `research/freebuff_runs/fs_ncaab_features.parquet`, `fs_parlay_legs.parquet`, `data/odds_hist.db` (`?mode=ro` audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap. 2022-23 raw totals are a descriptive seasonal drift reference (no closing lines).")
    L.append(f"- Historical NCAAB games with closing lines: {result['data_audit']['games_by_season']}; conf flag agreement vs fs_ncaab_features={result['data_audit']['conf_flag_agreement']}.")
    L.append(f"- Real-vig audit: NCAAB `book_game_contract` has ask > fair (vig present); zero `consensus_main` / `translated_main_fair` NCAAB rows; `odds_hist.db` NCAAB rows={result['realvig_audit'].get('odds_hist_ncaab_rows')}.")
    L.append("")
    L.append("## 2. Regime Cliff Test: Realized Dispersion by Season / Regime / Month")
    L.append("### 2.1 2022-23 raw total (descriptive, no closing line)")
    rows = []
    for r in result["raw_2022_23"]:
        rows.append([r["season"], r["regime"], r["n"], fnum(r["mean"], 2), fnum(r["sd"], 2)])
    L.append(md_table(["season", "regime", "n", "mean_total", "sd_total"], rows))
    L.append("")
    L.append("### 2.2 OOS residual dispersion vs B1 static Student-t sigma (F1/F2 test seasons)")
    rows = []
    for r in result["regime_drift"]:
        if r.get("spec") and r.get("spec") != "FULL":
            continue
        rows.append([r["market"], r["fold"], r["season"], r["regime"], r.get("spec", "B1"),
                     r["n"], fnum(r.get("realized_sd"), 2),
                     fnum(r.get("sigma_B1_t_sd") or r.get("sigma_model_t_sd_mean"), 2),
                     fnum(r.get("ratio_rms_over_B1_tsd") or r.get("ratio_rms_over_model_tsd"), 3)])
    L.append(md_table(["mkt", "fold", "season", "regime", "spec", "n", "realized_sd", "sigma_t_sd", "rms/sigma"], rows))
    L.append("")
    L.append("### 2.3 Formal regime dispersion tests (log variance ratio non-conf early vs conf play)")
    rows = []
    for t in result["tests"]:
        if t.get("family") != "regime_dispersion":
            continue
        rows.append([t.get("market"), t.get("fold"), t.get("band"), t.get("n"),
                     fnum(t.get("delta"), 4), ci_str(t.get("ci"), 3), fnum(t.get("p_value"), 4),
                     fnum(t.get("q_bh"), 4)])
    L.append(md_table(["mkt", "season", "contrast", "n", "log_var_ratio", "95% CI", "p", "q_BH"], rows))
    L.append("")
    L.append("## 3. Driver Groups & t2735u Creative Candidates")
    L.append(f"- Prior FBQ-457 baseline features: {result['driver_groups']['PRIOR_FBQ457']}")
    for k, v in result["driver_groups"]["GROUPS"].items():
        L.append(f"- `{k}`: {v}")
    L.append(f"- **t2735u invented candidates tested:** {result['driver_groups']['t2735u_features']}")
    L.append("")
    L.append("## 4. Historical OOS Driver Decomposition (F1/F2, vs closing-line B1 const Student-t)")
    L.append("Negative delta = model better loss. Bands include all, nonconf_early, conf_play, conf_early, 35-65c and 70-92c.")
    rows = []
    for s in result["hist_summaries"]:
        if s["market"] not in ("total", "spread") or s["fold"] not in ("F1", "F2"):
            continue
        t_b = [t for t in result["tests"] if t.get("id") == f"HIST|{s['spec']}|{s['market']}|{s['fold']}|brier|all|gid"]
        t_l = [t for t in result["tests"] if t.get("id") == f"HIST|{s['spec']}|{s['market']}|{s['fold']}|logloss|all|gid"]
        tb = t_b[0] if t_b else {}
        tl = t_l[0] if t_l else {}
        rows.append([s["spec"], s["market"], s["fold"], s["n_train"], s["n_test"],
                     fnum(s["sigma_model_mean"], 2), fnum(s["df_model"], 2),
                     fnum(tb.get("delta"), 5), fnum(tb.get("q_bh"), 4),
                     fnum(tl.get("delta"), 5), fnum(tl.get("q_bh"), 4)])
    L.append(md_table(["spec", "mkt", "fold", "n_train", "n_test", "sig_mean", "df", "dBrier_all", "q_BH", "dLogLoss_all", "q_BH"], rows))
    L.append("")
    L.append("### 4.1 Matched F1+F2 OOS pass cells (Brier/log-loss, q<=0.05)")
    if result["gates"]["matched_hist_specs"]:
        for x in result["gates"]["matched_hist_specs"][:20]:
            L.append(f"- {x}")
    else:
        L.append("- none")
    L.append("")
    L.append("## 5. F3 Real-Ask Diagnostics")
    L.append("### 5.1 Series summary")
    rows = []
    for s in result["f3_series_summary"]:
        rows.append([s["market"], s["legs"], s["games"], s["dates"], s["alt_legs"],
                     fnum(s.get("sigma_model_t_sd"), 2), fnum(s.get("sigma_B1_t_sd"), 2),
                     fnum(s.get("realized_residual_sd"), 2), fnum(s.get("mean_mid_yes"), 3),
                     fnum(s.get("mean_model_p"), 3), fnum(s.get("realized_yes"), 3)])
    L.append(md_table(["mkt", "legs", "games", "dates", "alt_legs", "model_t_sd", "B1_t_sd", "realized_sd", "mean_mid", "mean_model", "realized_yes"], rows))
    L.append("")
    L.append("### 5.2 Market-implied dispersion from tight real Kalshi alt rungs vs realized")
    rows = []
    for r in result["f3_dispersion"].get("rows", []):
        rows.append([r["market"], r["regime"], r["n_games"], r["n_dates"],
                     fnum(r["implied_t_sd_mean"], 2), fnum(r["realized_sd"], 2),
                     fnum(r["ratio_realized_over_implied"], 3), fnum(r["rms_std_resid_vs_implied"], 3)])
    L.append(md_table(["mkt", "regime", "games", "dates", "implied_t_sd", "realized_sd", "ratio", "rms_std"], rows))
    L.append(f"- {result['f3_dispersion'].get('note', '')}")
    L.append("")
    L.append("## 6. F3 Real-Ask Taker ROI Arms (exact ceil 0.07 fee, spread<=0.05)")
    rows = []
    for a in result["f3_arm_summary"]:
        if a.get("status") != "ok":
            continue
        gq = [t for t in result["tests"] if t.get("id") == f"ROI|{a['arm']}|taker|gid"]
        dq = [t for t in result["tests"] if t.get("id") == f"ROI|{a['arm']}|taker|date"]
        rows.append([a["arm"], a["n"], a["n_games"], a["n_dates"], fnum(a["avg_price"], 3),
                     fnum(a["hit_rate"], 3), fnum(a["roi"], 4), ci_str(a.get("ci_gid"), 3),
                     fnum(gq[0].get("q_bh"), 4) if gq else "-",
                     ci_str(a.get("ci_date"), 3), fnum(dq[0].get("q_bh"), 4) if dq else "-"])
    L.append(md_table(["arm", "n", "games", "dates", "avg_px", "hit", "ROI", "CI_gid", "q_BH", "CI_date", "q_BH"], rows))
    L.append("")
    L.append("### 6.1 Maker fill-conditional simulation")
    L.append(f"- arms matched={result['maker'].get('n_maker_arms_matched')}; AS tests={result['maker'].get('n_as_tests')}; shadow dates={result['maker'].get('shadow_dates')}; maker/AS pass gate requires n_fill>={result['gates'].get('maker_min_fill')}")
    rows = []
    for t in result["tests"]:
        if t.get("kind") != "maker" or t.get("variant") != "bid":
            continue
        rows.append([t["arm"], t["cluster"], t["n"], t["n_fill"], fnum(t.get("fill_rate"), 3),
                     fnum(t.get("adverse_vs_all"), 4), fnum(t.get("roi_fill"), 4),
                     ci_str(t.get("ci"), 3), fnum(t.get("q_bh"), 4)])
    L.append(md_table(["arm", "cluster", "n", "fill", "fill_rate", "AS", "ROI_fill", "95% CI", "q_BH"], rows[:30]))
    L.append("")
    L.append("## 7. Frozen Evaluator / Blind Recompute")
    L.append(f"- frozen_evaluator rows={result['frozen_evaluator'].get('preds_rows')} metrics={result['frozen_evaluator'].get('metrics')}")
    L.append(f"- blind_recompute result={result['blind_recompute'].get('result') if isinstance(result['blind_recompute'], dict) else result['blind_recompute']}")
    L.append("")
    L.append("## 8. Limitations")
    for x in result["limitations"]:
        L.append(f"- {x}")
    L.append("")
    L.append(f"- Script: `{Path(__file__).name}`; Metrics: `{OUT_JSON.name}`; Report: `{OUT_MD.name}`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction dumps and `fbq471_work/` caches deleted; no SQLite writes/live/API/secrets/git push.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")
    mlines = [
        f"1. **FBQ-471 NCAAB early non-conference vs mid-season conference variance regime cliff: verdict={result['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 full coverage gate={cov['full_f3_coverage_gate']}; tests={result['multiplicity']['n_tests']}, BH<=0.05={result['multiplicity']['n_bh_0_05']}, Holm<=0.05={result['multiplicity']['n_holm_0_05']}).",
        f"2. **Regime dispersion drift (F1/F2 OOS + 2022-23 raw):** historical test seasons residual dispersion split by nonconf_early vs conf_play; formal regime_dispersion tests n={sum(1 for t in result['tests'] if t.get('family')=='regime_dispersion')}; F3 real-rung implied dispersion games={result['f3_dispersion'].get('games')} (underdispersion rms_std rows on 15+ ET dates).",
        f"3. **Hist OOS F1/F2 (vs closing-line B1 const Student-t):** hist pass F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} ({len(g['matched_hist_specs'])} specs); tail-bust matched={g['tail_bust_pass']} ({len(g['matched_tail_specs'])} specs); specs PRIOR_FBQ457/REGIME_CLIFF/DYNAMIC_PHASE/TEMPO/THREE/FOUL_FT/SITE/SPREAD_BLOWOUT/T2735U_CREATIVE/MARKET_CONTROL/FULL evaluated.",
        f"4. **F3 real Kalshi asks (ET slate dates, real asks, exact ceil taker fee, spread<=0.05):** mapped legs={result['f3_mapping']['n_legs_kept']:,} (games={result['f3_mapping'].get('n_games', '-')}, dates={result['f3_mapping'].get('n_dates', '-')}); taker/maker ROI both-cluster pass={g['f3_roi_pass_both']} (both={g['n_f3_roi_pass_both']}, gid-only={g['n_f3_roi_pass_gid_only']}); |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
        f"5. **Guardrails & artifacts:** zero NCAAB translated_main_fair/consensus_main rows (real-vig book_game_contract only); maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` ({result['maker'].get('n_maker_arms_matched')} matched arms, shadow dates {result['maker'].get('shadow_dates')}); ET slate_date joins + full 15+ date/23k+ leg coverage; read-only odds_hist.db; script `{Path(__file__).name}`, JSON `{OUT_JSON.name}`, MD `{OUT_MD.name}`; frozen_evaluator+blind_recompute run then temp preds deleted; no live wiring/API/secrets/bets/git push.",
    ]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            already = False
            try:
                with open(MASTER, "r", encoding="utf-8") as fh:
                    already = "FBQ-471 NCAAB early non-conference" in fh.read()
            except Exception:
                pass
            if not already:
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n" + "\n".join(mlines) + "\n")
                log("appended 5-line summary to MASTER_FINDINGS.md")
            else:
                log("FBQ-471 summary already in MASTER_FINDINGS.md; not duplicated")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


def main():
    log("FBQ-471 start")
    # no-overwrite guard for study report/metrics
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                               capture_output=True, text=True)
            if r.returncode == 0:
                log(f"target {pth.name} is git-tracked; aborting to honor no-overwrite guard")
                return
            log(f"target {pth.name} exists untracked; will overwrite this study's own file")
    f3 = load_f3_ncaab()
    nc_raw = f3["ncaab"]
    games, rv_audit = build_ncaab_dataset()
    raw_2022_23 = build_raw_2022_23()
    games_by_season = {str(k): int(v) for k, v in games["season_label"].value_counts().sort_index().items()}
    data_audit = dict(
        games_by_season=games_by_season,
        n_games_total=int(len(games)),
        conf_flag_agreement=rv_audit.get("conf_flag_agreement_vs_fs_ncaab_features"),
        feature_groups={k: v for k, v in GROUPS.items()},
        prior_fbq457_features=FEAT_PRIOR,
        full_feature_count=len(FEAT_FULL),
        full_features=FEAT_FULL,
        t2735u_features=T2735U_FEATURES,
    )
    hist_out = run_hist_decomp(games)
    z, mapping = build_f3_mapped(nc_raw, games)
    mapping["n_dates"] = int(z["sd"].nunique())
    mapping["n_games"] = int(z["game_id"].nunique())
    fits = fit_final_specs(games)
    z = attach_f3_predictions(z, fits)
    z["df_FULL"] = np.where(z["market"] == "total", fits["total"]["FULL"]["df"], fits["spread"]["FULL"]["df"])
    z["df_B1"] = np.where(z["market"] == "total", fits["total"]["B1_CONST"]["df"], fits["spread"]["B1_CONST"]["df"])
    f3_summary = f3_series_summary(z, mapping)
    f3_disp = f3_dispersion(z, fits)
    run_f3_scoring(z, fits)
    th = build_regime_thresholds(games[games["season_label"].isin(ALL_HIST)])
    arm_trades, arm_rows = run_f3_roi(z, th)
    maker = run_maker_sim(arm_trades)
    mult = apply_multiplicity()
    gates = compute_gates()
    frozen, blind = run_frozen_eval(z)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    limitations = [
        "F3 real-ask ROI uses KXNCAAMBTOTAL/KXNCAAMBSPREAD settled results in results.jsonl across 17 ET dates (Dec 3-23, 2026); mapped legs after cbb outcome validation; Nov 28-29 excluded.",
        "Historical F1/F2 gate compares model vs closing-line-centered constant-sigma Student-t B1 (B1_CLOSING_CONST_T) on alt-rung grids because NCAAB local historical real-vig data has main closing lines only, not alt-rung quotes; no synthetic translated_main_fair rows are used.",
        "NCAAB fs_parlay_legs rows are book_game_contract (ask > fair, real vig); there are zero NCAAB consensus_main / translated_main_fair rows and odds_hist.db has zero NCAAB prop rows. Real-vig main-line ROI diagnostic is not an EDGE claim.",
        "Closing lines are retrospective provider close evidence (data/cbb README); they are used as pregame line center/controls, not for F3 ROI claims (F3 ROI uses real Kalshi asks).",
        "F3 team/game mapping uses fuzzy pair/title matching on ET slate date (+/-1 day fallback); kept legs validated by cbb score outcome agreement and inconsistent rows dropped.",
        "Maker fill-conditional ROI uses FBQ-404 shadow_sim cache (dates 2026-12-08..2026-12-21, 10 ET dates) so only the overlapping F3 subset is fill-simulated; raw shadow_quotes.db not touched; fill-conditional ROI includes adverse selection.",
        "F3 Dec-2026 is almost entirely early non-conference play, so the F3 sample tests the early non-conference side of the cliff; the mid-season conference side is tested on historical F1/F2/OOS Jan-Mar folds.",
        "All formal cells (hist scoring, hist dispersion, F3 scoring, F3 dispersion, ROI, maker, tail bust, AS reduction) enter the global BH/Holm multiplicity family; maker ROI and AS reduction pass gating require n_fill>=20 to reject tiny-fill artefacts; many regimes/bands have small n or low fill counts, so CIs are wide.",
        "Heteroscedastic Student-t models keep mu=0 (centered on closing line) as in FBQ-457 Part A; they model variance/tail shape only, not line direction.",
    ]
    result = dict(
        study=STUDY, spec="FBQ-471: NCAAB early non-conference blowout variance vs mid-season conference familiarity regime cliff",
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=rv_audit, data_audit=data_audit,
        driver_groups=dict(PRIOR_FBQ457=FEAT_PRIOR, GROUPS=GROUPS, FULL=FEAT_FULL,
                           t2735u_features=T2735U_FEATURES),
        raw_2022_23=raw_2022_23,
        regime_drift=hist_out["regime_drift"],
        hist_summaries=hist_out["hist_summaries"],
        f3_mapping=mapping, f3_series_summary=f3_summary,
        f3_dispersion=f3_disp,
        final_params={m: {k: dict(b0=float(v["model"]["b0"]), df=float(v["model"]["df"]),
                                  b=[float(x) for x in v["model"]["b"]], features=list(v["feat_cols"]),
                                  sigma_const=float(v["sigma_const"]))
                          for k, v in fits[m].items()}
                      for m in fits},
        regime_thresholds=th,
        f3_arm_summary=arm_rows,
        maker=maker,
        tests=TESTS,
        why_it_missed=None,
        next_hypothesis=("Pre-register a forward shadow-fill maker test on the early non-conference high-spread "
                         "subset over 20+ ET dates and test whether a conference-familiarity interaction "
                         "(game_no_min x conf_game) improves sigma adaptation once 2026-27 conference play starts."),
        frozen_evaluator=frozen, blind_recompute=blind,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    if verdict == "NO EDGE":
        result["why_it_missed"] = (
            "Regime-aware and dynamic-phase Student-t variance models do not deliver global BH q<=0.05 "
            "matched F1+F2 OOS Brier/log-loss improvements over the closing-line constant Student-t B1; "
            "early non-conference raw residual dispersion is only modestly different from conference play "
            "across seasons and the multi-feature sigma models move OOS loss by tiny amounts. F3 real-ask "
            "taker/maker ROI arms fail both-cluster BH q<=0.05 (and fill cells are low-n/low-fill).")
    save_outputs(result)
    log(f"DONE verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} elapsed={time.time()-T0:.1f}s")
    # disk hygiene: remove work caches and temp dumps
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq471_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
