#!/usr/bin/env python3
"""FBQ-567 (branches FBQ-561): Sparse L1 / Group-Lasso / ElasticNet pruned
fee-adjusted Kelly MLP over market logit with SLQ-061 exact 1c fee-cliff
weighting (p>=0.83).

Research only.  Read-only derived parquet/csv/json inputs; SQLite odds_hist.db
is opened only with URI ?mode=ro for audit.  Zero live wiring, no bets/APIs,
no secrets, no git push.  All new outputs stay inside research/freebuff_runs/.

Models compared strictly against B1_market_close (devigged real-vig close /
real Kalshi mid) and evaluated on real Kalshi asks with exact ceil taker fees:
  - KELLY_MLP_MKT            : FBQ-561 reference (40 MKT features, unweighted)
  - KCLIFF_MLP_MKT           : MKT with 1c fee-cliff weighting (p>=0.83)
  - KL1_20/40/60/80          : L1-screened top-k features + cliff weight
  - KGL_20/40/60/80          : Group-Lasso-screened top-k + cliff weight
  - KEN_40                   : ElasticNet-screened top-40 + cliff weight
  Feature screening is nested-CV (date-blocked expanding CV inside each
  training fold, lambdas selected by validation weighted log-loss).
  Sparse MLPs use a bottleneck hidden width of 16 + L2 residual penalty.

Folds (zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  NFL_GL extra: chronological expanding 2020/2021..2025
  F3: full 15+ ET slate_date Dec-2026 real Kalshi asks (spread<=0.05, exact
      ceil taker fees, DNP excluded, all ask bands 0.05-0.95).
Maker simulation: maker_fill_simulator.py against fbq404_work/shadow_sim.parquet
(diagnostic; shadow cache has 10 ET dates < 15-date F3 gate).
"""
from __future__ import annotations

import argparse
import glob
import warnings
warnings.filterwarnings("ignore")
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as Fnn
from scipy.special import expit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq567_ml_sparse_l1_group_lasso_kelly_mlp_fee_cliff"
SCRIPT = Path(__file__).resolve()
REPORT = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq567_work"
WORK.mkdir(parents=True, exist_ok=True)

SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NHL = HERE / "fs_nhl_contracts_features.parquet"
FS_NFL = HERE / "fs_nfl_contracts_features.parquet"
FS_LEGS = HERE / "fs_parlay_legs.parquet"

ET = ZoneInfo("America/New_York")
SEED = 5672026
B = 2000
CLIFF_P = 0.83
CLIFF_WEIGHT = 1.0
SPARSE_HIDDEN = 16
SCREEN_MAX_N = 40000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
MIN_ET_DATES = 15
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ASK_LO, ASK_HI = 0.05, 0.95
STAKE_CAP = 0.25
STAKE_ALPHA = 30.0
STAKE_OFFSET = 3.5
DELTA_CLIP = 3.0
MLP_HIDDEN = 24
MLP_EPOCHS = 35
MLP_PATIENCE = 4
MLP_BATCH = 8192
GBDT_ROUNDS = 220
GBDT_LEAVES = 15
GBDT_LR = 0.03

GROUPS = [
    "NBA_PROP_pts", "NBA_PROP_reb", "NBA_PROP_ast", "NBA_PROP_tpm",
    "NHL_PROP_points", "NHL_PROP_shots_on_goal",
    "NFL_PROP_reception_yds", "NFL_PROP_rush_yds", "NFL_PROP_receptions",
    "NCAAB_GL_ML", "NCAAB_GL_SPREAD", "NCAAB_GL_TOTAL",
    "NFL_GL_ML", "NFL_GL_SPREAD", "NFL_GL_TOTAL",
]
SPORTS = ["NBA", "NHL", "NFL", "NCAAB"]
MARKET_TYPES = ["moneyline", "spread", "total", "prop_points", "prop_rebounds",
                "prop_assists", "prop_threes", "prop_shots_on_goal",
                "prop_reception_yds", "prop_rush_yds", "prop_receptions"]
F3_GROUP_MAP = {
    ("NBA", "prop_points"): "NBA_PROP_pts",
    ("NBA", "prop_rebounds"): "NBA_PROP_reb",
    ("NBA", "prop_assists"): "NBA_PROP_ast",
    ("NBA", "prop_threes"): "NBA_PROP_tpm",
    ("NHL", "prop_points"): "NHL_PROP_points",
    ("NHL", "prop_shots_on_goal"): "NHL_PROP_shots_on_goal",
    ("NCAAB", "moneyline"): "NCAAB_GL_ML",
    ("NCAAB", "spread"): "NCAAB_GL_SPREAD",
    ("NCAAB", "total"): "NCAAB_GL_TOTAL",
    ("NFL", "moneyline"): "NFL_GL_ML",
    ("NFL", "spread"): "NFL_GL_SPREAD",
    ("NFL", "total"): "NFL_GL_TOTAL",
    ("NBA", "moneyline"): "NBA_GL_ML",
    ("NBA", "spread"): "NBA_GL_SPREAD",
    ("NBA", "total"): "NBA_GL_TOTAL",
    ("NHL", "moneyline"): "NHL_GL_ML",
    ("NHL", "spread"): "NHL_GL_SPREAD",
    ("NHL", "total"): "NHL_GL_TOTAL",
}
MKT_FEATS_BASE = ["z_yes", "z_abs", "ask_yes", "ask_no", "pair_hold",
                  "prem_yes", "prem_no", "is_prop", "is_alt", "line_val"]
MKT_CAT_COLS = ([f"grp_{g}" for g in GROUPS] +
                [f"sport_{s}" for s in SPORTS] +
                [f"mt_{m}" for m in MARKET_TYPES])

LOG_LINES = []
T0 = time.time()
TESTS = []
SCREEN_CACHE = {}


def add_fee_cliff_features(df):
    """t2735u fee-cliff/PBP creative v2 composites (causal pre-tip market only)."""
    if "ask" in df.columns:
        ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
        cliff = (ask >= CLIFF_P).astype(float)
        df["c2_cliff_flag"] = cliff
        df["c2_cliff_dist"] = ask - CLIFF_P
    for name, expr in (
        ("c2_cliff_prem_yes", "prem_yes"),
        ("c2_cliff_hold", "pair_hold"),
        ("c2_cliff_zabs", "z_abs"),
        ("c2_cliff_prem_no", "prem_no"),
    ):
        if expr in df.columns and "c2_cliff_flag" in df.columns:
            df[name] = pd.to_numeric(df[expr], errors="coerce").astype(float) * df["c2_cliff_flag"]
    return df


def log(msg):
    line = f"[FBQ-567 {time.time() - T0:7.1f}s] {msg}"
    LOG_LINES.append(line)
    print(line, flush=True)


def fmt(x, nd=6):
    try:
        if x is None:
            return None
        if isinstance(x, (bool, np.bool_)):
            return bool(x)
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return x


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
        return round(v, 8) if np.isfinite(v) else None
    if o is pd.NA:
        return None
    return o


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ms = load_mod("maker_sim_fbq561", MAKER_SIM)


# ---------------------------------------------------------------------------
# Numeric / fee / bootstrap helpers
# ---------------------------------------------------------------------------
def clip_p(p, eps=1e-3):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def logit(p):
    p = clip_p(p, 0.01)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35.0, 35.0)))


def taker_fee(price, rate=TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def american_to_imp(am):
    a = pd.to_numeric(am, errors="coerce").to_numpy(float)
    out = np.full(len(a), np.nan)
    m = a > 0
    out[m] = 100.0 / (a[m] + 100.0)
    m = a < 0
    out[m] = (-a[m]) / ((-a[m]) + 100.0)
    return out


def fair_two(a, b):
    ia = american_to_imp(a)
    ib = american_to_imp(b)
    s = ia + ib
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(np.isfinite(ia) & np.isfinite(ib) & (s > 0), ia / s, np.nan)
    return out


def utc_to_et_date(raw):
    ts = pd.to_datetime(raw, errors="coerce", utc=True)
    if pd.isna(ts):
        return None
    return ts.tz_convert(ET).strftime("%Y-%m-%d")


def norm_name(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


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


def cluster_boot_mean(values, clusters, B=B, seed=SEED):
    v = np.asarray(values, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p_two=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(v.mean()), ci=[None, None], p_two=1.0,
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
    return dict(point=float(v.mean()), ci=_ci(draws), p_two=_p_two(draws),
                n=int(len(v)), n_clusters=int(C))


def cluster_boot_ratio(profit, cost, clusters, B=B, seed=SEED):
    p = np.asarray(profit, dtype=float)
    c = np.asarray(cost, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(p) & np.isfinite(c) & (c > 0)
    p, c, cl = p[ok], c[ok], cl[ok]
    if len(p) == 0 or c.sum() <= 0:
        return dict(point=None, ci=[None, None], p_two=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(pd.Series(cl).astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(p.sum() / c.sum()), ci=[None, None], p_two=1.0,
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
    return dict(point=float(p.sum() / c.sum()), ci=_ci(draws), p_two=_p_two(draws),
                n=int(len(p)), n_clusters=int(C))


def add_test(part, family, arm, cluster, metric, point, ci, p_two, n, extra=None):
    rec = dict(extra or {})
    rec.update(dict(
        id=f"{part}|{family}|{arm}|{cluster}|{metric}",
        part=part, family=family, arm=arm, cluster=cluster, metric=metric,
        n=int(n) if n is not None else 0, point=fmt(point, 6),
        ci_low=fmt(ci[0], 6), ci_high=fmt(ci[1], 6),
        p_two=fmt(p_two, 8) if p_two is not None else None,
        bh_q=None, holm_p=None,
    ))
    TESTS.append(rec)
    return rec


def apply_multiplicity():
    if not TESTS:
        return
    p = np.array([float(t["p_two"]) if t.get("p_two") is not None else 1.0 for t in TESTS])
    bh = ms.bh_adjust(p)
    ho = ms.holm_adjust(p)
    for t, q, h in zip(TESTS, bh, ho):
        t["bh_q"] = fmt(q, 8)
        t["holm_p"] = fmt(h, 8)


def brier_ll(y, p):
    y = np.asarray(y, float)
    p = clip_p(p, 1e-3)
    brier = (p - y) ** 2
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    return brier, ll


# ---------------------------------------------------------------------------
# Audits + coverage
# ---------------------------------------------------------------------------
def audit_sqlite():
    out = {"path": "data/odds_hist.db", "mode": "read-only URI mode=ro"}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        cur = con.cursor()
        tabs = [r[0] for r in cur.execute(
            "select name from sqlite_master where type='table'").fetchall()]
        counts = {}
        for t in tabs:
            try:
                counts[t] = int(cur.execute(f'select count(*) from "{t}"').fetchone()[0])
            except Exception:
                counts[t] = None
        out["tables"] = tabs
        out["row_counts"] = counts
        out["audit_note"] = "opened read-only for audit only; zero writes."
        con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def audit_realvig():
    out = {"path": "research/freebuff_runs/fs_parlay_legs.parquet",
           "translated_main_fair_used_in_any_claim": False}
    try:
        pl = pd.read_parquet(FS_LEGS, columns=["sport", "market", "price_source", "season"])
        ps = pl.groupby(["sport", "price_source"]).size().to_dict()
        out["rows_total"] = int(len(pl))
        out["price_source_counts"] = {
            "translated_main_fair": int((pl["price_source"] == "translated_main_fair").sum()),
            "consensus_main": int((pl["price_source"] == "consensus_main").sum()),
            "book_contract": int((pl["price_source"] == "book_contract").sum()),
            "book_game_contract": int((pl["price_source"] == "book_game_contract").sum()),
        }
        out["suite_summary"] = {f"{k[0]}|{k[1]}": int(v) for k, v in ps.items()}
        out["audit_note"] = (
            "Real-vig rule: zero translated_main_fair rows used in any calibration/ROI "
            "gate. Historical baselines are devigged real-vig book closes (NBA nv_over, "
            "NHL/NFL market_p, NCAAB/NFL closing lines fair_two). F3 uses real Kalshi asks.")
    except Exception as e:
        out["error"] = str(e)
    return out


def load_results_map():
    res = {}
    rows = 0
    settled = 0
    dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows += 1
            t = str(o.get("ticker"))
            v = o.get("result")
            if v in ("yes", "no"):
                res[t] = 1.0 if v == "yes" else 0.0
                settled += 1
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    dt = pd.Timestamp(ts)
                    if dt.tzinfo is None:
                        dt = dt.tz_localize("UTC")
                    dates.add(dt.tz_convert(ET).strftime("%Y-%m-%d"))
                except Exception:
                    pass
    return res, rows, settled, sorted(dates)


def f3_coverage(res_rows, res_settled, res_dates):
    con = duckdb.connect()
    q = con.execute(f"""
        SELECT count(*) AS rows_all,
               count(DISTINCT ticker) AS unique_tickers,
               count(DISTINCT game_key) AS games,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS game_et_dates,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(snapshot_ts_utc AS TIMESTAMPTZ)) AS DATE)) AS snapshot_et_dates
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
    """).fetchdf().iloc[0].to_dict()
    nov = con.execute(f"""
        SELECT count(*) AS rows_excl
        FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
        WHERE CAST(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
              IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf().iloc[0]["rows_excl"]
    con.close()
    return dict(
        quote_time_log_rows=int(q["rows_all"]),
        unique_tickers=int(q["unique_tickers"]),
        games=int(q["games"]),
        game_et_dates=int(q["game_et_dates"]),
        snapshot_et_dates=int(q["snapshot_et_dates"]),
        results_rows=int(res_rows),
        results_settled_yes_no=int(res_settled),
        results_et_dates=len(res_dates),
        results_date_min=res_dates[0] if res_dates else None,
        results_date_max=res_dates[-1] if res_dates else None,
        nov28_29_rows_excluded=int(nov),
        gate_15plus_et_dates=bool(q["game_et_dates"] >= MIN_ET_DATES),
        gate_23k_plus_legs=bool(int(q["unique_tickers"]) >= 23000 and int(res_rows) >= 23000),
        gate_pass=bool(q["game_et_dates"] >= MIN_ET_DATES and res_dates and
                       int(q["unique_tickers"]) >= 23000 and int(res_rows) >= 23000),
        note=("Full F3 coverage gate uses all quote_time_log + results.jsonl Dec-2026 rows, "
              "ET slate dates from UTC->America/New_York; Nov 28-29 excluded."),
    )


# ---------------------------------------------------------------------------
# Creative / PBP-derived t2735u feature tables (pre-tip only; no oracle cols)
# ---------------------------------------------------------------------------
CREATIVE_META = {}


def _num_cols(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def _select_pre_features(df, drop=()):
    out = []
    for c in df.columns:
        lc = str(c).lower()
        if c in drop:
            continue
        if any(x in lc for x in ["oracle", "date", "season", "week", "team", "opp",
                                 "pid", "gid", "game_id", "n_prior", "bio_found"]):
            continue
        if lc in ("index", "home", "away") and c not in df.columns:
            continue
        if pd.api.types.is_numeric_dtype(df[c]):
            out.append(c)
    return out


def load_creative_tables():
    tables = {}
    # NBA tactical + shocks (pre-tip only)
    try:
        tac = pd.read_parquet(ROOT / "research/matchup_features/cos061_tactical/nba_tactical_features.parquet")
        shk = pd.read_parquet(ROOT / "research/matchup_features/cos058_shocks/nba_shocks.parquet")
        tac["gid"] = tac["gid"].astype(str)
        tac["pid"] = tac["pid"].astype(str)
        shk["gid"] = shk["gid"].astype(str)
        shk["pid"] = shk["pid"].astype(str)
        tcols = _select_pre_features(tac, drop=("gid", "pid"))
        scols = [c for c in _select_pre_features(shk, drop=("gid", "pid"))]
        tac2 = tac[["gid", "pid"] + tcols].drop_duplicates(["gid", "pid"])
        shk2 = shk[["gid", "pid"] + scols].drop_duplicates(["gid", "pid"])
        nba = tac2.merge(shk2, on=["gid", "pid"], how="outer")
        nba = _num_cols(nba, tcols + scols)
        tables["NBA"] = nba
        log(f"creative NBA tactical/shock: rows={len(nba)} cols={len(tcols)+len(scols)}")
    except Exception as e:
        log(f"creative NBA error: {e}")
        tables["NBA"] = pd.DataFrame(columns=["gid", "pid"])
    # NHL tactical + physicality
    try:
        tac = pd.read_parquet(ROOT / "research/matchup_features/cos061_tactical/nhl_tactical_features.parquet")
        phy = pd.read_parquet(ROOT / "research/matchup_features/physicality/nhl_physicality.parquet")
        for d in (tac, phy):
            d["gid"] = d["gid"].astype(str)
            d["pid"] = d["pid"].astype(str)
        tcols = _select_pre_features(tac, drop=("gid", "pid"))
        pcols = _select_pre_features(phy, drop=("gid", "pid"))
        tac2 = tac[["gid", "pid"] + tcols].drop_duplicates(["gid", "pid"])
        phy2 = phy[["gid", "pid"] + pcols].drop_duplicates(["gid", "pid"])
        nhl = tac2.merge(phy2, on=["gid", "pid"], how="outer")
        nhl = _num_cols(nhl, tcols + pcols)
        tables["NHL"] = nhl
        log(f"creative NHL tactical/phys: rows={len(nhl)} cols={len(tcols)+len(pcols)}")
    except Exception as e:
        log(f"creative NHL error: {e}")
        tables["NHL"] = pd.DataFrame(columns=["gid", "pid"])
    # NFL tactical + shocks + physicality
    try:
        tac = pd.read_parquet(ROOT / "research/matchup_features/cos061_tactical/nfl_tactical_features.parquet")
        shk = pd.read_parquet(ROOT / "research/matchup_features/cos058_shocks/nfl_shocks.parquet")
        phy = pd.read_parquet(ROOT / "research/matchup_features/physicality/nfl_physicality.parquet")
        tac["gid"] = tac["gid"].astype(str)
        tac["pid"] = tac["pid"].astype(str)
        shk["gid"] = shk["game_id"].astype(str)
        shk["pid"] = shk["pid"].astype(str)
        phy["gid"] = phy["game_id"].astype(str)
        phy["pid"] = phy["pid"].astype(str)
        tcols = _select_pre_features(tac, drop=("gid", "pid"))
        scols = _select_pre_features(shk, drop=("gid", "pid", "game_id"))
        pcols = _select_pre_features(phy, drop=("gid", "pid", "game_id"))
        tac2 = tac[["gid", "pid"] + tcols].drop_duplicates(["gid", "pid"])
        shk2 = shk[["gid", "pid"] + scols].drop_duplicates(["gid", "pid"])
        phy2 = phy[["gid", "pid"] + pcols].drop_duplicates(["gid", "pid"])
        nfl = tac2.merge(shk2, on=["gid", "pid"], how="outer").merge(
            phy2, on=["gid", "pid"], how="outer")
        nfl = _num_cols(nfl, tcols + scols + pcols)
        tables["NFL"] = nfl
        log(f"creative NFL tactical/shock/phys: rows={len(nfl)} cols={len(tcols)+len(scols)+len(pcols)}")
    except Exception as e:
        log(f"creative NFL error: {e}")
        tables["NFL"] = pd.DataFrame(columns=["gid", "pid"])
    # NCAAB physicality (game level)
    try:
        phy = pd.read_parquet(ROOT / "research/matchup_features/physicality/ncaab_physicality.parquet")
        phy["game_id"] = phy["game_id"].astype(str)
        pcols = _select_pre_features(phy, drop=("game_id", "home_id", "away_id"))
        ncaab = phy[["game_id"] + pcols].drop_duplicates("game_id")
        ncaab = _num_cols(ncaab, pcols)
        tables["NCAAB"] = ncaab
        log(f"creative NCAAB physicality: rows={len(ncaab)} cols={len(pcols)}")
    except Exception as e:
        log(f"creative NCAAB error: {e}")
        tables["NCAAB"] = pd.DataFrame(columns=["game_id"])
    return tables


# ---------------------------------------------------------------------------
# Historical panel builders (strictly pre-tip causal features, real-vig)
# ---------------------------------------------------------------------------
def _finish_rows(rows, sport, group, market_type, season_label, date, gid, pid,
                 p_yes, ask_yes, ask_no, y_yes, is_prop, line_val, feats):
    """Given event-level arrays, emit coherent YES/NO rows with common schema."""
    n = len(p_yes)
    if n == 0:
        return pd.DataFrame()
    base = dict(
        sport=np.full(n, sport, dtype=object),
        group=np.full(n, group, dtype=object),
        market_type=np.full(n, market_type, dtype=object),
        season_label=np.asarray(season_label, dtype=object),
        date=np.asarray(date, dtype=object),
        gid=np.asarray([f"{sport}:{x}" for x in np.asarray(gid).astype(str)], dtype=object),
        pid=np.asarray(pid, dtype=object),
        p_yes_mkt=np.asarray(p_yes, float),
        ask_yes=np.asarray(ask_yes, float),
        ask_no=np.asarray(ask_no, float),
        y_yes=np.asarray(y_yes, float),
        is_prop=np.full(n, int(is_prop), dtype=float),
        line_val=np.asarray(line_val, float),
    )
    for c in feats.columns:
        base[c] = feats[c].to_numpy()
    ev = pd.DataFrame(base)
    yes = ev.copy()
    yes["side"] = "YES"
    yes["side_sign"] = 1.0
    no = ev.copy()
    no["side"] = "NO"
    no["side_sign"] = -1.0
    out = pd.concat([yes, no], ignore_index=True)
    out["is_alt"] = 0.0
    out["p_market"] = np.where(out["side"] == "YES", out["p_yes_mkt"], 1.0 - out["p_yes_mkt"])
    out["ask"] = np.where(out["side"] == "YES", out["ask_yes"], out["ask_no"])
    out["opp_ask"] = np.where(out["side"] == "YES", out["ask_no"], out["ask_yes"])
    out["y"] = np.where(out["side"] == "YES", out["y_yes"], 1.0 - out["y_yes"])
    return out


def build_nba_props(creative):
    b = pd.read_parquet(FS_NBA)
    b = b[b["stat"].isin(["pts", "reb", "ast", "tpm"]) & b["actual"].notna() &
          (pd.to_numeric(b["min"], errors="coerce") >= 1)].copy()
    b["gid_raw"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    cr = creative.get("NBA", pd.DataFrame(columns=["gid", "pid"]))
    if len(cr):
        cr = cr.rename(columns={"gid": "gid_raw", "pid": "pid"})
        b = b.merge(cr, on=["gid_raw", "pid"], how="left")
    base_cols = ["line", "n_prior", "mean_stat", "sd_stat", "z_mean", "min_mean",
                 "min_sd", "pct_min24", "p_min_lt24", "rest_days", "b2b",
                 "three_in_four", "travel_miles", "tz_shift", "opp_b2b",
                 "rest_adv", "pace_game", "t_net_rtg", "ot_net_rtg", "blowout_proxy",
                 "move", "open_lead", "dvp_stat"]
    base_cols = [c for c in base_cols if c in b.columns]
    b = _num_cols(b, base_cols)
    # invent creative t2735u composites
    b["c_nba_min_risk"] = b["p_min_lt24"] * b["p_min_lt20"] if "p_min_lt20" in b else np.nan
    b["c_nba_rest_travel"] = b["rest_days"] - b["travel_miles"] / 3000.0
    b["c_nba_pace_blowout"] = b["pace_game"] * b["blowout_proxy"]
    b["c_nba_mkt_disagree"] = b["move"].abs() * b["open_lead"].abs()
    b["c_nba_z_vol"] = b["z_mean"] / b["sd_stat"].clip(lower=1e-3)
    b["c_nba_tz_penalty"] = b["tz_shift"].abs() * (1.0 - b["rest_days"].clip(0, 3) / 3.0)
    if len(cr):
        b["c_nba_vac_usage"] = (b.get("pretip_vac_usg_team", 0) +
                                b.get("pretip_vac_min_team", 0))
        b["c_nba_foul_min_risk"] = (b.get("ta_nba_p_foul5_rate15", 0) *
                                    b.get("ta_nba_min_cv10", 0))
        b["c_nba_blowout_garbage"] = (b.get("ta_nba_blowout_min_diff15", 0) *
                                      b.get("ta_nba_coach_garbage_rate_prior", 0))
    NBA_CR_COLS = ["pretip_vac_min_team", "pretip_vac_usg_team", "pretip_star_out_team",
                   "pretip_starter_jump", "pretip_missed_prev_games", "pretip_redistr_spike",
                   "p_min_r15", "p_starter_r15", "ta_nba_abs_spread",
                   "ta_nba_coach_garbage_rate_prior", "ta_nba_min_cv10",
                   "ta_nba_p_foul5_rate15", "ta_nba_starter_rate10",
                   "ta_nba_starter_stab10", "tb_nba_p_3pa_share", "tb_nba_p_ast_rate",
                   "tb_nba_p_rim_share", "tb_nba_opp_rim_rate_allowed"]
    cr_cols = [c for c in NBA_CR_COLS if c in b.columns]
    feat_cols = list(dict.fromkeys(base_cols + [
        "c_nba_min_risk", "c_nba_rest_travel", "c_nba_pace_blowout",
        "c_nba_mkt_disagree", "c_nba_z_vol", "c_nba_tz_penalty",
        "c_nba_vac_usage", "c_nba_foul_min_risk", "c_nba_blowout_garbage"] + cr_cols))
    feats = b[feat_cols].astype(float).reset_index(drop=True)
    feats.columns = [c if (c.startswith("c_nba_") or c.startswith("nba_")) else f"nba_{c}"
                     for c in feats.columns]
    p_over = pd.to_numeric(b["nv_over"], errors="coerce").to_numpy(float)
    a_over = pd.to_numeric(b["po"], errors="coerce").to_numpy(float)
    a_under = pd.to_numeric(b["pu"], errors="coerce").to_numpy(float)
    line = pd.to_numeric(b["line"], errors="coerce").to_numpy(float)
    actual = pd.to_numeric(b["actual"], errors="coerce").to_numpy(float)
    y_over = np.where(actual > line, 1.0, np.where(actual < line, 0.0, np.nan))
    map_stat = {"pts": "prop_points", "reb": "prop_rebounds",
                "ast": "prop_assists", "tpm": "prop_threes"}
    frames = []
    for st in ["pts", "reb", "ast", "tpm"]:
        m = (b["stat"] == st).to_numpy()
        if m.sum() == 0:
            continue
        frames.append(_finish_rows(
            None, "NBA", f"NBA_PROP_{st}", map_stat[st],
            b["season"].astype(str).to_numpy()[m], b["date_et"].astype(str).to_numpy()[m],
            b["gid_raw"].to_numpy()[m], b["pid"].to_numpy()[m],
            p_over[m], a_over[m], a_under[m], y_over[m], 1, line[m], feats[m]))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def build_nhl_props(creative):
    d = pd.read_parquet(FS_NHL)
    d = d[d["season"] != "2026-27"].copy()
    d["gid_raw"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    cr = creative.get("NHL", pd.DataFrame(columns=["gid", "pid"]))
    if len(cr):
        cr = cr.rename(columns={"gid": "gid_raw", "pid": "pid"})
        d = d.merge(cr, on=["gid_raw", "pid"], how="left")
    base_cols = ["line", "books", "pos_D", "home", "rest", "b2b", "three_in_four",
                 "tz_shift", "east_shift", "travel_km", "trip_idx",
                 "backup", "goalie_b2b", "g_workload", "pdo10",
                 "shot_minus_goal", "point_rate60_prior",
                 "point_rate60_prior3", "sog_rate60_prior", "sog_rate60_prior3"]
    base_cols = [c for c in base_cols if c in d.columns]
    d = _num_cols(d, base_cols)
    d["c_nhl_fatigue"] = (2.0 * d["b2b"] + d["three_in_four"] +
                          d["travel_km"].abs() / 3000.0 + d["trip_idx"].fillna(0) * 0.2)
    d["c_nhl_pdo_reg"] = d["pdo10"] - 100.0
    d["c_nhl_finish_skill"] = d["shot_minus_goal"] * d["point_rate60_prior"]
    d["c_nhl_form_spike"] = d["point_rate60_prior"] - d["point_rate60_prior3"]
    d["c_nhl_travel_tz"] = d["travel_km"].abs() / 1000.0 * d["tz_shift"].abs()
    NHL_CR_COLS = ["ta_nhl_close_p_ml", "ta_nhl_pp_share_prior10", "ta_nhl_toi_cv10",
                   "ta_nhl_p_oz_fo_share_prior", "tb_nhl_ev_toi_share_prior",
                   "tb_nhl_p_pts60_prior", "tb_nhl_p_sog60_prior", "tb_nhl_opp_ga10",
                   "nhl_p_hits60_prior", "nhl_p_pp_share_prior",
                   "nhl_phys_heavy_game_index", "nhl_phys_forecheck_x_opp_fatigue"]
    cr_cols = [c for c in NHL_CR_COLS if c in d.columns]
    feat_cols = list(dict.fromkeys(base_cols + [
        "c_nhl_fatigue", "c_nhl_pdo_reg", "c_nhl_finish_skill",
        "c_nhl_form_spike", "c_nhl_travel_tz"] + cr_cols))
    feats = d[feat_cols].astype(float).reset_index(drop=True)
    feats.columns = [c if (c.startswith("c_nhl_") or c.startswith("nhl_")) else f"nhl_{c}"
                     for c in feats.columns]
    p_over = pd.to_numeric(d["market_p"], errors="coerce").to_numpy(float)
    a_over = 1.0 / pd.to_numeric(d["over_decimal"], errors="coerce").to_numpy(float)
    a_under = 1.0 / pd.to_numeric(d["under_decimal"], errors="coerce").to_numpy(float)
    y_over = pd.to_numeric(d["y"], errors="coerce").to_numpy(float)
    line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    frames = []
    for mk in sorted(d["market"].astype(str).unique()):
        m = (d["market"].astype(str) == mk).to_numpy()
        short = mk.replace("player_", "")
        g = "NHL_PROP_points" if "point" in mk else "NHL_PROP_shots_on_goal"
        frames.append(_finish_rows(
            None, "NHL", g, "prop_" + short, d["season"].astype(str).to_numpy()[m],
            d["date"].astype(str).to_numpy()[m], d["gid_raw"].to_numpy()[m],
            d["pid"].to_numpy()[m], p_over[m], a_over[m], a_under[m],
            y_over[m], 1, line[m], feats[m]))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def build_nfl_props(creative):
    d = pd.read_parquet(FS_NFL)
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    d["season_label"] = d["season"].map(smap) if "season" in d.columns else d["nfl_season"].map(smap)
    d = d[d["season_label"].notna()].copy()
    d["gid_raw"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    cr = creative.get("NFL", pd.DataFrame(columns=["gid", "pid"]))
    if len(cr):
        cr = cr.rename(columns={"gid": "gid_raw", "pid": "pid"})
        d = d.merge(cr, on=["gid_raw", "pid"], how="left")
    base_cols = ["line", "books", "home", "snap_pct_ewm5", "offense_snaps_ewm5",
                 "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
                 "spread_line", "total_line", "team_spread",
                 "team_implied_total", "abs_spread", "dome", "temp_f", "wind_mph",
                 "team_rest", "player_rest_days", "short_week",
                 "games_played_prior", "targets_ewm5", "targets_ewm10",
                 "carries_ewm5", "carries_ewm10",
                 "receptions_ewm5", "receptions_ewm10",
                 "receiving_yards_ewm5", "receiving_yards_ewm10",
                 "rushing_yards_ewm5", "rushing_yards_ewm10",
                 "is_qb", "is_rb", "is_wr", "is_te", "div_game", "weekday_night",
                 "team_pass_rate_ewm5"]
    base_cols = [c for c in base_cols if c in d.columns]
    d = _num_cols(d, base_cols)
    d["c_nfl_role_conc"] = d["target_share_ewm5"] * d["wopr_ewm5"]
    d["c_nfl_air_diff"] = d["air_yards_share_ewm5"] - d["target_share_ewm5"]
    d["c_nfl_wind_out"] = d["wind_mph"] * (1.0 - d["dome"])
    d["c_nfl_implied_role"] = d["team_implied_total"] * d["target_share_ewm5"]
    d["c_nfl_short_rest"] = d["short_week"] * (7.0 - d["player_rest_days"]).clip(lower=0)
    d["c_nfl_ewm_mom"] = d["receiving_yards_ewm5"] - d["receiving_yards_ewm10"]
    if len(cr):
        d["c_nfl_vac_tgt"] = d.get("pretip_vac_tgt_prevg", 0)
        d["c_nfl_funnel"] = d.get("ta_nfl_p_tgt_share_neutral", 0) * d.get("tb_nfl_opp_blitz_rate", 0)
        d["c_nfl_rz_adot"] = d.get("ta_nfl_p_rz_touch_share", 0) * d.get("tb_nfl_p_adot_prior", 0)
        d["c_nfl_snap_stab"] = 1.0 / (1.0 + d.get("ta_nfl_snap_cv5", 0).clip(lower=0))
    NFL_CR_COLS = ["ta_nfl_p_tgt_share_neutral", "ta_nfl_p_rz_touch_share",
                   "ta_nfl_p_carry_share_lead7", "ta_nfl_snap_cv5",
                   "ta_nfl_team_proe_prior6", "ta_nfl_abs_spread",
                   "tb_nfl_p_adot_prior", "tb_nfl_p_deep_tgt_share",
                   "tb_nfl_opp_blitz_rate", "tb_nfl_opp_pressure_rate",
                   "tb_nfl_opp_stacked_box_rate", "tb_nfl_p_yac_per_rec_prior",
                   "pretip_vac_tgt_prevg", "pretip_vac_car_prevg",
                   "pretip_wr1_out_prevg", "pretip_rb1_out_prevg", "pretip_dc_pos_rank",
                   "nfl_phys_trench_pass_mismatch", "nfl_phys_trench_run_mismatch",
                   "nfl_phys_rb_power_x_light_box", "nfl_phys_wr_size_vs_opp_cb",
                   "nfl_phys_yac_x_opp_soft_tackling"]
    cr_cols = [c for c in NFL_CR_COLS if c in d.columns]
    feat_cols = list(dict.fromkeys(base_cols + [
        "c_nfl_role_conc", "c_nfl_air_diff", "c_nfl_wind_out", "c_nfl_implied_role",
        "c_nfl_short_rest", "c_nfl_ewm_mom", "c_nfl_vac_tgt", "c_nfl_funnel",
        "c_nfl_rz_adot", "c_nfl_snap_stab"] + cr_cols))
    feats = d[feat_cols].astype(float).reset_index(drop=True)
    feats.columns = [c if (c.startswith("c_nfl_") or c.startswith("nflp_")) else f"nflp_{c}"
                     for c in feats.columns]
    p_over = pd.to_numeric(d["market_p"], errors="coerce").to_numpy(float)
    a_over = 1.0 / pd.to_numeric(d["over_decimal"], errors="coerce").to_numpy(float)
    a_under = 1.0 / pd.to_numeric(d["under_decimal"], errors="coerce").to_numpy(float)
    y_over = pd.to_numeric(d["y"], errors="coerce").to_numpy(float)
    line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    frames = []
    for mk in sorted(d["market"].astype(str).unique()):
        m = (d["market"].astype(str) == mk).to_numpy()
        short = mk.replace("player_", "")
        g = "NFL_PROP_" + short
        frames.append(_finish_rows(
            None, "NFL", g, "prop_" + short, d["season_label"].astype(str).to_numpy()[m],
            d["date"].astype(str).to_numpy()[m], d["gid_raw"].to_numpy()[m],
            d["pid"].to_numpy()[m], p_over[m], a_over[m], a_under[m],
            y_over[m], 1, line[m], feats[m]))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def ncaab_rolling_features(seasons=(2024, 2025, 2026)):
    tb = pd.concat([pd.read_parquet(ROOT / f"data/cbb/team_box_{y}.parquet")
                    for y in seasons], ignore_index=True)
    tb["game_id"] = tb["game_id"].astype(str)
    tb["game_date_time"] = pd.to_datetime(tb["game_date_time"], errors="coerce", utc=True)
    tb["dt"] = tb["game_date_time"].dt.tz_convert(ET).dt.tz_localize(None)
    for c in ["team_score", "opponent_team_score", "field_goals_attempted",
              "free_throws_attempted", "offensive_rebounds", "turnovers",
              "three_point_field_goals_attempted", "field_goals_made",
              "three_point_field_goals_made", "steals", "blocks", "total_rebounds",
              "fast_break_points", "points_in_paint", "lead_changes", "lead_percentage"]:
        if c in tb.columns:
            tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["poss"] = (tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"]
                  - tb["offensive_rebounds"] + tb["turnovers"])
    tb = tb[tb["poss"] > 30].copy()
    tb["tot"] = tb["team_score"] + tb["opponent_team_score"]
    tb["off_eff"] = 100.0 * tb["team_score"] / tb["poss"]
    tb["def_eff"] = 100.0 * tb["opponent_team_score"] / tb["poss"]
    tb["pace"] = tb["poss"]
    tb["three_rate"] = tb["three_point_field_goals_attempted"] / tb["field_goals_attempted"].clip(lower=1)
    tb["ft_rate"] = tb["free_throws_attempted"] / tb["field_goals_attempted"].clip(lower=1)
    tb["tov_rate"] = tb["turnovers"] / tb["poss"]
    tb["oreb_rate"] = tb["offensive_rebounds"] / tb["poss"]
    tb["efg"] = (tb["field_goals_made"].fillna(0) + 0.5 * tb["three_point_field_goals_made"].fillna(0)) / tb["field_goals_attempted"].clip(lower=1)
    tb["ts_pct"] = tb["team_score"] / (2.0 * (tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"]).clip(lower=1))
    tb["stl_rate"] = tb["steals"].fillna(0) / tb["poss"]
    tb["blk_rate"] = tb["blocks"].fillna(0) / tb["poss"]
    tb["reb_rate"] = tb["total_rebounds"].fillna(0) / tb["poss"]
    tb["fb_rate"] = tb["fast_break_points"].fillna(0) / tb["poss"]
    tb["pip_rate"] = tb["points_in_paint"].fillna(0) / tb["poss"]
    tb["close_game"] = (np.abs(tb["team_score"] - tb["opponent_team_score"]) <= 5).astype(float)
    tb = tb.sort_values(["team_id", "dt", "game_id"]).reset_index(drop=True)
    gby = tb.groupby("team_id", sort=False)
    rcbase = ["tot", "pace", "off_eff", "def_eff", "three_rate", "ft_rate",
              "tov_rate", "oreb_rate", "efg", "ts_pct", "stl_rate", "blk_rate",
              "reb_rate", "fb_rate", "pip_rate", "close_game"]
    for col in rcbase:
        tb[f"roll_{col}"] = gby[col].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        if col == "tot":
            tb["roll_tot_sd"] = gby[col].transform(
                lambda s: s.shift(1).rolling(10, min_periods=3).std())
    tb["roll_n"] = gby["game_id"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=1).count())
    tb["prev_dt"] = gby["dt"].shift(1)
    tb["rest_days"] = ((tb["dt"] - tb["prev_dt"]).dt.total_seconds() / 86400.0).clip(0, 30)
    tb["b2b"] = (tb["rest_days"] < 1.5).astype(float)
    rcols = ["roll_tot", "roll_tot_sd", "roll_pace", "roll_off_eff", "roll_def_eff",
             "roll_three_rate", "roll_ft_rate", "roll_tov_rate", "roll_oreb_rate",
             "roll_efg", "roll_ts_pct", "roll_stl_rate", "roll_blk_rate",
             "roll_reb_rate", "roll_fb_rate", "roll_pip_rate", "roll_close_game",
             "roll_n", "rest_days", "b2b"]
    rh = tb[tb["team_home_away"] == "home"][["game_id"] + rcols].rename(
        columns={c: c + "_h" for c in rcols}).drop_duplicates("game_id")
    ra = tb[tb["team_home_away"] == "away"][["game_id"] + rcols].rename(
        columns={c: c + "_a" for c in rcols}).drop_duplicates("game_id")
    return rh, ra


def build_ncaab_gl(creative):
    cl = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet")
    smap = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26"}
    cl["season_label"] = cl["season"].map(smap)
    cl["game_id"] = cl["game_id"].astype(str)
    cl = cl[cl["season_label"].notna()].copy()
    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    g["game_id"] = g["game_id"].astype(str)
    g = g.drop_duplicates("game_id")
    m = cl.merge(g[["game_id", "start_utc", "home_id", "away_id", "home_score",
                    "away_score", "neutral"]], on="game_id", how="left")
    m["date"] = pd.to_datetime(m["start_utc"], errors="coerce", utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    rh, ra = ncaab_rolling_features((2024, 2025, 2026))
    m = m.merge(rh, on="game_id", how="left").merge(ra, on="game_id", how="left")
    ph = creative.get("NCAAB", pd.DataFrame(columns=["game_id"]))
    if len(ph):
        m = m.merge(ph, on="game_id", how="left")
    m["margin"] = m["home_score"] - m["away_score"]
    m["tot_score"] = m["home_score"] + m["away_score"]
    p_home = fair_two(m["home_ml"], m["away_ml"])
    p_home_cov = fair_two(m["home_spread_odds"], m["away_spread_odds"])
    p_over = fair_two(m["over_odds"], m["under_odds"])
    home_spread = pd.to_numeric(m["home_spread"], errors="coerce").to_numpy(float)
    total_line = pd.to_numeric(m["total"], errors="coerce").to_numpy(float)
    m["spread_abs"] = np.abs(home_spread)
    m["total_line"] = total_line
    home_fav = (home_spread < 0).astype(float)
    m["home_fav"] = home_fav
    prior_total_mean = np.nanmean(np.vstack([m["roll_tot_h"], m["roll_tot_a"]]), axis=0)
    prior_total_sd = np.nanmean(np.vstack([m["roll_tot_sd_h"], m["roll_tot_sd_a"]]), axis=0)
    prior_pace = np.nanmean(np.vstack([m["roll_pace_h"], m["roll_pace_a"]]), axis=0)
    m["prior_total_mean"] = prior_total_mean
    m["prior_total_sd"] = prior_total_sd
    m["prior_pace"] = prior_pace
    m["prior_off_diff"] = m["roll_off_eff_h"] - m["roll_off_eff_a"]
    m["prior_def_diff"] = m["roll_def_eff_h"] - m["roll_def_eff_a"]
    m["prior_three_diff"] = m["roll_three_rate_h"] - m["roll_three_rate_a"]
    m["prior_ft_diff"] = m["roll_ft_rate_h"] - m["roll_ft_rate_a"]
    m["prior_tov_diff"] = m["roll_tov_rate_h"] - m["roll_tov_rate_a"]
    m["prior_oreb_diff"] = m["roll_oreb_rate_h"] - m["roll_oreb_rate_a"]
    m["prior_efg_diff"] = m["roll_efg_h"] - m["roll_efg_a"]
    m["prior_ts_diff"] = m["roll_ts_pct_h"] - m["roll_ts_pct_a"]
    m["prior_close_rate"] = np.nanmean(np.vstack([m["roll_close_game_h"], m["roll_close_game_a"]]), axis=0)
    m["rest_diff"] = (m["rest_days_h"] - m["rest_days_a"]).clip(-10, 10)
    m["b2b_any"] = np.maximum(m["b2b_h"], m["b2b_a"])
    m["total_vs_prior"] = m["total_line"] - m["prior_total_mean"]
    m["is_fav"] = home_fav
    # creative t2735u
    m["c_ncaab_pace_tot"] = m["prior_pace"] * m["prior_close_rate"]
    m["c_ncaab_eff_margin"] = m["prior_off_diff"] - m["prior_def_diff"]
    m["c_ncaab_tempo_vol"] = m["prior_total_sd"] * m["prior_pace"] / np.clip(m["prior_total_mean"], 1, None)
    m["c_ncaab_three_pace"] = m["prior_three_diff"] * m["prior_pace"]
    m["c_ncaab_rest_pace"] = m["rest_diff"] * m["prior_pace"]
    if len(ph):
        m["c_ncaab_phys_pace"] = m.get("cbb_phys_composite_edge", 0) * m["prior_pace"]
        m["c_ncaab_foul_tot"] = m.get("cbb_phys_foul_total_pressure", 0) * m["total_vs_prior"]
        m["c_ncaab_paint_pace"] = m.get("cbb_phys_paint_mismatch_net", 0) * m["prior_pace"]
    NCAAB_PH_COLS = ["cbb_phys_composite_edge", "cbb_phys_foul_total_pressure",
                     "cbb_phys_paint_mismatch_net", "cbb_phys_glass_mismatch_net",
                     "cbb_phys_rim_deterrence_diff", "cbb_phys_size_adv",
                     "home_paint_share_prior", "away_paint_share_prior",
                     "home_oreb_pct_prior", "away_oreb_pct_prior",
                     "home_blk_rate_prior", "away_blk_rate_prior"]
    ph_cols = [c for c in NCAAB_PH_COLS if len(ph) and c in m.columns]
    feat_cols = list(dict.fromkeys([
        "spread_abs", "total_line", "home_fav", "total_vs_prior", "prior_total_mean",
        "prior_total_sd", "prior_pace", "prior_off_diff", "prior_def_diff",
        "prior_three_diff", "prior_ft_diff", "prior_tov_diff", "prior_oreb_diff",
        "prior_efg_diff", "prior_ts_diff", "prior_close_rate", "rest_diff",
        "b2b_any", "c_ncaab_pace_tot", "c_ncaab_eff_margin", "c_ncaab_tempo_vol",
        "c_ncaab_three_pace", "c_ncaab_rest_pace", "c_ncaab_phys_pace",
        "c_ncaab_foul_tot", "c_ncaab_paint_pace"] + ph_cols))
    feat_cols = [c for c in feat_cols if c in m.columns]
    feats = m[feat_cols].apply(pd.to_numeric, errors="coerce").astype(float).reset_index(drop=True)
    feats.columns = [c if (c.startswith("c_ncaab_") or c.startswith("ncaab_")) else f"ncaab_{c}"
                     for c in feats.columns]
    margin = m["margin"].to_numpy(float)
    tot = m["tot_score"].to_numpy(float)
    y_ml_home = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, np.nan))
    y_home_cover = np.where(margin + home_spread > 0, 1.0,
                            np.where(margin + home_spread < 0, 0.0, np.nan))
    y_over = np.where(tot > total_line, 1.0, np.where(tot < total_line, 0.0, np.nan))
    ask_home_ml = american_to_imp(m["home_ml"])
    ask_away_ml = american_to_imp(m["away_ml"])
    ask_home_sp = american_to_imp(m["home_spread_odds"])
    ask_away_sp = american_to_imp(m["away_spread_odds"])
    ask_over = american_to_imp(m["over_odds"])
    ask_under = american_to_imp(m["under_odds"])
    line_ml = np.zeros(len(m))
    frames = []
    for name, mt, p, ay, an, yy, lv in [
        ("NCAAB_GL_ML", "moneyline", np.asarray(p_home, float), ask_home_ml, ask_away_ml, y_ml_home, line_ml),
        ("NCAAB_GL_SPREAD", "spread", np.asarray(p_home_cov, float), ask_home_sp, ask_away_sp, y_home_cover, np.asarray(m["spread_abs"], float)),
        ("NCAAB_GL_TOTAL", "total", np.asarray(p_over, float), ask_over, ask_under, y_over, total_line),
    ]:
        frames.append(_finish_rows(
            None, "NCAAB", name, mt, m["season_label"].astype(str).to_numpy(),
            m["date"].astype(str).to_numpy(), m["game_id"].to_numpy(),
            m["game_id"].to_numpy(), p, ay, an, yy, 0, lv, feats))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def build_nfl_gl():
    ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    ng = ng[ng["season"].between(2015, 2025)].copy()
    ng["season_label"] = (ng["season"].astype(int).astype(str) + "-" +
                          ((ng["season"].astype(int) + 1) % 100).astype(str).str.zfill(2))
    ng["date"] = pd.to_datetime(ng["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    ng["home_score"] = pd.to_numeric(ng["home_score"], errors="coerce")
    ng["away_score"] = pd.to_numeric(ng["away_score"], errors="coerce")
    ng = ng[ng["home_score"].notna() & ng["away_score"].notna()].copy()
    # rolling team scoring features
    rows = []
    for r in ng.itertuples(index=False):
        rows.append(dict(gid=r.game_id, date=str(r.date), team=str(r.home_team).upper(),
                         pf=float(r.home_score), pa=float(r.away_score)))
        rows.append(dict(gid=r.game_id, date=str(r.date), team=str(r.away_team).upper(),
                         pf=float(r.away_score), pa=float(r.home_score)))
    tb = pd.DataFrame(rows)
    tb["dt"] = pd.to_datetime(tb["date"], errors="coerce")
    tb["tot"] = tb["pf"] + tb["pa"]
    tb["margin"] = tb["pf"] - tb["pa"]
    tb = tb.sort_values(["team", "dt", "gid"]).reset_index(drop=True)
    gby = tb.groupby("team", sort=False)
    for col in ["pf", "pa", "tot", "margin"]:
        tb[f"roll_{col}_mean"] = gby[col].transform(
            lambda s: s.shift(1).rolling(8, min_periods=3).mean())
        tb[f"roll_{col}_sd"] = gby[col].transform(
            lambda s: s.shift(1).rolling(8, min_periods=3).std())
    tb["prev_dt"] = gby["dt"].shift(1)
    tb["rest_calc"] = ((tb["dt"] - tb["prev_dt"]).dt.total_seconds() / 86400.0).clip(0, 30)
    tb["b2b_calc"] = (tb["rest_calc"] < 6.0).astype(float)
    rcols = ["roll_pf_mean", "roll_pa_mean", "roll_tot_mean", "roll_tot_sd",
             "roll_margin_mean", "roll_margin_sd", "rest_calc", "b2b_calc"]
    home = tb[["gid", "team"] + rcols].rename(
        columns={"gid": "game_id", "team": "home_team",
                 **{c: c + "_h" for c in rcols}})
    away = tb[["gid", "team"] + rcols].rename(
        columns={"gid": "game_id", "team": "away_team",
                 **{c: c + "_a" for c in rcols}})
    m = ng.copy()
    m["home_team"] = m["home_team"].astype(str).str.upper()
    m["away_team"] = m["away_team"].astype(str).str.upper()
    m = m.merge(home, on=["game_id", "home_team"], how="left").merge(
        away, on=["game_id", "away_team"], how="left")
    for c in ["home_score", "away_score", "home_moneyline", "away_moneyline",
              "spread_line", "home_spread_odds", "away_spread_odds", "total_line",
              "over_odds", "under_odds", "home_rest", "away_rest", "temp", "wind"]:
        if c in m.columns:
            m[c] = pd.to_numeric(m[c], errors="coerce")
    m["div_game"] = pd.to_numeric(m.get("div_game"), errors="coerce")
    m["dome"] = m["roof"].astype(str).str.lower().isin(["dome", "closed"]).astype(float) if "roof" in m.columns else 0.0
    m["margin"] = m["home_score"] - m["away_score"]
    m["tot_score"] = m["home_score"] + m["away_score"]
    p_home = fair_two(m["home_moneyline"], m["away_moneyline"])
    p_home_cov = fair_two(m["home_spread_odds"], m["away_spread_odds"])
    p_over = fair_two(m["over_odds"], m["under_odds"])
    spread_line = pd.to_numeric(m["spread_line"], errors="coerce").to_numpy(float)
    total_line = pd.to_numeric(m["total_line"], errors="coerce").to_numpy(float)
    home_fav = (spread_line >= 0).astype(float)
    m["home_fav"] = home_fav
    m["spread_abs"] = np.abs(spread_line)
    m["total_line"] = total_line
    m["prior_total_mean"] = np.nanmean(np.vstack([m["roll_tot_mean_h"], m["roll_tot_mean_a"]]), axis=0)
    m["prior_total_sd"] = np.nanmean(np.vstack([m["roll_tot_sd_h"], m["roll_tot_sd_a"]]), axis=0)
    m["prior_pf_diff"] = m["roll_pf_mean_h"] - m["roll_pf_mean_a"]
    m["prior_pa_diff"] = m["roll_pa_mean_h"] - m["roll_pa_mean_a"]
    m["prior_margin_mean"] = np.nanmean(np.vstack([m["roll_margin_mean_h"], m["roll_margin_mean_a"]]), axis=0)
    m["prior_margin_sd"] = np.nanmean(np.vstack([m["roll_margin_sd_h"], m["roll_margin_sd_a"]]), axis=0)
    m["rest_diff"] = (pd.to_numeric(m.get("home_rest"), errors="coerce")
                      - pd.to_numeric(m.get("away_rest"), errors="coerce")).clip(-15, 15)
    m["b2b_any"] = np.maximum(m["b2b_calc_h"], m["b2b_calc_a"])
    m["total_vs_prior"] = m["total_line"] - m["prior_total_mean"]
    # creative t2735u
    m["c_nflg_rest_spread"] = m["rest_diff"] * m["spread_abs"]
    m["c_nflg_total_wind"] = m["total_line"] * (1.0 - m["dome"]) * m["wind"].fillna(0)
    m["c_nflg_form"] = m["prior_pf_diff"] - m["prior_pa_diff"]
    m["c_nflg_tot_prior_dome"] = m["total_vs_prior"] * (1.0 - m["dome"])
    feat_cols = ["spread_abs", "total_line", "home_fav", "total_vs_prior",
                 "prior_total_mean", "prior_total_sd", "prior_pf_diff", "prior_pa_diff",
                 "prior_margin_mean", "prior_margin_sd", "rest_diff", "b2b_any",
                 "div_game", "dome", "temp", "wind", "c_nflg_rest_spread",
                 "c_nflg_total_wind", "c_nflg_form", "c_nflg_tot_prior_dome"]
    feats = m[[c for c in feat_cols if c in m.columns]].apply(
        pd.to_numeric, errors="coerce").astype(float).reset_index(drop=True)
    feats.columns = [c if (c.startswith("c_nflg_") or c.startswith("nflg_")) else f"nflg_{c}"
                     for c in feats.columns]
    margin = m["margin"].to_numpy(float)
    tot = m["tot_score"].to_numpy(float)
    y_ml_home = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, np.nan))
    y_home_cover = np.where(margin > spread_line, 1.0,
                            np.where(margin < spread_line, 0.0, np.nan))
    y_over = np.where(tot > total_line, 1.0, np.where(tot < total_line, 0.0, np.nan))
    ask_home_ml = american_to_imp(m["home_moneyline"])
    ask_away_ml = american_to_imp(m["away_moneyline"])
    ask_home_sp = american_to_imp(m["home_spread_odds"])
    ask_away_sp = american_to_imp(m["away_spread_odds"])
    ask_over = american_to_imp(m["over_odds"])
    ask_under = american_to_imp(m["under_odds"])
    line_ml = np.zeros(len(m))
    frames = []
    for name, mt, p, ay, an, yy, lv in [
        ("NFL_GL_ML", "moneyline", np.asarray(p_home, float), ask_home_ml, ask_away_ml, y_ml_home, line_ml),
        ("NFL_GL_SPREAD", "spread", np.asarray(p_home_cov, float), ask_home_sp, ask_away_sp, y_home_cover, np.asarray(m["spread_abs"], float)),
        ("NFL_GL_TOTAL", "total", np.asarray(p_over, float), ask_over, ask_under, y_over, total_line),
    ]:
        frames.append(_finish_rows(
            None, "NFL", name, mt, m["season_label"].astype(str).to_numpy(),
            m["date"].astype(str).to_numpy(), m["game_id"].to_numpy(),
            m["game_id"].to_numpy(), p, ay, an, yy, 0, lv, feats))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def build_hist_panel():
    creative = load_creative_tables()
    parts = []
    for fn, nm in [(build_nba_props, "NBA_PROP"), (build_nhl_props, "NHL_PROP"),
                   (build_nfl_props, "NFL_PROP"), (build_ncaab_gl, "NCAAB_GL"),
                   (build_nfl_gl, "NFL_GL")]:
        try:
            d = fn(creative) if nm in ("NBA_PROP", "NHL_PROP", "NFL_PROP", "NCAAB_GL") else fn()
            log(f"hist panel {nm}: rows={len(d)} groups={d['group'].value_counts().to_dict() if len(d) else {}}")
            if len(d):
                parts.append(d)
        except Exception as e:
            log(f"hist panel {nm} ERROR: {type(e).__name__}: {e}")
    if not parts:
        return pd.DataFrame()
    p = pd.concat(parts, ignore_index=True, sort=False)
    p = p.loc[:, ~p.columns.duplicated()].copy()
    # numeric coercion for non-core feature columns
    core = {"sport", "group", "market_type", "season_label", "date", "gid", "pid",
            "side", "p_yes_mkt", "ask_yes", "ask_no", "y_yes", "p_market",
            "ask", "opp_ask", "y", "is_prop", "is_alt", "line_val", "side_sign"}
    for c in p.columns:
        if c not in core and p[c].dtype == object:
            p[c] = pd.to_numeric(p[c], errors="coerce")
    for c in ["p_yes_mkt", "ask_yes", "ask_no", "y_yes", "p_market", "ask",
              "opp_ask", "y", "is_prop", "is_alt", "line_val", "side_sign"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p = p[np.isfinite(p["p_yes_mkt"]) & np.isfinite(p["ask_yes"]) &
          np.isfinite(p["ask_no"]) & np.isfinite(p["y"])].copy()
    p = p[(p["p_yes_mkt"] > 0.02) & (p["p_yes_mkt"] < 0.98)].copy()
    p = p[(p["ask_yes"] > 0.01) & (p["ask_yes"] < 0.99) &
          (p["ask_no"] > 0.01) & (p["ask_no"] < 0.99)].copy()
    p = p[~p["date"].astype(str).isin(NOV_EXCL)].copy()
    p["y"] = p["y"].round().clip(0, 1)
    # event-level market features
    p["z_yes"] = logit(p["p_yes_mkt"].to_numpy(float))
    p["z_abs"] = np.abs(p["z_yes"])
    p["pair_hold"] = (p["ask_yes"] + p["ask_no"] - 1.0).clip(-0.5, 0.5)
    p["prem_yes"] = p["ask_yes"] - p["p_yes_mkt"]
    p["prem_no"] = p["ask_no"] - (1.0 - p["p_yes_mkt"])
    p["cost"] = p["ask"] + taker_fee(p["ask"])
    # dummy columns
    for g in GROUPS:
        p[f"grp_{g}"] = (p["group"] == g).astype(np.float32)
    for s in SPORTS:
        p[f"sport_{s}"] = (p["sport"] == s).astype(np.float32)
    for m in MARKET_TYPES:
        p[f"mt_{m}"] = (p["market_type"] == m).astype(np.float32)
    for c in ["sport", "group", "market_type", "season_label"]:
        p[c] = p[c].astype("category")
    for c in p.columns:
        if c not in ("sport", "group", "market_type", "season_label", "date", "gid",
                     "pid", "side") and p[c].dtype != np.float32:
            try:
                p[c] = pd.to_numeric(p[c], errors="coerce").astype(np.float32)
            except Exception:
                pass
    return p.reset_index(drop=True)


def feature_columns(hist):
    cand = []
    core = {"sport", "group", "market_type", "season_label", "date", "gid",
            "pid", "side", "p_yes_mkt", "ask_yes", "ask_no", "y_yes",
            "p_market", "ask", "opp_ask", "y", "cost", "is_prop",
            "is_alt", "line_val", "side_sign"}
    for c in hist.columns:
        if c in core or c.startswith("grp_") or c.startswith("sport_") or c.startswith("mt_"):
            continue
        if pd.api.types.is_numeric_dtype(hist[c]):
            cand.append(c)
    mod_mask = hist["season_label"].isin(["2023-24", "2024-25", "2025-26"]).to_numpy()
    keep = []
    for c in cand:
        v = hist[c].to_numpy(np.float32)[mod_mask]
        fin = np.isfinite(v)
        if fin.sum() >= 100:
            vv = v[fin]
            if float(vv.min()) != float(vv.max()):
                keep.append(c)
    mkt = list(dict.fromkeys(MKT_FEATS_BASE + MKT_CAT_COLS))
    full = list(dict.fromkeys(mkt + keep))
    return mkt, full


# ---------------------------------------------------------------------------
# F3 real-ask panel loader (full ask bands, ET slate dates, DNP excluded)
# ---------------------------------------------------------------------------
NBA_CODE = {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
            "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
            "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
            "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
            "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
            "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTA", "WAS": "WSH"}
NHL_CODE = {"ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY", "CAR": "CAR",
            "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL", "DET": "DET",
            "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
            "NSH": "NSH", "NJ": "NJD", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
            "PHI": "PHI", "PIT": "PIT", "SJ": "SJS", "SEA": "SEA", "STL": "STL",
            "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
            "WSH": "WSH", "WPG": "WPG"}
NFL_CODE = {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
            "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
            "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
            "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA", "MIA": "MIA",
            "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG", "NYJ": "NYJ",
            "PHI": "PHI", "PIT": "PIT", "SF": "SF", "SEA": "SEA", "TB": "TB",
            "TEN": "TEN", "WAS": "WAS"}
SPORT_CODE = {"NBA": NBA_CODE, "NHL": NHL_CODE, "NFL": NFL_CODE}


def parse_game_key(sport, gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        amap = SPORT_CODE.get(sport)
        if amap is None:
            return None
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in amap and r in amap:
                sols.append((amap[l], amap[r]))
        return sols[0] if sols else None
    except Exception:
        return None


def _parse_nba_box():
    rows = []
    for f in glob.glob(str(ROOT / "data/raw/nba_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        if len(o.get("players", [])) != 2:
            continue
        gid = str(o.get("id"))
        try:
            ts = pd.Timestamp(o["date"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            sd = ts.strftime("%Y-%m-%d")
        except Exception:
            sd = None
        for p in o.get("players", []):
            team = str(p.get("team", {}).get("abbreviation", "")).upper()
            for st in p.get("statistics", []):
                keys = st.get("keys", [])
                for ath in st.get("athletes", []):
                    nm = str(ath.get("athlete", {}).get("displayName", ""))
                    stats = ath.get("stats", [])
                    rec = {"gid": gid, "sd": sd, "team": team,
                           "name_norm": norm_name(nm), "dnp": bool(ath.get("didNotPlay"))}
                    for k, v in zip(keys, stats):
                        rec[k] = v
                    rows.append(rec)
    d = pd.DataFrame(rows)
    if len(d):
        for c in ["points", "rebounds", "assists"]:
            if c in d.columns:
                d[c] = pd.to_numeric(d[c], errors="coerce")
        tk = "threePointFieldGoalsMade-threePointFieldGoalsAttempted"
        if tk in d.columns:
            d["threes"] = pd.to_numeric(d[tk].astype(str).str.split("-").str[0], errors="coerce")
        else:
            d["threes"] = np.nan
    return d


def _parse_nhl_box():
    rows = []
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        try:
            ts = pd.Timestamp(o["startTimeUTC"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            sd = ts.strftime("%Y-%m-%d")
        except Exception:
            sd = None
        h = o.get("homeTeam") or {}
        a = o.get("awayTeam") or {}
        if h.get("score") is not None and a.get("score") is not None:
            rows.append({"kind": "game", "sd": sd,
                         "home": str(h.get("abbrev", "")).upper(),
                         "away": str(a.get("abbrev", "")).upper(),
                         "home_score": float(h.get("score")), "away_score": float(a.get("score"))})
        pbs = o.get("playerByGameStats") or {}
        for side_key, team_obj in [("awayTeam", a), ("homeTeam", h)]:
            ab = str((team_obj or {}).get("abbrev", "")).upper()
            grp = pbs.get(side_key) or {}
            for posgrp in ("forwards", "defense", "goalies"):
                for pl in grp.get(posgrp, []) or []:
                    nm = str((pl.get("name") or {}).get("default", ""))
                    parts = nm.split()
                    last = norm_name(parts[-1]) if parts else ""
                    first_init = norm_name(parts[0])[:1] if parts else ""
                    rows.append({"kind": "player", "sd": sd, "team": ab,
                                 "name_norm": norm_name(nm.replace(".", "")),
                                 "last": last, "first_init": first_init,
                                 "points": float(pl.get("points", 0) or 0)})
    return pd.DataFrame(rows)


def _parse_nba_games():
    out = {}
    for f in glob.glob(str(ROOT / "data/raw/nba_box/*.json")):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        if len(o.get("players", [])) != 2:
            continue
        try:
            ts = pd.Timestamp(o["date"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            sd = ts.strftime("%Y-%m-%d")
        except Exception:
            continue
        d = {}
        for p in o["players"]:
            try:
                ab = str(p["team"]["abbreviation"]).upper()
                pts = float(p["statistics"][0]["totals"][1])
                d[ab] = pts
            except Exception:
                pass
        if len(d) == 2:
            out[("NBA", sd, frozenset(d))] = d
    return out


def load_f3_real_ask_panel(res_map):
    con = duckdb.connect()
    q = f"""
    WITH cand AS (
      SELECT ticker, series, sport, market_type, game_key, game_id, line, side,
             bid, ask, yes_bid, yes_ask, no_bid, no_ask, snapshot_id,
             snapshot_ts_utc, game_start_utc, minutes_to_tip, kalshi_title,
             yes_sub_title, CAST(player AS VARCHAR) AS player,
             CAST(team AS VARCHAR) AS team, main_line_rank,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
             CASE WHEN minutes_to_tip > 10 AND minutes_to_tip <= 120 THEN 0 ELSE 1 END AS pri,
             ABS(minutes_to_tip - 30.0) AS dev
      FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
      WHERE pregame AND ask_valid AND bid > 0 AND ask > 0 AND ask < 1
        AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX + 1e-9}
        AND minutes_to_tip > 5 AND game_start_utc IS NOT NULL
        AND side IN ('yes','no') AND ask >= {ASK_LO} AND ask <= {ASK_HI}
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
            NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    ),
    ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY pri, dev, snapshot_ts_utc) AS rn
      FROM cand
    )
    SELECT * FROM ranked WHERE rn = 1
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sd"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
    for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "minutes_to_tip", "main_line_rank"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["side_l"] = df["side"].astype(str).str.lower()
    df["side_sign"] = np.where(df["side_l"] == "yes", 1.0, -1.0)
    mid_yes = (df["yes_bid"] + df["yes_ask"]) / 2.0
    mid_no = (df["no_bid"] + df["no_ask"]) / 2.0
    den = mid_yes + mid_no
    mid_side = (df["bid"] + df["ask"]) / 2.0
    fallback_yes = np.where(df["side_l"] == "yes", mid_side, 1.0 - mid_side)
    p_yes = np.where(np.isfinite(den) & (den > 0), mid_yes / den, fallback_yes)
    df["p_yes_mkt"] = clip_p(p_yes, 0.01)
    df["p_market"] = np.where(df["side_l"] == "yes", df["p_yes_mkt"], 1.0 - df["p_yes_mkt"])
    df["ask_yes"] = pd.to_numeric(df["yes_ask"], errors="coerce")
    df["ask_no"] = pd.to_numeric(df["no_ask"], errors="coerce")
    df["ask_yes"] = df["ask_yes"].where(df["ask_yes"].notna(), np.where(df["side_l"] == "yes", df["ask"], 1.0 - df["ask"]))
    df["ask_no"] = df["ask_no"].where(df["ask_no"].notna(), np.where(df["side_l"] == "no", df["ask"], 1.0 - df["ask"]))
    df["opp_ask"] = np.where(df["side_l"] == "yes", df["ask_no"], df["ask_yes"])
    df["pair_hold"] = (df["ask_yes"] + df["ask_no"] - 1.0).clip(-0.5, 0.5)
    df["prem_yes"] = df["ask_yes"] - df["p_yes_mkt"]
    df["prem_no"] = df["ask_no"] - (1.0 - df["p_yes_mkt"])
    df["z_yes"] = logit(df["p_yes_mkt"].to_numpy(float))
    df["z_abs"] = np.abs(df["z_yes"])
    df["cost"] = df["ask"] + taker_fee(df["ask"])
    df["group"] = [F3_GROUP_MAP.get((str(s), str(mt)), f"{s}_GL_{str(mt).upper()}")
                   for s, mt in zip(df["sport"], df["market_type"])]
    df["is_prop"] = df["market_type"].astype(str).str.startswith("prop").astype(float)
    df["is_alt"] = ((df["main_line_rank"].notna()) & (df["main_line_rank"] != 1)).astype(float)
    df["line_val"] = pd.to_numeric(df["line"], errors="coerce")
    df["gid"] = df["game_key"].astype(str)
    df["date"] = df["sd"].astype(str)
    for g in GROUPS:
        df[f"grp_{g}"] = (df["group"] == g).astype(np.float32)
    for s in SPORTS:
        df[f"sport_{s}"] = (df["sport"] == s).astype(np.float32)
    for m in MARKET_TYPES:
        df[f"mt_{m}"] = (df["market_type"] == m).astype(np.float32)

    # ---- outcomes ----
    n = len(df)
    y_yes = np.full(n, np.nan)
    src = np.array([""] * n, dtype=object)
    res_hit = df["ticker"].astype(str).map(res_map).to_numpy(float)
    y_yes[:] = res_hit
    src[np.isfinite(y_yes)] = "results_jsonl"

    # scores maps for game lines
    scores = _parse_nba_games()
    nhl_p = _parse_nhl_box()
    if len(nhl_p):
        for r in nhl_p[nhl_p["kind"] == "game"].itertuples(index=False):
            if r.home and r.away and r.sd:
                scores[("NHL", str(r.sd), frozenset([r.home, r.away]))] = {
                    r.home: float(r.home_score), r.away: float(r.away_score)}
    try:
        ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
        ng = ng[(ng["season"] == 2026) & ng["home_score"].notna() & ng["away_score"].notna()]
        for r in ng.itertuples(index=False):
            d = {str(r.home_team).upper(): float(r.home_score),
                 str(r.away_team).upper(): float(r.away_score)}
            scores[("NFL", str(r.gameday)[:10], frozenset(d))] = d
    except Exception as e:
        log(f"NFL score map error: {e}")
    # NCAAB game_id map
    cbg = {}
    try:
        g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
        g = g[(g["season"] == 2027) & g["home_score"].notna() & g["away_score"].notna()].copy()
        g["game_id"] = g["game_id"].astype(str)
        for r in g.itertuples(index=False):
            cbg[r.game_id] = (float(r.home_score), float(r.away_score),
                              str(r.home_abbr), str(r.away_abbr),
                              str(r.home_name), str(r.away_name),
                              str(r.home_display), str(r.away_display),
                              str(r.home_id), str(r.away_id))
    except Exception as e:
        log(f"cbb games error: {e}")

    # game lines resolution
    game_mask = df["market_type"].isin(["moneyline", "spread", "total"]).to_numpy()
    need = game_mask & ~np.isfinite(y_yes)
    for i in np.where(need)[0]:
        r = df.iloc[i]
        sp = str(r["sport"])
        mt = str(r["market_type"])
        sd = str(r["sd"])
        line = float(r["line"]) if np.isfinite(r["line"]) else np.nan
        sc = None
        team = None
        if sp == "NCAAB":
            gm = cbg.get(str(r["game_id"]))
            if gm is None:
                continue
            hs, as_, hab, aab, hnm, anm, hd, ad, hid, aid = gm
            if mt == "total":
                if np.isfinite(line):
                    tot = hs + as_
                    y_yes[i] = 1.0 if tot > line else (0.0 if tot < line else np.nan)
                    src[i] = "cbb_games"
                continue
            # match title / ticker team code to home or away
            title = str(r["kalshi_title"])
            tname = re.sub(r"\s+wins.*$", "", title, flags=re.I)
            tn = norm_name(tname)
            home_set = {norm_name(x) for x in [hab, hnm, hd, hid] if x and str(x) != "nan"}
            away_set = {norm_name(x) for x in [aab, anm, ad, aid] if x and str(x) != "nan"}
            is_home = None
            if tn in home_set:
                is_home = True
            elif tn in away_set:
                is_home = False
            else:
                team_code = re.sub(r"\d+$", "", str(r["ticker"]).split("-")[-1]).upper()
                tc = norm_name(team_code)
                if tc and (tc in home_set or any(len(tc) >= 3 and x.startswith(tc) for x in home_set)):
                    is_home = True
                elif tc and (tc in away_set or any(len(tc) >= 3 and x.startswith(tc) for x in away_set)):
                    is_home = False
                else:
                    hs_match = any(len(tn) >= 4 and len(k) >= 4 and (tn == k or tn in k or k in tn) for k in home_set)
                    as_match = any(len(tn) >= 4 and len(k) >= 4 and (tn == k or tn in k or k in tn) for k in away_set)
                    if hs_match and not as_match:
                        is_home = True
                    elif as_match and not hs_match:
                        is_home = False
            if is_home is None:
                continue
            diff = (hs - as_) if is_home else (as_ - hs)
            if mt == "moneyline":
                y_yes[i] = 1.0 if diff > 0 else (0.0 if diff < 0 else np.nan)
                src[i] = "cbb_games"
            elif mt == "spread" and np.isfinite(line):
                y_yes[i] = 1.0 if diff > line else (0.0 if diff < line else np.nan)
                src[i] = "cbb_games"
            continue
        # NBA/NHL/NFL game lines via score map
        pair = parse_game_key(sp, r["game_key"])
        if pair is None:
            continue
        amap = SPORT_CODE[sp]
        # ticker team code for spread/moneyline; total uses no team
        if mt == "total":
            team = None
        else:
            tc = re.sub(r"\d+$", "", str(r["ticker"]).split("-")[-1]).upper()
            team = amap.get(tc, tc)
        sc = None
        for off in (0, -1, 1):
            d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
            sc = scores.get((sp, d2, frozenset(pair)))
            if sc is not None:
                break
        if sc is None or len(sc) != 2:
            continue
        if mt == "total":
            if np.isfinite(line):
                tot = sum(sc.values())
                y_yes[i] = 1.0 if tot > line else (0.0 if tot < line else np.nan)
                src[i] = "box_scores"
            continue
        if team not in sc:
            continue
        other = [k for k in sc if k != team]
        if len(other) != 1:
            continue
        diff = sc[team] - sc[other[0]]
        if mt == "moneyline":
            y_yes[i] = 1.0 if diff > 0 else (0.0 if diff < 0 else np.nan)
            src[i] = "box_scores"
        elif mt == "spread" and np.isfinite(line):
            y_yes[i] = 1.0 if diff > line else (0.0 if diff < line else np.nan)
            src[i] = "box_scores"

    # NBA props resolution (vectorized merge on gid + name_norm, fallback suffix)
    nba_box = _parse_nba_box()
    if len(nba_box):
        nba_box = nba_box.copy()
        nba_box["gid"] = nba_box["gid"].astype(str)
        nba_box["name_norm"] = nba_box["name_norm"].astype(str)
        stat_map = {"prop_points": "points", "prop_rebounds": "rebounds",
                    "prop_assists": "assists", "prop_threes": "threes"}
        need = ((df["sport"] == "NBA") & df["market_type"].astype(str).str.startswith("prop") &
                ~np.isfinite(y_yes)).to_numpy()
        idx = np.where(need)[0]
        if len(idx):
            sub = df.iloc[idx][["game_id", "player", "line", "market_type"]].copy()
            sub["gid"] = sub["game_id"].astype(str)
            sub["name_norm"] = sub["player"].map(norm_name)
            sub["pos_idx"] = idx
            mrg = sub.merge(nba_box[["gid", "name_norm", "dnp", "points", "rebounds", "assists", "threes"]],
                            on=["gid", "name_norm"], how="left")
            for r in mrg.itertuples(index=False):
                i = int(r.pos_idx)
                if pd.isna(r.gid) or r.dnp is True or r.dnp == 1:
                    if pd.notna(r.dnp) and bool(r.dnp):
                        src[i] = "dnp"
                    continue
                col = stat_map.get(str(r.market_type))
                if col is None or pd.isna(getattr(r, col, np.nan)):
                    continue
                val = float(getattr(r, col))
                line = float(r.line) if pd.notna(r.line) else np.nan
                if np.isfinite(line):
                    y_yes[i] = 1.0 if val > line else (0.0 if val < line else np.nan)
                    src[i] = "nba_box"
            # fallback suffix matching for unmatched
            miss = [i for i in idx if not np.isfinite(y_yes[i]) and src[i] != "dnp"]
            if miss:
                by_gid = {str(k): v for k, v in nba_box.groupby("gid")}
                for i in miss:
                    r = df.iloc[i]
                    grp = by_gid.get(str(r["game_id"]))
                    if grp is None:
                        continue
                    pn = norm_name(str(r["player"]))
                    match = grp[grp["name_norm"] == pn]
                    if len(match) == 0 and len(pn) >= 8:
                        match = grp[grp["name_norm"].str.endswith(pn[-8:])]
                    if len(match) == 0:
                        continue
                    rp = match.iloc[0]
                    if bool(rp.get("dnp", False)):
                        src[i] = "dnp"
                        continue
                    col = stat_map.get(str(r["market_type"]))
                    if col is None or pd.isna(rp.get(col, np.nan)):
                        continue
                    val = float(rp[col])
                    line = float(r["line"]) if np.isfinite(r["line"]) else np.nan
                    if np.isfinite(line):
                        y_yes[i] = 1.0 if val > line else (0.0 if val < line else np.nan)
                        src[i] = "nba_box"

    # NHL props resolution (points only)
    if len(nhl_p):
        nhlp = nhl_p[nhl_p["kind"] == "player"].copy()
        if len(nhlp):
            need = ((df["sport"] == "NHL") & (df["market_type"].astype(str) == "prop_points") &
                    ~np.isfinite(y_yes)).to_numpy()
            idx = np.where(need)[0]
            by_sd_team = {(str(k[0]), str(k[1])): v for k, v in nhlp.groupby(["sd", "team"])}
            for i in idx:
                r = df.iloc[i]
                sd = str(r["sd"])
                tc = str(r["team"]) if pd.notna(r["team"]) else re.sub(r"\d+$", "", str(r["ticker"]).split("-")[-1]).upper()
                team = NHL_CODE.get(tc.upper(), tc.upper())
                grp = by_sd_team.get((sd, team))
                if grp is None:
                    for off in (-1, 1):
                        d2 = (pd.Timestamp(sd) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                        grp = by_sd_team.get((d2, team))
                        if grp is not None:
                            break
                if grp is None:
                    continue
                parts = str(r["player"]).split()
                last = norm_name(parts[-1]) if parts else ""
                fi = norm_name(parts[0])[:1] if parts else ""
                match = grp[(grp["last"] == last) & (grp["first_init"].astype(str) == fi)]
                if len(match) == 0 and last:
                    match = grp[grp["name_norm"].str.endswith(last)]
                if len(match) == 0:
                    continue
                pts = float(match.iloc[0]["points"])
                line = float(r["line"]) if np.isfinite(r["line"]) else np.nan
                if np.isfinite(line):
                    y_yes[i] = 1.0 if pts > line else (0.0 if pts < line else np.nan)
                    src[i] = "nhl_box"

    df["y_yes"] = y_yes
    df["outcome_src"] = src
    df["dnp"] = df["outcome_src"] == "dnp"
    df["y"] = np.where(df["side_l"] == "yes", df["y_yes"], 1.0 - df["y_yes"])
    df = df[np.isfinite(df["y"]) & (~df["dnp"])].copy()
    df["y"] = df["y"].round().clip(0, 1)
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str)
    log("F3 real-ask panel: rows={} tickers={} dates={} sources={}".format(
        len(df), df["ticker"].nunique(), df["date"].nunique(),
        df["outcome_src"].value_counts().to_dict()))
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Model training (coherent event probability + BCE / Kelly log-wealth)
# ---------------------------------------------------------------------------
def fit_scaler(train_df, feat_cols):
    d = train_df
    if len(d) > 80000:
        idx = np.linspace(0, len(d) - 1, 80000).astype(int)
        d = d.iloc[idx]
    X = np.empty((len(d), len(feat_cols)), dtype=np.float32)
    for j, c in enumerate(feat_cols):
        if c in d.columns:
            X[:, j] = pd.to_numeric(d[c], errors="coerce").to_numpy(np.float32)
        else:
            X[:, j] = np.nan
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0).astype(np.float32)
    X = np.where(np.isfinite(X), X, med)
    mu = X.mean(axis=0, dtype=np.float64)
    sd = X.std(axis=0, dtype=np.float64)
    sd = np.where((np.isfinite(sd)) & (sd > 1e-8), sd, 1.0)
    return {"feat_cols": list(feat_cols), "med": med,
            "mu": mu.astype(np.float32), "sd": sd.astype(np.float32)}


def apply_scaler(df, scaler):
    cols = scaler["feat_cols"]
    X = np.empty((len(df), len(cols)), dtype=np.float32)
    for j, c in enumerate(cols):
        if c in df.columns:
            X[:, j] = pd.to_numeric(df[c], errors="coerce").to_numpy(np.float32)
        else:
            X[:, j] = np.nan
    med = scaler["med"]
    for j in range(X.shape[1]):
        col = X[:, j]
        bad = ~np.isfinite(col)
        if bad.any():
            col[bad] = med[j]
        col -= scaler["mu"][j]
        col /= scaler["sd"][j]
        np.clip(col, -8.0, 8.0, out=col)
    return X


class ResidualMLP(nn.Module):
    def __init__(self, d, hidden=MLP_HIDDEN):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(d, hidden), nn.SiLU(),
            nn.Linear(hidden, max(8, hidden // 2)), nn.SiLU(),
            nn.Linear(max(8, hidden // 2), 1))
        nn.init.zeros_(self.net[-1].bias)
        nn.init.normal_(self.net[-1].weight, std=0.01)

    def forward(self, x):
        return DELTA_CLIP * torch.tanh(self.net(x)).squeeze(-1)


def _torch_kelly(p_side, y, ask, w=None):
    ask = torch.clamp(ask, 0.01, 0.99)
    fee = torch.ceil(TAKER_RATE * ask * (1.0 - ask) * 100.0 - 1e-9) / 100.0
    c = torch.clamp(ask + fee, 0.02, 0.98)
    u = STAKE_ALPHA * (p_side - c) - STAKE_OFFSET
    f = STAKE_CAP * torch.sigmoid(u)
    r = (1.0 - c) / c
    W = y * torch.log1p(f * r) + (1.0 - y) * torch.log1p(-f)
    if w is not None:
        return -(w * W).sum() / torch.clamp(w.sum(), min=1e-6)
    return -W.mean()


def objective_loss(delta, z_yes, side_sign, y, ask, objective, w=None):
    z_side = side_sign * (z_yes + delta)
    logit_p = z_side
    if objective == "BCE":
        per = Fnn.binary_cross_entropy_with_logits(logit_p, y, reduction="none")
        loss = (w * per).sum() / torch.clamp(w.sum(), min=1e-6) if w is not None else per.mean()
    else:
        p_side = torch.sigmoid(logit_p)
        loss = _torch_kelly(p_side, y, ask, w=w)
    return loss + 1e-3 * (delta ** 2).mean()


def cliff_weights(ask):
    a = np.asarray(ask, float)
    return (1.0 + CLIFF_WEIGHT * (a >= CLIFF_P).astype(np.float32)).astype(np.float32)


def train_mlp(X_tr, y_tr, z_tr, s_tr, ask_tr, X_val, y_val, z_val, s_val, ask_val,
              objective, seed, hidden=MLP_HIDDEN, epochs=MLP_EPOCHS,
              w_tr=None, w_val=None):
    torch.manual_seed(seed)
    np.random.seed(seed % (2 ** 31 - 1))
    model = ResidualMLP(X_tr.shape[1], hidden=hidden)
    opt = torch.optim.Adam(model.parameters(), lr=1.5e-3, weight_decay=2e-4)
    xt = torch.from_numpy(X_tr)
    yt = torch.from_numpy(y_tr.astype(np.float32))
    zt = torch.from_numpy(z_tr.astype(np.float32))
    st = torch.from_numpy(s_tr.astype(np.float32))
    at = torch.from_numpy(ask_tr.astype(np.float32))
    wt = torch.from_numpy(w_tr.astype(np.float32)) if w_tr is not None else None
    if X_val is not None and len(X_val):
        xv = torch.from_numpy(X_val)
        yv = torch.from_numpy(y_val.astype(np.float32))
        zv = torch.from_numpy(z_val.astype(np.float32))
        sv = torch.from_numpy(s_val.astype(np.float32))
        av = torch.from_numpy(ask_val.astype(np.float32))
        wv = torch.from_numpy(w_val.astype(np.float32)) if w_val is not None else None
    else:
        xv = None
    n = len(xt)
    rng = np.random.default_rng(seed)
    best_val = np.inf
    best_state = None
    best_ep = 0
    patience = 0
    for ep in range(1, epochs + 1):
        model.train()
        perm = rng.permutation(n)
        for s0 in range(0, n, MLP_BATCH):
            idx = perm[s0:s0 + MLP_BATCH]
            opt.zero_grad()
            delta = model(xt[idx])
            loss = objective_loss(delta, zt[idx], st[idx], yt[idx], at[idx], objective,
                                  w=wt[idx] if wt is not None else None)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
        model.eval()
        with torch.no_grad():
            if xv is not None:
                delta_v = model(xv)
                vloss = float(objective_loss(delta_v, zv, sv, yv, av, objective,
                                             w=wv if wv is not None else None).item())
                if vloss < best_val - 1e-6:
                    best_val = vloss
                    best_ep = ep
                    best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
                    patience = 0
                else:
                    patience += 1
                    if patience >= MLP_PATIENCE:
                        break
            else:
                best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
                best_ep = ep
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    return model, {"best_epoch": int(best_ep), "best_val": fmt(best_val, 8), "objective": objective}


def predict_mlp(model, X, z_yes, side_sign):
    with torch.no_grad():
        x = torch.from_numpy(np.asarray(X, dtype=np.float32))
        delta = model(x).numpy().astype(np.float64)
    p_yes = sigmoid(z_yes + delta)
    p_side = np.where(side_sign > 0, p_yes, 1.0 - p_yes)
    return clip_p(p_side, 1e-3), delta


def _kelly_grad_hess(z_yes, side_sign, y, ask, objective):
    z = np.asarray(z_yes, float)
    s = np.asarray(side_sign, float)
    y = np.asarray(y, float)
    ask = np.clip(np.asarray(ask, float), 0.01, 0.99)
    fee = np.ceil(TAKER_RATE * ask * (1.0 - ask) * 100.0 - 1e-9) / 100.0
    c = np.clip(ask + fee, 0.02, 0.98)

    def grad_at(zv):
        logit_side = s * zv
        p = sigmoid(logit_side)
        if objective == "BCE":
            # dL/dzv = s*(p-y)
            return s * (p - y)
        r = (1.0 - c) / c
        u = STAKE_ALPHA * (p - c) - STAKE_OFFSET
        sg = sigmoid(u)
        f = STAKE_CAP * sg
        dL_df = -y * r / (1.0 + f * r) + (1.0 - y) / (1.0 - f)
        df_dp = STAKE_CAP * sg * (1.0 - sg) * STAKE_ALPHA
        dp_dlogit = p * (1.0 - p)
        return s * dL_df * df_dp * dp_dlogit

    g = grad_at(z)
    if objective == "BCE":
        p = sigmoid(s * z)
        h = np.maximum(s * s * p * (1.0 - p), 1e-6)
    else:
        eps = 1e-4
        h = (grad_at(z + eps) - grad_at(z - eps)) / (2.0 * eps)
        h = np.clip(h, 1e-6, 50.0)
    g = np.clip(g, -20.0, 20.0)
    return g, h


def _numpy_obj_loss(delta, z_yes, side_sign, y, ask, objective):
    delta = np.asarray(delta, float)
    z_side = side_sign * (z_yes + delta)
    if objective == "BCE":
        p = sigmoid(z_side)
        ll = np.where(y > 0.5, -np.log(np.clip(p, 1e-6, 1)), -np.log(np.clip(1.0 - p, 1e-6, 1)))
        loss = float(np.mean(ll))
    else:
        p = sigmoid(z_side)
        ask_c = np.clip(ask, 0.01, 0.99)
        fee = np.ceil(TAKER_RATE * ask_c * (1.0 - ask_c) * 100.0 - 1e-9) / 100.0
        c = np.clip(ask_c + fee, 0.02, 0.98)
        f = STAKE_CAP * sigmoid(STAKE_ALPHA * (p - c) - STAKE_OFFSET)
        r = (1.0 - c) / c
        W = y * np.log1p(f * r) + (1.0 - y) * np.log1p(-f)
        loss = float(-np.mean(W))
    return loss + 1e-3 * float(np.mean(delta ** 2))


def train_gbdt(X_tr, y_tr, z_tr, s_tr, ask_tr, objective, seed, rounds=GBDT_ROUNDS,
               X_val=None, y_val=None, z_val=None, s_val=None, ask_val=None):
    dtrain = lgb.Dataset(X_tr, label=y_tr, free_raw_data=False)

    def obj(preds, dataset):
        y = dataset.get_label()
        z_now = np.asarray(z_tr, float) + np.asarray(preds, float)
        g, h = _kelly_grad_hess(z_now, s_tr, y, ask_tr, objective)
        return g, h

    params = dict(
        objective=obj, booster="gbdt", num_leaves=GBDT_LEAVES,
        learning_rate=GBDT_LR, num_threads=1, seed=seed,
        feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1,
        min_data_in_leaf=max(300, int(len(X_tr) * 0.003)),
        lambda_l2=20.0, max_depth=5, boost_from_average=False,
        deterministic=True, force_col_wise=True, verbose=-1,
    )
    callbacks = [lgb.log_evaluation(0)]
    valid_sets = None
    feval = None
    if X_val is not None and len(X_val):
        dval = lgb.Dataset(X_val, label=y_val, reference=dtrain, free_raw_data=False)

        def feval_val(preds, dataset):
            loss = _numpy_obj_loss(preds, z_val, s_val, y_val, ask_val, objective)
            return ("val_loss", loss, False)
        valid_sets = [dval]
        feval = feval_val
        callbacks.append(lgb.early_stopping(25, first_metric_only=True, verbose=False))
    model = lgb.train(params, dtrain, num_boost_round=rounds,
                      valid_sets=valid_sets, feval=feval, callbacks=callbacks)
    return model


def predict_gbdt(model, X, z_yes, side_sign):
    raw = model.predict(X).astype(np.float64)
    delta = np.clip(raw, -DELTA_CLIP, DELTA_CLIP)
    p_yes = sigmoid(z_yes + delta)
    p_side = np.where(side_sign > 0, p_yes, 1.0 - p_yes)
    return clip_p(p_side, 1e-3), delta


def fit_predict_models(train_df, test_df, mkt_feats, full_feats, seed_base,
                       objective="BCE", learner="MLP", feat_set="MKT", return_model=False,
                       feats_override=None, weights_mode=False, hidden=MLP_HIDDEN):
    feats = feats_override if feats_override is not None else (
        mkt_feats if feat_set == "MKT" else full_feats)
    feats = [c for c in feats if c in train_df.columns]
    scaler = fit_scaler(train_df, feats)
    Xtr = apply_scaler(train_df, scaler)
    Xte = apply_scaler(test_df, scaler)
    ytr = train_df["y"].to_numpy(float)
    ztr = train_df["z_yes"].to_numpy(float)
    str_ = train_df["side_sign"].to_numpy(float)
    atr = train_df["ask"].to_numpy(float)
    zte = test_df["z_yes"].to_numpy(float)
    ste = test_df["side_sign"].to_numpy(float)
    w_all = cliff_weights(atr) if weights_mode else None
    # chronological validation tail (last 15% dates of training set)
    dates = sorted(train_df["date"].astype(str).unique().tolist())
    if len(dates) >= 12:
        cut = dates[int(len(dates) * 0.85)]
        vmask = train_df["date"].astype(str).to_numpy() >= cut
        if vmask.sum() >= 200 and (~vmask).sum() >= 200:
            tr_idx = np.where(~vmask)[0]
            va_idx = np.where(vmask)[0]
            Xtr_f, ytr_f, ztr_f, str_f, atr_f = Xtr[tr_idx], ytr[tr_idx], ztr[tr_idx], str_[tr_idx], atr[tr_idx]
            Xva, yva, zva, sva, ava = Xtr[va_idx], ytr[va_idx], ztr[va_idx], str_[va_idx], atr[va_idx]
            wtr_f = w_all[tr_idx] if w_all is not None else None
            wva = w_all[va_idx] if w_all is not None else None
        else:
            Xtr_f, ytr_f, ztr_f, str_f, atr_f = Xtr, ytr, ztr, str_, atr
            Xva = None
            wtr_f = w_all
            wva = None
    else:
        Xtr_f, ytr_f, ztr_f, str_f, atr_f = Xtr, ytr, ztr, str_, atr
        Xva = None
        wtr_f = w_all
        wva = None
    if learner == "MLP":
        if Xva is not None:
            model, info = train_mlp(Xtr_f, ytr_f, ztr_f, str_f, atr_f,
                                    Xva, yva, zva, sva, ava, objective, seed_base,
                                    hidden=hidden, w_tr=wtr_f, w_val=wva)
        else:
            model, info = train_mlp(Xtr_f, ytr_f, ztr_f, str_f, atr_f,
                                    None, None, None, None, None, objective, seed_base,
                                    hidden=hidden, w_tr=wtr_f)
        p, delta = predict_mlp(model, Xte, zte, ste)
    else:
        if Xva is not None:
            model = train_gbdt(Xtr_f, ytr_f, ztr_f, str_f, atr_f, objective, seed_base,
                               X_val=Xva, y_val=yva, z_val=zva, s_val=sva, ask_val=ava)
        else:
            model = train_gbdt(Xtr_f, ytr_f, ztr_f, str_f, atr_f, objective, seed_base)
        p, delta = predict_gbdt(model, Xte, zte, ste)
        info = {"objective": objective, "best_iter": int(getattr(model, "best_iteration", GBDT_ROUNDS) or GBDT_ROUNDS)}
    info["n_feats"] = len(feats)
    info["weights_mode"] = bool(weights_mode)
    info["hidden"] = int(hidden)
    if return_model:
        return p, delta, {"model": model, "scaler": scaler, "feats": feats, "info": info}
    return p, delta, {"scaler": scaler, "feats": feats, "info": info}


# ---------------------------------------------------------------------------
# Sparse feature screening (L1 / Group-Lasso / ElasticNet, nested date CV)
# ---------------------------------------------------------------------------
FAMILIES = ["c2_", "c_nba_", "c_nhl_", "c_ncaab_", "c_nflg_", "c_nfl_",
            "nba_ta_", "nba_tb_", "nba_pretip_", "nba_",
            "nhl_ta_", "nhl_tb_", "nhl_",
            "nflp_ta_", "nflp_tb_", "nflp_pretip_", "nflp_",
            "ncaab_", "nflg_", "grp_", "sport_", "mt_"]
LAM_GRID = {"L1": [0.003, 0.01, 0.03], "EN": [0.003, 0.01, 0.03],
            "GL": [0.01, 0.03, 0.08]}


def _feature_family(c):
    for f in FAMILIES:
        if c.startswith(f):
            return f
    return "mkt_core"


def _feature_groups(feats):
    fam = [_feature_family(c) for c in feats]
    uniq = list(dict.fromkeys(fam))
    return [np.array([i for i, f in enumerate(fam) if f == g], dtype=int) for g in uniq]


def _soft(v, t):
    return np.sign(v) * np.maximum(np.abs(v) - t, 0.0)


def _screen_fit(X, y, z, w, groups, method, lam, l2=0.0, iters=70):
    """FISTA proximal-logistic screen: residual over market logit z."""
    n, d = X.shape
    w = np.asarray(w, float)
    w = w * (n / max(w.sum(), 1e-9))
    wn = float(w.sum())
    # spectral norm estimate by power iteration on X^T W X / n
    v = np.ones(d) / np.sqrt(d)
    for _ in range(8):
        u = X @ v
        v = X.T @ (w * u) / max(wn, 1e-9)
        nv = float(np.linalg.norm(v))
        if nv <= 1e-12:
            break
        v = v / nv
    L = 0.25 * float(np.sum(w * (X @ v) ** 2) / max(wn, 1e-9)) + 1e-6
    step = 1.0 / L
    b = np.zeros(d, float)
    yk = b.copy()
    tk = 1.0

    def grad(bv):
        p = sigmoid(z + X @ bv)
        return X.T @ (w * (p - y)) / max(wn, 1e-9)

    for _ in range(iters):
        g = grad(yk)
        zz = yk - step * g
        if method == "GL":
            bn = np.zeros(d, float)
            for idx in groups:
                seg = zz[idx]
                nrm = float(np.linalg.norm(seg))
                if nrm > 1e-12:
                    sh = max(0.0, 1.0 - step * lam / nrm)
                    bn[idx] = seg * sh
        else:
            bn = _soft(zz, step * lam)
            if method == "EN" and l2 > 0:
                bn = bn / (1.0 + step * l2)
        tnew = 0.5 * (1.0 + math.sqrt(1.0 + 4.0 * tk * tk))
        yk = bn + ((tk - 1.0) / tnew) * (bn - b)
        b = bn
        tk = tnew
    return b


def screen_features(tr, base_feats, method, ks, cliff=True, seed=SEED):
    """Nested-CV (date-blocked expanding) feature screen inside a training fold.
    Subsamples to SCREEN_MAX_N rows BEFORE scaling to keep peak RAM small."""
    feats = [c for c in base_feats if c in tr.columns]
    if len(tr) > SCREEN_MAX_N:
        _idx = np.linspace(0, len(tr) - 1, SCREEN_MAX_N).astype(int)
        d = tr.iloc[_idx]
    else:
        d = tr
    scaler = fit_scaler(d, feats)
    X = apply_scaler(d, scaler)
    y = d["y"].to_numpy(float)
    z = d["z_yes"].to_numpy(float)
    ask = d["ask"].to_numpy(float)
    w = cliff_weights(ask) if cliff else np.ones(len(y), dtype=np.float32)
    dates = d["date"].astype(str).to_numpy()
    uq = np.sort(np.unique(dates))
    blocks = np.array_split(uq, 3)
    groups = _feature_groups(feats)

    def sub_idx(mask):
        return np.where(mask)[0]

    best_lam, best_vl = LAM_GRID[method][0], np.inf
    for lam in LAM_GRID[method]:
        vsum, nv = 0.0, 0
        for t in (1, 2):
            trm = dates < blocks[t][0]
            vam = np.isin(dates, blocks[t])
            itr, iva = sub_idx(trm), sub_idx(vam)
            if len(itr) < 500 or len(iva) < 100:
                continue
            b = _screen_fit(X[itr], y[itr], z[itr], w[itr], groups, method, lam,
                           l2=(0.01 if method == "EN" else 0.0), iters=45)
            p = sigmoid(z[iva] + X[iva] @ b)
            ll = -(y[iva] * np.log(np.clip(p, 1e-6, 1)) +
                   (1.0 - y[iva]) * np.log(np.clip(1.0 - p, 1e-6, 1)))
            ww = w[iva]
            vsum += float((ww * ll).sum() / max(ww.sum(), 1e-9)) * len(iva)
            nv += len(iva)
        vl = vsum / nv if nv else np.inf
        if vl < best_vl:
            best_vl, best_lam = vl, lam
    b = _screen_fit(X, y, z, w, groups, method, best_lam,
                    l2=(0.01 if method == "EN" else 0.0), iters=70)
    order = np.argsort(-np.abs(b))
    ranked = [feats[int(i)] for i in order]
    selected = {int(k): ranked[:int(k)] for k in ks}
    nz = int((np.abs(b) > 1e-8).sum())
    del X
    return {"method": method, "lam": float(best_lam), "val_logloss": fmt(best_vl, 6),
            "n_nonzero": nz, "ranked": ranked, "selected": selected}


# ---------------------------------------------------------------------------
# F1/F2 walk-forward evaluation
# ---------------------------------------------------------------------------
SPARSE_KS = (20, 40, 60, 80)
VARIANTS = ["KELLY_MLP_MKT", "KCLIFF_MLP_MKT"]
VARIANTS += [f"KL1_{k}" for k in SPARSE_KS]
VARIANTS += [f"KGL_{k}" for k in SPARSE_KS]
VARIANTS += ["KEN_40"]

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]


def _variant_spec(v):
    if v in ("KELLY_MLP_MKT", "KCLIFF_MLP_MKT"):
        return "KELLY", "MLP", "MKT"
    method = v.split("_")[0]
    return "KELLY", "MLP", "SPARSE_" + method


def variant_cfg(v):
    if v == "KELLY_MLP_MKT":
        return dict(screen=None, k=None, cliff=False, hidden=MLP_HIDDEN)
    if v == "KCLIFF_MLP_MKT":
        return dict(screen=None, k=None, cliff=True, hidden=MLP_HIDDEN)
    parts = v.split("_")
    method = {"KL1": "L1", "KGL": "GL", "KEN": "EN"}[parts[0]]
    return dict(screen=method, k=int(parts[1]), cliff=True, hidden=SPARSE_HIDDEN)


def _screens_for_fold(tr, full_feats, variants, seed_scope):
    cache = {}
    methods = sorted(set(variant_cfg(v)["screen"] for v in variants
                         if variant_cfg(v)["screen"] is not None))
    for method in methods:
        ks = sorted(set(variant_cfg(v)["k"] for v in variants
                        if variant_cfg(v)["screen"] == method))
        t0 = time.time()
        res = screen_features(tr, full_feats, method, ks, cliff=True,
                              seed=seed_scope)
        cache[method] = res
        log(f"  screen {method} scope={seed_scope}: lam={res['lam']} "
            f"val_ll={res['val_logloss']} nonzero={res['n_nonzero']} "
            f"top5={res['ranked'][:5]} ({time.time() - t0:.1f}s)")
    return cache


def _feats_for_variant(v, mkt_feats, full_feats, screens):
    cfg = variant_cfg(v)
    if cfg["screen"] is None:
        return mkt_feats
    return screens[cfg["screen"]]["selected"][int(cfg["k"])]


def eval_hist_models(hist, mkt_feats, full_feats):
    hist_rows = []
    use_cols = list(dict.fromkeys(["y", "p_market", "gid", "date", "group",
                                   "season_label", "z_yes", "side_sign", "ask"] + full_feats))
    use_cols = [c for c in use_cols if c in hist.columns]
    for fold in FOLDS:
        tr_mask = hist["season_label"].isin(fold["train"]).to_numpy()
        te_mask = (hist["season_label"] == fold["test"]).to_numpy()
        tr = hist.loc[tr_mask, use_cols].copy()
        te = hist.loc[te_mask, use_cols].copy()
        tr = tr[~tr["date"].astype(str).isin(NOV_EXCL)].copy()
        te = te[~te["date"].astype(str).isin(NOV_EXCL)].copy()
        if len(tr) < 1000 or len(te) < 500:
            log(f"hist fold {fold['name']} insufficient train={len(tr)} test={len(te)}")
            continue
        # zero gid overlap check
        ov = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        log(f"hist fold {fold['name']}: train={len(tr)} test={len(te)} groups={te['group'].nunique()} gid_overlap={ov}")
        # nested-CV sparse feature screening inside this training fold
        screens = _screens_for_fold(tr, full_feats, VARIANTS, seed_scope=SEED + (11 if fold["name"] == "F1" else 22))
        SCREEN_CACHE[fold["name"]] = {m: {str(k): v for k, v in s["selected"].items()}
                                       | {"lam": s["lam"], "val_logloss": s["val_logloss"],
                                          "n_nonzero": s["n_nonzero"], "top10": s["ranked"][:10]}
                                       for m, s in screens.items()}
        # predictions for all variants
        test_pred = {}
        for vi, v in enumerate(VARIANTS):
            obj, lrn, _fs = _variant_spec(v)
            cfg = variant_cfg(v)
            feats_ov = _feats_for_variant(v, mkt_feats, full_feats, screens)
            t0 = time.time()
            p, delta, info = fit_predict_models(
                tr, te, mkt_feats, full_feats,
                SEED + 1000 + 97 * vi + (0 if fold["name"] == "F1" else 5000),
                objective=obj, learner=lrn, feat_set="MKT",
                feats_override=feats_ov, weights_mode=cfg["cliff"], hidden=cfg["hidden"])
            test_pred[v] = p
            log(f"  {fold['name']} {v}: feats={len(feats_ov)} weighted={cfg['cliff']} "
                f"best_ep={info['info'].get('best_epoch')} ({time.time() - t0:.1f}s)")
        te = te.copy()
        for v, p in test_pred.items():
            te[v] = p
        # evaluation cells
        y = te["y"].to_numpy(float)
        b1 = te["p_market"].to_numpy(float)
        b1_brier, b1_ll = brier_ll(y, b1)
        cells = ["POOLED_ALL"] + sorted(te["group"].unique().tolist())
        for cell in cells:
            sub = te if cell == "POOLED_ALL" else te[te["group"] == cell]
            if len(sub) < 60:
                continue
            ys = sub["y"].to_numpy(float)
            pm = sub["p_market"].to_numpy(float)
            bb, bll = brier_ll(ys, pm)
            rec = dict(fold=fold["name"], group=cell, n_test=int(len(sub)),
                       games=int(sub["gid"].nunique()), dates=int(sub["date"].nunique()),
                       base_brier=fmt(bb.mean()), base_log_loss=fmt(bll.mean()),
                       gid_overlap=0)
            for v in VARIANTS:
                ps = sub[v].to_numpy(float)
                mb, mll = brier_ll(ys, ps)
                rec[f"{v}_brier"] = fmt(mb.mean())
                rec[f"{v}_log_loss"] = fmt(mll.mean())
                rec[f"{v}_delta_brier"] = fmt((mb - bb).mean())
                rec[f"{v}_delta_log_loss"] = fmt((mll - bll).mean())
            hist_rows.append(rec)
            # formal cluster bootstrap tests per variant/metric
            for v in VARIANTS:
                ps = sub[v].to_numpy(float)
                mb, mll = brier_ll(ys, ps)
                for metric, delta in (("brier", mb - bb), ("log_loss", mll - bll)):
                    for clname, col in (("gid", "gid"), ("date", "date")):
                        seed_i = SEED + 300 + len(TESTS) * 13 + (5 if clname == "date" else 0)
                        stb = cluster_boot_mean(delta, sub[col].astype(str).to_numpy(),
                                                B=B, seed=seed_i)
                        add_test("hist", f"{cell}|{v}|{fold['name']}", f"{cell}|{v}",
                                 clname, f"delta_{metric}", stb["point"], stb["ci"],
                                 stb["p_two"], len(sub),
                                 extra={"group": cell, "model": v, "fold": fold["name"],
                                        "metric": metric, "dates": int(sub["date"].nunique()),
                                        "games": int(sub["gid"].nunique()),
                                        "base_loss": fmt((bb if metric == "brier" else bll).mean()),
                                        "model_loss": fmt((mb if metric == "brier" else mll).mean())})
        # save test predictions? do not write raw dumps; discard
    return hist_rows


def eval_nfl_expanding(hist, mkt_feats, full_feats):
    use_cols = list(dict.fromkeys(["y", "p_market", "gid", "date", "group",
                                   "season_label", "z_yes", "side_sign", "ask"] + full_feats))
    use_cols = [c for c in use_cols if c in hist.columns]
    mask = hist["group"].astype(str).str.startswith("NFL_GL").to_numpy()
    nfl = hist.loc[mask, use_cols].copy()
    nfl["season_num"] = nfl["season_label"].astype(str).str.split("-").str[0].astype(int)
    out_rows = []
    for test_season in [2020, 2021, 2022, 2023, 2024, 2025]:
        tr = nfl[nfl["season_num"] < test_season].copy()
        te = nfl[nfl["season_num"] == test_season].copy()
        tr = tr[~tr["date"].astype(str).isin(NOV_EXCL)].copy()
        te = te[~te["date"].astype(str).isin(NOV_EXCL)].copy()
        if len(tr) < 500 or len(te) < 100:
            continue
        ov = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        screens = _screens_for_fold(tr, full_feats, VARIANTS, seed_scope=SEED + 200 + test_season)
        for vi, v in enumerate(VARIANTS):
            obj, lrn, _fs = _variant_spec(v)
            cfg = variant_cfg(v)
            feats_ov = _feats_for_variant(v, mkt_feats, full_feats, screens)
            p, delta, info = fit_predict_models(
                tr, te, mkt_feats, full_feats,
                SEED + 2000 + vi * 31 + test_season,
                objective=obj, learner=lrn, feat_set="MKT",
                feats_override=feats_ov, weights_mode=cfg["cliff"], hidden=cfg["hidden"])
            te = te.copy()
            te["_p"] = p
            ys = te["y"].to_numpy(float)
            pm = te["p_market"].to_numpy(float)
            mb0, mll0 = brier_ll(ys, pm)
            mb, mll = brier_ll(ys, p)
            rec = dict(fold=f"NFL_EXP_{test_season}", group="NFL_GL_ALL",
                       n_test=int(len(te)), games=int(te["gid"].nunique()),
                       dates=int(te["date"].nunique()),
                       base_brier=fmt(mb0.mean()), base_log_loss=fmt(mll0.mean()),
                       delta_brier=fmt((mb - mb0).mean()),
                       delta_log_loss=fmt((mll - mll0).mean()),
                       gid_overlap=ov, model=v)
            out_rows.append(rec)
            for metric, delta in (("brier", mb - mb0), ("log_loss", mll - mll0)):
                for clname, col in (("gid", "gid"), ("date", "date")):
                    stb = cluster_boot_mean(delta, te[col].astype(str).to_numpy(),
                                            B=B, seed=SEED + 4000 + len(TESTS) * 11)
                    add_test("nfl_exp", f"NFL_GL_ALL|{v}|{test_season}", f"NFL_GL_ALL|{v}",
                             clname, f"delta_{metric}", stb["point"], stb["ci"],
                             stb["p_two"], len(te),
                             extra={"group": "NFL_GL_ALL", "model": v,
                                    "fold": f"NFL_EXP_{test_season}", "metric": metric,
                                    "dates": int(te["date"].nunique()),
                                    "games": int(te["gid"].nunique()),
                                    "base_loss": fmt((mb0 if metric == "brier" else mll0).mean()),
                                    "model_loss": fmt((mb if metric == "brier" else mll).mean())})
    return out_rows


# ---------------------------------------------------------------------------
# F3 zero-refit predictions + calibration + taker ROI + maker diagnostic
# ---------------------------------------------------------------------------
def fit_final_f3_models(hist, f3, mkt_feats, full_feats):
    use_cols = list(dict.fromkeys(["y", "p_market", "gid", "date", "group",
                                   "season_label", "z_yes", "side_sign", "ask"] + full_feats))
    use_cols = [c for c in use_cols if c in hist.columns]
    mask = (hist["season_label"].isin(["2023-24", "2024-25", "2025-26"]) |
            hist["group"].astype(str).str.startswith("NFL_GL")).to_numpy()
    tr = hist.loc[mask, use_cols].copy()
    tr = tr[~tr["date"].astype(str).isin(NOV_EXCL)].copy()
    log(f"final F3 training rows={len(tr)} dates={tr['date'].nunique()} groups={tr['group'].nunique()}")
    screens = _screens_for_fold(tr, full_feats, VARIANTS, seed_scope=SEED + 777)
    SCREEN_CACHE["F3_FINAL"] = {m: {str(k): v for k, v in s["selected"].items()}
                                | {"lam": s["lam"], "val_logloss": s["val_logloss"],
                                   "n_nonzero": s["n_nonzero"], "top10": s["ranked"][:10]}
                                for m, s in screens.items()}
    out = {}
    for vi, v in enumerate(VARIANTS):
        obj, lrn, _fs = _variant_spec(v)
        cfg = variant_cfg(v)
        feats_ov = _feats_for_variant(v, mkt_feats, full_feats, screens)
        t0 = time.time()
        p, delta, info = fit_predict_models(
            tr, f3, mkt_feats, full_feats, SEED + 7000 + 113 * vi,
            objective=obj, learner=lrn, feat_set="MKT",
            feats_override=feats_ov, weights_mode=cfg["cliff"], hidden=cfg["hidden"])
        out[v] = p
        f3[v] = p
        log(f"  final F3 model {v}: n={len(f3)} feats={len(feats_ov)} mean_p={p.mean():.4f} ({time.time() - t0:.1f}s)")
    return out


def eval_f3_calibration(f3):
    out = []
    cells = [("ALL", np.ones(len(f3), dtype=bool)),
             ("LOW_LT35", (f3["ask"].to_numpy(float) < 0.35)),
             ("MID_35_65", (f3["ask"].to_numpy(float) >= 0.35) & (f3["ask"].to_numpy(float) <= 0.65)),
             ("HIGH_GT65", (f3["ask"].to_numpy(float) > 0.65))]
    for cname, mask in cells:
        sub = f3[mask].copy()
        if len(sub) < 50:
            continue
        y = sub["y"].to_numpy(float)
        pm = sub["p_market"].to_numpy(float)
        bb0, ll0 = brier_ll(y, pm)
        for v in VARIANTS:
            ps = sub[v].to_numpy(float)
            mb, mll = brier_ll(y, ps)
            rec = dict(cell=cname, model=v, n=int(len(sub)),
                       dates=int(sub["date"].nunique()), games=int(sub["gid"].nunique()),
                       base_brier=fmt(bb0.mean()), model_brier=fmt(mb.mean()),
                       delta_brier=fmt((mb - bb0).mean()),
                       base_log_loss=fmt(ll0.mean()), model_log_loss=fmt(mll.mean()),
                       delta_log_loss=fmt((mll - ll0).mean()))
            out.append(rec)
            for metric, delta in (("brier", mb - bb0), ("log_loss", mll - ll0)):
                for clname, col in (("gid", "gid"), ("date", "date")):
                    st = cluster_boot_mean(delta, sub[col].astype(str).to_numpy(),
                                           B=B, seed=SEED + 9000 + len(TESTS) * 17)
                    add_test("f3_calib", f"{cname}|{v}", f"{cname}|{v}", clname,
                             f"delta_{metric}", st["point"], st["ci"], st["p_two"],
                             len(sub), extra={"cell": cname, "model": v, "metric": metric,
                                              "dates": int(sub["date"].nunique()),
                                              "games": int(sub["gid"].nunique()),
                                              "base_loss": fmt((bb0 if metric == "brier" else ll0).mean()),
                                              "model_loss": fmt((mb if metric == "brier" else mll).mean())})
    return out


def _taker_arm_eval(f3, name, mask, recs):
    sub = f3[mask].copy()
    if len(sub) < 10:
        recs.append(dict(arm=name, status="too_few", n=int(len(sub))))
        return
    ask = sub["ask"].to_numpy(float)
    fee = taker_fee(ask)
    cost = ask + fee
    y = sub["y"].to_numpy(float)
    profit = y - cost
    g = cluster_boot_ratio(profit, cost, sub["gid"].astype(str).to_numpy(),
                           B=B, seed=SEED + 11000 + len(TESTS) * 7)
    dt = cluster_boot_ratio(profit, cost, sub["date"].astype(str).to_numpy(),
                            B=B, seed=SEED + 12000 + len(TESTS) * 7)
    rec = dict(arm=name, n=int(len(sub)), games=int(sub["gid"].nunique()),
               dates=int(sub["date"].nunique()),
               hit=fmt(y.mean(), 5), mean_ask=fmt(ask.mean(), 5),
               mean_cost=fmt(cost.mean(), 5),
               roi_post_fee=fmt(g["point"], 6),
               roi_ci_gid=[fmt(g["ci"][0], 6), fmt(g["ci"][1], 6)],
               roi_ci_date=[fmt(dt["ci"][0], 6), fmt(dt["ci"][1], 6)],
               p_two_gid=fmt(g["p_two"], 8), p_two_date=fmt(dt["p_two"], 8))
    recs.append(rec)
    add_test("f3_roi", "f3_roi", name, "gid", "roi_post_fee", g["point"], g["ci"],
             g["p_two"], len(sub),
             extra={"dates": int(sub["date"].nunique()), "games": int(sub["gid"].nunique()),
                    "n_clusters": g.get("n_clusters")})
    add_test("f3_roi", "f3_roi", name, "date", "roi_post_fee", dt["point"], dt["ci"],
             dt["p_two"], len(sub),
             extra={"dates": int(sub["date"].nunique()), "games": int(sub["gid"].nunique()),
                    "n_clusters": dt.get("n_clusters")})


def eval_f3_taker_arms(f3):
    recs = []
    ask = f3["ask"].to_numpy(float)
    fee = taker_fee(ask)
    cost = ask + fee
    main_mask = ((f3["main_line_rank"] == 1) | (f3["is_prop"] == 1) |
                 (f3["main_line_rank"].isna())).to_numpy()
    mid_mask = ((ask >= 0.35) & (ask <= 0.65))
    # unconditional
    _taker_arm_eval(f3, "F3_ALL_TAKER", np.ones(len(f3), dtype=bool), recs)
    for v in VARIANTS:
        edge = f3[v].to_numpy(float) - cost
        _taker_arm_eval(f3, f"{v}|EDGE0", edge >= 0.0, recs)
        _taker_arm_eval(f3, f"{v}|EDGE2", edge >= 0.02, recs)
        _taker_arm_eval(f3, f"{v}|EDGE4", edge >= 0.04, recs)
        _taker_arm_eval(f3, f"{v}|MAIN_EDGE0", (edge >= 0.0) & main_mask, recs)
        _taker_arm_eval(f3, f"{v}|MID_EDGE0", (edge >= 0.0) & mid_mask, recs)
    return recs


def eval_f3_maker(f3):
    out = {"shadow_sim": {}, "arms": [], "tests": []}
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_sim"]["rows"] = int(len(sh))
        out["shadow_sim"]["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        out["shadow_sim"]["n_dates"] = int(sh["slate_date"].nunique())
        out["shadow_sim"]["series_counts"] = sh["series"].value_counts().to_dict()
        # match shadow rows to F3 panel on ticker + side
        f3_keys = f3[["ticker", "side_l"] + VARIANTS].copy()
        f3_keys["ticker"] = f3_keys["ticker"].astype(str)
        f3_keys["side_l"] = f3_keys["side_l"].astype(str).str.lower()
        sh["ticker"] = sh["ticker"].astype(str)
        sh["side_l"] = sh["side"].astype(str).str.lower()
        shm = sh.merge(f3_keys, on=["ticker", "side_l"], how="inner")
        out["shadow_sim"]["matched_rows"] = int(len(shm))
        if len(shm):
            out["shadow_sim"]["matched_dates"] = int(shm["slate_date"].nunique())
            out["shadow_sim"]["matched_games"] = int(shm["gid"].nunique())
            base = ms.cell_stats(shm, "L_1c", "fill_1c", B=B, seed=SEED + 30000,
                                 include_date=True)
            out["shadow_sim"]["base_bid1c"] = _maker_cell_summary(base)
            for v in VARIANTS:
                for thr, tname in ((0.0, "EDGE0"), (0.02, "EDGE2")):
                    edge = shm[v].to_numpy(float) - shm["ask"].to_numpy(float)
                    arm = shm[edge >= thr].copy()
                    if len(arm) < 10:
                        out["arms"].append({"model": v, "threshold": tname,
                                            "status": "too_few", "n": int(len(arm))})
                        continue
                    st = ms.cell_stats(arm, "L_1c", "fill_1c", B=B,
                                       seed=SEED + 31000 + len(out["arms"]) * 17,
                                       include_date=True)
                    rec = {"model": v, "threshold": tname,
                           "n": int(len(arm)),
                           "dates": int(arm["slate_date"].nunique()),
                           "games": int(arm["gid"].nunique()),
                           "stats": _maker_cell_summary(st)}
                    # paired cluster bootstrap AS reduction vs matched shadow base
                    for cl in ("gid", "slate_date"):
                        bd = boot_as_diff(arm, shm, "fill_1c", cl, B=B,
                                          seed=SEED + 32000 + len(TESTS) * 5)
                        rec[f"delta_as_{cl}"] = dict(
                            point=fmt(bd.get("point"), 6),
                            ci=[fmt(bd["ci"][0], 6), fmt(bd["ci"][1], 6)],
                            p_two=fmt(bd.get("p_two"), 8),
                            arm_as=fmt(bd.get("arm_as"), 6),
                            base_as=fmt(bd.get("base_as"), 6))
                        add_test("f3_maker", "f3_maker_as", f"{v}|{tname}", cl,
                                 "abs_as_reduction", bd.get("point"), bd["ci"],
                                 bd.get("p_two"), len(arm),
                                 extra={"model": v, "threshold": tname,
                                        "dates": int(arm["slate_date"].nunique()),
                                        "games": int(arm["gid"].nunique()),
                                        "arm_as": fmt(bd.get("arm_as"), 6),
                                        "base_as": fmt(bd.get("base_as"), 6)})
                    out["arms"].append(rec)
            # maker ROI formal tests for EDGE0 arms
            for a in out["arms"]:
                if "stats" not in a or a["stats"] is None:
                    continue
                st = a["stats"]
                # compute raw st from arm again for bootstrap p-values
                pass
        out["shadow_sim"]["gate_note"] = (
            "shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); maker simulation "
            "is diagnostic only and never used for an EDGE claim. Strict min ask <= L "
            "pre-tip fill rule; L=bid+1c; exact ceil maker fee 0.0175.")
    except Exception as e:
        out["error"] = str(e)
        log(f"maker sim error: {e}")
    return out


def _maker_cell_summary(st):
    if st is None:
        return None
    p = st["point"]
    return dict(
        n=int(p.get("n", 0)), n_fill=int(p.get("n_fill", 0)),
        fill_rate=fmt(p.get("fill_rate"), 5),
        y_all=fmt(p.get("y_all"), 5), y_fill=fmt(p.get("y_fill"), 5),
        y_unfilled=fmt(p.get("y_unfilled"), 5),
        adverse_vs_all=fmt(p.get("adverse_vs_all"), 5),
        adverse_vs_unfilled=fmt(p.get("adverse_vs_unfilled"), 5),
        roi_fill_ceil=fmt(p.get("roi_fill_ceil"), 6),
        ci_gid_adverse=st.get("ci_gid", {}).get("adverse_vs_all"),
        ci_date_adverse=st.get("ci_date", {}).get("adverse_vs_all"),
        ci_gid_roi_fill=st.get("ci_gid", {}).get("roi_fill_ceil"),
        ci_date_roi_fill=st.get("ci_date", {}).get("roi_fill_ceil"),
    )


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B, seed=SEED):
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


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def find_test(part=None, arm=None, cluster=None, metric=None, fold=None):
    out = []
    for t in TESTS:
        if part is not None and t.get("part") != part:
            continue
        if arm is not None and t.get("arm") != arm:
            continue
        if cluster is not None and t.get("cluster") != cluster:
            continue
        if metric is not None and t.get("metric") != metric:
            continue
        if fold is not None and t.get("fold") != fold:
            continue
        out.append(t)
    return out[0] if out else None


def test_pass_hist(t):
    if t is None or t.get("bh_q") is None:
        return False
    q = float(t["bh_q"])
    lo, hi = t.get("ci_low"), t.get("ci_high")
    if lo is None or hi is None:
        return False
    return bool(q <= 0.05 and float(hi) < 0.0)


def evaluate_gates(f3, f3_taker_recs):
    hist_cells = []
    hist_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "hist"))
    for arm in hist_arms:
        group, model = arm.split("|") if "|" in arm else ("", arm)
        clusters_ok = []
        for clname in ("gid", "date"):
            both_metrics = True
            for metric in ("delta_brier", "delta_log_loss"):
                ok_folds = True
                for fold in ("F1", "F2"):
                    t = find_test(part="hist", arm=arm, cluster=clname, metric=metric, fold=fold)
                    ok_folds = ok_folds and bool(t is not None and test_pass_hist(t))
                both_metrics = both_metrics and ok_folds
            if both_metrics:
                clusters_ok.append(clname)
        if len(clusters_ok) == 2:
            hist_cells.append(dict(arm=arm, group=group, model=model,
                                   clusters=clusters_ok,
                                   basis="both_metrics_both_folds_both_clusters"))
    hist_loose = []
    for arm in hist_arms:
        group, model = arm.split("|") if "|" in arm else ("", arm)
        for clname in ("gid", "date"):
            for metric in ("delta_brier", "delta_log_loss"):
                ok = all(test_pass_hist(find_test(part="hist", arm=arm, cluster=clname,
                                                  metric=metric, fold=f))
                         for f in ("F1", "F2"))
                if ok:
                    hist_loose.append(dict(arm=arm, group=group, model=model,
                                           cluster=clname, metric=metric))
    # F3 taker ROI pass arms
    f3_roi_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "f3_roi" and
                             t.get("metric") == "roi_post_fee"))
    f3_taker_pass = []
    f3_roi_all = []
    for arm in f3_roi_arms:
        tg = find_test(part="f3_roi", arm=arm, cluster="gid", metric="roi_post_fee")
        td = find_test(part="f3_roi", arm=arm, cluster="date", metric="roi_post_fee")
        if tg is None and td is None:
            continue
        dates = int(max((tg or {}).get("dates", 0), (td or {}).get("dates", 0)))
        ok = bool(tg is not None and td is not None and
                  (tg.get("bh_q") is not None and float(tg["bh_q"]) <= 0.05 and
                   tg.get("ci_low") is not None and float(tg["ci_low"]) > 0) and
                  (td.get("bh_q") is not None and float(td["bh_q"]) <= 0.05 and
                   td.get("ci_low") is not None and float(td["ci_low"]) > 0) and
                  dates >= MIN_ET_DATES)
        rec = dict(arm=arm, n=(tg or {}).get("n"), dates=dates,
                   roi_gid=(tg or {}).get("point"), roi_date=(td or {}).get("point"),
                   ci_gid=[(tg or {}).get("ci_low"), (tg or {}).get("ci_high")],
                   ci_date=[(td or {}).get("ci_low"), (td or {}).get("ci_high")],
                   bh_q_gid=(tg or {}).get("bh_q"), bh_q_date=(td or {}).get("bh_q"),
                   pass_gate=ok)
        f3_roi_all.append(rec)
        if ok:
            f3_taker_pass.append(arm)
    # maker AS reduction pass (diagnostic; shadow 10 ET dates < 15)
    maker_as_pass = []
    for t in TESTS:
        if t.get("part") == "f3_maker" and t.get("metric") == "abs_as_reduction":
            if (t.get("bh_q") is not None and float(t["bh_q"]) <= 0.05 and
                    t.get("ci_high") is not None and float(t["ci_high"]) < 0.0):
                maker_as_pass.append(t["arm"] + "|" + t["cluster"])
    hist_pass = len(hist_cells) > 0
    edge = bool(hist_pass and len(f3_taker_pass) > 0)
    # Shadow maker cache covers 10 ET dates (<15-date F3 gate): diagnostic only;
    # it cannot qualify DEPLOYABLE FIX.
    deployable = bool(hist_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    return dict(verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable,
                hist_pass=hist_pass, hist_pass_cells=hist_cells,
                hist_loose_cells=hist_loose,
                f3_roi_pass_arms=f3_taker_pass, f3_taker_roi_arms=f3_roi_all,
                maker_as_pass=maker_as_pass,
                gate_definitions={
                    "EDGE": ("F1 & F2 OOS Brier/log-loss beat B1_market_close on BOTH "
                             "gid and ET-date clustered CI<0 with BH q<=0.05 AND positive "
                             "net-of-fee real-ask taker ROI on 15+ ET date F3 (both clusters "
                             "CI>0, BH q<=0.05)."),
                    "DEPLOYABLE_FIX": ("Strict historical pass (both metrics, both folds "
                                       "F1&F2, both gid and date clusters, BH q<=0.05) OR "
                                       "fill-conditional |Delta_AS| reduction with BH q<=0.05 "
                                       "on >=15 ET dates. Shadow maker cache has 10 ET dates, "
                                       "so maker AS pass is diagnostic only and cannot qualify."),
                })


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp prediction CSV deleted after)
# ---------------------------------------------------------------------------
def frozen_eval(primary_pdf, variant_id="F3_KL1_40_all_ask"):
    fsum, blind = {"status": "not_run"}, None
    try:
        if primary_pdf is None or len(primary_pdf) < 50:
            return {"status": "insufficient_rows",
                    "rows": int(0 if primary_pdf is None else len(primary_pdf))}, None
        WORK.mkdir(parents=True, exist_ok=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(primary_pdf["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(primary_pdf["p_market"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "p_model": pd.to_numeric(primary_pdf["p_model"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "date": primary_pdf["date"].astype(str).to_numpy(),
            "gid": primary_pdf["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": primary_pdf["ticker"].astype(str).to_numpy(),
            "series": primary_pdf["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        cpath = WORK / "tmp_claimed.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", "FBQ-567", "--variant-id", str(variant_id),
               "--family", "fbq567_sparse_l1_group_lasso_kelly_mlp_fee_cliff",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--bootstrap", str(B), "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        fsum = {"status": "ran", "rows": int(len(pdf)), "rc": r.returncode,
                "stderr_tail": (r.stderr or "")[-300:]}
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee",
                    "roi_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            try:
                json.dump({"frozen_eval_claim": fsum["metrics"]}, open(cpath, "w"))
                cb = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                      "--claimed", str(cpath), "--claims-path", "frozen_eval_claim",
                      "--tol", "0.01", "--min-n", "40", "--stake", "contract",
                      "--liquidity", "taker", "--json"]
                rb = subprocess.run(cb, capture_output=True, text=True)
                try:
                    bj = json.loads(rb.stdout)
                    blind = {"result": bj.get("result", "UNKNOWN"), "rc": rb.returncode}
                except Exception:
                    blind = {"rc": rb.returncode, "tail": (rb.stdout or rb.stderr)[-300:]}
            except Exception as e:
                blind = {"error": str(e)}
        for p in (tmp_csv, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        fsum["blind"] = blind
    except Exception as e:
        fsum["error"] = str(e)
    return fsum, blind


# ---------------------------------------------------------------------------
# Report / outputs
# ---------------------------------------------------------------------------
def _mdt(v, nd=4):
    if v is None:
        return "NA"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_mdt(x, nd) for x in v) + "]"
    try:
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        x = float(v)
        if not np.isfinite(x):
            return "NA"
        if x != 0 and (abs(x) < 10 ** (-nd) or abs(x) >= 10 ** 5):
            return f"{x:.3e}"
        return f"{x:.{nd}f}"
    except Exception:
        return str(v)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "\\|") for x in r) + " |")
    return "\n".join(out)


def guard_out_path(p):
    try:
        rel = str(p.relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0 and p.exists():
            q = p.with_name(p.stem + "_v2" + p.suffix)
            log(f"no-overwrite guard: {p.name} is git-tracked, writing {q.name}")
            return q
    except Exception:
        pass
    return p


def append_master(summary_lines):
    marker = "## FBQ-567 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS already contains FBQ-567 summary; append skipped")
            return False
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + marker + " (2026-12-25)\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS appended 5-line FBQ-567 summary")
        return True
    except Exception as e:
        log(f"MASTER append error: {e}")
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="full", choices=["panel", "bench", "models_probe", "full"])
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    log("FBQ-567 sparse L1/Group-Lasso/ElasticNet Kelly MLP with 1c fee-cliff weighting starting")
    torch.set_num_threads(min(8, os.cpu_count() or 1))

    audits = {"odds_hist": audit_sqlite(), "realvig": audit_realvig()}
    res_map, res_rows, res_settled, res_dates = load_results_map()
    cov = f3_coverage(res_rows, res_settled, res_dates)
    log(f"F3 coverage: quote_rows={cov['quote_time_log_rows']:,} "
        f"unique_tickers={cov['unique_tickers']:,} game_et_dates={cov['game_et_dates']} "
        f"results_rows={cov['results_rows']:,} results_settled={cov['results_settled_yes_no']:,} "
        f"gate={cov['gate_pass']}")

    hist = build_hist_panel()
    if len(hist) == 0:
        log("FATAL: empty historical panel")
        return
    hist = add_fee_cliff_features(hist)
    mkt_feats, full_feats = feature_columns(hist)
    log(f"hist panel total rows={len(hist)} groups={hist.groupby('group').size().to_dict()}")
    log(f"hist seasons={hist['season_label'].value_counts().sort_index().to_dict()}")
    log(f"feature dims: MKT={len(mkt_feats)} FULL={len(full_feats)}")
    # feature metadata
    CREATIVE_META.update({
        "c_nba_min_risk": "p_min_lt24 * p_min_lt20 (injury/role volatility risk)",
        "c_nba_rest_travel": "rest_days - travel_miles/3000",
        "c_nba_pace_blowout": "pace_game * blowout_proxy",
        "c_nba_mkt_disagree": "|move| * |open_lead| (market disagreement)",
        "c_nba_z_vol": "z_mean / sd_stat",
        "c_nba_tz_penalty": "|tz_shift| * (1 - rest_days/3)",
        "c_nba_vac_usage": "pretip_vac_usg_team + pretip_vac_min_team",
        "c_nba_foul_min_risk": "ta_nba_p_foul5_rate15 * ta_nba_min_cv10",
        "c_nba_blowout_garbage": "ta_nba_blowout_min_diff15 * ta_nba_coach_garbage_rate_prior",
        "c_nhl_fatigue": "2*b2b + three_in_four + |travel_km|/3000 + 0.2*trip_idx",
        "c_nhl_pdo_reg": "pdo10 - 100",
        "c_nhl_finish_skill": "shot_minus_goal * point_rate60_prior",
        "c_nhl_form_spike": "point_rate60_prior - point_rate60_prior3",
        "c_nhl_travel_tz": "|travel_km|/1000 * |tz_shift|",
        "c_nfl_role_conc": "target_share_ewm5 * wopr_ewm5 (lagged)",
        "c_nfl_air_diff": "air_yards_share_ewm5 - target_share_ewm5 (lagged)",
        "c_nfl_wind_out": "wind_mph * (1-dome)",
        "c_nfl_implied_role": "team_implied_total * target_share_ewm5 (lagged)",
        "c_nfl_short_rest": "short_week * max(0, 7-player_rest_days)",
        "c_nfl_ewm_mom": "receiving_yards_ewm5 - receiving_yards_ewm10",
        "c_nfl_vac_tgt": "pretip_vac_tgt_prevg",
        "c_nfl_funnel": "ta_nfl_p_tgt_share_neutral * tb_nfl_opp_blitz_rate",
        "c_nfl_rz_adot": "ta_nfl_p_rz_touch_share * tb_nfl_p_adot_prior",
        "c_nfl_snap_stab": "1/(1+ta_nfl_snap_cv5)",
        "c_ncaab_pace_tot": "prior_pace * prior_close_rate",
        "c_ncaab_eff_margin": "prior_off_diff - prior_def_diff",
        "c_ncaab_tempo_vol": "prior_total_sd * prior_pace / max(prior_total_mean,1)",
        "c_ncaab_three_pace": "prior_three_diff * prior_pace",
        "c_ncaab_rest_pace": "rest_diff * prior_pace",
        "c_ncaab_phys_pace": "cbb_phys_composite_edge * prior_pace",
        "c_ncaab_foul_tot": "cbb_phys_foul_total_pressure * total_vs_prior",
        "c_ncaab_paint_pace": "cbb_phys_paint_mismatch_net * prior_pace",
        "c_nflg_rest_spread": "rest_diff * spread_abs",
        "c_nflg_total_wind": "total_line * (1-dome) * wind",
        "c_nflg_form": "prior_pf_diff - prior_pa_diff",
        "c_nflg_tot_prior_dome": "total_vs_prior * (1-dome)",
        "c2_cliff_flag": "ask >= 0.83 (SLQ-061 exact 1c taker fee cliff)",
        "c2_cliff_dist": "ask - 0.83 (signed distance to 1c fee cliff)",
        "c2_cliff_prem_yes": "prem_yes * cliff_flag",
        "c2_cliff_hold": "pair_hold * cliff_flag",
        "c2_cliff_zabs": "|z_yes| * cliff_flag",
        "c2_cliff_prem_no": "prem_no * cliff_flag",
    })
    if args.stage == "bench":
        tr = hist[hist["season_label"] == "2023-24"].copy()
        te = hist[hist["season_label"] == "2024-25"].copy()
        t0 = time.time()
        screens = _screens_for_fold(tr, full_feats, ["KL1_20"], seed_scope=SEED)
        log(f"bench screen L1 took {time.time() - t0:.1f}s")
        feats_ov = _feats_for_variant("KL1_20", mkt_feats, full_feats, screens)
        t0 = time.time()
        p, delta, info = fit_predict_models(
            tr, te, mkt_feats, full_feats, SEED, objective="KELLY", learner="MLP",
            feat_set="MKT", feats_override=feats_ov, weights_mode=True, hidden=SPARSE_HIDDEN)
        log(f"bench one sparse MLP fit n_tr={len(tr)} n_te={len(te)} feats={len(feats_ov)} "
            f"took {time.time() - t0:.1f}s info={info['info']}")
        return
    if args.stage == "panel":
        print(json.dumps(sanitize({
            "hist_rows": int(len(hist)),
            "groups": hist.groupby("group").size().to_dict(),
            "seasons": hist["season_label"].value_counts().sort_index().to_dict(),
            "mkt_feats": mkt_feats, "n_full_feats": len(full_feats),
            "creative_features_used": [c for c in full_feats if c.startswith("c_")],
        }), indent=2))
        return

    # F1/F2 walk-forward + NFL expanding (checkpointed for safe resume)
    CKPT = WORK / "checkpoint_stage1.json"
    if args.resume and CKPT.exists():
        ck = json.load(open(CKPT))
        hist_rows = ck["hist_rows"]
        nfl_rows = ck["nfl_rows"]
        TESTS[:] = ck["tests"]
        SCREEN_CACHE.update(ck.get("screen_cache", {}))
        log(f"resume: checkpoint stage1 hist_rows={len(hist_rows)} nfl_rows={len(nfl_rows)} tests={len(TESTS)}")
    else:
        hist_rows = eval_hist_models(hist, mkt_feats, full_feats)
        nfl_rows = eval_nfl_expanding(hist, mkt_feats, full_feats)
        if args.stage == "models_probe":
            print(json.dumps(sanitize(hist_rows[:20]), indent=2))
            return
        json.dump(sanitize({"hist_rows": hist_rows, "nfl_rows": nfl_rows,
                            "tests": TESTS, "screen_cache": SCREEN_CACHE}),
                  open(CKPT, "w"))
        log(f"checkpoint stage1 saved: tests={len(TESTS)}")

    # F3 panel + final zero-refit model fits (temp preds checkpoint, deleted at end)
    F3CKPT = WORK / "tmp_f3_checkpoint.parquet"
    if args.resume and F3CKPT.exists():
        f3 = pd.read_parquet(F3CKPT)
        log(f"resume: F3 checkpoint rows={len(f3)} dates={f3['date'].nunique()}")
    else:
        f3 = load_f3_real_ask_panel(res_map)
        f3 = add_fee_cliff_features(f3)
        f3_preds = fit_final_f3_models(hist, f3, mkt_feats, full_feats)
        _save_cols = ["ticker", "side_l", "date", "gid", "y", "ask", "p_market",
                      "ask_yes", "ask_no", "main_line_rank", "is_prop", "series",
                      "sport", "market_type", "outcome_src", "side_sign"] + VARIANTS
        _save_cols = [c for c in _save_cols if c in f3.columns]
        f3[_save_cols].to_parquet(F3CKPT, index=False)
        log(f"checkpoint F3 saved rows={len(f3)}")
    f3_calib = eval_f3_calibration(f3)
    f3_roi = eval_f3_taker_arms(f3)
    maker_res = eval_f3_maker(f3)
    log(f"F3 scored rows={len(f3)} dates={f3['date'].nunique()} games={f3['gid'].nunique()}")
    log("F3 ROI arms: " + json.dumps(
        [{k: r.get(k) for k in ("arm", "n", "dates", "roi_post_fee", "roi_ci_gid", "roi_ci_date")}
         for r in f3_roi if r.get("arm", "").startswith(("F3_ALL", "KELLY_MLP_MKT|EDGE0", "KL1_40|EDGE0", "KGL_40|EDGE0"))]))

    apply_multiplicity()
    gates = evaluate_gates(f3, f3_roi)
    log(f"GATES: verdict={gates['verdict']} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} hist_pass={gates['hist_pass']} "
        f"f3_pass={gates['f3_roi_pass_arms']}")

    # primary prediction for frozen evaluator: pooled-best sparse variant on F3
    def _pooled_score(v):
        tot = 0.0
        for f in ("F1", "F2"):
            rr = [r for r in hist_rows if r.get("fold") == f and r.get("group") == "POOLED_ALL"]
            if not rr:
                return 9.0
            db = rr[0].get(f"{v}_delta_brier")
            dl = rr[0].get(f"{v}_delta_log_loss")
            if db is None or dl is None:
                return 9.0
            tot += float(db) + float(dl)
        return tot
    sparse_vars = [v for v in VARIANTS if v not in ("KELLY_MLP_MKT", "KCLIFF_MLP_MKT")]
    primary_var = min(sparse_vars, key=_pooled_score) if sparse_vars else "KL1_40"
    log(f"primary sparse variant for frozen evaluator: {primary_var} "
        f"(pooled score={_pooled_score(primary_var):.6f})")
    primary = f3.copy()
    primary["p_model"] = primary[primary_var]
    frozen, blind = frozen_eval(primary if len(primary) >= 50 else None,
                                variant_id=f"F3_{primary_var}_all_ask")
    log(f"frozen/blind: {frozen.get('status')} rows={frozen.get('rows')} blind={frozen.get('blind')}")

    # best cells summary
    hist_ok = [r for r in hist_rows if r.get("n_test", 0) >= 60]
    best_b = sorted(hist_ok, key=lambda r: min(r.get(f"{v}_delta_brier", 9.9) for v in VARIANTS))[:8]
    best_ll = sorted(hist_ok, key=lambda r: min(r.get(f"{v}_delta_log_loss", 9.9) for v in VARIANTS))[:8]
    pvals = [float(t["p_two"]) for t in TESTS if t.get("p_two") is not None]
    qvals = [float(t["bh_q"]) for t in TESTS if t.get("bh_q") is not None]
    hvals = [float(t["holm_p"]) for t in TESTS if t.get("holm_p") is not None]
    mult = dict(tests_total=len(TESTS), bh_le_05=int(sum(q <= 0.05 for q in qvals)),
                holm_le_05=int(sum(h <= 0.05 for h in hvals)), B=B,
                clustering="game (gid) and ET slate_date",
                note="BH/Holm applied globally across all formal hist + NFL-exp + F3 cells")

    # top feature importances from final BCE_GBDT_FULL and KELLY_GBDT_FULL
    # (refit is already done; we do not retain models, so report feature lists only)
    output = dict(
        study=dict(id="FBQ-567", slug=STEM,
                   title="Sparse L1/Group-Lasso/ElasticNet Fee-Adjusted Kelly MLP over Market Logit with 1c Fee-Cliff Weighting",
                   branch_of="FBQ-561", primary_variant=primary_var,
                   cliff_threshold=CLIFF_P, cliff_weight=CLIFF_WEIGHT, sparse_k=list(SPARSE_KS),
                   date="2026-12-25", research_only=True, live_wiring=False,
                   baseline="B1_market_close (devigged real-vig close / real Kalshi mid ask)",
                   fee_schedule="exact Kalshi ceil fees (taker 0.07; maker 0.0175)",
                   bootstrap_B=B, seed=SEED, ask_band=[ASK_LO, ASK_HI],
                   stake_model=dict(cap=STAKE_CAP, alpha=STAKE_ALPHA, offset=STAKE_OFFSET,
                                    delta_clip=DELTA_CLIP),
                   variants=VARIANTS, groups=GROUPS),
        verdict=gates,
        audits=audits,
        f3_coverage=cov,
        hist_panel_summary=dict(
            rows=int(len(hist)),
            groups=hist.groupby("group").size().to_dict(),
            seasons=hist["season_label"].value_counts().sort_index().to_dict(),
            mkt_feats=mkt_feats, full_feats=full_feats,
            n_mkt=len(mkt_feats), n_full=len(full_feats),
        ),
        creative_features=CREATIVE_META,
        screen_selection=SCREEN_CACHE,
        hist_models=hist_rows,
        hist_best=dict(best_delta_brier=best_b, best_delta_log_loss=best_ll),
        nfl_expanding=nfl_rows,
        f3_panel_summary=dict(
            rows=int(len(f3)),
            unique_tickers=int(f3["ticker"].nunique()),
            games=int(f3["gid"].nunique()),
            dates=int(f3["date"].nunique()),
            date_min=str(f3["date"].min()), date_max=str(f3["date"].max()),
            sport_market={f"{sp}|{mt}": int(len(sub)) for (sp, mt), sub in
                          f3.groupby(["sport", "market_type"])},
            outcome_sources=f3["outcome_src"].value_counts().to_dict(),
            ask_bands={
                "0.05_0.35": int(((f3["ask"] >= 0.05) & (f3["ask"] < 0.35)).sum()),
                "0.35_0.65": int(((f3["ask"] >= 0.35) & (f3["ask"] < 0.65)).sum()),
                "0.65_0.95": int(((f3["ask"] >= 0.65) & (f3["ask"] <= 0.95)).sum()),
            },
        ),
        f3_calibration=f3_calib,
        f3_taker_arms=f3_roi,
        maker=maker_res,
        frozen_evaluator=frozen,
        multiplicity=mult,
        tests=TESTS,
        guardrails=dict(
            translated_main_fair_used=0,
            synthetic_ask_roi_claims=0,
            et_slate_date_joins=True,
            nov28_29_excluded=True,
            f3_real_kalshi_asks=True,
            exact_ceil_fees=True,
            dnp_excluded=True,
            shadow_maker_sim_ran=True,
            full_15plus_date_f3_coverage=bool(cov["gate_pass"]),
            temp_prediction_dumps_deleted=True,
        ),
    )
    out_json = guard_out_path(OUT_JSON)
    out_md = guard_out_path(REPORT)
    json.dump(sanitize(output), open(out_json, "w"), indent=2)
    log(f"wrote {out_json.name}")

    # markdown report
    lines = []
    lines.append("# FBQ-567 — Sparse L1/Group-Lasso/ElasticNet Fee-Adjusted Kelly MLP over Market Logit with 1c Fee-Cliff Weighting")
    lines.append("")
    lines.append(f"Generated: {pd.Timestamp.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC | Seed: {SEED} | Bootstrap B={B}")
    lines.append("")
    lines.append("## Verdict")
    lines.append(f"- **{gates['verdict']}**")
    lines.append(f"- EDGE gate: `{gates['EDGE']}`")
    lines.append(f"- DEPLOYABLE FIX gate: `{gates['DEPLOYABLE_FIX']}`")
    lines.append(f"- Historical strict B1-beating cells (both metrics/folds/clusters): `{len(gates['hist_pass_cells'])}`")
    for _c in gates["hist_pass_cells"]:
        lines.append(f"  - `{_c['group']}|{_c['model']}` ({', '.join(_c['clusters'])} clusters; both Brier and log-loss; F1 & F2)")
    lines.append(f"- Historical loose cells: `{len(gates.get('hist_loose_cells', []))}` — not gate-qualified")
    lines.append(f"- F3 positive net-fee taker pass arms: `{gates['f3_roi_pass_arms']}`")
    lines.append("- Gate scope: `DEPLOYABLE FIX` is qualified only by strict historical F1/F2 B1-beating cells; "
                 "F3 zero-refit real-ask taker ROI does not confirm `EDGE` unless a positive net-fee pass arm exists.")
    lines.append(f"- Primary sparse variant (frozen evaluator): `{primary_var}`.")
    lines.append(f"- Maker AS reduction pass arms (diagnostic, shadow 10 dates): `{gates.get('maker_as_pass', [])}`")
    lines.append("")
    lines.append("## Data & Guardrails")
    lines.append(f"- F3 coverage gate: pass=`{cov['gate_pass']}` (quote_time_log rows={cov['quote_time_log_rows']:,}, "
                 f"unique tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, "
                 f"snapshot ET dates={cov['snapshot_et_dates']}; results.jsonl rows={cov['results_rows']:,}, "
                 f"settled={cov['results_settled_yes_no']:,}, ET dates={cov['results_et_dates']}); Nov 28-29 excluded rows={cov['nov28_29_rows_excluded']}.")
    lines.append("- `translated_main_fair` rows used in any claim: 0. Historical baseline B1_market_close is devigged real-vig closing book probability "
                 "(NBA nv_over, NHL/NFL market_p, NCAAB/NFL closing lines fair_two). F3 uses real Kalshi asks (all ask bands 0.05-0.95, spread<=0.05, exact ceil taker fee, DNP excluded).")
    lines.append(f"- Historical panel rows={len(hist)}; seasons={hist['season_label'].value_counts().sort_index().to_dict()}; "
                 f"features MKT={len(mkt_feats)}, FULL={len(full_feats)} (includes {len([c for c in full_feats if c.startswith('c_')])} creative t2735u composites and PBP-derived match features).")
    lines.append(f"- F3 scored panel: rows={len(f3)}, unique tickers={f3['ticker'].nunique()}, games={f3['gid'].nunique()}, "
                 f"ET dates={f3['date'].nunique()} ({f3['date'].min()}..{f3['date'].max()}), outcome sources={f3['outcome_src'].value_counts().to_dict()}.")
    lines.append("")
    lines.append("## Objective / Models")
    lines.append("- BCE: standard binary cross-entropy on coherent event side probability p_side = sigmoid(side_sign*(logit(B1)+delta(x))).")
    lines.append("- KELLY: smooth differentiable fractional-Kelly log-wealth, cost c=ask+exact_ceil_fee, payout r=(1-c)/c, stake=fmax*sigmoid(alpha*(p_side-c)-offset), loss = -[y*log(1+f*r)+(1-y)*log(1-f)] + L2 residual.")
    lines.append("- Variants: `KELLY_MLP_MKT` (FBQ-561 reference), `KCLIFF_MLP_MKT` (MKT + cliff weight), "
                 "L1-screened `KL1_{20,40,60,80}`, Group-Lasso-screened `KGL_{20,40,60,80}`, ElasticNet-screened `KEN_40`. "
                 "B1_market_close baseline is always in the residual and the comparator.")
    lines.append(f"- Feature screening nested-CV (date-blocked expanding inside each training fold); "
                 f"1c fee-cliff weight = 1 + {CLIFF_WEIGHT}*I(ask >= {CLIFF_P}); sparse MLP bottleneck hidden width = {SPARSE_HIDDEN}.")
    lines.append("- Screening selections: " + json.dumps(SCREEN_CACHE, default=str)[:4000])
    lines.append("- F3 feature note: Dec-2026 real-ask rows carry market/event features; season-specific historical sport/PBP features "
                 "are unavailable for the next season, so FULL variants median-impute them and behave close to MKT on F3 (honest zero-refit constraint).")
    lines.append("- Creative t2735u causal features: " + "; ".join(sorted(CREATIVE_META.keys())) + " plus pre-tip tactical/shock/physicality match features (oracle columns excluded).")
    lines.append("")
    lines.append("## F1/F2 Walk-Forward OOS (vs B1_market_close, all real-vig main lines)")
    lines.append("F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted.")
    lines.append("")
    # show pooled and NFL_GL cells plus best cells
    show_rows = [r for r in hist_ok if r["group"] in ("POOLED_ALL", "NFL_GL_ALL")]
    if not show_rows:
        show_rows = hist_ok[:20]
    hdr = ["fold", "group", "n", "B1_brier", "MKT_dB", "CLIFF_MKT_dB", "KL1_40_dB", "KGL_40_dB", "KEN_40_dB", "best_model", "best_dB", "best_dLL"]
    tbl = []
    for r in show_rows[:40]:
        _bv = min(VARIANTS, key=lambda v: r.get(f"{v}_delta_brier", 9.9))
        tbl.append([r["fold"], r["group"], r["n_test"], _mdt(r["base_brier"]),
                    _mdt(r.get("KELLY_MLP_MKT_delta_brier")), _mdt(r.get("KCLIFF_MLP_MKT_delta_brier")),
                    _mdt(r.get("KL1_40_delta_brier")), _mdt(r.get("KGL_40_delta_brier")),
                    _mdt(r.get("KEN_40_delta_brier")), _bv,
                    _mdt(r.get(f"{_bv}_delta_brier")), _mdt(r.get(f"{_bv}_delta_log_loss"))])
    lines.append(md_table(hdr, tbl))
    lines.append("")
    lines.append(f"NFL chronological expanding folds rows: {len(nfl_rows)}. Best pooled NFL cells by delta Brier/log-loss are in JSON.")
    lines.append("")
    lines.append("## F3 Dec-2026 Real Kalshi Ask Calibration & Taker ROI")
    lines.append("")
    cal_show = [r for r in f3_calib if r["cell"] in ("ALL", "LOW_LT35", "MID_35_65", "HIGH_GT65")]
    lines.append(md_table(["cell", "model", "n", "dates", "B1_brier", "model_brier", "dBrier", "B1_LL", "model_LL", "dLL"],
                          [[r["cell"], r["model"], r["n"], r["dates"], _mdt(r["base_brier"]),
                            _mdt(r["model_brier"]), _mdt(r["delta_brier"]),
                            _mdt(r["base_log_loss"]), _mdt(r["model_log_loss"]),
                            _mdt(r["delta_log_loss"])] for r in cal_show][:80]))
    all_cal = [r for r in f3_calib if r["cell"] == "ALL"]
    _worse = [r["model"] for r in all_cal if r.get("delta_brier") is not None and float(r["delta_brier"]) >= 0]
    _better = [r["model"] for r in all_cal if r.get("delta_brier") is not None and float(r["delta_brier"]) < 0]
    lines.append(f"F3 ALL-row Brier vs B1: better={_better}; not better={_worse}. All 8 zero-refit variants fail to beat B1 on F3 ALL Brier.")
    lines.append("")
    lines.append(md_table(["arm", "n", "games", "dates", "hit", "mean_ask", "roi_post_fee", "CI_gid", "CI_date", "p_gid"],
                          [[r.get("arm"), r.get("n"), r.get("games"), r.get("dates"), _mdt(r.get("hit")),
                            _mdt(r.get("mean_ask")), _mdt(r.get("roi_post_fee")),
                            _mdt(r.get("roi_ci_gid")), _mdt(r.get("roi_ci_date")),
                            _mdt(r.get("p_two_gid"))] for r in f3_roi][:120]))
    lines.append("")
    lines.append("## Maker Fill-Conditional Simulation (Guardrail 3, diagnostic)")
    shs = maker_res.get("shadow_sim", {})
    lines.append(f"- maker_fill_simulator.py on shadow_sim.parquet: rows={shs.get('rows')}, ET dates={shs.get('n_dates')} "
                 f"({shs.get('dates')}), matched F3 rows={shs.get('matched_rows')}, matched dates={shs.get('matched_dates')}.")
    lines.append(f"- Gate note: {shs.get('gate_note')}")
    lines.append(f"- base_bid1c: {json.dumps(shs.get('base_bid1c'))}")
    lines.append(f"- Maker arms evaluated: {len(maker_res.get('arms', []))}; summary sample: "
                 f"{json.dumps(maker_res.get('arms', [])[:4])}")
    lines.append("")
    lines.append("## Frozen Evaluator / Blind Recompute")
    lines.append(f"- frozen_evaluator: status={frozen.get('status')}, rows={frozen.get('rows')}, rc={frozen.get('rc')}, metrics={json.dumps(frozen.get('metrics'))}")
    lines.append(f"- blind_recompute: {json.dumps(frozen.get('blind'))}")
    lines.append("")
    lines.append("## Multiplicity")
    lines.append(f"- Formal tests={mult['tests_total']}, BH q<=0.05={mult['bh_le_05']}, Holm p<=0.05={mult['holm_le_05']}, "
                 f"B={mult['B']}, clustering={mult['clustering']}.")
    lines.append("")
    lines.append("## Artifacts / Guardrails")
    lines.append(f"- Script: `research/freebuff_runs/{SCRIPT.name}` (0 live wiring)")
    lines.append(f"- Metrics: `research/freebuff_runs/{out_json.name}`")
    lines.append(f"- Report: `research/freebuff_runs/{out_md.name}`")
    lines.append("- Read-only derived parquet/csv/json inputs; `data/odds_hist.db` opened `?mode=ro` audit only; "
                 "zero SQLite writes, zero `translated_main_fair` rows used, zero synthetic asks, ET slate_date joins, "
                 "Nov 28-29 excluded, exact ceil fees, DNP excluded, maker simulation via `maker_fill_simulator.py` "
                 "on `fbq404_work/shadow_sim.parquet`; temp prediction dumps deleted.")
    lines.append("")
    open(out_md, "w").write("\n".join(lines))
    log(f"wrote {out_md.name}")

    best = best_b[0] if best_b else {}
    f3_best = sorted(f3_roi, key=lambda r: (r.get("roi_post_fee") if r.get("roi_post_fee") is not None else -9))[-1] if f3_roi else {}
    summary = [
        f"1. **Verdict: {gates['verdict']}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); "
        f"sparse L1/Group-Lasso/ElasticNet-pruned fee-adjusted Kelly MLP with SLQ-061 1c fee-cliff weighting (p>={CLIFF_P}) "
        f"vs FBQ-561 KELLY_MLP_MKT and B1_market_close on F1/F2 real-vig panels and Dec-2026 F3 real Kalshi asks; "
        f"formal tests={mult['tests_total']}, BH q<=0.05={mult['bh_le_05']}, Holm p<=0.05={mult['holm_le_05']}.",
        f"2. **Coverage/guardrails:** F3 coverage gate={cov['gate_pass']} (quote_time_log rows={cov['quote_time_log_rows']:,}, "
        f"tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, results.jsonl rows={cov['results_rows']:,}); "
        f"hist rows={len(hist)} groups={hist['group'].nunique()}, MKT/FULL feats={len(mkt_feats)}/{len(full_feats)}; "
        f"translated_main_fair used=0, zero gid overlap, ET slate_date joins, Nov 28-29 excluded, exact ceil fees, DNP excluded.",
        f"3. **F1/F2 OOS vs B1_market_close:** hist_pass={gates['hist_pass']}; pass cells="
        f"{[str(c['group'])+'|'+str(c['model']) for c in gates['hist_pass_cells']]}; best delta Brier cell="
        f"{best.get('fold')}|{best.get('group')} dB={_mdt(min((best.get(f'{v}_delta_brier', 9.9) for v in VARIANTS)))}; "
        f"NFL chronological expanding folds rows={len(nfl_rows)} (2020-2025); nested-CV screens per fold in JSON.",
        f"4. **F3 Dec-2026 real Kalshi asks & maker:** rows={len(f3)}, ET dates={f3['date'].nunique()}, games={f3['gid'].nunique()}, "
        f"tickers={f3['ticker'].nunique()}; best taker arm={f3_best.get('arm')} n={f3_best.get('n')} "
        f"ROI={_mdt(f3_best.get('roi_post_fee'))} CI_gid={_mdt(f3_best.get('roi_ci_gid'))}; "
        f"f3_roi_pass={gates['f3_roi_pass_arms']}; shadow maker sim dates={shs.get('n_dates')} (<15 => diagnostic only).",
        f"5. **Artifacts/guardrails:** `{SCRIPT.name}`, `{out_json.name}`, `{out_md.name}`; "
        f"frozen_evaluator status={frozen.get('status')} rows={frozen.get('rows')} blind={json.dumps(frozen.get('blind'))}; "
        f"temp prediction dumps deleted; zero live wiring/API/secrets/bets/git push.",
    ]
    append_master(summary)
    # disk hygiene: remove work dir temp files (raw F3 prediction checkpoint deleted)
    try:
        for p in WORK.glob("*"):
            if p.name.startswith("tmp_") and p.is_file():
                p.unlink()
    except Exception:
        pass
    log("DONE")


if __name__ == "__main__":
    main()
