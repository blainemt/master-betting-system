#!/usr/bin/env python3
"""FBQ-568: Joint discrete-count (NB2 / ZIP / Hurdle-Poisson) PMF head +
differentiable fee-adjusted Kelly log-wealth residual on low-count props
(NBA 3PM, NHL Points/SOG, NFL Receptions/ATTD-where-available).

Research only. Read-only derived parquet/json inputs; odds_hist.db is opened
only with URI ?mode=ro for audit. Zero live wiring, no bets/APIs/secrets,
no git push. All new outputs stay inside research/freebuff_runs/.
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
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as Fnn
from scipy.special import expit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq568_ml_discrete_count_hurdle_kelly_low_count_props"
SCRIPT = Path(__file__).resolve()
REPORT = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq568_work"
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
FS_NFL_MULTI = HERE / "fs_nfl_dataset.parquet"

ET = ZoneInfo("America/New_York")
SEED = 5682026
B = 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
MIN_ET_DATES = 15
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ASK_LO, ASK_HI = 0.05, 0.95
STAKE_CAP = 0.25
STAKE_ALPHA = 30.0
STAKE_OFFSET = 3.5
DELTA_CLIP = 3.0
KMAX = 25
LBFGS_MAX_ITER = 35

LOW_GROUPS = ["NBA_PROP_tpm", "NHL_PROP_points", "NHL_PROP_shots_on_goal",
              "NFL_PROP_receptions"]
SPORTS = ["NBA", "NHL", "NFL"]
MARKET_TYPES = ["prop_threes", "prop_points", "prop_shots_on_goal",
                "prop_receptions"]
F3_GROUP_MAP = {
    ("NBA", "prop_threes"): "NBA_PROP_tpm",
    ("NHL", "prop_points"): "NHL_PROP_points",
    ("NHL", "prop_shots_on_goal"): "NHL_PROP_shots_on_goal",
    ("NFL", "prop_receptions"): "NFL_PROP_receptions",
}
MKT_BASE = ["z_yes", "z_abs", "ask_yes", "ask_no", "pair_hold",
            "prem_yes", "prem_no", "is_prop", "is_alt", "line_val",
            "log1p_line"]
MKT_CAT_COLS = ([f"grp_{g}" for g in LOW_GROUPS] +
                [f"sport_{s}" for s in SPORTS])

LOG_LINES = []
T0 = time.time()
TESTS = []


def log(msg):
    line = f"[FBQ-568 {time.time() - T0:7.1f}s] {msg}"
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


ms = load_mod("maker_sim_fbq568", MAKER_SIM)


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
        pl = pd.read_parquet(HERE / "fs_parlay_legs.parquet",
                             columns=["sport", "market", "price_source", "season"])
        out["rows_total"] = int(len(pl))
        out["price_source_counts"] = {
            "translated_main_fair": int((pl["price_source"] == "translated_main_fair").sum()),
            "consensus_main": int((pl["price_source"] == "consensus_main").sum()),
            "book_contract": int((pl["price_source"] == "book_contract").sum()),
            "book_game_contract": int((pl["price_source"] == "book_game_contract").sum()),
        }
        out["audit_note"] = (
            "Real-vig rule: zero translated_main_fair rows used in any claim. "
            "Historical baseline is devigged real-vig closing book probability "
            "(NBA nv_over, NHL/NFL market_p). F3 uses real Kalshi asks.")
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


def gc(df, col, default=np.nan):
    if col in df.columns:
        return pd.to_numeric(df[col], errors="coerce").to_numpy(float)
    return np.full(len(df), default, dtype=float)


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
        scols = _select_pre_features(shk, drop=("gid", "pid"))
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
    return tables


# ---------------------------------------------------------------------------
# Event-level low-count builders (strictly pre-tip causal features, real-vig)
# ---------------------------------------------------------------------------
def _make_ev(sport, group, market_type, season_label, date, gid, pid, line,
             p_yes, ask_yes, ask_no, y_yes, actual_count, feats):
    n = len(feats)
    if n == 0:
        return pd.DataFrame()
    ev = pd.DataFrame(dict(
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
        line_val=np.asarray(line, float),
        actual_count=np.asarray(actual_count, float),
        is_prop=np.ones(n, dtype=float),
        is_alt=np.zeros(n, dtype=float),
    ))
    for c in feats.columns:
        ev[c] = feats[c].to_numpy(float)
    return ev


def _prep_feats(df, base_cols, cr_cols, comps, prefix):
    """Numeric coercion, composites, prefixing, and float frame."""
    cols = [c for c in dict.fromkeys(list(base_cols) + list(cr_cols)) if c in df.columns]
    _num_cols(df, cols)
    for name, arr in comps.items():
        df[name] = np.asarray(arr, float)
    used = [c for c in dict.fromkeys(cols + list(comps.keys())) if c in df.columns]
    feats = df[used].apply(pd.to_numeric, errors="coerce").astype(float).reset_index(drop=True)
    feats.columns = [c if (c.startswith("c_") or c.startswith(prefix)) else f"{prefix}{c}"
                     for c in feats.columns]
    return feats


def build_nba_tpm(creative):
    b = pd.read_parquet(FS_NBA)
    b = b[b["stat"] == "tpm"].copy()
    b["actual_count"] = pd.to_numeric(b["tpm"], errors="coerce")
    b = b[b["actual_count"].notna() &
          (pd.to_numeric(b["min"], errors="coerce") >= 1)].copy()
    b = b[b["actual_count"] >= 0].copy()
    b["gid_raw"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    cr = creative.get("NBA", pd.DataFrame(columns=["gid", "pid"]))
    if len(cr):
        cr = cr.rename(columns={"gid": "gid_raw"})
        b = b.merge(cr, on=["gid_raw", "pid"], how="left")
    base_cols = ["line", "n_prior", "mean_stat", "sd_stat", "cv", "z_mean",
                 "min_mean", "min_sd", "pct_min24", "pct_min20", "p_min_lt24",
                 "p_min_lt20", "prior_over_main", "rest_days", "b2b",
                 "three_in_four", "travel_miles", "tz_shift", "opp_b2b",
                 "rest_adv", "pace_game", "t_net_rtg", "ot_net_rtg",
                 "blowout_proxy", "move", "open_lead", "dvp_stat",
                 "dvp_posg_tpm"]
    cr_cols = [c for c in _select_pre_features(cr, drop=("gid_raw", "pid"))
               if c in b.columns] if len(cr) else []
    min_mean, min_sd = gc(b, "min_mean"), gc(b, "min_sd")
    min_cv = gc(b, "ta_nba_min_cv10")
    p3 = gc(b, "tb_nba_p_3pa_share")
    opp3 = gc(b, "tb_nba_opp_3pa_rate_allowed")
    pm24, pm20 = gc(b, "p_min_lt24"), gc(b, "p_min_lt20")
    foul5 = gc(b, "ta_nba_p_foul5_rate15")
    vac = gc(b, "pretip_vac_usg_team", 0.0) + gc(b, "pretip_vac_min_team", 0.0)
    rest = gc(b, "rest_days", 0.0)
    minvol = min_sd / np.maximum(min_mean, 1.0)
    comps = {
        "c_nba_tpm_minvol": minvol,
        "c_nba_tpm_mincv": min_cv,
        "c_nba_tpm_shot_diet_vol": p3 * (1.0 + np.nan_to_num(min_cv, nan=0.0)),
        "c_nba_tpm_usage_vol": pm24 * (1.0 + np.nan_to_num(pm20, nan=0.0)),
        "c_nba_tpm_3pa_def": p3 * opp3,
        "c_nba_tpm_minx3pa": min_mean * p3,
        "c_nba_tpm_foul_risk": pm24 * foul5,
        "c_nba_tpm_vac": p3 * vac,
        "c_nba_tpm_diet_conc": gc(b, "tb_nba_ix_3pa_x_3pa_conc"),
        "c_nba_tpm_var_proxy": min_mean * p3 * np.square(minvol),
        "c_nba_tpm_rest_shot": p3 * (1.0 - np.clip(rest, 0, 3) / 3.0),
    }
    feats = _prep_feats(b, base_cols, cr_cols, comps, "nba_")
    line = gc(b, "line")
    actual = b["actual_count"].to_numpy(float)
    p_over = gc(b, "nv_over")
    ask_over = gc(b, "po")
    ask_under = gc(b, "pu")
    y_over = np.where(actual > line, 1.0, np.where(actual < line, 0.0, np.nan))
    ev = _make_ev("NBA", "NBA_PROP_tpm", "prop_threes", b["season"].astype(str).to_numpy(),
                  b["date_et"].astype(str).to_numpy(), b["gid_raw"].to_numpy(),
                  b["pid"].to_numpy(), line, p_over, ask_over, ask_under, y_over,
                  actual, feats)
    return ev


def build_nhl_props(creative):
    d = pd.read_parquet(FS_NHL)
    d = d[d["season"].astype(str) != "2026-27"].copy()
    d = d[d["market"].astype(str).isin(["player_points", "player_shots_on_goal"])].copy()
    d["actual_count"] = pd.to_numeric(d["actual"], errors="coerce")
    d = d[d["actual_count"].notna() & (d["actual_count"] >= 0)].copy()
    d["gid_raw"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    cr = creative.get("NHL", pd.DataFrame(columns=["gid", "pid"]))
    if len(cr):
        cr = cr.rename(columns={"gid": "gid_raw"})
        d = d.merge(cr, on=["gid_raw", "pid"], how="left")
    base_cols = ["line", "books", "pos_D", "home", "rest", "b2b", "three_in_four",
                 "tz_shift", "east_shift", "travel_km", "trip_idx", "backup",
                 "goalie_b2b", "g_workload", "pdo10", "shot_minus_goal",
                 "point_rate60_prior", "point_rate60_prior3", "goal_rate60_prior",
                 "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
                 "sog_rate60_prior", "sog_rate60_prior3", "toi_prior", "toi_prior3",
                 "pp_toi_prior", "pp_toi_prior3", "toi_trend", "miss_toi_F",
                 "miss_toi_D", "opp_miss_toi_F", "opp_miss_toi_D", "opp_pdo10",
                 "opp_shot_minus_goal", "opp_ppg_for", "opp_ppg_against",
                 "opp_pp_toi_prior", "opp_toi_prior", "team_sog_f10",
                 "opp_team_sog_f10"]
    cr_cols = [c for c in _select_pre_features(cr, drop=("gid_raw", "pid"))
               if c in d.columns] if len(cr) else []
    pp1 = gc(d, "ta_nhl_pp_share_prior10")
    toicv = gc(d, "ta_nhl_toi_cv10")
    ppsh = gc(d, "nhl_p_pp_share_prior")
    sog60 = gc(d, "sog_rate60_prior")
    sog60_3 = gc(d, "sog_rate60_prior3")
    pt60 = gc(d, "point_rate60_prior")
    pt60_3 = gc(d, "point_rate60_prior3")
    go60 = gc(d, "goal_rate60_prior")
    go60_3 = gc(d, "goal_rate60_prior3")
    comps = {
        "c_nhl_pp1_toivar": pp1 * toicv,
        "c_nhl_pp1_toivar_phys": ppsh * toicv,
        "c_nhl_sog_rate_var": sog60 * (1.0 + toicv),
        "c_nhl_pp1_sog60": pp1 * sog60,
        "c_nhl_pts_finish_reg": pt60 - pt60_3,
        "c_nhl_sog_finish_reg": sog60 - sog60_3,
        "c_nhl_goal_reg": go60 - go60_3,
        "c_nhl_opp_ga_x_sog": gc(d, "tb_nhl_opp_ga10") * sog60,
        "c_nhl_pp_opppk": gc(d, "ta_nhl_pp_share_x_opp_pk"),
        "c_nhl_phys_sog_block": gc(d, "nhl_phys_sog_vs_shot_blockers") * sog60,
        "c_nhl_pp_pts_share": gc(d, "tb_nhl_p_pp_pts_share_prior") * pp1,
        "c_nhl_sog_toivar": sog60 * toicv,
    }
    feats = _prep_feats(d, base_cols, cr_cols, comps, "nhl_")
    line = gc(d, "line")
    actual = d["actual_count"].to_numpy(float)
    p_over = gc(d, "market_p")
    ask_over = 1.0 / pd.to_numeric(d["over_decimal"], errors="coerce").to_numpy(float)
    ask_under = 1.0 / pd.to_numeric(d["under_decimal"], errors="coerce").to_numpy(float)
    y_over = np.where(actual > line, 1.0, np.where(actual < line, 0.0, np.nan))
    frames = []
    for mk, grp, mt in [("player_points", "NHL_PROP_points", "prop_points"),
                        ("player_shots_on_goal", "NHL_PROP_shots_on_goal", "prop_shots_on_goal")]:
        m = (d["market"].astype(str) == mk).to_numpy()
        if m.sum() == 0:
            continue
        frames.append(_make_ev(
            "NHL", grp, mt, d["season"].astype(str).to_numpy()[m],
            d["date"].astype(str).to_numpy()[m], d["gid_raw"].to_numpy()[m],
            d["pid"].to_numpy()[m], line[m], p_over[m], ask_over[m],
            ask_under[m], y_over[m], actual[m], feats[m].reset_index(drop=True)))
    return pd.concat(frames, ignore_index=True, sort=False) if frames else pd.DataFrame()


def build_nfl_receptions(creative):
    d = pd.read_parquet(FS_NFL)
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    d["season_label"] = d["season"].map(smap) if "season" in d.columns else d["nfl_season"].map(smap)
    d = d[d["season_label"].notna()].copy()
    d = d[d["market"].astype(str) == "player_receptions"].copy()
    d["actual_count"] = pd.to_numeric(d["actual"], errors="coerce")
    d = d[d["actual_count"].notna() & (d["actual_count"] >= 0)].copy()
    d["gid_raw"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    cr = creative.get("NFL", pd.DataFrame(columns=["gid", "pid"]))
    if len(cr):
        cr = cr.rename(columns={"gid": "gid_raw"})
        d = d.merge(cr, on=["gid_raw", "pid"], how="left")
    base_cols = ["line", "books", "home", "snap_pct_ewm5", "offense_snaps_ewm5",
                 "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
                 "route_proxy_prior", "spread_line", "total_line", "team_spread",
                 "team_implied_total", "abs_spread", "dome", "temp_f", "wind_mph",
                 "team_rest", "player_rest_days", "short_week",
                 "games_played_prior", "targets_ewm5", "targets_ewm10",
                 "targets_ma3", "carries_ewm5", "carries_ewm10",
                 "receptions_ewm5", "receptions_ewm10", "receptions_ma3",
                 "receiving_yards_ewm5", "receiving_yards_ewm10",
                 "rushing_yards_ewm5", "rushing_yards_ewm10",
                 "is_qb", "is_rb", "is_wr", "is_te", "div_game", "weekday_night",
                 "team_pass_rate_ewm5"]
    cr_cols = [c for c in _select_pre_features(cr, drop=("gid_raw", "pid", "game_id"))
               if c in d.columns] if len(cr) else []
    ts = gc(d, "target_share_ewm5")
    t5, t10 = gc(d, "targets_ewm5"), gc(d, "targets_ewm10")
    snap = gc(d, "snap_pct_ewm5")
    route = gc(d, "route_proxy_prior")
    wopr = gc(d, "wopr_ewm5")
    comps = {
        "c_nfl_rec_tgtvol": ts * (t5 - t10),
        "c_nfl_rec_role_mix": ts * snap,
        "c_nfl_rec_tgtcv": np.abs(t5 - t10) / np.maximum(t5, 0.5),
        "c_nfl_rec_vac_tgt": ts * gc(d, "pretip_vac_tgt_prevg", 0.0),
        "c_nfl_rec_blitz_tgt": gc(d, "ta_nfl_p_tgt_share_neutral") * gc(d, "tb_nfl_opp_blitz_rate"),
        "c_nfl_rec_snapstab": snap / (1.0 + np.maximum(gc(d, "ta_nfl_snap_cv5"), 0.0)),
        "c_nfl_rec_route_vol": route * t5,
        "c_nfl_rec_rz": gc(d, "ta_nfl_p_rz_touch_share") * snap,
        "c_nfl_rec_short_rest": snap * gc(d, "short_week"),
        "c_nfl_rec_wopr_x_snap": wopr * snap,
    }
    feats = _prep_feats(d, base_cols, cr_cols, comps, "nfl_")
    line = gc(d, "line")
    actual = d["actual_count"].to_numpy(float)
    p_over = gc(d, "market_p")
    ask_over = 1.0 / pd.to_numeric(d["over_decimal"], errors="coerce").to_numpy(float)
    ask_under = 1.0 / pd.to_numeric(d["under_decimal"], errors="coerce").to_numpy(float)
    y_over = np.where(actual > line, 1.0, np.where(actual < line, 0.0, np.nan))
    return _make_ev(
        "NFL", "NFL_PROP_receptions", "prop_receptions",
        d["season_label"].astype(str).to_numpy(), d["date"].astype(str).to_numpy(),
        d["gid_raw"].to_numpy(), d["pid"].to_numpy(), line, p_over,
        ask_over, ask_under, y_over, actual, feats)


def build_lowcount_events():
    creative = load_creative_tables()
    parts = []
    for fn, nm in [(build_nba_tpm, "NBA_TPM"), (build_nhl_props, "NHL_PROPS"),
                   (build_nfl_receptions, "NFL_REC")]:
        try:
            d = fn(creative)
            log(f"lowcount events {nm}: rows={len(d)} "
                f"groups={d['group'].value_counts().to_dict() if len(d) else {}}")
            if len(d):
                parts.append(d)
        except Exception as e:
            log(f"lowcount events {nm} ERROR: {type(e).__name__}: {e}")
    if not parts:
        return pd.DataFrame()
    ev = pd.concat(parts, ignore_index=True, sort=False)
    ev = ev.loc[:, ~ev.columns.duplicated()].copy()
    for c in ["p_yes_mkt", "ask_yes", "ask_no", "y_yes", "line_val",
              "actual_count", "is_prop", "is_alt"]:
        ev[c] = pd.to_numeric(ev[c], errors="coerce")
    ev = ev[np.isfinite(ev["p_yes_mkt"]) & np.isfinite(ev["ask_yes"]) &
            np.isfinite(ev["ask_no"]) & np.isfinite(ev["y_yes"]) &
            np.isfinite(ev["line_val"]) & np.isfinite(ev["actual_count"])].copy()
    ev = ev[(ev["p_yes_mkt"] > 0.02) & (ev["p_yes_mkt"] < 0.98)].copy()
    ev = ev[(ev["ask_yes"] > 0.01) & (ev["ask_yes"] < 0.99) &
            (ev["ask_no"] > 0.01) & (ev["ask_no"] < 0.99)].copy()
    ev = ev[~ev["date"].astype(str).isin(NOV_EXCL)].copy()
    ev["y_yes"] = ev["y_yes"].round().clip(0, 1)
    ev["z_yes"] = logit(ev["p_yes_mkt"].to_numpy(float))
    ev["z_abs"] = np.abs(ev["z_yes"])
    ev["pair_hold"] = (ev["ask_yes"] + ev["ask_no"] - 1.0).clip(-0.5, 0.5)
    ev["prem_yes"] = ev["ask_yes"] - ev["p_yes_mkt"]
    ev["prem_no"] = ev["ask_no"] - (1.0 - ev["p_yes_mkt"])
    ev["log1p_line"] = np.log1p(np.maximum(ev["line_val"].to_numpy(float), 0.0))
    for g in LOW_GROUPS:
        ev[f"grp_{g}"] = (ev["group"] == g).astype(float)
    for s in SPORTS:
        ev[f"sport_{s}"] = (ev["sport"] == s).astype(float)
    ev = ev.sort_values(["date", "sport", "gid", "pid"]).reset_index(drop=True)
    ev["ev_idx"] = np.arange(len(ev))
    return ev


def make_sides(ev):
    keep = ["ev_idx", "sport", "group", "market_type", "season_label", "date",
            "gid", "pid", "p_yes_mkt", "ask_yes", "ask_no", "y_yes", "line_val"]
    yes = ev[keep].copy()
    yes["side"] = "YES"
    yes["side_sign"] = 1.0
    yes["p_market"] = yes["p_yes_mkt"]
    yes["ask"] = yes["ask_yes"]
    yes["opp_ask"] = yes["ask_no"]
    yes["y"] = yes["y_yes"]
    no = ev[keep].copy()
    no["side"] = "NO"
    no["side_sign"] = -1.0
    no["p_market"] = 1.0 - no["p_yes_mkt"]
    no["ask"] = no["ask_no"]
    no["opp_ask"] = no["ask_yes"]
    no["y"] = 1.0 - no["y_yes"]
    out = pd.concat([yes, no], ignore_index=True, sort=False)
    out["cost"] = out["ask"] + taker_fee(out["ask"])
    out["y"] = out["y"].round().clip(0, 1)
    return out


def choose_features(ev):
    core = {"ev_idx", "sport", "group", "market_type", "season_label", "date",
            "gid", "pid", "p_yes_mkt", "ask_yes", "ask_no", "y_yes",
            "actual_count", "line_val", "is_prop", "is_alt"}
    mkt = [c for c in (MKT_BASE + MKT_CAT_COLS) if c in ev.columns]
    mod_mask = ev["season_label"].astype(str).isin(["2023-24", "2024-25", "2025-26"]).to_numpy()
    keep = []
    for c in ev.columns:
        if c in core or c in mkt:
            continue
        if not pd.api.types.is_numeric_dtype(ev[c]):
            continue
        v = ev[c].to_numpy(np.float64)[mod_mask]
        fin = np.isfinite(v)
        if fin.sum() >= 100 and float(np.nanmin(v[fin])) != float(np.nanmax(v[fin])):
            keep.append(c)
    full = list(dict.fromkeys(mkt + keep))
    disp_mkt = [c for c in mkt if c in ("line_val", "log1p_line", "z_abs") or c.startswith("grp_")]
    disp_full = list(dict.fromkeys(disp_mkt + [c for c in keep if c.startswith("c_")]))
    return mkt, full, disp_mkt, disp_full


# ---------------------------------------------------------------------------
# Standardisation + Torch discrete-count PMF head + joint Kelly residual
# ---------------------------------------------------------------------------
def fit_scaler(ev_tr, feat_cols):
    X = np.full((len(ev_tr), len(feat_cols)), np.nan, dtype=np.float64)
    for j, c in enumerate(feat_cols):
        if c in ev_tr.columns:
            X[:, j] = pd.to_numeric(ev_tr[c], errors="coerce").to_numpy(np.float64)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    X = np.where(np.isfinite(X), X, med)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(np.isfinite(sd) & (sd > 1e-8), sd, 1.0)
    return {"feat_cols": list(feat_cols), "med": med, "mu": mu, "sd": sd}


def apply_scaler_df(df, scaler):
    cols = scaler["feat_cols"]
    X = np.full((len(df), len(cols)), np.nan, dtype=np.float64)
    for j, c in enumerate(cols):
        if c in df.columns:
            X[:, j] = pd.to_numeric(df[c], errors="coerce").to_numpy(np.float64)
    X = np.where(np.isfinite(X), X, scaler["med"])
    X = (X - scaler["mu"]) / scaler["sd"]
    return np.clip(X, -8.0, 8.0)


K_GRID = torch.arange(KMAX, dtype=torch.float64)


def _tlogit(p, eps=1e-4):
    p = torch.clamp(p, eps, 1.0 - eps)
    return torch.log(p) - torch.log1p(-p)


def _count_forward(pd_, X, Xdisp, L, head_type, k=None):
    """Return (survival P(Y>L), count NLL or None)."""
    kg = K_GRID.unsqueeze(0)
    floorL = torch.floor(L).unsqueeze(1)
    mask = (kg <= floorL).to(X.dtype)
    if head_type in ("NB2", "POISSON", "ZIP", "HURDLE"):
        eta = torch.clamp(pd_["b_mu"] + X @ pd_["w_mu"], -8.0, 5.0)
        mu = torch.exp(eta).clamp(1e-4, 80.0)
    if head_type == "POISSON":
        logp = kg * torch.log(mu).unsqueeze(1) - mu.unsqueeze(1) - torch.special.gammaln(kg + 1.0)
        pmf = torch.exp(torch.clamp(logp, -60.0, 0.0))
        surv = (1.0 - (pmf * mask).sum(1)).clamp(1e-4, 1.0 - 1e-4)
        nll = None
        if k is not None:
            ll = k * torch.log(mu) - mu - torch.special.gammaln(k + 1.0)
            nll = -torch.clamp(ll, -60.0, 60.0).mean()
        return surv, nll
    if head_type == "NB2":
        if Xdisp.shape[1] > 0:
            raw_a = pd_["b_alpha"] + Xdisp @ pd_["w_disp"]
        else:
            raw_a = pd_["b_alpha"] + torch.zeros_like(mu)
        alpha = (Fnn.softplus(raw_a) + 1e-3).clamp(1e-3, 20.0)
        r = 1.0 / alpha
        rb = r.unsqueeze(1)
        mb = mu.unsqueeze(1)
        logp = (torch.special.gammaln(kg + rb) - torch.special.gammaln(rb) -
                torch.special.gammaln(kg + 1.0) + rb * torch.log(rb / (rb + mb)) +
                kg * torch.log(mb / (rb + mb)))
        pmf = torch.exp(torch.clamp(logp, -60.0, 5.0))
        surv = (1.0 - (pmf * mask).sum(1)).clamp(1e-4, 1.0 - 1e-4)
        nll = None
        if k is not None:
            ll = (torch.special.gammaln(k + r) - torch.special.gammaln(r) -
                  torch.special.gammaln(k + 1.0) + r * torch.log(r / (r + mu)) +
                  k * torch.log(mu / (r + mu)))
            nll = -torch.clamp(ll, -60.0, 60.0).mean()
        return surv, nll
    if head_type == "ZIP":
        lam = mu
        pi = torch.sigmoid(pd_["b_pi"])
        logpois = kg * torch.log(lam).unsqueeze(1) - lam.unsqueeze(1) - torch.special.gammaln(kg + 1.0)
        pois = torch.exp(torch.clamp(logpois, -60.0, 0.0))
        pmf_pos = (1.0 - pi) * pois
        pmf0 = (pi + (1.0 - pi) * torch.exp(-lam)).unsqueeze(1)
        pmf = torch.cat([pmf0, pmf_pos[:, 1:]], dim=1)
        surv = (1.0 - (pmf * mask).sum(1)).clamp(1e-4, 1.0 - 1e-4)
        nll = None
        if k is not None:
            ll0 = torch.log((pi + (1.0 - pi) * torch.exp(-lam)).clamp(1e-12, 1.0))
            llk = (torch.log((1.0 - pi).clamp(1e-12, 1.0)) + k * torch.log(lam) -
                   lam - torch.special.gammaln(k + 1.0))
            ll = torch.where(k < 0.5, ll0, llk)
            nll = -torch.clamp(ll, -60.0, 60.0).mean()
        return surv, nll
    if head_type == "HURDLE":
        lam = mu
        pi = torch.sigmoid(pd_["b_pi"])
        denom = (1.0 - torch.exp(-lam)).clamp(1e-8, 1.0)
        logpois = kg * torch.log(lam).unsqueeze(1) - lam.unsqueeze(1) - torch.special.gammaln(kg + 1.0)
        pois = torch.exp(torch.clamp(logpois, -60.0, 0.0))
        pmf_pos = (1.0 - pi) * pois / denom.unsqueeze(1)
        pmf0 = pi.reshape(1).expand_as(pmf_pos[:, :1])
        pmf = torch.cat([pmf0, pmf_pos[:, 1:]], dim=1)
        surv = (1.0 - (pmf * mask).sum(1)).clamp(1e-4, 1.0 - 1e-4)
        nll = None
        if k is not None:
            ll0 = torch.log(pi.clamp(1e-12, 1.0))
            llk = (torch.log((1.0 - pi).clamp(1e-12, 1.0)) + k * torch.log(lam) -
                   lam - torch.special.gammaln(k + 1.0) - torch.log(denom))
            ll = torch.where(k < 0.5, ll0.expand_as(llk), llk)
            nll = -torch.clamp(ll, -60.0, 60.0).mean()
        return surv, nll
    raise ValueError(head_type)


def _torch_kelly(p_side, y, ask):
    ask = torch.clamp(ask, 0.01, 0.99)
    fee = torch.ceil(TAKER_RATE * ask * (1.0 - ask) * 100.0 - 1e-9) / 100.0
    c = torch.clamp(ask + fee, 0.02, 0.98)
    u = STAKE_ALPHA * (p_side - c) - STAKE_OFFSET
    f = STAKE_CAP * torch.sigmoid(u)
    r = (1.0 - c) / c
    W = y * torch.log1p(f * r) + (1.0 - y) * torch.log1p(-f.clamp(max=0.95))
    return -W.mean()


def _init_params(head_type, feat_dim, disp_dim, mean_k):
    def P(arr):
        return torch.tensor(arr, dtype=torch.float64, requires_grad=True)
    b0 = float(np.log(max(mean_k, 0.05) + 0.15))
    d = {}
    d["b_mu"] = P(b0)
    d["w_mu"] = P(np.zeros(feat_dim))
    if head_type == "NB2":
        d["b_alpha"] = P(-1.0)
        d["w_disp"] = P(np.zeros(disp_dim))
    if head_type in ("ZIP", "HURDLE"):
        d["b_pi"] = P(-2.0)
    d["beta"] = P(0.5)
    d["b_res"] = P(0.0)
    d["w_res"] = P(np.zeros(feat_dim))
    return d


def fit_joint(ev_tr, sides_tr, feat_cols, disp_cols, head_type, objective, seed,
              l2_mu=5e-3, l2_res=1e-2, l2_disp=5e-2, max_iter=LBFGS_MAX_ITER,
              joint_binary=True):
    torch.manual_seed(seed)
    np.random.seed(seed % (2 ** 31 - 1))
    feat_cols = [c for c in feat_cols if c in ev_tr.columns]
    disp_cols = [c for c in disp_cols if c in feat_cols]
    disp_idx = [feat_cols.index(c) for c in disp_cols]
    scaler = fit_scaler(ev_tr, feat_cols)
    Xev = torch.tensor(apply_scaler_df(ev_tr, scaler), dtype=torch.float64)
    Xdisp = Xev[:, disp_idx] if disp_idx else torch.zeros((len(ev_tr), 0), dtype=torch.float64)
    k = torch.tensor(ev_tr["actual_count"].to_numpy(float), dtype=torch.float64).clamp(0, 30)
    L = torch.tensor(ev_tr["line_val"].to_numpy(float), dtype=torch.float64)
    z_yes_arr = (ev_tr["z_yes"].to_numpy(float) if "z_yes" in ev_tr.columns
                 else np.zeros(len(ev_tr), dtype=float))
    z_yes_ev = torch.tensor(z_yes_arr, dtype=torch.float64)
    if joint_binary and sides_tr is not None and len(sides_tr):
        ev_idx = torch.tensor(sides_tr["ev_idx"].to_numpy(int), dtype=torch.long)
        Xpair = Xev[ev_idx]
        ssign = torch.tensor(sides_tr["side_sign"].to_numpy(float), dtype=torch.float64)
        y_s = torch.tensor(sides_tr["y"].to_numpy(float), dtype=torch.float64)
        ask_s = torch.tensor(sides_tr["ask"].to_numpy(float), dtype=torch.float64)
    else:
        ev_idx = None
    params = _init_params(head_type, len(feat_cols), len(disp_idx), float(k.mean()))
    if not joint_binary:
        for _k in ("beta", "b_res", "w_res"):
            params.pop(_k, None)
    plist = list(params.values())

    def compute_loss():
        surv, cnll = _count_forward(params, Xev, Xdisp, L, head_type, k=k)
        reg = l2_mu * (params["w_mu"] ** 2).mean()
        if "w_res" in params:
            reg = reg + l2_res * (params["w_res"] ** 2).mean() + 1e-4 * params["b_res"] ** 2
        if "w_disp" in params and params["w_disp"].numel() > 0:
            reg = reg + l2_disp * (params["w_disp"] ** 2).mean()
        if "b_pi" in params:
            reg = reg + 1e-4 * params["b_pi"] ** 2
        bloss = torch.zeros((), dtype=torch.float64)
        if joint_binary and ev_idx is not None:
            zc = _tlogit(surv)
            zy = z_yes_ev[ev_idx]
            delta = params["beta"] * (zc[ev_idx] - zy) + Xpair @ params["w_res"] + params["b_res"]
            p_side = torch.sigmoid(ssign * (zy + delta)).clamp(1e-4, 1.0 - 1e-4)
            if objective == "BCE":
                bloss = Fnn.binary_cross_entropy(p_side, y_s)
                wbin = 1.0
            else:
                bloss = _torch_kelly(p_side, y_s, ask_s)
                wbin = 25.0
            total = cnll + wbin * bloss + reg
        else:
            total = cnll + reg
        return total, cnll, bloss

    opt = torch.optim.LBFGS(plist, lr=0.6, max_iter=max_iter, history_size=15,
                            tolerance_grad=1e-7, tolerance_change=1e-10,
                            line_search_fn="strong_wolfe")

    def closure():
        opt.zero_grad()
        loss, _, _ = compute_loss()
        if not torch.isfinite(loss):
            return torch.tensor(1e9, dtype=torch.float64, requires_grad=True)
        loss.backward()
        return loss

    try:
        opt.step(closure)
    except Exception as e:
        log(f"LBFGS error ({head_type}/{objective}): {type(e).__name__}: {e}; fallback Adam")
    bad = any((not torch.isfinite(p).all()) for p in plist)
    if bad:
        log(f"non-finite params after LBFGS for {head_type}/{objective}; retry Adam")
        for p_ in plist:
            p_.data = torch.nan_to_num(p_.data, nan=0.0, posinf=0.0, neginf=0.0)
        opt2 = torch.optim.Adam(plist, lr=0.01)
        for _ in range(120):
            opt2.zero_grad()
            loss, _, _ = compute_loss()
            if not torch.isfinite(loss):
                break
            loss.backward()
            opt2.step()
    with torch.no_grad():
        loss_v, cnll_v, bloss_v = compute_loss()
    store = dict(
        head_type=head_type, objective=objective, scaler=scaler,
        feat_cols=feat_cols, disp_cols=disp_cols,
        params={k_: v.detach().clone().numpy().copy() for k_, v in params.items()},
        meta=dict(
            train_total=fmt(float(loss_v), 6), train_count_nll=fmt(float(cnll_v), 6),
            train_binary=fmt(float(bloss_v), 8),
            beta=fmt(float(params["beta"].detach()), 5) if "beta" in params else None,
            alpha_mean=None, pi_mean=None,
        ),
    )
    if head_type == "NB2":
        with torch.no_grad():
            raw_a = params["b_alpha"] + (Xdisp @ params["w_disp"] if Xdisp.shape[1] > 0
                                          else torch.zeros_like(k))
            alpha = Fnn.softplus(raw_a) + 1e-3
            store["meta"]["alpha_mean"] = fmt(float(alpha.mean()), 5)
            store["meta"]["alpha_q10_q90"] = [fmt(float(torch.quantile(alpha, 0.1)), 5),
                                                fmt(float(torch.quantile(alpha, 0.9)), 5)]
    if head_type in ("ZIP", "HURDLE"):
        store["meta"]["pi_mean"] = fmt(float(torch.sigmoid(params["b_pi"]).detach()), 5)
    return store


def _store_tensors(store):
    pt = {k_: torch.tensor(v, dtype=torch.float64) for k_, v in store["params"].items()}
    return pt


def predict_side_probs(store, df_rows, ev_idx=None):
    """Return side probabilities and count-head P(Y>L) for rows.

    If ev_idx is provided, df_rows is event-level and rows are side rows in
    sides frame order (ev_idx maps each side to its event row). If ev_idx is
    None, each row is its own event-like row (used for F3 side rows).
    """
    scaler = store["scaler"]
    feat_cols = store["feat_cols"]
    disp_idx = [feat_cols.index(c) for c in store["disp_cols"] if c in feat_cols]
    Xnp = apply_scaler_df(df_rows, scaler)
    X = torch.tensor(Xnp, dtype=torch.float64)
    Xdisp = X[:, disp_idx] if disp_idx else torch.zeros((len(df_rows), 0), dtype=torch.float64)
    if ev_idx is None:
        Lv = df_rows["line_val"].to_numpy(float)
        zy_v = df_rows["z_yes"].to_numpy(float)
        ss_v = df_rows["side_sign"].to_numpy(float)
        idx_np = np.arange(len(df_rows), dtype=int)
    else:
        Lv = df_rows["line_val"].to_numpy(float)
        zy_v = df_rows["z_yes"].to_numpy(float)
        idx_np = np.asarray(ev_idx, dtype=int)
        ss_v = None
    L_t = torch.tensor(Lv, dtype=torch.float64)
    pt = _store_tensors(store)
    with torch.no_grad():
        surv, _ = _count_forward(pt, X, Xdisp, L_t, store["head_type"], k=None)
        zc = _tlogit(surv)
        idx = torch.tensor(idx_np, dtype=torch.long)
        zy = torch.tensor(zy_v, dtype=torch.float64)
        delta = (pt["beta"] * (zc[idx] - zy[idx]) + X[idx] @ pt["w_res"] +
                 pt["b_res"])
        p_over_model = torch.sigmoid(zy[idx] + delta)
        p_over_np = p_over_model.numpy().astype(np.float64)
        zc_np = zc.numpy().astype(np.float64)
    return p_over_np, zc_np


def predict_f3_side(store, f3):
    scaler = store["scaler"]
    feat_cols = store["feat_cols"]
    disp_idx = [feat_cols.index(c) for c in store["disp_cols"] if c in feat_cols]
    Xnp = apply_scaler_df(f3, scaler)
    X = torch.tensor(Xnp, dtype=torch.float64)
    Xdisp = X[:, disp_idx] if disp_idx else torch.zeros((len(f3), 0), dtype=torch.float64)
    L_t = torch.tensor(f3["line_val"].to_numpy(float), dtype=torch.float64)
    zy = torch.tensor(f3["z_yes"].to_numpy(float), dtype=torch.float64)
    ss = torch.tensor(f3["side_sign"].to_numpy(float), dtype=torch.float64)
    pt = _store_tensors(store)
    with torch.no_grad():
        surv, _ = _count_forward(pt, X, Xdisp, L_t, store["head_type"], k=None)
        zc = _tlogit(surv)
        delta = pt["beta"] * (zc - zy) + X @ pt["w_res"] + pt["b_res"]
        p_side = torch.sigmoid(ss * (zy + delta)).clamp(1e-3, 1.0 - 1e-3).numpy().astype(np.float64)
    return p_side


def eval_count_nll(store, ev_df):
    scaler = store["scaler"]
    feat_cols = store["feat_cols"]
    disp_idx = [feat_cols.index(c) for c in store["disp_cols"] if c in feat_cols]
    X = torch.tensor(apply_scaler_df(ev_df, scaler), dtype=torch.float64)
    Xdisp = X[:, disp_idx] if disp_idx else torch.zeros((len(ev_df), 0), dtype=torch.float64)
    L_t = torch.tensor(ev_df["line_val"].to_numpy(float), dtype=torch.float64)
    k_t = torch.tensor(ev_df["actual_count"].to_numpy(float), dtype=torch.float64).clamp(0, 30)
    pt = _store_tensors(store)
    with torch.no_grad():
        _, nll = _count_forward(pt, X, Xdisp, L_t, store["head_type"], k=k_t)
    return float(nll.item())


# ---------------------------------------------------------------------------
# F3 real-ask low-count panel loader (ET slate dates, DNP excluded)
# ---------------------------------------------------------------------------
NHL_CODE = {"ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY", "CAR": "CAR",
            "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL", "DET": "DET",
            "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
            "NSH": "NSH", "NJ": "NJD", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
            "PHI": "PHI", "PIT": "PIT", "SJ": "SJS", "SEA": "SEA", "STL": "STL",
            "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK",
            "WSH": "WSH", "WPG": "WPG"}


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
        pbs = o.get("playerByGameStats") or {}
        for side_key, team_k in [("awayTeam", "awayTeam"), ("homeTeam", "homeTeam")]:
            team_obj = o.get(team_k) or {}
            ab = str(team_obj.get("abbrev", "")).upper()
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
        AND ((sport = 'NBA' AND market_type = 'prop_threes') OR
             (sport = 'NHL' AND market_type = 'prop_points'))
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
    df["ask_yes"] = df["yes_ask"].where(df["yes_ask"].notna(),
                                         np.where(df["side_l"] == "yes", df["ask"], 1.0 - df["ask"]))
    df["ask_no"] = df["no_ask"].where(df["no_ask"].notna(),
                                       np.where(df["side_l"] == "no", df["ask"], 1.0 - df["ask"]))
    df["opp_ask"] = np.where(df["side_l"] == "yes", df["ask_no"], df["ask_yes"])
    df["pair_hold"] = (df["ask_yes"] + df["ask_no"] - 1.0).clip(-0.5, 0.5)
    df["prem_yes"] = df["ask_yes"] - df["p_yes_mkt"]
    df["prem_no"] = df["ask_no"] - (1.0 - df["p_yes_mkt"])
    df["z_yes"] = logit(df["p_yes_mkt"].to_numpy(float))
    df["z_abs"] = np.abs(df["z_yes"])
    df["cost"] = df["ask"] + taker_fee(df["ask"])
    df["group"] = [F3_GROUP_MAP.get((str(s), str(mt)), "OTHER")
                   for s, mt in zip(df["sport"], df["market_type"])]
    df["is_prop"] = 1.0
    df["is_alt"] = ((df["main_line_rank"].notna()) & (df["main_line_rank"] != 1)).astype(float)
    df["line_val"] = pd.to_numeric(df["line"], errors="coerce")
    df["log1p_line"] = np.log1p(np.maximum(df["line_val"].to_numpy(float), 0.0))
    df["gid"] = df["game_key"].astype(str)
    df["date"] = df["sd"].astype(str)
    for g in LOW_GROUPS:
        df[f"grp_{g}"] = (df["group"] == g).astype(float)
    for s in SPORTS:
        df[f"sport_{s}"] = (df["sport"] == s).astype(float)

    n = len(df)
    y_yes = np.full(n, np.nan)
    src = np.array([""] * n, dtype=object)
    y_yes[:] = df["ticker"].astype(str).map(res_map).to_numpy(float)
    src[np.isfinite(y_yes)] = "results_jsonl"

    # NBA threes resolution
    nba_box = _parse_nba_box()
    if len(nba_box):
        nba_box = nba_box.copy()
        nba_box["gid"] = nba_box["gid"].astype(str)
        nba_box["name_norm"] = nba_box["name_norm"].astype(str)
        need = ((df["sport"] == "NBA") & ~np.isfinite(y_yes)).to_numpy()
        idx = np.where(need)[0]
        if len(idx):
            sub = df.iloc[idx][["game_id", "player", "line"]].copy()
            sub["gid"] = sub["game_id"].astype(str)
            sub["name_norm"] = sub["player"].map(norm_name)
            sub["pos_idx"] = idx
            mrg = sub.merge(nba_box[["gid", "name_norm", "dnp", "threes"]],
                            on=["gid", "name_norm"], how="left")
            for r in mrg.itertuples(index=False):
                i = int(r.pos_idx)
                if pd.isna(r.gid) or r.dnp is True or r.dnp == 1:
                    if pd.notna(r.dnp) and bool(r.dnp):
                        src[i] = "dnp"
                    continue
                if pd.isna(getattr(r, "threes", np.nan)):
                    continue
                line = float(r.line) if pd.notna(r.line) else np.nan
                if np.isfinite(line):
                    y_yes[i] = 1.0 if float(r.threes) > line else (0.0 if float(r.threes) < line else np.nan)
                    src[i] = "nba_box"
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
                    if pd.isna(rp.get("threes", np.nan)):
                        continue
                    line = float(r["line"]) if np.isfinite(r["line"]) else np.nan
                    if np.isfinite(line):
                        y_yes[i] = 1.0 if float(rp["threes"]) > line else (0.0 if float(rp["threes"]) < line else np.nan)
                        src[i] = "nba_box"

    # NHL points resolution
    nhl_p = _parse_nhl_box()
    if len(nhl_p):
        nhlp = nhl_p.copy()
        need = ((df["sport"] == "NHL") & ~np.isfinite(y_yes)).to_numpy()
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
    df = df[np.isfinite(df["y"]) & (~df["dnp"]) & np.isfinite(df["line_val"])].copy()
    df["y"] = df["y"].round().clip(0, 1)
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str)
    log("F3 low-count real-ask panel: rows={} tickers={} dates={} groups={} sources={}".format(
        len(df), df["ticker"].nunique(), df["date"].nunique(),
        df["group"].value_counts().to_dict(),
        df["outcome_src"].value_counts().to_dict()))
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Two-stage joint architecture: count PMF head -> residual MLP (BCE/Kelly)
# ---------------------------------------------------------------------------
class ResidualMLP(torch.nn.Module):
    def __init__(self, d, hidden=24):
        super().__init__()
        self.net = torch.nn.Sequential(
            torch.nn.Linear(d, hidden), torch.nn.SiLU(),
            torch.nn.Linear(hidden, max(8, hidden // 2)), torch.nn.SiLU(),
            torch.nn.Linear(max(8, hidden // 2), 1))
        torch.nn.init.zeros_(self.net[-1].bias)
        torch.nn.init.normal_(self.net[-1].weight, std=0.01)

    def forward(self, x):
        return DELTA_CLIP * torch.tanh(self.net(x)).squeeze(-1)


def compute_count_z(store, df_rows):
    scaler = store["scaler"]
    feat_cols = store["feat_cols"]
    disp_idx = [feat_cols.index(c) for c in store["disp_cols"] if c in feat_cols]
    X = torch.tensor(apply_scaler_df(df_rows, scaler), dtype=torch.float64)
    Xdisp = X[:, disp_idx] if disp_idx else torch.zeros((len(df_rows), 0), dtype=torch.float64)
    L = torch.tensor(df_rows["line_val"].to_numpy(float), dtype=torch.float64)
    pt = _store_tensors(store)
    with torch.no_grad():
        surv, _ = _count_forward(pt, X, Xdisp, L, store["head_type"], k=None)
        zc = _tlogit(surv)
    return zc.numpy().astype(np.float64)


def _build_resid_design(store, df_rows, mu=None, sd=None):
    Z = compute_count_z(store, df_rows)
    X0 = apply_scaler_df(df_rows, store["scaler"]).astype(np.float64)
    zy = np.asarray(df_rows["z_yes"].to_numpy(float), dtype=np.float64)
    D = np.column_stack([X0, Z - zy, Z])
    if mu is not None and sd is not None:
        D = (D - mu) / sd
    return D.astype(np.float32)


def _mlp_from_state(res_store):
    d = int(res_store["in_dim"])
    mlp = ResidualMLP(d, hidden=int(res_store.get("hidden", 24)))
    sd = {k: torch.tensor(np.asarray(v, dtype=np.float32)) for k, v in res_store["mlp_state"].items()}
    mlp.load_state_dict(sd)
    mlp.eval()
    return mlp


def fit_residual_mlp(count_store, ev_tr, objective, seed, epochs=20, batch=4096, hidden=24):
    torch.manual_seed(seed)
    np.random.seed(seed % (2 ** 31 - 1))
    D = _build_resid_design(count_store, ev_tr).astype(np.float64)
    mu = D.mean(0)
    sd = D.std(0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Xe = ((D - mu) / sd).astype(np.float32)
    Xe_t = torch.from_numpy(Xe)
    zy = torch.tensor(ev_tr["z_yes"].to_numpy(float), dtype=torch.float32)
    yy = torch.tensor(ev_tr["y_yes"].to_numpy(float), dtype=torch.float32)
    ay = torch.tensor(ev_tr["ask_yes"].to_numpy(float), dtype=torch.float32)
    an = torch.tensor(ev_tr["ask_no"].to_numpy(float), dtype=torch.float32)
    mlp = ResidualMLP(Xe.shape[1], hidden=hidden)
    params = list(mlp.parameters())
    opt = torch.optim.Adam(params, lr=1.5e-3, weight_decay=2e-4)
    dates = sorted(ev_tr["date"].astype(str).unique().tolist())
    if len(dates) >= 12:
        cut = dates[int(len(dates) * 0.85)]
        vm = (ev_tr["date"].astype(str).to_numpy() >= cut)
        tr_idx = np.where(~vm)[0]
        va_idx = np.where(vm)[0]
    else:
        tr_idx = np.arange(len(ev_tr))
        va_idx = tr_idx[:0]
    if len(tr_idx) < 500 or len(va_idx) < 300:
        tr_idx = np.arange(len(ev_tr))
        va_idx = tr_idx[:0]

    def loss_on(idx):
        xb = Xe_t[idx]
        zyb = zy[idx]
        yyb = yy[idx]
        ayb = ay[idx]
        anb = an[idx]
        dl = mlp(xb)
        po = torch.sigmoid(zyb + dl).clamp(1e-4, 1.0 - 1e-4)
        pn = (1.0 - po).clamp(1e-4, 1.0 - 1e-4)
        if objective == "BCE":
            bloss = 0.5 * (Fnn.binary_cross_entropy(po, yyb) +
                           Fnn.binary_cross_entropy(pn, 1.0 - yyb))
            wb = 1.0
        else:
            bloss = 0.5 * (_torch_kelly(po, yyb, ayb) +
                           _torch_kelly(pn, 1.0 - yyb, anb))
            wb = 25.0
        reg = 1e-3 * (dl * dl).mean()
        return wb * bloss + reg

    best_val = np.inf
    best_state = None
    best_ep = 0
    pat = 0
    rng = np.random.default_rng(seed)
    tr_t = torch.tensor(tr_idx, dtype=torch.long)
    va_t = torch.tensor(va_idx, dtype=torch.long)
    for ep in range(1, epochs + 1):
        mlp.train()
        perm = rng.permutation(tr_idx)
        for s0 in range(0, len(perm), batch):
            ids = torch.tensor(perm[s0:s0 + batch], dtype=torch.long)
            opt.zero_grad()
            loss = loss_on(ids)
            if not torch.isfinite(loss):
                continue
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 5.0)
            opt.step()
        mlp.eval()
        with torch.no_grad():
            if len(va_idx):
                vloss = float(loss_on(va_t).item())
            else:
                vloss = float(loss_on(tr_t[:2000]).item())
        if vloss < best_val - 1e-5:
            best_val = vloss
            best_ep = ep
            best_state = {k_: v.detach().clone().numpy().copy()
                          for k_, v in mlp.state_dict().items()}
            pat = 0
        else:
            pat += 1
            if pat >= 4:
                break
    if best_state is None:
        best_state = {k_: v.detach().clone().numpy().copy()
                      for k_, v in mlp.state_dict().items()}
    mlp.load_state_dict({k_: torch.tensor(v) for k_, v in best_state.items()})
    mlp.eval()
    with torch.no_grad():
        train_loss = float(loss_on(tr_t).item())
    return dict(
        objective=objective, in_dim=int(Xe.shape[1]), hidden=int(hidden),
        mu=mu, sd=sd, mlp_state=best_state,
        meta=dict(best_epoch=int(best_ep), best_val=fmt(best_val, 8),
                  train_loss=fmt(train_loss, 8), objective=objective,
                  hidden=int(hidden), epochs_max=int(epochs)),
    )


def predict_variant_hist(count_store, res_store, ev_df, sides_df):
    D = _build_resid_design(count_store, ev_df, res_store["mu"], res_store["sd"])
    mlp = _mlp_from_state(res_store)
    zy = torch.tensor(ev_df["z_yes"].to_numpy(float), dtype=torch.float32)
    with torch.no_grad():
        delta = mlp(torch.from_numpy(D))
        po = torch.sigmoid(zy + delta).numpy().astype(np.float64)
    idx = sides_df["ev_idx"].to_numpy(int)
    sgn = sides_df["side_sign"].to_numpy(float)
    return np.where(sgn > 0, po[idx], 1.0 - po[idx])


def predict_variant_f3(count_store, res_store, f3_df):
    D = _build_resid_design(count_store, f3_df, res_store["mu"], res_store["sd"])
    mlp = _mlp_from_state(res_store)
    zy = torch.tensor(f3_df["z_yes"].to_numpy(float), dtype=torch.float32)
    ss = torch.tensor(f3_df["side_sign"].to_numpy(float), dtype=torch.float32)
    with torch.no_grad():
        delta = mlp(torch.from_numpy(D))
        p = torch.sigmoid(ss * (zy + delta)).clamp(1e-3, 1.0 - 1e-3).numpy().astype(np.float64)
    return p


# ---------------------------------------------------------------------------
# F1/F2 walk-forward evaluation (vs B1_market_close)
# ---------------------------------------------------------------------------
VARIANTS = []
for _head in ("NB2", "ZIP", "HURDLE"):
    for _obj in ("KELLY", "BCE"):
        for _fs in ("MKT", "FULL"):
            VARIANTS.append(f"{_head}_{_obj}_{_fs}")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]


def _variant_spec(v):
    parts = v.split("_")
    return parts[0], parts[1], parts[2]


def predict_sides_hist(store, ev_df, sides_df):
    scaler = store["scaler"]
    feat_cols = store["feat_cols"]
    disp_idx = [feat_cols.index(c) for c in store["disp_cols"] if c in feat_cols]
    X = torch.tensor(apply_scaler_df(ev_df, scaler), dtype=torch.float64)
    Xdisp = X[:, disp_idx] if disp_idx else torch.zeros((len(ev_df), 0), dtype=torch.float64)
    L_t = torch.tensor(ev_df["line_val"].to_numpy(float), dtype=torch.float64)
    zy_ev = torch.tensor(ev_df["z_yes"].to_numpy(float), dtype=torch.float64)
    idx = torch.tensor(sides_df["ev_idx"].to_numpy(int), dtype=torch.long)
    ss = torch.tensor(sides_df["side_sign"].to_numpy(float), dtype=torch.float64)
    pt = _store_tensors(store)
    with torch.no_grad():
        surv, _ = _count_forward(pt, X, Xdisp, L_t, store["head_type"], k=None)
        zc = _tlogit(surv)
        delta = (pt["beta"] * (zc[idx] - zy_ev[idx]) + X[idx] @ pt["w_res"] +
                 pt["b_res"])
        p_side = torch.sigmoid(ss * (zy_ev[idx] + delta)).clamp(1e-3, 1.0 - 1e-3)
    return p_side.numpy().astype(np.float64)


def eval_hist_models(ev, mkt_feats, full_feats, disp_mkt, disp_full):
    hist_rows = []
    count_diag = []
    for fold in FOLDS:
        ev_tr = ev[ev["season_label"].astype(str).isin(fold["train"])].reset_index(drop=True).copy()
        ev_te = ev[ev["season_label"].astype(str) == fold["test"]].reset_index(drop=True).copy()
        ev_tr["ev_idx"] = np.arange(len(ev_tr))
        ev_te["ev_idx"] = np.arange(len(ev_te))
        if len(ev_tr) < 500 or len(ev_te) < 200:
            log(f"hist fold {fold['name']} insufficient train={len(ev_tr)} test={len(ev_te)}")
            continue
        ov = len(set(ev_tr["gid"].astype(str)) & set(ev_te["gid"].astype(str)))
        sides_tr = make_sides(ev_tr)
        sides_te = make_sides(ev_te)
        log(f"hist fold {fold['name']}: train_ev={len(ev_tr)} test_ev={len(ev_te)} "
            f"test_sides={len(sides_te)} groups={ev_te['group'].value_counts().to_dict()} "
            f"gid_overlap={ov}")
        test_pred = {}
        count_cache = {}
        for head in ("NB2", "ZIP", "HURDLE"):
            for fset in ("MKT", "FULL"):
                feats = mkt_feats if fset == "MKT" else full_feats
                disp = disp_mkt if fset == "MKT" else disp_full
                ci = {"NB2": 0, "ZIP": 1, "HURDLE": 2}[head] + (0 if fset == "MKT" else 10)
                cstore = fit_joint(ev_tr, None, feats, disp, head, "BCE",
                                   SEED + 1000 + 53 * ci + (0 if fold["name"] == "F1" else 5000),
                                   joint_binary=False, max_iter=25)
                cnll_te = eval_count_nll(cstore, ev_te)
                count_cache[(head, fset)] = (cstore, cnll_te)
                log(f"  count head {head}/{fset} {fold['name']}: "
                    f"train_nll={cstore['meta']['train_count_nll']} test_nll={cnll_te:.4f} "
                    f"alpha={cstore['meta'].get('alpha_mean')} pi={cstore['meta'].get('pi_mean')}")
        for vi, v in enumerate(VARIANTS):
            head, obj, fset = _variant_spec(v)
            cstore, cnll_te = count_cache[(head, fset)]
            res = fit_residual_mlp(cstore, ev_tr, obj,
                                   SEED + 1500 + 67 * vi + (0 if fold["name"] == "F1" else 5000))
            test_pred[v] = predict_variant_hist(cstore, res, ev_te, sides_te)
            count_diag.append(dict(
                fold=fold["name"], model=v, head=head, objective=obj,
                feat_set=fset, count_nll_test=fmt(cnll_te, 5),
                train_count_nll=cstore["meta"]["train_count_nll"],
                alpha_mean=cstore["meta"].get("alpha_mean"),
                pi_mean=cstore["meta"].get("pi_mean"),
                residual=res["meta"]))
            if fold["name"] == "F1" and v in ("NB2_KELLY_FULL", "NB2_BCE_MKT"):
                log(f"  trained {v} fold F1 residual={res['meta']} test_count_nll={cnll_te:.4f}")
        te = sides_te.copy()
        for v, p in test_pred.items():
            te[v] = p
        cells = ["POOLED_LOWCOUNT"] + sorted(te["group"].unique().tolist())
        for cell in cells:
            sub = te if cell == "POOLED_LOWCOUNT" else te[te["group"] == cell]
            if len(sub) < 60:
                continue
            ys = sub["y"].to_numpy(float)
            pm = sub["p_market"].to_numpy(float)
            bb, bll = brier_ll(ys, pm)
            rec = dict(fold=fold["name"], group=cell, n_test=int(len(sub)),
                       games=int(sub["gid"].nunique()),
                       dates=int(sub["date"].nunique()),
                       base_brier=fmt(bb.mean()), base_log_loss=fmt(bll.mean()),
                       gid_overlap=int(ov))
            for v in VARIANTS:
                ps = sub[v].to_numpy(float)
                mb, mll = brier_ll(ys, ps)
                rec[f"{v}_brier"] = fmt(mb.mean())
                rec[f"{v}_log_loss"] = fmt(mll.mean())
                rec[f"{v}_delta_brier"] = fmt((mb - bb).mean())
                rec[f"{v}_delta_log_loss"] = fmt((mll - bll).mean())
            hist_rows.append(rec)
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
                                        "metric": metric,
                                        "dates": int(sub["date"].nunique()),
                                        "games": int(sub["gid"].nunique()),
                                        "base_loss": fmt((bb if metric == "brier" else bll).mean()),
                                        "model_loss": fmt((mb if metric == "brier" else mll).mean())})
    return hist_rows, count_diag


# ---------------------------------------------------------------------------
# NFL multi-season chronological count WF (2020 -> 2021-2025 receptions)
# ---------------------------------------------------------------------------
def build_nfl_multi_events():
    d = pd.read_parquet(FS_NFL_MULTI)
    d = d[d["season"].astype(int).between(2020, 2025)].copy()
    if "position" in d.columns:
        d = d[d["position"].astype(str).str.upper().isin(["WR", "TE", "RB", "FB"])].copy()
    d["actual_count"] = pd.to_numeric(d["receptions"], errors="coerce")
    d = d[d["actual_count"].notna() & (d["actual_count"] >= 0)].copy()
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    drop = {"gid", "pid", "date", "season", "week", "team", "opponent", "home_flag",
            "player_name", "position", "targets", "carries", "receptions",
            "receiving_yards", "rushing_yards", "snap_pct", "offense_snaps",
            "target_share", "air_yards_share", "wopr", "receiving_air_yards",
            "route_proxy"}
    num_cols = [c for c in d.columns if c not in drop and pd.api.types.is_numeric_dtype(d[c])]
    feats = d[num_cols].apply(pd.to_numeric, errors="coerce").astype(float).reset_index(drop=True)
    ts = gc(d, "target_share_ewm5")
    t5, t10 = gc(d, "targets_ewm5"), gc(d, "targets_ewm10")
    snap = gc(d, "snap_pct_ewm5")
    route = gc(d, "route_proxy_ewm5")
    wopr = gc(d, "wopr_ewm5")
    comps = {
        "c_nfl_rec_tgtvol": ts * (t5 - t10),
        "c_nfl_rec_role_mix": ts * snap,
        "c_nfl_rec_tgtcv": np.abs(t5 - t10) / np.maximum(t5, 0.5),
        "c_nfl_rec_route_vol": route * t5,
        "c_nfl_rec_wopr_x_snap": wopr * snap,
    }
    for name, arr in comps.items():
        feats[name] = arr
    ev = pd.DataFrame(dict(
        sport=np.full(len(d), "NFL", dtype=object),
        group=np.full(len(d), "NFL_PROP_receptions", dtype=object),
        season_label=d["season"].astype(str).to_numpy(),
        date=d["date"].astype(str).to_numpy(),
        gid=np.asarray([f"NFL:{x}" for x in d["gid"].astype(str)], dtype=object),
        pid=d["pid"].astype(str).to_numpy(),
        line_val=np.full(len(d), 0.5, dtype=float),
        actual_count=d["actual_count"].to_numpy(float),
    ))
    for c in feats.columns:
        ev[c] = feats[c].to_numpy(float)
    ev = ev.sort_values(["date", "gid", "pid"]).reset_index(drop=True)
    return ev


def predict_count_prob(store, df_rows, threshold):
    """P(Y > threshold) from count head only."""
    scaler = store["scaler"]
    feat_cols = store["feat_cols"]
    disp_idx = [feat_cols.index(c) for c in store["disp_cols"] if c in feat_cols]
    X = torch.tensor(apply_scaler_df(df_rows, scaler), dtype=torch.float64)
    Xdisp = X[:, disp_idx] if disp_idx else torch.zeros((len(df_rows), 0), dtype=torch.float64)
    L = torch.full((len(df_rows),), float(threshold), dtype=torch.float64)
    pt = _store_tensors(store)
    with torch.no_grad():
        surv, _ = _count_forward(pt, X, Xdisp, L, store["head_type"], k=None)
    return surv.numpy().astype(np.float64)


def eval_nfl_count_folds():
    ev = build_nfl_multi_events()
    if len(ev) == 0:
        return [], []
    all_feats = [c for c in ev.columns if c not in (
        "sport", "group", "season_label", "date", "gid", "pid", "line_val",
        "actual_count") and pd.api.types.is_numeric_dtype(ev[c])]
    keep = []
    for c in all_feats:
        v = ev[c].to_numpy(float)
        fin = np.isfinite(v)
        if fin.sum() >= 200 and float(np.nanmin(v[fin])) != float(np.nanmax(v[fin])):
            keep.append(c)
    feats = keep
    disp = [c for c in feats if c.startswith("c_nfl_")]
    rows = []
    diags = []
    log(f"NFL multi count events rows={len(ev)} seasons={ev['season_label'].value_counts().sort_index().to_dict()} feats={len(feats)}")
    for test_season in [2021, 2022, 2023, 2024, 2025]:
        tr = ev[ev["season_label"].astype(int) < test_season].reset_index(drop=True)
        te = ev[ev["season_label"].astype(int) == test_season].reset_index(drop=True)
        if len(tr) < 500 or len(te) < 100:
            continue
        ov = len(set(tr["gid"]) & set(te["gid"]))
        stores = {}
        for head in ("POISSON", "NB2", "ZIP", "HURDLE"):
            seed_i = SEED + 6000 + test_season * 17 + {"POISSON": 0, "NB2": 1, "ZIP": 2, "HURDLE": 3}[head]
            stores[head] = fit_joint(tr, None, feats, disp, head, "BCE", seed_i,
                                     joint_binary=False, max_iter=22)
        nlls = {h: eval_count_nll(st, te) for h, st in stores.items()}
        y_ge3 = (te["actual_count"].to_numpy(float) >= 3).astype(float)
        base_rate = float((tr["actual_count"].to_numpy(float) >= 3).mean())
        base_brier = (base_rate - y_ge3) ** 2
        for head in ("NB2", "ZIP", "HURDLE", "POISSON"):
            st = stores[head]
            p3 = predict_count_prob(st, te, 2.5)
            mb = (p3 - y_ge3) ** 2
            rec = dict(fold=f"NFL_EXP_{test_season}", model=head, train_rows=int(len(tr)),
                       test_rows=int(len(te)), games=int(te["gid"].nunique()),
                       dates=int(te["date"].nunique()), gid_overlap=int(ov),
                       count_nll_test=fmt(nlls[head], 5),
                       delta_nll_vs_poisson=fmt(nlls[head] - nlls["POISSON"], 5),
                       p_ge3_base_rate=fmt(p3.mean(), 5),
                       p_ge3_brier=fmt(mb.mean(), 5),
                       p_ge3_brier_const=fmt(base_brier.mean(), 5),
                       p_ge3_delta_brier=fmt((mb - base_brier).mean(), 5),
                       **{k_: v_ for k_, v_ in st["meta"].items()
                          if k_ in ("alpha_mean", "pi_mean")})
            rows.append(rec)
            if head in ("NB2", "ZIP", "HURDLE"):
                dn = np.full(len(te), nlls[head] - nlls["POISSON"], dtype=float)
                for clname, col in (("gid", "gid"), ("date", "date")):
                    stb = cluster_boot_mean(dn, te[col].astype(str).to_numpy(), B=B,
                                            seed=SEED + 7000 + test_season * 31 + (5 if clname == "date" else 0))
                    add_test("nfl_count", f"NFL_REC|{head}|{test_season}", f"{head}_vs_POISSON",
                             clname, "delta_count_nll", stb["point"], stb["ci"],
                             stb["p_two"], len(te),
                             extra={"fold": f"NFL_EXP_{test_season}", "model": head,
                                    "dates": int(te["date"].nunique()),
                                    "games": int(te["gid"].nunique())})
                for clname, col in (("gid", "gid"), ("date", "date")):
                    stb = cluster_boot_mean(mb - base_brier, te[col].astype(str).to_numpy(), B=B,
                                            seed=SEED + 8000 + test_season * 37 + (5 if clname == "date" else 0))
                    add_test("nfl_count", f"NFL_REC_PGE3|{head}|{test_season}", f"{head}_PGE3",
                             clname, "delta_brier_pge3", stb["point"], stb["ci"],
                             stb["p_two"], len(te),
                             extra={"fold": f"NFL_EXP_{test_season}", "model": head,
                                    "dates": int(te["date"].nunique()),
                                    "games": int(te["gid"].nunique()),
                                    "base_brier": fmt(base_brier.mean()),
                                    "model_brier": fmt(mb.mean())})
        diags.append(dict(fold=f"NFL_EXP_{test_season}", nlls={k_: fmt(v_, 5) for k_, v_ in nlls.items()}))
    return rows, diags


# ---------------------------------------------------------------------------
# F3 zero-refit predictions, calibration, taker ROI, maker diagnostic
# ---------------------------------------------------------------------------
def fit_final_f3_models(ev, f3, mkt_feats, full_feats, disp_mkt, disp_full):
    mask = ev["season_label"].astype(str).isin(["2023-24", "2024-25", "2025-26"]).to_numpy()
    ev_tr = ev.loc[mask].reset_index(drop=True).copy()
    ev_tr["ev_idx"] = np.arange(len(ev_tr))
    sides_tr = make_sides(ev_tr)
    log(f"final F3 training events={len(ev_tr)} sides={len(sides_tr)} "
        f"groups={ev_tr['group'].value_counts().to_dict()}")
    diag = []
    count_cache = {}
    for head in ("NB2", "ZIP", "HURDLE"):
        for fset in ("MKT", "FULL"):
            feats = mkt_feats if fset == "MKT" else full_feats
            disp = disp_mkt if fset == "MKT" else disp_full
            ci = {"NB2": 0, "ZIP": 1, "HURDLE": 2}[head] + (0 if fset == "MKT" else 10)
            cstore = fit_joint(ev_tr, None, feats, disp, head, "BCE",
                               SEED + 8000 + 53 * ci, joint_binary=False, max_iter=25)
            count_cache[(head, fset)] = cstore
            log(f"  final count head {head}/{fset}: {cstore['meta']}")
    for vi, v in enumerate(VARIANTS):
        head, obj, fset = _variant_spec(v)
        cstore = count_cache[(head, fset)]
        res = fit_residual_mlp(cstore, ev_tr, obj, SEED + 9000 + 113 * vi)
        f3[v] = predict_variant_f3(cstore, res, f3)
        diag.append(dict(model=v, head=head, objective=obj, feat_set=fset,
                         train_count_nll=cstore["meta"].get("train_count_nll"),
                         alpha_mean=cstore["meta"].get("alpha_mean"),
                         pi_mean=cstore["meta"].get("pi_mean"),
                         residual=res["meta"]))
        log(f"  final F3 model {v}: n={len(f3)} mean_p={float(np.mean(f3[v])):.4f} "
            f"residual={res['meta']}")
    return diag


def eval_f3_calibration(f3):
    out = []
    cells = [("ALL_LOWCOUNT", np.ones(len(f3), dtype=bool)),
             ("NBA_PROP_tpm", (f3["group"] == "NBA_PROP_tpm").to_numpy()),
             ("NHL_PROP_points", (f3["group"] == "NHL_PROP_points").to_numpy())]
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
                       dates=int(sub["date"].nunique()),
                       games=int(sub["gid"].nunique()),
                       base_brier=fmt(bb0.mean()), model_brier=fmt(mb.mean()),
                       delta_brier=fmt((mb - bb0).mean()),
                       base_log_loss=fmt(ll0.mean()), model_log_loss=fmt(mll.mean()),
                       delta_log_loss=fmt((mll - ll0).mean()))
            out.append(rec)
            for metric, delta in (("brier", mb - bb0), ("log_loss", mll - ll0)):
                for clname, col in (("gid", "gid"), ("date", "date")):
                    st = cluster_boot_mean(delta, sub[col].astype(str).to_numpy(),
                                           B=B, seed=SEED + 11000 + len(TESTS) * 17)
                    add_test("f3_calib", f"{cname}|{v}", f"{cname}|{v}", clname,
                             f"delta_{metric}", st["point"], st["ci"],
                             st["p_two"], len(sub),
                             extra={"cell": cname, "model": v, "metric": metric,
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
                           B=B, seed=SEED + 13000 + len(TESTS) * 7)
    dt = cluster_boot_ratio(profit, cost, sub["date"].astype(str).to_numpy(),
                            B=B, seed=SEED + 14000 + len(TESTS) * 7)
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
             extra={"dates": int(sub["date"].nunique()),
                    "games": int(sub["gid"].nunique()),
                    "n_clusters": g.get("n_clusters")})
    add_test("f3_roi", "f3_roi", name, "date", "roi_post_fee", dt["point"], dt["ci"],
             dt["p_two"], len(sub),
             extra={"dates": int(sub["date"].nunique()),
                    "games": int(sub["gid"].nunique()),
                    "n_clusters": dt.get("n_clusters")})


def eval_f3_taker_arms(f3):
    recs = []
    ask = f3["ask"].to_numpy(float)
    fee = taker_fee(ask)
    cost = ask + fee
    mid_mask = (ask >= 0.35) & (ask <= 0.65)
    _taker_arm_eval(f3, "F3_ALL_TAKER", np.ones(len(f3), dtype=bool), recs)
    for v in VARIANTS:
        edge = f3[v].to_numpy(float) - cost
        _taker_arm_eval(f3, f"{v}|EDGE0", edge >= 0.0, recs)
        _taker_arm_eval(f3, f"{v}|EDGE2", edge >= 0.02, recs)
        _taker_arm_eval(f3, f"{v}|EDGE4", edge >= 0.04, recs)
        _taker_arm_eval(f3, f"{v}|MID_EDGE0", (edge >= 0.0) & mid_mask, recs)
        _taker_arm_eval(f3, f"{v}|NBA_TPM_EDGE0",
                        (edge >= 0.0) & (f3["group"] == "NBA_PROP_tpm").to_numpy(), recs)
        _taker_arm_eval(f3, f"{v}|NHL_PTS_EDGE0",
                        (edge >= 0.0) & (f3["group"] == "NHL_PROP_points").to_numpy(), recs)
    return recs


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


def eval_f3_maker(f3):
    out = {"shadow_sim": {}, "arms": [], "tests": []}
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_sim"]["rows"] = int(len(sh))
        out["shadow_sim"]["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        out["shadow_sim"]["n_dates"] = int(sh["slate_date"].nunique())
        out["shadow_sim"]["series_counts"] = sh["series"].value_counts().to_dict()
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
                    arm["model_p"] = arm[v].to_numpy(float)
                    st = ms.cell_stats(arm, "L_1c", "fill_1c", B=B,
                                       seed=SEED + 31000 + len(out["arms"]) * 17,
                                       include_date=True)
                    rec = {"model": v, "threshold": tname,
                           "n": int(len(arm)),
                           "dates": int(arm["slate_date"].nunique()),
                           "games": int(arm["gid"].nunique()),
                           "stats": _maker_cell_summary(st)}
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
                    # fill-conditional maker ROI test from cell_stats bootstrap
                    ci_roi = st.get(f"ci_{'gid' if cl == 'gid' else 'date'}", {}).get("roi_fill_ceil")
                    p_pos = st.get(f"ci_{'gid' if cl == 'gid' else 'date'}", {}).get("p_roi_fill_pos")
                    p_two = None if p_pos is None else min(1.0, 2.0 * min(p_pos, 1.0 - p_pos))
                    add_test("f3_maker", "f3_maker_roi", f"{v}|{tname}", cl,
                             "roi_fill_ceil", st["point"].get("roi_fill_ceil"),
                             ci_roi if ci_roi else [None, None], p_two, len(arm),
                             extra={"model": v, "threshold": tname,
                                    "dates": int(arm["slate_date"].nunique()),
                                    "games": int(arm["gid"].nunique())})
                    out["arms"].append(rec)
        out["shadow_sim"]["gate_note"] = (
            "shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); maker simulation "
            "is diagnostic only and never used for an EDGE claim. Strict min ask <= L "
            "pre-tip fill rule; L=bid+1c; exact ceil maker fee 0.0175.")
    except Exception as e:
        out["error"] = str(e)
        log(f"maker sim error: {e}")
    return out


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
    maker_as_pass = []
    maker_roi_pass = []
    for t in TESTS:
        if t.get("part") != "f3_maker":
            continue
        dates = int(t.get("dates", 0))
        if t.get("metric") == "abs_as_reduction":
            if (t.get("bh_q") is not None and float(t["bh_q"]) <= 0.05 and
                    t.get("ci_high") is not None and float(t["ci_high"]) < 0.0):
                maker_as_pass.append(t["arm"] + "|" + t["cluster"])
        if t.get("metric") == "roi_fill_ceil" and dates >= MIN_ET_DATES:
            if (t.get("bh_q") is not None and float(t["bh_q"]) <= 0.05 and
                    t.get("ci_low") is not None and float(t["ci_low"]) > 0):
                maker_roi_pass.append(t["arm"] + "|" + t["cluster"])
    hist_pass = len(hist_cells) > 0
    edge = bool(hist_pass and (len(f3_taker_pass) > 0 or len(maker_roi_pass) > 0))
    deployable = bool(hist_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    return dict(verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable,
                hist_pass=hist_pass, hist_pass_cells=hist_cells,
                hist_loose_cells=hist_loose,
                f3_roi_pass_arms=f3_taker_pass, f3_taker_roi_arms=f3_roi_all,
                maker_as_pass=maker_as_pass, maker_roi_pass=maker_roi_pass,
                gate_definitions={
                    "EDGE": ("F1 & F2 OOS Brier/log-loss beat B1_market_close on BOTH "
                             "gid and ET-date clustered CI<0 with BH q<=0.05 AND positive "
                             "net-of-fee real-ask taker ROI or fill-conditional maker ROI "
                             "on 15+ ET date F3 (both clusters CI>0, BH q<=0.05)."),
                    "DEPLOYABLE_FIX": ("Strict historical pass (both metrics, both folds "
                                       "F1&F2, both gid and date clusters, BH q<=0.05) OR "
                                       "fill-conditional |Delta_AS| reduction with BH q<=0.05 "
                                       "on >=15 ET dates. Shadow maker cache has 10 ET dates, "
                                       "so maker AS pass is diagnostic only and cannot qualify."),
                })


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp prediction CSV deleted after)
# ---------------------------------------------------------------------------
def frozen_eval(primary_pdf):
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
               "--study-id", "FBQ-568", "--variant-id", "F3_NB2_KELLY_FULL_lowcount_all_ask",
               "--family", "fbq568_discrete_count_hurdle_kelly",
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
    marker = "## FBQ-568 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS already contains FBQ-568 summary; append skipped")
            return False
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + marker + " (2026-12-25)\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS appended 5-line FBQ-568 summary")
        return True
    except Exception as e:
        log(f"MASTER append error: {e}")
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="full", choices=["probe", "full"])
    args = ap.parse_args()
    log("FBQ-568 joint discrete-count NB2/ZIP/Hurdle-Poisson + fee-adjusted Kelly residual study starting")
    torch.set_num_threads(min(8, os.cpu_count() or 1))

    audits = {"odds_hist": audit_sqlite(), "realvig": audit_realvig()}
    res_map, res_rows, res_settled, res_dates = load_results_map()
    cov = f3_coverage(res_rows, res_settled, res_dates)
    log(f"F3 coverage: quote_rows={cov['quote_time_log_rows']:,} "
        f"unique_tickers={cov['unique_tickers']:,} game_et_dates={cov['game_et_dates']} "
        f"results_rows={cov['results_rows']:,} results_settled={cov['results_settled_yes_no']:,} "
        f"gate={cov['gate_pass']}")

    ev = build_lowcount_events()
    if len(ev) == 0:
        log("FATAL: empty low-count historical event panel")
        return
    mkt_feats, full_feats, disp_mkt, disp_full = choose_features(ev)
    log(f"hist low-count events={len(ev)} groups={ev.groupby('group').size().to_dict()}")
    log(f"hist seasons={ev['season_label'].value_counts().sort_index().to_dict()}")
    log(f"feature dims: MKT={len(mkt_feats)} FULL={len(full_feats)} "
        f"DISP_MKT={len(disp_mkt)} DISP_FULL={len(disp_full)}")
    log(f"creative count-variance features={[c for c in full_feats if c.startswith('c_')]}")

    if args.stage == "probe":
        fold = FOLDS[0]
        ev_tr = ev[ev["season_label"].astype(str).isin(fold["train"])].reset_index(drop=True).copy()
        ev_te = ev[ev["season_label"].astype(str) == fold["test"]].reset_index(drop=True).copy()
        ev_tr["ev_idx"] = np.arange(len(ev_tr))
        ev_te["ev_idx"] = np.arange(len(ev_te))
        sides_tr = make_sides(ev_tr)
        sides_te = make_sides(ev_te)
        cstore = fit_joint(ev_tr, None, full_feats, disp_full, "NB2", "BCE",
                           SEED + 1, joint_binary=False, max_iter=25)
        res = fit_residual_mlp(cstore, ev_tr, "KELLY", SEED + 2)
        p = predict_variant_hist(cstore, res, ev_te, sides_te)
        y = sides_te["y"].to_numpy(float)
        pm = sides_te["p_market"].to_numpy(float)
        bb, bll = brier_ll(y, pm)
        mb, mll = brier_ll(y, p)
        cnll = eval_count_nll(cstore, ev_te)
        print(json.dumps(sanitize(dict(
            probe=True, train_ev=int(len(ev_tr)), test_ev=int(len(ev_te)),
            count_meta=cstore["meta"], residual_meta=res["meta"],
            count_nll_test=fmt(cnll, 5),
            base_brier=fmt(bb.mean()), model_brier=fmt(mb.mean()),
            delta_brier=fmt((mb - bb).mean()),
            base_ll=fmt(bll.mean()), model_ll=fmt(mll.mean()),
            delta_ll=fmt((mll - bll).mean()))), indent=2))
        return

    hist_rows, count_diag = eval_hist_models(ev, mkt_feats, full_feats, disp_mkt, disp_full)
    nfl_rows, nfl_diag = eval_nfl_count_folds()
    f3 = load_f3_real_ask_panel(res_map)
    f3_final_diag = fit_final_f3_models(ev, f3, mkt_feats, full_feats, disp_mkt, disp_full)
    f3_calib = eval_f3_calibration(f3)
    f3_roi = eval_f3_taker_arms(f3)
    maker_res = eval_f3_maker(f3)
    log(f"F3 scored rows={len(f3)} dates={f3['date'].nunique()} games={f3['gid'].nunique()}")

    apply_multiplicity()
    gates = evaluate_gates(f3, f3_roi)
    log(f"GATES: verdict={gates['verdict']} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} hist_pass={gates['hist_pass']} "
        f"f3_pass={gates['f3_roi_pass_arms']}")

    primary = f3.copy()
    primary["p_model"] = primary["NB2_KELLY_FULL"]
    frozen, blind = frozen_eval(primary if len(primary) >= 50 else None)
    log(f"frozen/blind: {frozen.get('status')} rows={frozen.get('rows')} blind={frozen.get('blind')}")

    hist_ok = [r for r in hist_rows if r.get("n_test", 0) >= 60]
    best_b = sorted(hist_ok, key=lambda r: min(r.get(f"{v}_delta_brier", 9.9) for v in VARIANTS))[:10]
    best_ll = sorted(hist_ok, key=lambda r: min(r.get(f"{v}_delta_log_loss", 9.9) for v in VARIANTS))[:10]
    pvals = [float(t["p_two"]) for t in TESTS if t.get("p_two") is not None]
    qvals = [float(t["bh_q"]) for t in TESTS if t.get("bh_q") is not None]
    hvals = [float(t["holm_p"]) for t in TESTS if t.get("holm_p") is not None]
    mult = dict(tests_total=len(TESTS), bh_le_05=int(sum(q <= 0.05 for q in qvals)),
                holm_le_05=int(sum(h <= 0.05 for h in hvals)), B=B,
                clustering="game (gid) and ET slate_date",
                note="BH/Holm applied globally across all formal hist + NFL count + F3 + maker cells")

    f3_panel_summary = dict(
        rows=int(len(f3)), unique_tickers=int(f3["ticker"].nunique()),
        games=int(f3["gid"].nunique()), dates=int(f3["date"].nunique()),
        date_min=str(f3["date"].min()), date_max=str(f3["date"].max()),
        groups={k: int(v) for k, v in f3["group"].value_counts().to_dict().items()},
        group_dates={k: int(v) for k, v in f3.groupby("group")["date"].nunique().to_dict().items()},
        outcome_sources=f3["outcome_src"].value_counts().to_dict(),
        ask_bands={
            "0.05_0.35": int(((f3["ask"] >= 0.05) & (f3["ask"] < 0.35)).sum()),
            "0.35_0.65": int(((f3["ask"] >= 0.35) & (f3["ask"] < 0.65)).sum()),
            "0.65_0.95": int(((f3["ask"] >= 0.65) & (f3["ask"] <= 0.95)).sum()),
        },
    )
    output = dict(
        study=dict(id="FBQ-568", slug=STEM,
                   title="Joint Discrete-Count (NB2/ZIP/Hurdle-Poisson) + Differentiable Fee-Adjusted Kelly Head on Low-Count Props",
                   date="2026-12-25", research_only=True, live_wiring=False,
                   baseline="B1_market_close (devigged real-vig close / real Kalshi mid ask)",
                   fee_schedule="exact Kalshi ceil fees (taker 0.07; maker 0.0175)",
                   bootstrap_B=B, seed=SEED, ask_band=[ASK_LO, ASK_HI],
                   stake_model=dict(cap=STAKE_CAP, alpha=STAKE_ALPHA, offset=STAKE_OFFSET),
                   variants=VARIANTS, low_groups=LOW_GROUPS,
                   note="ATTD absent from local derived data and Dec-2026 quote_time_log; NFL receptions used. NHL SOG absent from F3 quote_time_log; F3 uses NBA 3PM + NHL points."),
        verdict=gates, audits=audits, f3_coverage=cov,
        hist_panel_summary=dict(
            rows=int(len(ev)), events=int(len(ev)),
            groups=ev.groupby("group").size().to_dict(),
            seasons=ev["season_label"].value_counts().sort_index().to_dict(),
            mkt_feats=mkt_feats, full_feats=full_feats,
            disp_mkt=disp_mkt, disp_full=disp_full,
            n_mkt=len(mkt_feats), n_full=len(full_feats),
        ),
        creative_features={c: CREATIVE_META.get(c, "t2735u causal count-variance composite")
                           for c in full_feats if c.startswith("c_")},
        hist_models=hist_rows, hist_best=dict(best_delta_brier=best_b, best_delta_log_loss=best_ll),
        count_head_diagnostics=dict(hist=count_diag, f3_final=f3_final_diag),
        nfl_count_folds=nfl_rows, nfl_count_diag=nfl_diag,
        f3_panel_summary=f3_panel_summary,
        f3_calibration=f3_calib, f3_taker_arms=f3_roi, maker=maker_res,
        frozen_evaluator=frozen, multiplicity=mult, tests=TESTS,
        guardrails=dict(
            translated_main_fair_used=0, synthetic_ask_roi_claims=0,
            et_slate_date_joins=True, nov28_29_excluded=True,
            f3_real_kalshi_asks=True, exact_ceil_fees=True, dnp_excluded=True,
            shadow_maker_sim_ran=bool(maker_res.get("shadow_sim")),
            full_15plus_date_f3_coverage=bool(cov["gate_pass"]),
            temp_prediction_dumps_deleted=True,
        ),
    )
    out_json = guard_out_path(OUT_JSON)
    out_md = guard_out_path(REPORT)
    json.dump(sanitize(output), open(out_json, "w"), indent=2)
    log(f"wrote {out_json.name}")

    lines = []
    lines.append("# FBQ-568 — Joint Discrete-Count (NB2/ZIP/Hurdle-Poisson) + Differentiable Fee-Adjusted Kelly Head on Low-Count Props")
    lines.append("")
    lines.append(f"Generated: {pd.Timestamp.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC | Seed: {SEED} | Bootstrap B={B}")
    lines.append("")
    lines.append("## Verdict")
    lines.append(f"- **{gates['verdict']}**")
    lines.append(f"- EDGE gate: `{gates['EDGE']}`")
    lines.append(f"- DEPLOYABLE FIX gate: `{gates['DEPLOYABLE_FIX']}`")
    lines.append(f"- Historical strict B1-beating cells (both metrics/folds/clusters): `{len(gates['hist_pass_cells'])}`")
    for _c in gates["hist_pass_cells"]:
        lines.append(f"  - `{_c['group']}|{_c['model']}` ({', '.join(_c['clusters'])} clusters; F1 & F2)")
    lines.append(f"- Historical loose cells: `{len(gates.get('hist_loose_cells', []))}` — not gate-qualified")
    lines.append(f"- F3 positive net-fee taker pass arms: `{gates['f3_roi_pass_arms']}`")
    lines.append(f"- Maker AS reduction pass arms (diagnostic, shadow 10 dates): `{gates.get('maker_as_pass', [])}`")
    lines.append("")
    lines.append("## Data & Guardrails")
    lines.append(f"- F3 coverage gate: pass=`{cov['gate_pass']}` (quote_time_log rows={cov['quote_time_log_rows']:,}, "
                 f"unique tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, "
                 f"snapshot ET dates={cov['snapshot_et_dates']}; results.jsonl rows={cov['results_rows']:,}, "
                 f"settled={cov['results_settled_yes_no']:,}, ET dates={cov['results_et_dates']}); Nov 28-29 excluded rows={cov['nov28_29_rows_excluded']}.")
    lines.append("- `translated_main_fair` rows used in any claim: 0. Historical baseline B1_market_close is devigged real-vig closing book probability "
                 "(NBA nv_over, NHL/NFL market_p). F3 uses real Kalshi asks (ask 0.05-0.95, spread<=0.05, exact ceil taker fee, DNP excluded).")
    lines.append(f"- Historical low-count event panel rows={len(ev)}; groups={ev.groupby('group').size().to_dict()}; "
                 f"seasons={ev['season_label'].value_counts().sort_index().to_dict()}; "
                 f"features MKT={len(mkt_feats)}, FULL={len(full_feats)}.")
    lines.append(f"- F3 scored low-count panel: rows={len(f3)}, unique tickers={f3['ticker'].nunique()}, games={f3['gid'].nunique()}, "
                 f"ET dates={f3['date'].nunique()} ({f3['date'].min()}..{f3['date'].max()}), "
                 f"groups={f3['group'].value_counts().to_dict()}, group_dates={f3_panel_summary['group_dates']}, "
                 f"outcome sources={f3['outcome_src'].value_counts().to_dict()}.")
    lines.append("- Coverage note: local data has no NFL ATTD market and Dec-2026 quote_time_log has no NFL props or NHL SOG; "
                 "historical F1/F2 tests NBA 3PM, NHL Points, NHL SOG, NFL Receptions; F3 real-ask tests NBA 3PM + NHL Points.")
    lines.append("")
    lines.append("## Objective / Models")
    lines.append("- Discrete count heads: NB2 (feature-dependent dispersion alpha = softplus(a0 + X_disp w)), ZIP (zero-inflated Poisson), Hurdle-Poisson (zero hurdle + truncated Poisson). "
                 "Each is fit on actual integer counts (event-level count NLL).")
    lines.append("- Two-stage joint architecture: stage 1 fits the count head on event-level integer count NLL; stage 2 fits a residual MLP "
                 "(hidden 24, delta=3*tanh(...)) on paired YES/NO sides with count-head input z_count = logit(p_count(win)), "
                 "z_count - logit(B1_market_close), and z_count appended to features. Final p_side = sigmoid(side_sign*(logit(B1_market_close) + delta_mlp)). "
                 "Binary loss is either BCE or smooth differentiable fee-adjusted Kelly log-wealth "
                 "(c = ask + exact ceil fee, f = 0.25*sigmoid(30*(p_side-c)-3.5), loss = -[y log(1+f r)+(1-y) log(1-f)]); early stopping on last 15% chronological dates.")
    lines.append("- Variants: {NB2,ZIP,HURDLE} x {KELLY,BCE} x {MKT,FULL}. B1_market_close/A is always the residual anchor and comparator.")
    lines.append("- Creative t2735u count-variance features: " + "; ".join(sorted(output["creative_features"].keys())) + ".")
    lines.append("")
    lines.append("## F1/F2 Walk-Forward OOS (vs B1_market_close)")
    lines.append("F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted.")
    lines.append("")
    show_rows = hist_ok[:40]
    hdr = ["fold", "group", "n", "B1_brier", "NB2_KELLY_F", "ZIP_KELLY_F", "HURL_KELLY_F", "NB2_BCE_F", "best_model", "best_dB", "best_dLL"]
    tbl = []
    for r in show_rows:
        best_v = min(VARIANTS, key=lambda v: r.get(f"{v}_delta_brier", 9.9))
        tbl.append([r["fold"], r["group"], r["n_test"], _mdt(r["base_brier"]),
                    _mdt(r.get("NB2_KELLY_FULL_delta_brier")),
                    _mdt(r.get("ZIP_KELLY_FULL_delta_brier")),
                    _mdt(r.get("HURDLE_KELLY_FULL_delta_brier")),
                    _mdt(r.get("NB2_BCE_FULL_delta_brier")),
                    best_v,
                    _mdt(r.get(f"{best_v}_delta_brier")),
                    _mdt(r.get(f"{best_v}_delta_log_loss"))])
    lines.append(md_table(hdr, tbl))
    lines.append("")
    lines.append("### Count-head and residual-MLP diagnostics (test event count NLL, residual fit, dispersion)")
    cd_tbl = []
    for r in count_diag[:24]:
        rr = r.get("residual") or {}
        cd_tbl.append([r.get("fold"), r.get("model"), _mdt(r.get("count_nll_test")),
                       rr.get("best_epoch"), _mdt(rr.get("train_loss")),
                       _mdt(r.get("alpha_mean")), _mdt(r.get("pi_mean"))])
    lines.append(md_table(["fold", "model", "count_nll_test", "resid_best_epoch", "resid_train_loss", "alpha_mean", "pi_mean"], cd_tbl))
    lines.append("")
    lines.append("## NFL Multi-Season Chronological Count WF (2020 -> 2021-2025 receptions)")
    nfl_tbl = []
    for r in nfl_rows[:24]:
        nfl_tbl.append([r.get("fold"), r.get("model"), r.get("test_rows"),
                        _mdt(r.get("count_nll_test")), _mdt(r.get("delta_nll_vs_poisson")),
                        _mdt(r.get("p_ge3_delta_brier")), _mdt(r.get("alpha_mean")), _mdt(r.get("pi_mean"))])
    lines.append(md_table(["fold", "model", "n_test", "count_nll", "dNLL_vs_Pois", "dBrier_P>=3", "alpha", "pi"], nfl_tbl))
    lines.append("")
    lines.append("## F3 Dec-2026 Real Kalshi Ask Calibration & Taker ROI")
    lines.append("")
    cal_show = [r for r in f3_calib if r["cell"] in ("ALL_LOWCOUNT", "NBA_PROP_tpm", "NHL_PROP_points")]
    lines.append(md_table(["cell", "model", "n", "dates", "B1_brier", "model_brier", "dBrier", "B1_LL", "model_LL", "dLL"],
                          [[r["cell"], r["model"], r["n"], r["dates"], _mdt(r["base_brier"]),
                            _mdt(r["model_brier"]), _mdt(r["delta_brier"]),
                            _mdt(r["base_log_loss"]), _mdt(r["model_log_loss"]),
                            _mdt(r["delta_log_loss"])] for r in cal_show][:80]))
    lines.append("")
    roi_rows = [r for r in f3_roi if r.get("n", 0) >= 10]
    roi_rows = sorted(roi_rows, key=lambda r: r.get("roi_post_fee") if r.get("roi_post_fee") is not None else -9, reverse=True)[:40]
    lines.append(md_table(["arm", "n", "games", "dates", "hit", "mean_ask", "roi_post_fee", "CI_gid", "CI_date", "p_gid"],
                          [[r.get("arm"), r.get("n"), r.get("games"), r.get("dates"), _mdt(r.get("hit")),
                            _mdt(r.get("mean_ask")), _mdt(r.get("roi_post_fee")),
                            _mdt(r.get("roi_ci_gid")), _mdt(r.get("roi_ci_date")),
                            _mdt(r.get("p_two_gid"))] for r in roi_rows]))
    lines.append("")
    lines.append("## Maker Fill-Conditional Simulation (Guardrail 3, diagnostic)")
    shs = maker_res.get("shadow_sim", {})
    lines.append(f"- maker_fill_simulator.py on shadow_sim.parquet: rows={shs.get('rows')}, ET dates={shs.get('n_dates')} "
                 f"({shs.get('dates')}), matched F3 rows={shs.get('matched_rows')}, matched dates={shs.get('matched_dates')}.")
    lines.append(f"- Gate note: {shs.get('gate_note')}")
    lines.append(f"- base_bid1c: {json.dumps(shs.get('base_bid1c'))}")
    lines.append(f"- Maker arms evaluated: {len(maker_res.get('arms', []))}; sample: {json.dumps(maker_res.get('arms', [])[:2])}")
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
    lines.append("- Read-only derived parquet/json inputs; odds_hist.db opened ?mode=ro audit only; "
                 "zero SQLite writes, zero translated_main_fair rows used, zero synthetic asks, ET slate_date joins, "
                 "Nov 28-29 excluded, exact ceil fees, DNP excluded, maker simulation via maker_fill_simulator.py "
                 "on fbq404_work/shadow_sim.parquet; temp prediction dumps deleted.")
    lines.append("")
    open(out_md, "w").write("\n".join(lines))
    log(f"wrote {out_md.name}")

    best = best_b[0] if best_b else {}
    f3_best = sorted([r for r in f3_roi if r.get("roi_post_fee") is not None],
                     key=lambda r: r.get("roi_post_fee"))[-1] if f3_roi else {}
    summary = [
        f"1. **Verdict: {gates['verdict']}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); "
        f"joint NB2/ZIP/Hurdle-Poisson count head + differentiable fee-adjusted Kelly residual on low-count props "
        f"(NBA 3PM, NHL Points/SOG, NFL Receptions; ATTD absent locally) across F1/F2 real-vig and zero-refit F3 real Kalshi asks; "
        f"formal tests={mult['tests_total']}, BH q<=0.05={mult['bh_le_05']}, Holm p<=0.05={mult['holm_le_05']}.",
        f"2. **Coverage/guardrails:** F3 coverage gate={cov['gate_pass']} (quote_time_log rows={cov['quote_time_log_rows']:,}, "
        f"tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, results.jsonl rows={cov['results_rows']:,}); "
        f"hist events={len(ev)} groups={ev.groupby('group').size().to_dict()}, MKT/FULL feats={len(mkt_feats)}/{len(full_feats)}; "
        f"translated_main_fair used=0, zero gid overlap, ET slate_date joins, Nov 28-29 excluded, exact ceil fees, DNP excluded.",
        f"3. **F1/F2 OOS vs B1_market_close:** hist_pass={gates['hist_pass']}; pass cells="
        f"{[str(c['group'])+'|'+str(c['model']) for c in gates['hist_pass_cells']]}; best dBrier cell="
        f"{best.get('fold')}|{best.get('group')} dB={_mdt(min((best.get(f'{v}_delta_brier', 9.9) for v in VARIANTS), default=None))}; "
        f"NFL chronological multi-season count folds rows={len(nfl_rows)} (2020->2021-2025).",
        f"4. **F3 Dec-2026 real Kalshi asks & maker:** rows={len(f3)}, ET dates={f3['date'].nunique()}, games={f3['gid'].nunique()}, "
        f"groups={f3_panel_summary['groups']}, group_dates={f3_panel_summary['group_dates']}; best taker arm={f3_best.get('arm')} "
        f"n={f3_best.get('n')} ROI={_mdt(f3_best.get('roi_post_fee'))} CI_gid={_mdt(f3_best.get('roi_ci_gid'))}; "
        f"f3_roi_pass={gates['f3_roi_pass_arms']}; shadow maker sim dates={shs.get('n_dates')} (<15 => diagnostic only).",
        f"5. **Artifacts/guardrails:** `{SCRIPT.name}`, `{out_json.name}`, `{out_md.name}`; "
        f"frozen_evaluator status={frozen.get('status')} rows={frozen.get('rows')} blind={json.dumps(frozen.get('blind'))}; "
        f"temp prediction dumps deleted; zero live wiring/API/secrets/bets/git push.",
    ]
    append_master(summary)
    try:
        import shutil
        for p in WORK.glob("tmp_*"):
            if p.is_file():
                p.unlink()
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("DONE")


if __name__ == "__main__":
    main()







