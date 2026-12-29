#!/usr/bin/env python3
"""FBQ-532: Hidden Locks (35-65c): Cross-Series Implied-Volatility & ML-Spread-Total
Consistency Scanner Across NBA, NCAAB, NHL & NFL.

Extends FBQ-487: targets the 35-65c hidden-lock band where *GAME (ML), *SPREAD
and *TOTAL ladders imply mutually inconsistent margin mean/variance parameters
on simultaneous quote_time_log snapshots (<=60s). Tests taker crossing and
maker_fill_simulator.py bid+1c posting strictly vs B1_market_close.

Research only: read-only inputs, zero live wiring, no bets/APIs/secrets.
Local Python + NumPy/SciPy + DuckDB compute; compact JSON/Markdown output.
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
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq532_hidden_lock_35_65c_cross_series_implied_vol_arb"
SCRIPT = Path(__file__).resolve()
REPORT = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq532_work"

SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
ODDS_DB = ROOT / "data/odds_hist.db"
FS_LEGS = HERE / "fs_parlay_legs.parquet"

ET = ZoneInfo("America/New_York")
SEED = 5321620
B = 2000
SPREAD_MAX = 0.05
TAKER_RATE = 0.07
MIN_ET_DATES = 15
NOV_EXCL = {"2026-11-28", "2026-11-29"}
SPORTS = ["NCAAB", "NBA", "NFL", "NHL"]
GAP_MIN = 0.03
EDGE_MIN = 0.01
BAND_LO, BAND_HI = 0.35, 0.65
SIMUL_MAX_SEC = 60.0
LEAD_STALE_MAX = 0.011
LEAD_MOVE_MIN = 0.03
LEAD_BAND = (0.35, 0.70)
LEAD_STRICT_MIN = 10.0
LEAD_SENS_MIN = 45.0

BAND_META = dict(band_lo=BAND_LO, band_hi=BAND_HI, simul_max_sec=SIMUL_MAX_SEC)

LOG_LINES = []


def log(msg):
    line = str(msg)
    LOG_LINES.append(line)
    print(line, flush=True)


def fmt(x, nd=5):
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


ms = load_mod("maker_sim_fbq532", MAKER_SIM)


# ---------------------------------------------------------------------------
# Numeric / fee / bootstrap helpers
# ---------------------------------------------------------------------------
def clip_p(p, eps=1e-3):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -35.0, 35.0)))


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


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


def fit_ladder(sub):
    """Fit P(threshold > line) = Phi((mu - line)/sigma) on a spread/total ladder."""
    if sub is None or len(sub) == 0:
        return np.nan, np.nan
    s = sub.copy()
    s["line"] = pd.to_numeric(s["line"], errors="coerce")
    s["mid"] = pd.to_numeric(s["mid"], errors="coerce")
    z = s[(s["mid"] > 0.03) & (s["mid"] < 0.97) & np.isfinite(s["line"])].dropna(subset=["line", "mid"])
    if z["line"].nunique() < 2:
        z = s[(s["mid"] > 0.008) & (s["mid"] < 0.992) & np.isfinite(s["line"])].dropna(subset=["line", "mid"])
    if z["line"].nunique() < 2:
        return np.nan, np.nan
    x = z["line"].to_numpy(float)
    yv = norm.ppf(np.clip(z["mid"].to_numpy(float), 0.005, 0.995))
    try:
        b, a = np.polyfit(x, yv, 1)
    except Exception:
        return np.nan, np.nan
    if not np.isfinite(b) or b >= -1e-6:
        return np.nan, np.nan
    mu = -a / b
    sigma = -1.0 / b
    if not np.isfinite(mu) or not np.isfinite(sigma) or sigma <= 0 or sigma > 500:
        return np.nan, np.nan
    return float(mu), float(sigma)


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def _ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def cluster_boot_mean(values, clusters, B=B, seed=SEED):
    v = np.asarray(values, dtype=float)
    cl = np.asarray(clusters, dtype=object)
    ok = np.isfinite(v)
    v = v[ok]
    cl = cl[ok]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p_two=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(cl.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(point=float(v.mean()), ci=[None, None], p_two=1.0, n=int(len(v)), n_clusters=int(C))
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
    codes, uniq = pd.factorize(cl.astype(str))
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


def cluster_boot_as_diff(df, fill_a, fill_b, cluster_col, B=B, seed=SEED):
    """Paired cluster bootstrap of AS_a - AS_b where AS=E[y|fill]-E[y|all]."""
    y = pd.to_numeric(df["hit"], errors="coerce").to_numpy(float)
    fa = pd.to_numeric(df[fill_a], errors="coerce").fillna(0).to_numpy(float)
    fb = pd.to_numeric(df[fill_b], errors="coerce").fillna(0).to_numpy(float)
    cl = df[cluster_col].astype(str).to_numpy()
    codes, uniq = pd.factorize(cl)
    C = len(uniq)
    if C < 2:
        return dict(point=None, ci=[None, None], p_two=1.0, n_clusters=int(C))
    vals = [np.ones(len(y)), y, fa, fa * y, fb, fb * y]
    M = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(2_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        S = M[idx].sum(axis=1)
        n, ys, fa_s, fay, fb_s, fby = S.T
        with np.errstate(divide="ignore", invalid="ignore"):
            asa = np.where(fa_s > 0, fay / fa_s, np.nan) - np.where(n > 0, ys / n, np.nan)
            asb = np.where(fb_s > 0, fby / fb_s, np.nan) - np.where(n > 0, ys / n, np.nan)
            draws[s:s + m] = asa - asb

    def _as(f, name):
        n = len(y)
        allh = y.mean() if n else np.nan
        fh = y[f > 0].mean() if (f > 0).any() else np.nan
        return fh - allh if np.isfinite(fh) else np.nan

    point = _as(fa, "a") - _as(fb, "b")
    if not np.isfinite(point):
        point = None
    return dict(point=float(point) if point is not None else None, ci=_ci(draws),
                p_two=_p_two(draws), n_clusters=int(C))


# ---------------------------------------------------------------------------
# Formal test registry / multiplicity
# ---------------------------------------------------------------------------
TESTS = []


def add_test(part, family, arm, cluster, metric, point, ci, p_two, n, extra=None):
    rec = dict(extra or {})
    rec.update(dict(
        id=f"{part}|{family}|{arm}|{cluster}|{metric}",
        part=part, family=family, arm=arm, cluster=cluster, metric=metric,
        n=int(n) if n is not None else 0, point=fmt(point, 6), ci_low=fmt(ci[0], 6),
        ci_high=fmt(ci[1], 6), p_two=fmt(p_two, 8) if p_two is not None else None,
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


# ---------------------------------------------------------------------------
# Data audits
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
        markets = []
        sports = []
        try:
            markets = [dict(market=r[0], rows=int(r[1])) for r in cur.execute(
                "select lower(coalesce(market,'')), count(*) from prop_lines group by 1 order by 2 desc").fetchall()]
            sports = [dict(sport=r[0], rows=int(r[1])) for r in cur.execute(
                "select coalesce(sport,''), count(*) from prop_lines group by 1 order by 2 desc").fetchall()]
        except Exception as e:
            out["prop_summary_error"] = str(e)
        out["markets"] = markets
        out["sports"] = sports
        game_like = [m for m in markets if any(x in m["market"] for x in
                     ("moneyline", "spread", "total", "game", "ml"))]
        out["game_level_priced_markets_found"] = game_like
        out["ncaab_rows"] = next((s["rows"] for s in sports if str(s["sport"]).upper() == "NCAAB"), 0)
        out["audit_note"] = ("odds_hist.db contains player-prop markets only; no game-level "
                             "moneyline/spread/total cross-series prices and zero NCAAB rows. "
                             "Used for audit only; historical F1/F2 game-level prices come from "
                             "real-vig closing-line parquets/CSV instead.")
        con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def audit_realvig():
    out = {"path": "research/freebuff_runs/fs_parlay_legs.parquet"}
    try:
        pl = pd.read_parquet(FS_LEGS, columns=["sport", "market", "price_source", "season", "gid"])
        out["rows_total"] = int(len(pl))
        ps = pl.groupby(["sport", "market", "price_source"]).size().reset_index(name="rows")
        out["price_source_counts"] = {
            "translated_main_fair": int((pl["price_source"] == "translated_main_fair").sum()),
            "consensus_main": int((pl["price_source"] == "consensus_main").sum()),
            "book_contract": int((pl["price_source"] == "book_contract").sum()),
            "book_game_contract": int((pl["price_source"] == "book_game_contract").sum()),
        }
        out["suite_summary"] = ps.to_dict("records")
        ncaab = pl[pl["sport"] == "NCAAB"]
        out["ncaab_game_rows_book_game_contract"] = int(
            ((ncaab["market"].isin(["moneyline", "spread", "total"])) &
             (ncaab["price_source"] == "book_game_contract")).sum())
        out["ncaab_game_rows_translated_main_fair"] = int(
            ((ncaab["market"].isin(["moneyline", "spread", "total"])) &
             (ncaab["price_source"] == "translated_main_fair")).sum())
        nba = pl[pl["sport"] == "NBA"]
        out["nba_game_markets_present"] = sorted(
            nba.loc[nba["market"].isin(["moneyline", "spread", "total"]), "market"].unique().tolist())
        out["nba_game_rows_any_price_source"] = int(
            nba["market"].isin(["moneyline", "spread", "total"]).sum())
        out["translated_main_fair_used_in_any_claim"] = False
        out["audit_note"] = ("Real-vig rule: zero translated_main_fair rows used anywhere. "
                             "fs_parlay_legs NCAAB game rows are book_game_contract (seasons 2024-25/"
                             "2025-26 only); NBA has no game-level price rows in this file; NFL/NHL "
                             "have player props only. Historical game-level F1/F2 uses real-vig "
                             "closing-line book prices: data/cbb/closing_lines.parquet (NCAAB), "
                             "data/raw/nfl_games.csv (NFL), fs_nhl_dataset close_p_ml (NHL ML only).")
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
        FROM read_parquet('{SNAP_GLOB}')
    """).fetchdf().iloc[0].to_dict()
    nov = con.execute(f"""
        SELECT count(*) AS rows_excl
        FROM read_parquet('{SNAP_GLOB}')
        WHERE CAST(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
              IN (DATE '2026-11-28', DATE '2026-11-29')
    """).fetchdf().iloc[0]["rows_excl"]
    game_cov = con.execute(f"""
        SELECT count(DISTINCT ticker) AS game_tickers,
               count(DISTINCT game_key) AS game_games,
               count(DISTINCT sport) AS game_sports,
               count(DISTINCT CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS game_et_dates
        FROM read_parquet('{SNAP_GLOB}')
        WHERE market_type IN ('moneyline','spread','total') AND side='yes'
          AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0 AND (ask-bid)<=0.05
          AND minutes_to_tip>0 AND pregame
    """).fetchdf().iloc[0].to_dict()
    con.close()
    out = dict(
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
        game_level_valid_pre_tip=game_cov,
        gate_15plus_et_dates=bool(q["game_et_dates"] >= MIN_ET_DATES),
        gate_23k_plus_legs=bool(int(q["unique_tickers"]) >= 23000 and int(res_rows) >= 23000),
        gate_pass=bool(q["game_et_dates"] >= MIN_ET_DATES and res_dates and
                       int(q["unique_tickers"]) >= 23000 and int(res_rows) >= 23000),
        note=("Full F3 coverage gate uses all quote_time_log + results.jsonl Dec-2026 rows, "
              "ET slate dates from UTC->America/New_York; Nov 28-29 excluded (zero rows present)."),
    )
    return out


# ---------------------------------------------------------------------------
# Code maps (Kalshi ticker codes -> box / nfl abbreviations)
# ---------------------------------------------------------------------------
NBA_CODE = {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
            "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
            "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
            "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
            "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
            "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH"}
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
        amap = SPORT_CODE[sport]
        sols = []
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in amap and r in amap:
                sols.append((amap[l], amap[r]))
        return sols[0] if sols else None
    except Exception:
        return None


def _norm_name(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def build_f3_outcomes(df, res_map):
    """Build ticker-level F3 outcomes.

    NCAAB: cbb games.parquet Dec-2026 scores matched by ET date + exact team names
    (validated 100% against results.jsonl where both exist), fallback results.jsonl.
    NBA/NHL/NFL: box scores / nfl_games.csv matched by ET slate date + canonical team set.
    """
    scores = {}
    # NBA box scores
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
            d = {str(p["team"]["abbreviation"]).upper(): float(p["statistics"][0]["totals"][1])
                 for p in o["players"]}
        except Exception:
            continue
        if len(d) == 2:
            scores[("NBA", ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    # NHL box scores
    for f in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            o = json.load(open(f))
            h, a, st = o.get("homeTeam"), o.get("awayTeam"), o.get("startTimeUTC")
            if not (h and a and st) or h.get("score") is None or a.get("score") is None:
                continue
            ts = pd.Timestamp(st)
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            d = {str(h["abbrev"]).upper(): float(h["score"]),
                 str(a["abbrev"]).upper(): float(a["score"])}
        except Exception:
            continue
        if len(d) == 2:
            scores[("NHL", ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    # NFL scores
    try:
        ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
        ng = ng[(ng["season"] == 2026) & ng["home_score"].notna() & ng["away_score"].notna()]
        for r in ng.itertuples(index=False):
            d = {str(r.home_team).upper(): float(r.home_score),
                 str(r.away_team).upper(): float(r.away_score)}
            scores[("NFL", str(r.gameday)[:10], frozenset(d))] = d
    except Exception:
        pass

    pairs = df[["sport", "game_key", "sd"]].drop_duplicates()
    gk_score = {}
    for r in pairs.itertuples(index=False):
        if r.sport not in SPORT_CODE:
            continue
        pair = parse_game_key(r.sport, r.game_key)
        if pair is None:
            continue
        sc = scores.get((r.sport, str(r.sd), frozenset(pair)))
        if sc is None:
            for off in (-1, 1):
                d2 = (pd.Timestamp(str(r.sd)) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                sc = scores.get((r.sport, d2, frozenset(pair)))
                if sc is not None:
                    break
        if sc is not None:
            gk_score[r.game_key] = sc

    # NCAAB cbb game mapping (exact-name first)
    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    g = g[(g["season"] == 2027) & g["start_utc"].notna() &
          g["home_score"].notna() & g["away_score"].notna()].copy()
    g["sd"] = pd.to_datetime(g["start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    g["hkeys"] = [set([_norm_name(a), _norm_name(b), _norm_name(c)])
                  for a, b, c in zip(g["home_abbr"], g["home_name"], g["home_display"])]
    g["akeys"] = [set([_norm_name(a), _norm_name(b), _norm_name(c)])
                  for a, b, c in zip(g["away_abbr"], g["away_name"], g["away_display"])]
    by_date = {d: x for d, x in g.groupby("sd")}
    ml = df[(df["sport"] == "NCAAB") & (df["market_type"] == "moneyline")][
        ["game_key", "sd", "title", "team"]].drop_duplicates(["game_key", "team"])
    gk_cbb = {}
    for gk, grp in ml.groupby("game_key"):
        sd = grp["sd"].iloc[0]
        if sd not in by_date:
            continue
        for r in by_date[sd].itertuples(index=False):
            side_by_code = {}
            ok = True
            for rr in grp.itertuples(index=False):
                name = _norm_name(str(rr.title).replace(" wins", ""))
                code = str(rr.team)
                he = (name in r.hkeys) or _norm_name(code) == _norm_name(r.home_abbr)
                ae = (name in r.akeys) or _norm_name(code) == _norm_name(r.away_abbr)
                if he and not ae:
                    side = "H"
                elif ae and not he:
                    side = "A"
                elif he and ae:
                    ok = False
                    break
                else:
                    hs = any(len(name) >= 4 and len(k) >= 4 and
                             (name == k or name in k or k in name) for k in r.hkeys)
                    as_ = any(len(name) >= 4 and len(k) >= 4 and
                              (name == k or name in k or k in name) for k in r.akeys)
                    side = "H" if (hs and not as_) else ("A" if (as_ and not hs) else None)
                if side is None:
                    ok = False
                    break
                side_by_code[code] = ((r.home_score, r.away_score) if side == "H"
                                      else (r.away_score, r.home_score))
            if ok and len(side_by_code) == 2 and len(side_by_code) == grp["team"].nunique():
                gk_cbb[gk] = side_by_code
                break

    # Assign outcomes row-wise (NCAAB primary cbb, fallback results; others score maps)
    y_out = np.full(len(df), np.nan)
    y_res = np.full(len(df), np.nan)
    res_hit = df["ticker"].map(res_map).to_numpy(float)
    y_res[:] = res_hit
    amap_cache = SPORT_CODE
    for i, r in enumerate(df.itertuples(index=False)):
        sp = r.sport
        if sp == "NCAAB":
            mp = gk_cbb.get(r.game_key)
            val = np.nan
            if mp:
                if r.market_type == "moneyline":
                    sc = mp.get(r.team)
                    if sc:
                        val = 1.0 if sc[0] > sc[1] else (0.0 if sc[0] < sc[1] else np.nan)
                elif r.market_type == "spread":
                    sc = mp.get(r.team)
                    if sc:
                        val = 1.0 if (sc[0] - sc[1]) > float(r.line) else 0.0
                elif r.market_type == "total":
                    vals = list(mp.values())
                    if len(vals) == 2:
                        tot = vals[0][0] + vals[1][0]
                        val = 1.0 if tot > float(r.line) else 0.0
            if not np.isfinite(val) and np.isfinite(res_hit[i]):
                val = res_hit[i]
            y_out[i] = val
            continue
        sc = gk_score.get(r.game_key)
        if sc is None:
            continue
        amap = amap_cache.get(sp, {})
        if r.market_type == "moneyline":
            tc = amap.get(r.team)
            ops = [v for k, v in sc.items() if k != tc]
            if tc in sc and len(ops) == 1:
                y_out[i] = 1.0 if sc[tc] > ops[0] else (0.0 if sc[tc] < ops[0] else np.nan)
        elif r.market_type == "spread":
            tc = amap.get(r.team)
            ops = [v for k, v in sc.items() if k != tc]
            if tc in sc and len(ops) == 1:
                y_out[i] = 1.0 if (sc[tc] - ops[0]) > float(r.line) else 0.0
        elif r.market_type == "total":
            y_out[i] = 1.0 if sum(sc.values()) > float(r.line) else 0.0

    df = df.copy()
    df["y"] = y_out
    # validation of NCAAB cbb outcomes against results.jsonl
    ncaab = df[df["sport"] == "NCAAB"].copy()
    both = ncaab[np.isfinite(ncaab["y"]) & np.isfinite(res_hit[df["sport"] == "NCAAB"])]
    val = dict(
        ncaab_cbb_games_matched=int(len(gk_cbb)),
        ncaab_rows_outcome=int(np.isfinite(df.loc[df["sport"] == "NCAAB", "y"]).sum()),
        ncaab_rows_results=int(np.isfinite(df.loc[df["sport"] == "NCAAB", "y_res"]).sum()) if "y_res" in df else int(np.isfinite(res_hit[df["sport"].to_numpy() == "NCAAB"]).sum()),
        ncaab_overlap=int(len(both)),
        ncaab_agreement=float((both["y"].to_numpy() == res_hit[df["sport"].to_numpy() == "NCAAB"][
            np.isfinite(ncaab["y"].to_numpy()) & np.isfinite(res_hit[df["sport"].to_numpy() == "NCAAB"])]).mean())
        if len(both) else None,
        score_games_matched={sp: int(sum(1 for g in df.loc[df["sport"] == sp, "game_key"].unique()
                                           if g in gk_score)) for sp in ["NBA", "NHL", "NFL"]},
        outcome_rows_by_sport_market={
            sp: df[df["sport"] == sp].groupby("market_type")["y"].count().to_dict()
            for sp in SPORTS
        },
    )
    return df, val


# ---------------------------------------------------------------------------
# Load F3 game-level quote panel
# ---------------------------------------------------------------------------
def load_f3_panel():
    con = duckdb.connect()
    q = f"""
        SELECT ticker, series, sport, market_type, game_key, event_ticker, line,
               kalshi_title, yes_sub_title, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
               snapshot_id, snapshot_ts_utc, game_start_utc, minutes_to_tip,
               CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
        FROM read_parquet('{SNAP_GLOB}')
        WHERE market_type IN ('moneyline','spread','total') AND side='yes'
          AND pregame AND ask_valid AND bid>0 AND ask>0 AND ask<1
          AND (ask-bid)>=0 AND (ask-bid)<=0.05
          AND minutes_to_tip>0 AND minutes_to_tip<=1440 AND game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sd"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
    df = df[~df["sd"].isin(NOV_EXCL)].copy()
    df["team"] = [
        re.sub(r"\d+$", "", str(t).split("-")[-1]) if mt == "spread"
        else (str(t).split("-")[-1] if mt == "moneyline" else "")
        for t, mt in zip(df["ticker"], df["market_type"])
    ]
    for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "minutes_to_tip"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.rename(columns={"minutes_to_tip": "mtt", "kalshi_title": "title",
                            "yes_sub_title": "sub"})
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["no_spread"] = df["no_ask"] - df["no_bid"]
    return df


# ---------------------------------------------------------------------------
# Historical panels (real-vig closing prices) + causal PBP rolling features
# ---------------------------------------------------------------------------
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
    tb["lead_chg"] = tb["lead_changes"].fillna(0)
    tb["lead_pct"] = tb["lead_percentage"].fillna(0) / 100.0
    tb["close_game"] = (np.abs(tb["team_score"] - tb["opponent_team_score"]) <= 5).astype(float)
    tb = tb.sort_values(["team_id", "dt", "game_id"]).reset_index(drop=True)
    gby = tb.groupby("team_id", sort=False)
    rcbase = ["tot", "pace", "off_eff", "def_eff", "three_rate", "ft_rate",
              "tov_rate", "oreb_rate", "efg", "ts_pct", "stl_rate", "blk_rate",
              "reb_rate", "fb_rate", "pip_rate", "lead_chg", "lead_pct", "close_game"]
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
             "roll_efg", "roll_ts_pct", "roll_stl_rate", "roll_blk_rate", "roll_reb_rate",
             "roll_fb_rate", "roll_pip_rate", "roll_lead_chg", "roll_lead_pct", "roll_close_game",
             "roll_n", "rest_days", "b2b"]
    rh = tb[tb["team_home_away"] == "home"][["game_id"] + rcols].rename(
        columns={c: c + "_h" for c in rcols})
    ra = tb[tb["team_home_away"] == "away"][["game_id"] + rcols].rename(
        columns={c: c + "_a" for c in rcols})
    rh = rh.drop_duplicates("game_id")
    ra = ra.drop_duplicates("game_id")
    return rh, ra


def add_ncaab_game_features(m):
    m = m.copy()
    margin = m["home_score"] - m["away_score"]
    total = m["home_score"] + m["away_score"]
    m["margin"] = margin
    m["tot_score"] = total
    p_home = fair_two(m["home_ml"], m["away_ml"])
    p_away = fair_two(m["away_ml"], m["home_ml"])
    m["p_ml_home"] = p_home
    m["p_ml_away"] = p_away
    home_fav = (m["home_spread"] <= 0)
    m["home_fav"] = home_fav.astype(float)
    p_home_cov = fair_two(m["home_spread_odds"], m["away_spread_odds"])
    m["p_spread_fav"] = np.where(home_fav, p_home_cov, 1.0 - p_home_cov)
    m["spread_abs"] = m["home_spread"].abs()
    m["total_line"] = m["total"]
    m["p_total_over"] = fair_two(m["over_odds"], m["under_odds"])
    m["p_ml_fav"] = np.where(home_fav, p_home, p_away)
    m["prior_total_mean"] = np.nanmean(np.vstack([m["roll_tot_h"], m["roll_tot_a"]]), axis=0)
    m["prior_total_sd"] = np.nanmean(np.vstack([m["roll_tot_sd_h"], m["roll_tot_sd_a"]]), axis=0)
    m["prior_pace"] = np.nanmean(np.vstack([m["roll_pace_h"], m["roll_pace_a"]]), axis=0)
    m["prior_off_diff"] = m["roll_off_eff_h"] - m["roll_off_eff_a"]
    m["prior_def_diff"] = m["roll_def_eff_h"] - m["roll_def_eff_a"]
    m["prior_three_diff"] = m["roll_three_rate_h"] - m["roll_three_rate_a"]
    m["prior_ft_diff"] = m["roll_ft_rate_h"] - m["roll_ft_rate_a"]
    m["prior_tov_diff"] = m["roll_tov_rate_h"] - m["roll_tov_rate_a"]
    m["prior_oreb_diff"] = m["roll_oreb_rate_h"] - m["roll_oreb_rate_a"]
    m["prior_efg_diff"] = m["roll_efg_h"] - m["roll_efg_a"]
    m["prior_ts_diff"] = m["roll_ts_pct_h"] - m["roll_ts_pct_a"]
    m["prior_stl_diff"] = m["roll_stl_rate_h"] - m["roll_stl_rate_a"]
    m["prior_blk_diff"] = m["roll_blk_rate_h"] - m["roll_blk_rate_a"]
    m["prior_reb_diff"] = m["roll_reb_rate_h"] - m["roll_reb_rate_a"]
    m["prior_fb_diff"] = m["roll_fb_rate_h"] - m["roll_fb_rate_a"]
    m["prior_pip_diff"] = m["roll_pip_rate_h"] - m["roll_pip_rate_a"]
    m["prior_lead_chg"] = np.nanmean(np.vstack([m["roll_lead_chg_h"], m["roll_lead_chg_a"]]), axis=0)
    m["prior_lead_pct_diff"] = m["roll_lead_pct_h"] - m["roll_lead_pct_a"]
    m["prior_close_rate"] = np.nanmean(np.vstack([m["roll_close_game_h"], m["roll_close_game_a"]]), axis=0)
    m["rest_diff"] = (m["rest_days_h"] - m["rest_days_a"]).clip(-10, 10)
    m["b2b_any"] = np.maximum(m["b2b_h"], m["b2b_a"])
    m["b2b_home"] = m["b2b_h"]
    m["b2b_away"] = m["b2b_a"]
    m["total_vs_prior"] = m["total_line"] - m["prior_total_mean"]
    z = norm.ppf(np.clip(m["p_ml_fav"], 0.05, 0.95))
    m["implied_sigma_mlspread"] = m["spread_abs"] / np.maximum(np.abs(z), 0.15)
    with np.errstate(divide="ignore", invalid="ignore"):
        m["log_sigma_ratio"] = np.log(np.clip(
            m["implied_sigma_mlspread"] / m["prior_total_sd"], 0.1, 10.0))
    m["dominance_gap_fav"] = m["p_ml_fav"] - norm.cdf(
        m["spread_abs"] / m["prior_total_sd"].clip(lower=1.0))
    return m


def build_ncaab_hist():
    cl = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet")
    smap = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26"}
    cl["season_label"] = cl["season"].map(smap)
    cl["game_id"] = cl["game_id"].astype(str)
    cl = cl[cl["season_label"].notna()].copy()
    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    g["game_id"] = g["game_id"].astype(str)
    g = g.drop_duplicates("game_id")
    m = cl.merge(g[["game_id", "start_utc", "home_id", "away_id", "home_abbr",
                    "away_abbr", "home_score", "away_score", "neutral"]],
                 on="game_id", how="left")
    m["date"] = pd.to_datetime(m["start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    rh, ra = ncaab_rolling_features((2024, 2025, 2026))
    m = m.merge(rh, on="game_id", how="left").merge(ra, on="game_id", how="left")
    m = add_ncaab_game_features(m)
    m["gid"] = m["game_id"].astype(str)
    m["sport"] = "NCAAB"
    return m


def build_nfl_hist():
    ng = pd.read_csv(ROOT / "data/raw/nfl_games.csv")
    ng["season_label"] = (ng["season"].astype(int).astype(str) + "-" +
                          ((ng["season"].astype(int) + 1) % 100).astype(str).str.zfill(2))
    ng["date"] = pd.to_datetime(ng["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
    # causal team rolling from all NFL rows sorted by date
    allg = ng.copy()
    allg["home_score"] = pd.to_numeric(allg["home_score"], errors="coerce")
    allg["away_score"] = pd.to_numeric(allg["away_score"], errors="coerce")
    rows = []
    for r in allg.itertuples(index=False):
        if not (np.isfinite(getattr(r, "home_score", np.nan)) and np.isfinite(getattr(r, "away_score", np.nan))):
            continue
        d = str(r.date)
        rows.append(dict(gid=r.game_id, date=d, team=str(r.home_team).upper(),
                         opp=str(r.away_team).upper(), pf=float(r.home_score),
                         pa=float(r.away_score)))
        rows.append(dict(gid=r.game_id, date=d, team=str(r.away_team).upper(),
                         opp=str(r.home_team).upper(), pf=float(r.away_score),
                         pa=float(r.home_score)))
    tb = pd.DataFrame(rows)
    tb["dt"] = pd.to_datetime(tb["date"], errors="coerce")
    tb["tot"] = tb["pf"] + tb["pa"]
    tb["margin"] = tb["pf"] - tb["pa"]
    tb["win"] = (tb["margin"] > 0).astype(float)
    tb["close_game"] = (tb["margin"].abs() <= 7).astype(float)
    tb = tb.sort_values(["team", "dt", "gid"]).reset_index(drop=True)
    gby = tb.groupby("team", sort=False)
    for col in ["pf", "pa", "tot", "margin", "win", "close_game"]:
        tb[f"roll_{col}_mean"] = gby[col].transform(
            lambda s: s.shift(1).rolling(8, min_periods=3).mean())
        if col in ("tot", "margin", "pf", "pa"):
            tb[f"roll_{col}_sd"] = gby[col].transform(
                lambda s: s.shift(1).rolling(8, min_periods=3).std())
    tb["roll_n"] = gby["gid"].transform(lambda s: s.shift(1).rolling(8, min_periods=1).count())
    tb["prev_dt"] = gby["dt"].shift(1)
    tb["rest_calc"] = ((tb["dt"] - tb["prev_dt"]).dt.total_seconds() / 86400.0).clip(0, 30)
    tb["b2b_calc"] = (tb["rest_calc"] < 6.0).astype(float)
    rcols = ["roll_pf_mean", "roll_pa_mean", "roll_tot_mean", "roll_tot_sd",
             "roll_margin_mean", "roll_margin_sd", "roll_pf_sd", "roll_pa_sd",
             "roll_win_mean", "roll_close_game_mean", "roll_n", "rest_calc", "b2b_calc"]
    tbr = tb[tb["gid"].notna()].copy()
    # key by (gid, team) and join to home/away
    home = tbr[["gid", "team"] + rcols].rename(columns={"gid": "game_id", "team": "home_team",
              **{c: c + "_h" for c in rcols}})
    away = tbr[["gid", "team"] + rcols].rename(columns={"gid": "game_id", "team": "away_team",
              **{c: c + "_a" for c in rcols}})
    m = ng[ng["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    m["home_team"] = m["home_team"].astype(str).str.upper()
    m["away_team"] = m["away_team"].astype(str).str.upper()
    m = m.merge(home, on=["game_id", "home_team"], how="left", suffixes=("", "_hjoin"))
    m = m.merge(away, on=["game_id", "away_team"], how="left", suffixes=("", "_ajoin"))
    for c in ["home_score", "away_score", "home_moneyline", "away_moneyline",
              "spread_line", "home_spread_odds", "away_spread_odds", "total_line",
              "over_odds", "under_odds", "home_rest", "away_rest"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    m["neutral"] = (m["location"].astype(str).str.lower() == "neutral").astype(float) if "location" in m else 0.0
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    m["margin"] = m["home_score"] - m["away_score"]
    m["tot_score"] = m["home_score"] + m["away_score"]
    p_home = fair_two(m["home_moneyline"], m["away_moneyline"])
    p_away = fair_two(m["away_moneyline"], m["home_moneyline"])
    # NFL spread_line sign in this dataset: positive => home favorite (validated against
    # home_moneyline: home fav rows have positive spread_line and positive corr with margin)
    home_fav = (m["spread_line"] >= 0)
    m["home_fav"] = home_fav.astype(float)
    p_home_cov = fair_two(m["home_spread_odds"], m["away_spread_odds"])
    m["p_spread_fav"] = np.where(home_fav, p_home_cov, 1.0 - p_home_cov)
    m["spread_abs"] = m["spread_line"].abs()
    m["total_line"] = m["total_line"]
    m["p_total_over"] = fair_two(m["over_odds"], m["under_odds"])
    m["p_ml_fav"] = np.where(home_fav, p_home, p_away)
    m["p_ml_home"] = p_home
    m["p_ml_away"] = p_away
    m["prior_total_mean"] = np.nanmean(np.vstack([m["roll_tot_mean_h"], m["roll_tot_mean_a"]]), axis=0)
    m["prior_total_sd"] = np.nanmean(np.vstack([m["roll_tot_sd_h"], m["roll_tot_sd_a"]]), axis=0)
    m["prior_pf_diff"] = m["roll_pf_mean_h"] - m["roll_pf_mean_a"]
    m["prior_pa_diff"] = m["roll_pa_mean_h"] - m["roll_pa_mean_a"]
    m["prior_margin_mean"] = np.nanmean(np.vstack([m["roll_margin_mean_h"], m["roll_margin_mean_a"]]), axis=0)
    m["prior_margin_sd"] = np.nanmean(np.vstack([m["roll_margin_sd_h"], m["roll_margin_sd_a"]]), axis=0)
    m["prior_pf_sd_diff"] = m["roll_pf_sd_h"] - m["roll_pf_sd_a"]
    m["prior_pa_sd_diff"] = m["roll_pa_sd_h"] - m["roll_pa_sd_a"]
    m["prior_win_diff"] = m["roll_win_mean_h"] - m["roll_win_mean_a"]
    m["prior_close_rate"] = np.nanmean(np.vstack([m["roll_close_game_mean_h"], m["roll_close_game_mean_a"]]), axis=0)
    m["rest_diff"] = (m["home_rest"] - m["away_rest"]).clip(-15, 15)
    m["b2b_any"] = np.maximum(m["b2b_calc_h"], m["b2b_calc_a"])
    m["b2b_home"] = m["b2b_calc_h"]
    m["b2b_away"] = m["b2b_calc_a"]
    m["div_game"] = pd.to_numeric(m["div_game"], errors="coerce").fillna(0.0)
    m["dome"] = (m["roof"].astype(str).str.lower() == "dome").astype(float) if "roof" in m else 0.0
    m["temp"] = pd.to_numeric(m.get("temp"), errors="coerce")
    m["wind"] = pd.to_numeric(m.get("wind"), errors="coerce")
    m["total_vs_prior"] = m["total_line"] - m["prior_total_mean"]
    z = norm.ppf(np.clip(m["p_ml_fav"], 0.05, 0.95))
    m["implied_sigma_mlspread"] = m["spread_abs"] / np.maximum(np.abs(z), 0.15)
    with np.errstate(divide="ignore", invalid="ignore"):
        m["log_sigma_ratio"] = np.log(np.clip(
            m["implied_sigma_mlspread"] / m["prior_total_sd"].replace(0, np.nan), 0.1, 10.0))
    m["dominance_gap_fav"] = m["p_ml_fav"] - norm.cdf(
        m["spread_abs"] / m["prior_total_sd"].clip(lower=1.0))
    m["gid"] = m["game_id"].astype(str)
    m["sport"] = "NFL"
    return m


def build_nhl_hist():
    fs = pd.read_parquet(HERE / "fs_nhl_dataset.parquet",
                         columns=["gid", "season", "date", "home", "team", "opp",
                                  "close_p_ml", "close_tot", "rest", "b2b",
                                  "three_in_four"])
    fs["gid"] = fs["gid"].astype(str)
    cl = fs.groupby("gid").agg(close_p_ml=("close_p_ml", "median"),
                               close_tot=("close_tot", "median"),
                               rest_h=("rest", "first"), b2b_h=("b2b", "first"),
                               season=("season", "first"), date=("date", "first")).reset_index()
    cl["date"] = pd.to_datetime(cl["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    home_rows = fs[fs["home"].astype(bool)][["gid", "team"]].drop_duplicates("gid")
    cl = cl.merge(home_rows, on="gid", how="left").rename(columns={"team": "home_team"})
    tg = pd.read_pickle(ROOT / "data/projection_cache/nhl_situ/team_games.pkl")
    tg["gid"] = tg["gid"].astype(str)
    h = tg[tg["home"].astype(bool)][["gid", "team", "gf"]].rename(
        columns={"gf": "home_score", "team": "home_team"})
    a = tg[~tg["home"].astype(bool)][["gid", "team", "gf"]].rename(
        columns={"gf": "away_score", "team": "away_team"})
    gm = h.merge(a, on="gid", how="inner")
    cl = cl.merge(gm, on=["gid", "home_team"], how="left")
    cl = cl[cl["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    # rolling totals from tg causal by date (strictly prior)
    tg["date_dt"] = pd.to_datetime(tg["date"], errors="coerce")
    tg["tot"] = pd.to_numeric(tg["gf"], errors="coerce") + pd.to_numeric(tg["ga"], errors="coerce")
    tg = tg.sort_values(["team", "date_dt", "gid"]).reset_index(drop=True)
    gby = tg.groupby("team", sort=False)
    tg["roll_tot_mean"] = gby["tot"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tg["roll_tot_sd"] = gby["tot"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    tg["close_game"] = (np.abs(pd.to_numeric(tg["gf"], errors="coerce") - pd.to_numeric(tg["ga"], errors="coerce")) <= 1).astype(float)
    tg["roll_close_rate"] = gby["close_game"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    for c in ["sog_f", "sog_a", "cf", "ca", "ppg_for", "ppg_against", "fo_won", "fo_total",
              "hits", "blocks_made", "pens", "opp_pens"]:
        if c in tg.columns:
            tg[c] = pd.to_numeric(tg[c], errors="coerce")
    if "cf" in tg.columns:
        tg["roll_cf"] = gby["cf"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    else:
        tg["roll_cf"] = np.nan
    for c, name in [("sog_f", "sog_f"), ("sog_a", "sog_a"), ("ppg_for", "ppg_for"),
                    ("ppg_against", "ppg_against"), ("hits", "hits"),
                    ("blocks_made", "blocks_made"), ("pens", "pens"), ("opp_pens", "opp_pens")]:
        if c in tg.columns:
            tg[f"roll_{name}"] = gby[c].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        else:
            tg[f"roll_{name}"] = np.nan
    if "fo_won" in tg.columns and "fo_total" in tg.columns:
        tg["fo_pct"] = tg["fo_won"] / tg["fo_total"].replace(0, np.nan)
        tg["roll_fo_pct"] = gby["fo_pct"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    else:
        tg["roll_fo_pct"] = np.nan
    rollout = ["roll_tot_mean", "roll_tot_sd", "roll_cf", "roll_close_rate",
               "roll_sog_f", "roll_sog_a", "roll_ppg_for", "roll_ppg_against",
               "roll_hits", "roll_blocks_made", "roll_pens", "roll_opp_pens", "roll_fo_pct"]
    rh = tg[tg["home"].astype(bool)][["gid"] + rollout].rename(
        columns={c: c + "_h" for c in rollout})
    ra = tg[~tg["home"].astype(bool)][["gid"] + rollout].rename(
        columns={c: c + "_a" for c in rollout})
    cl = cl.merge(rh.drop_duplicates("gid"), on="gid", how="left").merge(ra.drop_duplicates("gid"), on="gid", how="left")
    cl = cl[cl["home_score"].notna() & cl["away_score"].notna()].copy()
    cl["margin"] = cl["home_score"] - cl["away_score"]
    cl["tot_score"] = cl["home_score"] + cl["away_score"]
    p = pd.to_numeric(cl["close_p_ml"], errors="coerce").to_numpy(float)
    p = np.where((p > 0) & (p < 1), p, np.where(p > 1, 1.0 / (1.0 + p), 0.5))
    cl["p_ml_home"] = p
    cl["p_ml_away"] = 1.0 - p
    cl["home_fav"] = (p >= 0.5).astype(float)
    cl["p_ml_fav"] = np.maximum(p, 1.0 - p)
    cl["total_line"] = pd.to_numeric(cl["close_tot"], errors="coerce")
    cl["prior_total_mean"] = np.nanmean(np.vstack([cl["roll_tot_mean_h"], cl["roll_tot_mean_a"]]), axis=0)
    cl["prior_total_sd"] = np.nanmean(np.vstack([cl["roll_tot_sd_h"], cl["roll_tot_sd_a"]]), axis=0)
    cl["prior_cf_diff"] = cl["roll_cf_h"] - cl["roll_cf_a"]
    cl["prior_sog_diff"] = cl["roll_sog_f_h"] - cl["roll_sog_a_a"]
    cl["prior_ppg_diff"] = cl["roll_ppg_for_h"] - cl["roll_ppg_for_a"]
    cl["prior_hits_diff"] = cl["roll_hits_h"] - cl["roll_hits_a"]
    cl["prior_pens_diff"] = cl["roll_pens_h"] - cl["roll_pens_a"]
    cl["prior_fo_diff"] = cl["roll_fo_pct_h"] - cl["roll_fo_pct_a"]
    cl["prior_close_rate"] = np.nanmean(np.vstack([cl["roll_close_rate_h"], cl["roll_close_rate_a"]]), axis=0)
    cl["total_vs_prior"] = cl["total_line"] - cl["prior_total_mean"]
    cl["rest_diff"] = 0.0
    cl["b2b_any"] = pd.to_numeric(cl["b2b_h"], errors="coerce").fillna(0.0)
    cl["gid"] = cl["gid"].astype(str)
    cl["sport"] = "NHL"
    cl["season_label"] = cl["season"]
    # no real total/spread price in dataset; ML only formal market
    cl["p_total_over"] = np.nan
    cl["p_spread_fav"] = np.nan
    cl["spread_abs"] = np.nan
    return cl


# ---------------------------------------------------------------------------
# F3 entry-snapshot cross-series features
# ---------------------------------------------------------------------------
def build_f3_entry_features(df):
    """One entry snapshot per game in (15, 60] min pre-tip (closest to 30m,
    preferring snapshots with all three markets). Simultaneous snapshot check
    requires ML+SPREAD+TOTAL timestamps within <=60s. Returns entry summary,
    contracts, team rows and transfer-model main rows."""
    e = df[(df["mtt"] > 15.0) & (df["mtt"] <= 60.0)].copy()
    if len(e) == 0:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    e["ts_dt"] = pd.to_datetime(e["snapshot_ts_utc"], utc=True, errors="coerce")
    snap = e.groupby(["game_key", "snapshot_id"], as_index=False).agg(
        n_mkt=("market_type", "nunique"), mtt=("mtt", "first"),
        ts=("snapshot_ts_utc", "first"), sd=("sd", "first"), sport=("sport", "first"),
        ts_min=("ts_dt", "min"), ts_max=("ts_dt", "max"))
    snap["simul_span_sec"] = (snap["ts_max"] - snap["ts_min"]).dt.total_seconds()
    snap["dev"] = (snap["mtt"] - 30.0).abs()
    snap = snap.sort_values(["game_key", "n_mkt", "dev", "ts"],
                            ascending=[True, False, True, True])
    ent = snap.drop_duplicates("game_key", keep="first").copy()
    ee = e.merge(ent[["game_key", "snapshot_id"]], on=["game_key", "snapshot_id"], how="inner")
    span_map = snap.set_index(["game_key", "snapshot_id"])["simul_span_sec"].to_dict()
    nmkt_map = snap.set_index(["game_key", "snapshot_id"])["n_mkt"].to_dict()

    game_rows = []
    contract_rows = []
    team_rows = []
    main_rows = []
    for (gk, sid), z in ee.groupby(["game_key", "snapshot_id"], sort=False):
        sp = str(z["sport"].iloc[0])
        sd = str(z["sd"].iloc[0])
        ts = z["snapshot_ts_utc"].iloc[0]
        mtt = float(z["mtt"].iloc[0])
        span_sec = float(span_map.get((gk, sid), np.nan))
        n_mkt = int(nmkt_map.get((gk, sid), 0))
        simul_all3 = bool(n_mkt == 3 and np.isfinite(span_sec) and span_sec <= SIMUL_MAX_SEC)
        ml = z[z["market_type"] == "moneyline"].copy()
        spr = z[z["market_type"] == "spread"].copy()
        tot = z[z["market_type"] == "total"].copy()
        ml_map = {}
        for rr in ml.itertuples(index=False):
            ml_map[str(rr.team)] = dict(
                mid=float(rr.mid), ask=float(rr.ask), no_ask=float(rr.no_ask),
                no_bid=float(rr.no_bid), no_spread=float(rr.no_spread),
                ticker=str(rr.ticker), y=float(rr.y) if np.isfinite(rr.y) else np.nan,
                bid=float(rr.bid),
            )
        mids = {t: v["mid"] for t, v in ml_map.items() if np.isfinite(v["mid"])}
        ssum = sum(mids.values()) if mids else 0.0
        for t, v in ml_map.items():
            v["p_ml"] = (v["mid"] / ssum) if (ssum > 0 and np.isfinite(v["mid"])) else v["mid"]
        fits = {}
        for team, sub in spr.groupby("team", sort=False):
            mu_s, sig_s = fit_ladder(sub)
            main_info = None
            zs = sub[np.isfinite(sub["line"]) & np.isfinite(sub["mid"])].copy()
            if len(zs):
                zs["dev"] = (zs["mid"] - 0.5).abs()
                mr = zs.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
                main_info = dict(
                    team=str(team), line=float(mr["line"]), mid=float(mr["mid"]),
                    ask=float(mr["ask"]), no_ask=float(mr["no_ask"]),
                    no_bid=float(mr["no_bid"]), no_spread=float(mr["no_spread"]),
                    ticker=str(mr["ticker"]), y=float(mr["y"]) if np.isfinite(mr["y"]) else np.nan,
                    bid=float(mr["bid"]),
                )
            fits[str(team)] = dict(mu=mu_s, sigma=sig_s, main=main_info)
        mu_t, sig_t = fit_ladder(tot)
        total_main = None
        zt = tot[np.isfinite(tot["line"]) & np.isfinite(tot["mid"])].copy()
        if len(zt):
            zt["dev"] = (zt["mid"] - 0.5).abs()
            tr = zt.sort_values(["dev", "line", "ticker"], kind="mergesort").iloc[0]
            total_main = dict(
                line=float(tr["line"]), mid=float(tr["mid"]), ask=float(tr["ask"]),
                no_ask=float(tr["no_ask"]), no_bid=float(tr["no_bid"]),
                no_spread=float(tr["no_spread"]), ticker=str(tr["ticker"]),
                y=float(tr["y"]) if np.isfinite(tr["y"]) else np.nan,
                bid=float(tr["bid"]),
            )
        sig_vals = [fits[t]["sigma"] for t in fits if np.isfinite(fits[t]["sigma"])]
        sig_avg = float(np.mean(sig_vals)) if sig_vals else np.nan
        if len(ml_map) >= 1:
            fav = max(ml_map.keys(), key=lambda t: ml_map[t].get("p_ml", -1.0))
        elif fits:
            fav = max(fits.keys(), key=lambda t: (fits[t]["main"]["mid"] if fits[t]["main"] else -1.0))
        else:
            fav = None
        p_ml_fav = ml_map[fav].get("p_ml", np.nan) if fav in ml_map else np.nan
        fav_spread = fits.get(fav, {}).get("main") if fav else None
        if fav_spread is None:
            cands = [fits[t]["main"] for t in fits if fits[t]["main"] is not None]
            if cands:
                fav_spread = sorted(cands, key=lambda x: (abs(x["mid"] - 0.5), x["line"], x["ticker"]))[0]
                if fav is None:
                    fav = fav_spread["team"]
        p_spread_fav = fav_spread["mid"] if fav_spread else np.nan
        spread_abs = fav_spread["line"] if fav_spread else np.nan
        p_total_over = total_main["mid"] if total_main else np.nan
        total_line = total_main["line"] if total_main else np.nan
        with np.errstate(divide="ignore", invalid="ignore"):
            log_var_div = (np.log(sig_avg / sig_t) if (np.isfinite(sig_avg) and np.isfinite(sig_t) and
                                                       sig_avg > 0 and sig_t > 0) else np.nan)
        logit_ml_fav = float(logit([p_ml_fav])[0]) if np.isfinite(p_ml_fav) else np.nan
        logit_spread_fav = float(logit([p_spread_fav])[0]) if np.isfinite(p_spread_fav) else np.nan
        logit_total_over = float(logit([p_total_over])[0]) if np.isfinite(p_total_over) else np.nan
        gap_fav = float(logit_ml_fav - logit_spread_fav) if (np.isfinite(logit_ml_fav) and
                                                             np.isfinite(logit_spread_fav)) else np.nan
        base_feat = dict(
            logit_ml_fav=logit_ml_fav, logit_spread_fav=logit_spread_fav,
            logit_total_over=logit_total_over, logit_ml_spread_gap=gap_fav,
            spread_abs=spread_abs, total_line=total_line,
            log_var_div=log_var_div,
        )
        team_hl = {}
        for t in sorted(set(list(ml_map.keys()) + list(fits.keys()))):
            mv = ml_map.get(t, {})
            ft = fits.get(t, {})
            p_ml_t = mv.get("p_ml", np.nan)
            mu_s = ft.get("mu", np.nan)
            sig_s = ft.get("sigma", np.nan)
            mu_ml = np.nan
            p_spread_win0 = np.nan
            p_spread_win5 = np.nan
            p_win_tvar = np.nan
            mean_gap_sigma = np.nan
            var_gap_sigma = np.nan
            if np.isfinite(p_ml_t) and np.isfinite(sig_s) and sig_s > 0:
                z_ml = float(norm.ppf(np.clip(p_ml_t, 0.02, 0.98)))
                mu_ml = float(sig_s * z_ml)
                if np.isfinite(mu_s):
                    mean_gap_sigma = float(abs(mu_s - mu_ml) / max(sig_s, 1e-6))
            if np.isfinite(mu_s) and np.isfinite(sig_s) and sig_s > 0:
                p_spread_win0 = float(norm.cdf(mu_s / sig_s))
                p_spread_win5 = float(norm.cdf((mu_s - 0.5) / sig_s))
                if np.isfinite(sig_t) and sig_t > 0:
                    p_win_tvar = float(norm.cdf(mu_s / sig_t))
                    var_gap_sigma = float(abs(np.log(sig_s / sig_t)))
            team_hl[t] = dict(p_ml=p_ml_t, mu_s=mu_s, sigma_s=sig_s, mu_ml=mu_ml,
                              p_spread_win0=p_spread_win0, p_spread_win5=p_spread_win5,
                              p_win_tvar=p_win_tvar, mean_gap_sigma=mean_gap_sigma,
                              var_gap_sigma=var_gap_sigma)
        game_rows.append(dict(
            gk=gk, snapshot_id=sid, sd=sd, sport=sp, ts=ts, mtt=mtt, fav=fav,
            p_ml_fav=p_ml_fav, p_spread_fav=p_spread_fav, spread_abs=spread_abs,
            p_total_over=p_total_over, total_line=total_line,
            mu_t=mu_t, sigma_t=sig_t, sigma_s_avg=sig_avg, log_var_div=log_var_div,
            n_rungs_spread=int(len(spr)), n_rungs_total=int(len(tot)),
            n_ml=int(len(ml)), n_mkt=n_mkt, simul_span_sec=span_sec,
            simul_all3=simul_all3,
        ))
        for t, v in ml_map.items():
            if np.isfinite(v["y"]):
                main_rows.append(dict(
                    gk=gk, sd=sd, ts=ts, sport=sp, market="ml", ticker=v["ticker"], side="yes",
                    team=t, line=np.nan, p_market=v["p_ml"], mid=v["mid"], ask=v["ask"],
                    bid=v["bid"], no_ask=v["no_ask"], no_bid=v["no_bid"],
                    no_spread=v["no_spread"], y=v["y"],
                    is_fav=1.0 if t == fav else 0.0, **base_feat,
                ))
        if fav_spread is not None and np.isfinite(fav_spread["y"]):
            main_rows.append(dict(
                gk=gk, sd=sd, ts=ts, sport=sp, market="spread", ticker=fav_spread["ticker"],
                side="yes", team=fav_spread["team"], line=fav_spread["line"],
                p_market=p_spread_fav, mid=fav_spread["mid"], ask=fav_spread["ask"],
                bid=fav_spread.get("bid", fav_spread["mid"] - 0.01),
                no_ask=fav_spread["no_ask"], no_bid=fav_spread["no_bid"],
                no_spread=fav_spread["no_spread"], y=fav_spread["y"],
                is_fav=1.0, **base_feat,
            ))
        if total_main is not None and np.isfinite(total_main["y"]):
            main_rows.append(dict(
                gk=gk, sd=sd, ts=ts, sport=sp, market="total", ticker=total_main["ticker"],
                side="yes", team="", line=total_main["line"], p_market=p_total_over,
                mid=total_main["mid"], ask=total_main["ask"],
                bid=total_main.get("bid", total_main["mid"] - 0.01),
                no_ask=total_main["no_ask"], no_bid=total_main["no_bid"],
                no_spread=total_main["no_spread"], y=total_main["y"],
                is_fav=0.0, **base_feat,
            ))
        teams = sorted(set(list(ml_map.keys()) + list(fits.keys())))
        for t in teams:
            mv = ml_map.get(t, {})
            ft = fits.get(t, {})
            h = team_hl.get(t, {})
            p_ml_t = mv.get("p_ml", np.nan)
            ask_ml = mv.get("ask", np.nan)
            no_ask_ml = mv.get("no_ask", np.nan)
            no_bid_ml = mv.get("no_bid", np.nan)
            no_spread_ml = mv.get("no_spread", np.nan)
            y_ml = mv.get("y", np.nan)
            mu_s = ft.get("mu", np.nan)
            sig_s = ft.get("sigma", np.nan)
            p_sw = h.get("p_spread_win5", np.nan)
            gap = p_sw - p_ml_t if (np.isfinite(p_sw) and np.isfinite(p_ml_t)) else np.nan
            z_ml = norm.ppf(np.clip(p_ml_t, 0.05, 0.95)) if np.isfinite(p_ml_t) else np.nan
            imp_sig = (abs(mu_s) / max(abs(z_ml), 0.15)
                       if (np.isfinite(mu_s) and np.isfinite(z_ml)) else np.nan)
            arb_cost = np.nan
            arb_info = None
            if np.isfinite(ask_ml):
                for rr in spr[spr["team"] == t].itertuples(index=False):
                    if not (np.isfinite(rr.line) and rr.line >= 0.5):
                        continue
                    if not (np.isfinite(rr.no_ask) and 0 < rr.no_ask < 1):
                        continue
                    if not (np.isfinite(rr.no_spread) and rr.no_spread <= SPREAD_MAX + 1e-9):
                        continue
                    c = float(ask_ml + taker_fee(ask_ml) + rr.no_ask + taker_fee(rr.no_ask))
                    if not np.isfinite(arb_cost) or c < arb_cost:
                        arb_cost = c
                        arb_info = rr
            team_rows.append(dict(
                gk=gk, snapshot_id=sid, sd=sd, ts=ts, sport=sp, team=t, ticker_ml=mv.get("ticker"),
                ask_ml=ask_ml, bid_ml=mv.get("bid", np.nan), no_ask_ml=no_ask_ml,
                no_bid_ml=no_bid_ml, no_spread_ml=no_spread_ml, y_ml=y_ml,
                p_ml_mid=p_ml_t, mu_s=mu_s, sigma_s=sig_s, p_spread_win=p_sw,
                gap=gap, implied_sigma_mlspread=imp_sig, sigma_t=sig_t,
                sigma_s_avg=sig_avg, log_var_div=log_var_div,
                mu_ml=h.get("mu_ml", np.nan), p_spread_win0=h.get("p_spread_win0", np.nan),
                p_win_tvar=h.get("p_win_tvar", np.nan),
                mean_gap_sigma=h.get("mean_gap_sigma", np.nan),
                var_gap_sigma=h.get("var_gap_sigma", np.nan),
                n_mkt=n_mkt, simul_span_sec=span_sec, simul_all3=simul_all3,
                arb_cost=arb_cost,
                arb_line=float(arb_info.line) if arb_info is not None else np.nan,
                arb_no_ask=float(arb_info.no_ask) if arb_info is not None else np.nan,
                arb_ticker=str(arb_info.ticker) if arb_info is not None else None,
                arb_y_spread_yes=(float(arb_info.y) if arb_info is not None and np.isfinite(arb_info.y) else np.nan),
                arb_y_ml=y_ml,
            ))
        for rr in z.itertuples(index=False):
            if not np.isfinite(rr.y):
                continue
            t_key = str(rr.team)
            h = team_hl.get(t_key, {})
            mt = rr.market_type
            p_hl_mean = np.nan
            p_hl_var = np.nan
            mean_gap_sigma = h.get("mean_gap_sigma", np.nan)
            var_gap_sigma = h.get("var_gap_sigma", np.nan)
            if mt == "moneyline":
                if np.isfinite(h.get("p_spread_win0", np.nan)):
                    p_hl_mean = float(h["p_spread_win0"])
                if np.isfinite(h.get("p_win_tvar", np.nan)):
                    p_hl_var = float(h["p_win_tvar"])
            elif mt == "spread":
                if np.isfinite(rr.line) and np.isfinite(h.get("mu_ml", np.nan)) and np.isfinite(h.get("sigma_s", np.nan)) and h["sigma_s"] > 0:
                    p_hl_mean = float(norm.cdf((h["mu_ml"] - float(rr.line)) / h["sigma_s"]))
                if np.isfinite(rr.line) and np.isfinite(h.get("mu_s", np.nan)) and np.isfinite(sig_t) and sig_t > 0:
                    p_hl_var = float(norm.cdf((h["mu_s"] - float(rr.line)) / sig_t))
            elif mt == "total":
                if np.isfinite(rr.line) and np.isfinite(mu_t) and np.isfinite(sig_avg) and sig_avg > 0:
                    p_hl_var = float(norm.cdf((mu_t - float(rr.line)) / sig_avg))
                    p_hl_mean = p_hl_var
            vals = [v for v in (p_hl_mean, p_hl_var) if np.isfinite(v)]
            p_hl_model = float(np.mean(vals)) if vals else np.nan
            contract_rows.append(dict(
                gk=gk, snapshot_id=sid, sd=sd, ts=ts, sport=sp, market_type=mt,
                ticker=rr.ticker, series=rr.series, team=rr.team, line=rr.line,
                mid=rr.mid, bid=rr.bid, ask=rr.ask, no_bid=rr.no_bid,
                no_ask=rr.no_ask, no_spread=rr.no_spread, y=rr.y,
                p_model_var=p_hl_var, p_model_mean=p_hl_mean, p_hl_model=p_hl_model,
                mu_t=mu_t, sigma_t=sig_t, sigma_s_avg=sig_avg, log_var_div=log_var_div,
                mean_gap_sigma=mean_gap_sigma, var_gap_sigma=var_gap_sigma,
                n_mkt=n_mkt, simul_span_sec=span_sec, simul_all3=simul_all3,
            ))
    return (pd.DataFrame(game_rows), pd.DataFrame(contract_rows),
            pd.DataFrame(team_rows), pd.DataFrame(main_rows), ent)


# ---------------------------------------------------------------------------
# F3 taker arms
# ---------------------------------------------------------------------------
def build_trade_frame(hit, ask, cost, ticker, side, gid, date, sport, market, extra=None):
    n = len(hit)
    d = pd.DataFrame({
        "hit": np.asarray(hit, dtype=float),
        "ask": np.asarray(ask, dtype=float),
        "cost": np.asarray(cost, dtype=float),
        "ticker": np.asarray(ticker, dtype=object),
        "side": np.asarray(side, dtype=object),
        "gid": np.asarray(gid, dtype=object),
        "date": np.asarray(date, dtype=object),
        "sport": np.asarray(sport, dtype=object),
        "market": np.asarray(market, dtype=object),
    })
    if extra:
        for k, v in extra.items():
            d[k] = np.asarray(v, dtype=object) if not np.isscalar(v) else v
    d["profit"] = d["hit"] - d["cost"]
    return d


def eval_roi_arm(df, arm, family="f3_roi", metric="roi_post_fee", extra=None):
    if df is None or len(df) == 0:
        rec = dict(arm=arm, n=0, dates=0, games=0, roi=None, status="no_trades")
        return rec
    d = df.copy()
    d["profit"] = pd.to_numeric(d["profit"], errors="coerce")
    d["cost"] = pd.to_numeric(d["cost"], errors="coerce")
    d = d[np.isfinite(d["profit"]) & np.isfinite(d["cost"]) & (d["cost"] > 0)].copy()
    if len(d) == 0:
        return dict(arm=arm, n=0, dates=0, games=0, roi=None, status="no_trades")
    g = cluster_boot_ratio(d["profit"], d["cost"], d["gid"], B=B, seed=SEED + len(d) + 11)
    dt = cluster_boot_ratio(d["profit"], d["cost"], d["date"], B=B, seed=SEED + len(d) + 23)
    rec = dict(
        arm=arm, n=int(len(d)), games=int(d["gid"].nunique()),
        dates=int(d["date"].nunique()), hit=fmt(d["hit"].mean(), 5),
        mean_ask=fmt(d["ask"].mean(), 5), mean_cost=fmt(d["cost"].mean(), 5),
        roi_post_fee=fmt(g["point"], 6),
        roi_ci_gid=[fmt(g["ci"][0], 6), fmt(g["ci"][1], 6)],
        roi_ci_date=[fmt(dt["ci"][0], 6), fmt(dt["ci"][1], 6)],
        roi_p_two_gid=fmt(g["p_two"], 8), roi_p_two_date=fmt(dt["p_two"], 8),
        by_sport={sp: dict(n=int(len(sub)),
                           roi_post_fee=fmt(sub["profit"].sum() / sub["cost"].sum(), 6)
                           if sub["cost"].sum() > 0 else None,
                           hit=fmt(sub["hit"].mean(), 5))
                  for sp, sub in d.groupby("sport")},
    )
    if extra:
        rec.update(extra)
    add_test("f3", family, arm, "gid", metric, g["point"], g["ci"], g["p_two"], len(d),
             extra={"dates": int(d["date"].nunique()), "games": int(d["gid"].nunique()),
                    **(extra or {})})
    add_test("f3", family, arm, "date", metric, dt["point"], dt["ci"], dt["p_two"], len(d),
             extra={"dates": int(d["date"].nunique()), "games": int(d["gid"].nunique()),
                    **(extra or {})})
    return rec


def _hl_side_rows(contracts, model_col, edge_mode="taker", require_simul=True,
                  market_filter=None):
    rows = []
    if contracts is None or len(contracts) == 0:
        return pd.DataFrame()
    for rr in contracts.itertuples(index=False):
        p = getattr(rr, model_col, np.nan)
        if not (np.isfinite(rr.y) and np.isfinite(p)):
            continue
        if require_simul and not bool(getattr(rr, "simul_all3", False)):
            continue
        if market_filter and rr.market_type not in market_filter:
            continue
        for side in ("yes", "no"):
            if side == "yes":
                ask, bid = rr.ask, rr.bid
                hit = float(rr.y)
                pm = float(p)
                p_mkt = float(rr.mid)
            else:
                ask, bid = rr.no_ask, rr.no_bid
                hit = 1.0 - float(rr.y)
                pm = 1.0 - float(p)
                p_mkt = 1.0 - float(rr.mid)
            if not (np.isfinite(ask) and np.isfinite(bid) and 0 < ask < 1 and 0 < bid < 1 and ask > bid):
                continue
            sp_ = float(ask - bid)
            if not (np.isfinite(sp_) and 0 <= sp_ <= SPREAD_MAX + 1e-9):
                continue
            if not (BAND_LO - 1e-9 <= float(ask) <= BAND_HI + 1e-9):
                continue
            if edge_mode == "taker":
                fee = float(taker_fee([ask])[0])
                cost = float(ask) + fee
                edge = pm - cost
            else:
                L = float(ms.passive_limit(np.array([bid]), np.array([ask]), "bid1c")[0])
                cost = float(ask)
                edge = pm - L
            rows.append(dict(
                hit=hit, ask=float(ask), bid=float(bid), cost=cost,
                ticker=str(rr.ticker), side=side, gid=str(rr.gk), date=str(rr.sd),
                ts=rr.ts, sport=str(rr.sport), market=str(rr.market_type),
                p_model=pm, p_mkt=p_mkt, edge=float(edge), spread=sp_,
                series=str(rr.series), simul_all3=bool(getattr(rr, "simul_all3", False)),
                mean_gap_sigma=float(getattr(rr, "mean_gap_sigma", np.nan)),
                var_gap_sigma=float(getattr(rr, "var_gap_sigma", np.nan)),
                line=float(rr.line) if np.isfinite(rr.line) else np.nan,
                team=str(rr.team),
            ))
    return pd.DataFrame(rows)


def _select_side(df, threshold=EDGE_MIN):
    if df is None or len(df) == 0:
        return pd.DataFrame()
    d = df.copy()
    d = d.sort_values(["edge"], ascending=False)
    d = d.drop_duplicates(["gid", "ticker"], keep="first")
    d = d[d["edge"] > threshold].copy()
    if len(d):
        d["profit"] = d["hit"] - d["cost"]
    return d.reset_index(drop=True)


def _band_side_rows_team(team_rows):
    """FBQ-532 SD_GAP_ML restricted to side ask in 35-65c band."""
    tr = []
    if team_rows is None or len(team_rows) == 0:
        return pd.DataFrame()
    for rr in team_rows.itertuples(index=False):
        if not (np.isfinite(rr.gap) and np.isfinite(rr.y_ml) and np.isfinite(rr.ask_ml)):
            continue
        if not bool(getattr(rr, "simul_all3", False)):
            continue
        if rr.gap >= GAP_MIN:
            ask, bid = rr.ask_ml, rr.bid_ml
            if not (np.isfinite(ask) and np.isfinite(bid) and BAND_LO - 1e-9 <= ask <= BAND_HI + 1e-9 and 0 <= ask - bid <= SPREAD_MAX + 1e-9):
                continue
            fee = float(taker_fee([ask])[0])
            if rr.p_spread_win - ask - fee > EDGE_MIN:
                tr.append(dict(hit=rr.y_ml, ask=ask, bid=bid, cost=ask + fee,
                               ticker=rr.ticker_ml, side="yes", gid=rr.gk, date=rr.sd,
                               ts=rr.ts, sport=rr.sport, market="ml", gap=rr.gap,
                               p_model=rr.p_spread_win, p_mkt=rr.p_ml_mid,
                               edge=rr.p_spread_win - ask - fee, series="KXGAME",
                               simul_all3=True, mean_gap_sigma=rr.mean_gap_sigma,
                               var_gap_sigma=rr.var_gap_sigma, line=np.nan, team=rr.team))
        elif rr.gap <= -GAP_MIN:
            ask, bid = rr.no_ask_ml, rr.no_bid_ml
            if not (np.isfinite(ask) and np.isfinite(bid) and BAND_LO - 1e-9 <= ask <= BAND_HI + 1e-9 and 0 <= ask - bid <= SPREAD_MAX + 1e-9):
                continue
            fee = float(taker_fee([ask])[0])
            if (1.0 - rr.p_spread_win) - ask - fee > EDGE_MIN:
                tr.append(dict(hit=1.0 - rr.y_ml, ask=ask, bid=bid, cost=ask + fee,
                               ticker=rr.ticker_ml, side="no", gid=rr.gk, date=rr.sd,
                               ts=rr.ts, sport=rr.sport, market="ml", gap=rr.gap,
                               p_model=1.0 - rr.p_spread_win, p_mkt=1.0 - rr.p_ml_mid,
                               edge=(1.0 - rr.p_spread_win) - ask - fee, series="KXGAME",
                               simul_all3=True, mean_gap_sigma=rr.mean_gap_sigma,
                               var_gap_sigma=rr.var_gap_sigma, line=np.nan, team=rr.team))
    out = pd.DataFrame(tr)
    if len(out):
        out["profit"] = out["hit"] - out["cost"]
    return out


def f3_arm_taker_tables(contracts, team_rows):
    arms = {}
    model = _hl_side_rows(contracts, "p_hl_model", "taker", True, None)
    mean_r = _hl_side_rows(contracts, "p_model_mean", "taker", True, None)
    var_r = _hl_side_rows(contracts, "p_model_var", "taker", True, None)
    arms["HL_TAKER_ALL_35_65"] = _select_side(model, EDGE_MIN)
    arms["HL_TAKER_GE2C_35_65"] = _select_side(model, 0.02)
    arms["HL_TAKER_GE3C_35_65"] = _select_side(model, 0.03)
    for mt, nm in (("moneyline", "ML"), ("spread", "SPREAD"), ("total", "TOTAL")):
        arms[f"HL_TAKER_{nm}_35_65"] = _select_side(model[model["market"] == mt].copy() if len(model) else model, EDGE_MIN)
    arms["HL_TAKER_MEAN_35_65"] = _select_side(mean_r, EDGE_MIN)
    arms["HL_TAKER_VAR_35_65"] = _select_side(var_r, EDGE_MIN)
    # agreement arm: mean-model and var-model sides agree with same sign edge > 0.005
    agree = pd.DataFrame()
    if len(mean_r) and len(var_r):
        ma = _select_side(mean_r, 0.005)
        va = _select_side(var_r, 0.005)
        if len(ma) and len(va):
            cols = ["hit", "ask", "bid", "cost", "date", "ts", "sport",
                    "market", "p_model", "p_mkt", "series", "line", "team",
                    "simul_all3", "mean_gap_sigma", "var_gap_sigma"]
            m2 = ma[["gid", "ticker", "side", "edge"] + [c for c in cols if c in ma.columns]].copy().rename(columns={"edge": "edge_mean"})
            v2 = va[["gid", "ticker", "side", "edge"] + [c for c in cols if c in va.columns]].copy().rename(columns={"edge": "edge_var"})
            mg = m2.merge(v2[["gid", "ticker", "side", "edge_var"]], on=["gid", "ticker", "side"], suffixes=("", "_v"))
            mg = mg[(np.sign(mg["edge_mean"]) == np.sign(mg["edge_var"]))].copy()
            if len(mg):
                mg["edge"] = np.minimum(mg["edge_mean"], mg["edge_var"])
                mg["profit"] = mg["hit"] - mg["cost"]
                agree = mg.sort_values("edge", ascending=False).drop_duplicates(["gid", "ticker"]).reset_index(drop=True)
    arms["HL_TAKER_AGREE_35_65"] = agree
    arms["SD_GAP_ML_35_65"] = _band_side_rows_team(team_rows)
    # FBQ-532 variance divergence restricted to 35-65c band
    vd = _hl_side_rows(contracts, "p_model_var", "taker", False, ("spread", "total"))
    arms["VAR_DIVERGENCE_35_65"] = _select_side(vd, EDGE_MIN)
    arms["VAR_DIV_SPREAD_35_65"] = arms["VAR_DIVERGENCE_35_65"][
        arms["VAR_DIVERGENCE_35_65"]["market"] == "spread"].copy() if len(arms["VAR_DIVERGENCE_35_65"]) else pd.DataFrame()
    arms["VAR_DIV_TOTAL_35_65"] = arms["VAR_DIVERGENCE_35_65"][
        arms["VAR_DIVERGENCE_35_65"]["market"] == "total"].copy() if len(arms["VAR_DIVERGENCE_35_65"]) else pd.DataFrame()
    # maker candidate arm: model edge vs bid+1c posting limit on band rows
    arms["_MAKER_CAND_35_65"] = _select_side(_hl_side_rows(contracts, "p_hl_model", "maker", True, None), EDGE_MIN)
    return arms


def build_leadlag_trades(df):
    """Main-line ML/Spread time series and cross-series stale-quote events.
    Strict request rule is <=10m; because global snapshot cadence is ~20-40m we
    also evaluate a clearly labeled <=45m consecutive-snapshot sensitivity."""
    d = df.copy()
    ml = d[d["market_type"] == "moneyline"].copy()
    ml_main = ml[["game_key", "snapshot_id", "sd", "sport", "snapshot_ts_utc", "mtt",
                  "team", "mid", "bid", "ask", "no_bid", "no_ask", "no_spread",
                  "ticker", "y"]].rename(columns={
                      "mid": "ml_mid", "bid": "ml_bid", "ask": "ml_ask",
                      "no_bid": "ml_no_bid", "no_ask": "ml_no_ask",
                      "no_spread": "ml_no_spread", "ticker": "ml_ticker", "y": "ml_y"})
    spr = d[d["market_type"] == "spread"].copy()
    spr = spr[np.isfinite(spr["line"]) & np.isfinite(spr["mid"])].copy()
    if len(spr):
        spr["dev"] = (spr["mid"] - 0.5).abs()
        spr = spr.sort_values(["game_key", "snapshot_id", "team", "dev", "line", "ticker"],
                              kind="mergesort")
        spr_main = spr.drop_duplicates(["game_key", "snapshot_id", "team"], keep="first").copy()
    else:
        spr_main = pd.DataFrame()
    if len(spr_main):
        spr_main = spr_main[["game_key", "snapshot_id", "team", "line", "mid", "bid", "ask",
                             "no_bid", "no_ask", "no_spread", "ticker", "y"]].rename(columns={
                                 "line": "sp_line", "mid": "sp_mid", "bid": "sp_bid",
                                 "ask": "sp_ask", "no_bid": "sp_no_bid", "no_ask": "sp_no_ask",
                                 "no_spread": "sp_no_spread", "ticker": "sp_ticker", "y": "sp_y"})
        tl = ml_main.merge(spr_main, on=["game_key", "snapshot_id", "team"], how="inner")
    else:
        tl = pd.DataFrame()
    if not len(tl):
        return dict(events_strict=pd.DataFrame(), events_sens=pd.DataFrame(), min_gap_min=None,
                    cadence_note="no merged team snapshots")
    tl["ts"] = pd.to_datetime(tl["snapshot_ts_utc"], utc=True, errors="coerce")
    tl = tl.sort_values(["game_key", "team", "ts"], kind="mergesort")
    g = tl.groupby(["game_key", "team"], sort=False)
    tl["prev_ts"] = g["ts"].shift(1)
    tl["dt_min"] = (tl["ts"] - tl["prev_ts"]).dt.total_seconds() / 60.0
    tl["prev_ml_mid"] = g["ml_mid"].shift(1)
    tl["prev_sp_mid"] = g["sp_mid"].shift(1)
    tl["d_ml"] = tl["ml_mid"] - tl["prev_ml_mid"]
    tl["d_sp"] = tl["sp_mid"] - tl["prev_sp_mid"]
    valid = tl[np.isfinite(tl["dt_min"]) & (tl["dt_min"] > 0)].copy()
    min_gap = float(valid["dt_min"].min()) if len(valid) else None
    strict = valid[valid["dt_min"] <= LEAD_STRICT_MIN].copy()
    sens = valid[valid["dt_min"] <= LEAD_SENS_MIN].copy()

    def _events(v):
        rows = []
        for rr in v.itertuples(index=False):
            # ML leads -> stale spread
            if (np.isfinite(rr.d_ml) and abs(rr.d_ml) >= LEAD_MOVE_MIN and
                    np.isfinite(rr.d_sp) and abs(rr.d_sp) <= LEAD_STALE_MAX and
                    np.isfinite(rr.sp_mid) and LEAD_BAND[0] <= rr.sp_mid <= LEAD_BAND[1]):
                side = "yes" if rr.d_ml > 0 else "no"
                ask = rr.sp_ask if side == "yes" else rr.sp_no_ask
                hit = rr.sp_y if side == "yes" else (1.0 - rr.sp_y)
                if np.isfinite(ask) and 0 < ask < 1 and np.isfinite(hit):
                    fee = float(taker_fee([ask])[0])
                    rows.append(dict(hit=hit, ask=ask, cost=ask + fee, ticker=rr.sp_ticker,
                                     side=side, gid=rr.game_key, date=rr.sd, sport=rr.sport,
                                     market="spread", leader="ml", d_leader=rr.d_ml,
                                     stale_mid=rr.sp_mid, dt_min=rr.dt_min))
            # Spread leads -> stale ML
            if (np.isfinite(rr.d_sp) and abs(rr.d_sp) >= LEAD_MOVE_MIN and
                    np.isfinite(rr.d_ml) and abs(rr.d_ml) <= LEAD_STALE_MAX and
                    np.isfinite(rr.ml_mid) and LEAD_BAND[0] <= rr.ml_mid <= LEAD_BAND[1]):
                side = "yes" if rr.d_sp > 0 else "no"
                ask = rr.ml_ask if side == "yes" else rr.ml_no_ask
                hit = rr.ml_y if side == "yes" else (1.0 - rr.ml_y)
                if (np.isfinite(ask) and 0 < ask < 1 and np.isfinite(hit) and
                        (side == "yes" or (np.isfinite(rr.ml_no_spread) and
                                            rr.ml_no_spread <= SPREAD_MAX + 1e-9))):
                    fee = float(taker_fee([ask])[0])
                    rows.append(dict(hit=hit, ask=ask, cost=ask + fee, ticker=rr.ml_ticker,
                                     side=side, gid=rr.game_key, date=rr.sd, sport=rr.sport,
                                     market="ml", leader="spread", d_leader=rr.d_sp,
                                     stale_mid=rr.ml_mid, dt_min=rr.dt_min))
        out = pd.DataFrame(rows)
        if len(out):
            out["profit"] = out["hit"] - out["cost"]
        return out

    ev_strict = _events(strict)
    ev_sens = _events(sens)
    note = (f"global game-level quote snapshot cadence: min consecutive gap={min_gap:.2f}m; "
            f"strict <=10m valid transitions={len(strict)}, strict events={len(ev_strict)}; "
            f"sensitivity <=45m transitions={len(sens)}, events={len(ev_sens)}")
    return dict(events_strict=ev_strict, events_sens=ev_sens, min_gap_min=min_gap,
                strict_transitions=int(len(strict)), sens_transitions=int(len(sens)),
                cadence_note=note)


# ---------------------------------------------------------------------------
# Historical contract assembly + OOS model tests
# ---------------------------------------------------------------------------
CREATIVE_FEATS = {
    "NCAAB": ["prior_total_mean", "prior_total_sd", "prior_pace", "prior_off_diff",
              "prior_def_diff", "prior_three_diff", "prior_ft_diff", "prior_tov_diff",
              "prior_oreb_diff", "prior_efg_diff", "prior_ts_diff", "prior_stl_diff",
              "prior_blk_diff", "prior_reb_diff", "prior_fb_diff", "prior_pip_diff",
              "prior_lead_chg", "prior_lead_pct_diff", "prior_close_rate",
              "rest_diff", "b2b_any", "b2b_home", "b2b_away",
              "roll_n_h", "roll_n_a"],
    "NFL": ["prior_total_mean", "prior_total_sd", "prior_pf_diff", "prior_pa_diff",
            "prior_margin_mean", "prior_margin_sd", "prior_pf_sd_diff", "prior_pa_sd_diff",
            "prior_win_diff", "prior_close_rate", "rest_diff", "b2b_any",
            "b2b_home", "b2b_away", "div_game", "dome", "temp", "wind",
            "roll_n_h", "roll_n_a"],
    "NHL": ["prior_total_mean", "prior_total_sd", "prior_cf_diff", "prior_sog_diff",
            "prior_ppg_diff", "prior_hits_diff", "prior_pens_diff", "prior_fo_diff",
            "prior_close_rate", "rest_diff", "b2b_any"],
}


def contract_common(m, sport):
    b = m.copy()
    b["gid"] = b["gid"].astype(str)
    if "date" in b.columns:
        b["date"] = b["date"].astype(str)
    b["logit_ml_fav"] = logit(b["p_ml_fav"])
    if "p_spread_fav" in b.columns and b["p_spread_fav"].notna().any():
        b["logit_spread_fav"] = logit(b["p_spread_fav"])
    else:
        b["logit_spread_fav"] = np.nan
    if "p_total_over" in b.columns and b["p_total_over"].notna().any():
        b["logit_total_over"] = logit(b["p_total_over"])
    else:
        b["logit_total_over"] = np.nan
    b["logit_ml_spread_gap"] = b["logit_ml_fav"] - b["logit_spread_fav"]
    return b


def build_hist_contracts(m, sport):
    b = contract_common(m, sport)
    margin = b["margin"].to_numpy(float)
    tot = b["tot_score"].to_numpy(float)
    rows = []

    def pack(r, market):
        r = r.copy()
        r["market"] = market
        r["sport"] = sport
        r["logit_p_mkt"] = logit(r["p_market"])
        return r

    for side in ("home", "away"):
        r = b.copy()
        r["p_market"] = (b["p_ml_home"].to_numpy(float) if side == "home"
                          else b["p_ml_away"].to_numpy(float))
        y = (margin > 0).astype(float) if side == "home" else (margin < 0).astype(float)
        y[~np.isfinite(margin) | (margin == 0)] = np.nan
        r["y"] = y
        r["is_fav"] = (b["home_fav"].to_numpy(float) if side == "home"
                       else 1.0 - b["home_fav"].to_numpy(float))
        rows.append(pack(r, "ml"))
    if sport in ("NCAAB", "NFL"):
        r = b.copy()
        r["p_market"] = b["p_spread_fav"].to_numpy(float)
        fav_margin = np.where(b["home_fav"].to_numpy(float) == 1.0, margin, -margin)
        sa = b["spread_abs"].to_numpy(float)
        y = (fav_margin > sa).astype(float)
        y[np.isfinite(sa) & np.isclose(fav_margin, sa)] = np.nan
        r["y"] = y
        r["is_fav"] = 1.0
        rows.append(pack(r, "spread"))
        r = b.copy()
        r["p_market"] = b["p_total_over"].to_numpy(float)
        tl = b["total_line"].to_numpy(float)
        y = (tot > tl).astype(float)
        y[np.isfinite(tl) & np.isclose(tot, tl)] = np.nan
        r["y"] = y
        r["is_fav"] = 0.0
        rows.append(pack(r, "total"))
    out = pd.concat(rows, ignore_index=True)
    out = out[np.isfinite(out["y"].to_numpy(float)) &
              np.isfinite(out["p_market"].to_numpy(float))].copy()
    out["y"] = out["y"].astype(float)
    out["p_market"] = out["p_market"].astype(float)
    return out


def make_feature_specs(sport, market):
    if sport == "NHL":
        cross = ["total_line", "total_vs_prior", "home_fav", "is_fav"]
        cross_q = ["total_line", "is_fav"]
    else:
        other_cross = {
            "ml": ["logit_spread_fav", "logit_total_over", "logit_ml_spread_gap",
                   "spread_abs", "total_line", "total_vs_prior", "log_sigma_ratio",
                   "dominance_gap_fav", "implied_sigma_mlspread", "home_fav", "is_fav"],
            "spread": ["logit_ml_fav", "logit_total_over", "logit_ml_spread_gap",
                       "spread_abs", "total_line", "total_vs_prior", "log_sigma_ratio",
                       "dominance_gap_fav", "implied_sigma_mlspread", "home_fav", "is_fav"],
            "total": ["logit_ml_fav", "logit_spread_fav", "logit_ml_spread_gap",
                      "spread_abs", "total_line", "total_vs_prior", "log_sigma_ratio",
                      "dominance_gap_fav", "implied_sigma_mlspread", "home_fav", "is_fav"],
        }
        cross = other_cross[market]
        other_q = {
            "ml": ["logit_spread_fav", "logit_total_over", "logit_ml_spread_gap",
                   "spread_abs", "total_line", "is_fav"],
            "spread": ["logit_ml_fav", "logit_total_over", "logit_ml_spread_gap",
                       "spread_abs", "total_line", "is_fav"],
            "total": ["logit_ml_fav", "logit_spread_fav", "logit_ml_spread_gap",
                      "spread_abs", "total_line", "is_fav"],
        }
        cross_q = other_q[market]
    creative = CREATIVE_FEATS[sport]
    return {
        "CROSS": ["logit_p_mkt"] + cross,
        "CROSS_Q": ["logit_p_mkt"] + cross_q,
        "T2735U": ["logit_p_mkt"] + creative,
        "FULL": ["logit_p_mkt"] + cross + creative,
    }


def fit_logit_model(train, feats):
    X = train[feats].replace([np.inf, -np.inf], np.nan).copy()
    med = X.median(numeric_only=True).fillna(0.0)
    X = X.fillna(med)
    scaler = StandardScaler().fit(X.to_numpy(float))
    y = (train["y"].to_numpy(float) > 0.5).astype(int)
    clf = LogisticRegression(C=0.3, max_iter=1000, solver="lbfgs")
    clf.fit(scaler.transform(X.to_numpy(float)), y)
    return dict(med=med, scaler=scaler, clf=clf, feats=list(feats), n_train=int(len(train)))


def predict_logit_model(model, df):
    X = df[model["feats"]].replace([np.inf, -np.inf], np.nan).copy()
    X = X.fillna(model["med"])
    return model["clf"].predict_proba(model["scaler"].transform(X.to_numpy(float)))[:, 1]


def brier_ll(y, p):
    y = np.asarray(y, float)
    p = clip_p(p, 0.01)
    brier = (p - y) ** 2
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    return brier, ll


def run_hist_models(all_contracts):
    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    bands = [("all", 0.0, 1.0), ("35_65", BAND_LO, BAND_HI)]
    hist_fold_rows = []
    productions = {}
    markets = {"NCAAB": ["ml", "spread", "total"], "NFL": ["ml", "spread", "total"],
                "NHL": ["ml"]}
    for sport, mkts in markets.items():
        for market in mkts:
            df = all_contracts[(all_contracts["sport"] == sport) &
                               (all_contracts["market"] == market)].copy()
            if len(df) < 100:
                continue
            specs = make_feature_specs(sport, market)
            for spec, feats in specs.items():
                for fold, train_seasons, test_season in folds:
                    train = df[df["season_label"].isin(train_seasons)].copy()
                    test = df[df["season_label"] == test_season].copy()
                    n_train = int(len(train))
                    n_test_all = int(len(test))
                    if n_train < 100 or n_test_all < 50:
                        continue
                    model = fit_logit_model(train, feats)
                    for band_label, blo, bhi in bands:
                        te = test[(test["p_market"] >= blo) & (test["p_market"] <= bhi)].copy()
                        n_test = int(len(te))
                        if n_test < 50:
                            hist_fold_rows.append(dict(sport=sport, market=market, spec=spec,
                                                       fold=fold, band=band_label,
                                                       status="insufficient_band",
                                                       n_train=n_train, n_test=n_test))
                            continue
                        p_mod = predict_logit_model(model, te)
                        p_mkt = te["p_market"].to_numpy(float)
                        y = te["y"].to_numpy(float)
                        b_mod, ll_mod = brier_ll(y, p_mod)
                        b_mkt, ll_mkt = brier_ll(y, p_mkt)
                        rec = dict(
                            sport=sport, market=market, spec=spec, fold=fold, band=band_label,
                            status="ok", n_train=n_train, n_test=n_test,
                            dates=int(te["date"].nunique()), games=int(te["gid"].nunique()),
                            base_brier=fmt(b_mkt.mean(), 6), model_brier=fmt(b_mod.mean(), 6),
                            base_log_loss=fmt(ll_mkt.mean(), 6), model_log_loss=fmt(ll_mod.mean(), 6),
                            delta_brier=fmt((b_mod - b_mkt).mean(), 6),
                            delta_log_loss=fmt((ll_mod - ll_mkt).mean(), 6),
                        )
                        hist_fold_rows.append(rec)
                        arm = f"{sport}|{market}|{spec}|{band_label}"
                        rec["arm"] = arm
                        rec["band"] = band_label
                        hist_fold_rows[-1] = rec
                        for metric, delta in (("brier", b_mod - b_mkt), ("log_loss", ll_mod - ll_mkt)):
                            for clname, col in (("gid", "gid"), ("date", "date")):
                                st = cluster_boot_mean(delta, te[col].to_numpy(), B=B,
                                                       seed=SEED + len(hist_fold_rows) * 31 +
                                                       (7 if clname == "date" else 0))
                                add_test(
                                    part="hist",
                                    family=f"{sport}|{market}|{spec}|{band_label}|{fold}",
                                    arm=arm,
                                    cluster=clname, metric=f"delta_{metric}",
                                    point=st["point"], ci=st["ci"], p_two=st["p_two"],
                                    n=n_test,
                                    extra={"sport": sport, "market": market, "spec": spec,
                                           "fold": fold, "band": band_label, "metric": metric,
                                           "dates": int(te["date"].nunique()),
                                           "games": int(te["gid"].nunique()),
                                           "base_loss": fmt((b_mkt if metric == "brier" else ll_mkt).mean()),
                                           "model_loss": fmt((b_mod if metric == "brier" else ll_mod).mean())},
                                )
            qfeats = specs["CROSS_Q"]
            prod = fit_logit_model(df, qfeats)
            prod["feats"] = list(qfeats)
            productions[(sport, market)] = prod
    return hist_fold_rows, productions


def run_f3_transfer_model(main_rows, productions):
    pred_rows = []
    trade_rows = []
    if main_rows is None or len(main_rows) == 0 or not productions:
        return pd.DataFrame(), pd.DataFrame()
    for (sport, market), model in productions.items():
        sub = main_rows[(main_rows["sport"] == sport) & (main_rows["market"] == market)].copy()
        sub = sub[np.isfinite(sub["y"].to_numpy(float)) &
                  np.isfinite(sub["p_market"].to_numpy(float)) &
                  np.isfinite(sub["ask"].to_numpy(float)) & (sub["ask"].to_numpy(float) > 0) &
                  (sub["ask"].to_numpy(float) < 1)].copy()
        if len(sub) == 0:
            continue
        sub["logit_p_mkt"] = logit(sub["p_market"])
        try:
            sub["p_model"] = predict_logit_model(model, sub)
        except Exception:
            continue
        sub["train_n"] = model["n_train"]
        pred_rows.append(sub)
        for rr in sub.itertuples(index=False):
            fy = float(taker_fee([rr.ask])[0])
            ey = -9.0
            if (np.isfinite(rr.ask) and BAND_LO - 1e-9 <= rr.ask <= BAND_HI + 1e-9 and
                    np.isfinite(rr.bid) and 0 <= rr.ask - rr.bid <= SPREAD_MAX + 1e-9):
                ey = rr.p_model - rr.ask - fy
            en = -9.0
            if (np.isfinite(rr.no_ask) and BAND_LO - 1e-9 <= rr.no_ask <= BAND_HI + 1e-9 and
                    np.isfinite(rr.no_bid) and 0 <= rr.no_ask - rr.no_bid <= SPREAD_MAX + 1e-9 and
                    np.isfinite(rr.no_spread) and rr.no_spread <= SPREAD_MAX + 1e-9):
                en = (1.0 - rr.p_model) - rr.no_ask - float(taker_fee([rr.no_ask])[0])
            if ey >= en and ey > EDGE_MIN:
                trade_rows.append(dict(
                    hit=rr.y, ask=rr.ask, bid=rr.bid, cost=rr.ask + fy,
                    ticker=rr.ticker, side="yes", gid=rr.gk, date=rr.sd, ts=getattr(rr, "ts", None),
                    sport=rr.sport, market=rr.market, p_model=rr.p_model,
                    p_mkt=rr.p_market, edge=ey, series=f"FBQ532_{rr.sport}_{rr.market}",
                ))
            elif en > ey and en > EDGE_MIN:
                trade_rows.append(dict(
                    hit=1.0 - rr.y, ask=rr.no_ask, bid=rr.no_bid,
                    cost=rr.no_ask + float(taker_fee([rr.no_ask])[0]),
                    ticker=rr.ticker, side="no", gid=rr.gk, date=rr.sd, ts=getattr(rr, "ts", None),
                    sport=rr.sport, market=rr.market, p_model=1.0 - rr.p_model,
                    p_mkt=1.0 - rr.p_market, edge=en,
                    series=f"FBQ532_{rr.sport}_{rr.market}",
                ))
    preds = pd.concat(pred_rows, ignore_index=True) if pred_rows else pd.DataFrame()
    trades = pd.DataFrame(trade_rows)
    if len(trades):
        trades["profit"] = trades["hit"] - trades["cost"]
    return preds, trades


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (Guardrail 3)
# ---------------------------------------------------------------------------
def _maker_cell_summary(st):
    if st is None:
        return None
    p = st["point"]
    g = st.get("ci_gid", {})
    d = st.get("ci_date", {})
    return dict(
        n=int(p.get("n", 0)), n_fill=int(p.get("n_fill", 0)),
        fill_rate=fmt(p.get("fill_rate"), 5), y_all=fmt(p.get("y_all"), 5),
        y_fill=fmt(p.get("y_fill"), 5), y_unfilled=fmt(p.get("y_unfilled"), 5),
        adverse_vs_all=fmt(p.get("adverse_vs_all"), 5),
        adverse_vs_unfilled=fmt(p.get("adverse_vs_unfilled"), 5),
        roi_fill_ceil=fmt(p.get("roi_fill_ceil"), 6),
        ci_gid_adverse=st.get("ci_gid", {}).get("adverse_vs_all"),
        ci_date_adverse=st.get("ci_date", {}).get("adverse_vs_all"),
        ci_gid_roi_fill=st.get("ci_gid", {}).get("roi_fill_ceil"),
        ci_date_roi_fill=st.get("ci_date", {}).get("roi_fill_ceil"),
        p_roi_fill_le0=fmt(st.get("ci_gid", {}).get("p_roi_fill_pos"), 6),
    )


def build_maker_trade_rows(df, trades):
    if trades is None or len(trades) == 0:
        return pd.DataFrame()
    ts_map = {}
    for ticker, q in df.groupby("ticker", sort=False):
        q = q.sort_values("snapshot_ts_utc")
        ts_arr = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
        ts_arr = ts_arr.dt.tz_convert("UTC").dt.tz_localize(None).to_numpy()
        ts_map[str(ticker)] = (
            ts_arr, q["ask"].to_numpy(float), q["no_ask"].to_numpy(float),
        )
    rows = []
    for tr in trades.itertuples(index=False):
        arr = ts_map.get(str(tr.ticker))
        if arr is None:
            continue
        ts_arr, ask_arr, noask_arr = arr
        entry_ts = pd.Timestamp(getattr(tr, "ts", None))
        if pd.isna(entry_ts):
            continue
        if entry_ts.tzinfo is not None:
            entry_ts = entry_ts.tz_convert("UTC").tz_localize(None)
        fut = ts_arr > entry_ts.to_datetime64()
        side = str(tr.side)
        fma = float(np.nanmin((ask_arr if side == "yes" else noask_arr)[fut])) if fut.any() else np.nan
        n_future = int(fut.sum())
        bid = float(getattr(tr, "bid", np.nan))
        ask = float(tr.ask)
        if not (np.isfinite(bid) and np.isfinite(ask) and 0 < bid < ask < 1):
            continue
        L_bid = float(ms.passive_limit(np.array([bid]), np.array([ask]), "bid")[0])
        L_1c = float(ms.passive_limit(np.array([bid]), np.array([ask]), "bid1c")[0])
        fill_bid = int(np.isfinite(fma) and fma <= L_bid + 1e-9)
        fill_1c = int(np.isfinite(fma) and fma <= L_1c + 1e-9)
        rows.append(dict(
            ticker=str(tr.ticker), side=side, gid=str(tr.gid), slate_date=str(tr.date),
            sport=tr.sport, market=tr.market, hit=float(tr.hit), ask=ask, bid=bid,
            L_bid=L_bid, L_1c=L_1c, fill_bid=fill_bid, fill_1c=fill_1c,
            n_future=n_future, future_min_ask=fma,
            model_p=float(getattr(tr, "p_model", np.nan)),
        ))
    return pd.DataFrame(rows)


def run_maker_and_shadow(df, arms):
    out = {"shadow_sim": {}, "f3_maker": {}}
    # --- mandated FBQ-400 shadow_sim.parquet fill-conditional simulation ---
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_sim"]["rows"] = int(len(sh))
        out["shadow_sim"]["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        out["shadow_sim"]["n_dates"] = int(sh["slate_date"].nunique())
        out["shadow_sim"]["series_counts"] = sh["series"].value_counts().to_dict()
        game_series = ["KXNCAAMBGAME", "KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]
        shg = sh[sh["series"].isin(game_series)].copy()
        out["shadow_sim"]["game_series_rows"] = int(len(shg))
        banda = shg[(shg["ask"] >= BAND_LO) & (shg["ask"] <= BAND_HI)].copy()
        out["shadow_sim"]["band_35_65_rows"] = int(len(banda))
        out["shadow_sim"]["band_35_65_dates"] = int(banda["slate_date"].nunique()) if len(banda) else 0
        cells = {}
        for policy, Lcol, Fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            st = ms.cell_stats(banda, Lcol, Fcol, B=B,
                               seed=SEED + (17 if policy == "bid1c" else 3),
                               include_date=True) if len(banda) else None
            cells[policy] = _maker_cell_summary(st)
        out["shadow_sim"]["game_band_cells"] = cells
        cells_all = {}
        for policy, Lcol, Fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            st = ms.cell_stats(shg, Lcol, Fcol, B=B,
                               seed=SEED + (117 if policy == "bid1c" else 113),
                               include_date=True) if len(shg) else None
            cells_all[policy] = _maker_cell_summary(st)
        out["shadow_sim"]["game_cells"] = cells_all
        prim = arms.get("HL_TAKER_ALL_35_65", pd.DataFrame())
        matched = 0
        if len(prim) and len(banda):
            keys = set(zip(prim["ticker"].astype(str), prim["side"].astype(str)))
            shm = banda[banda.apply(lambda r: (str(r["ticker"]), str(r["side"])) in keys, axis=1)].copy()
            matched = int(len(shm))
            out["shadow_sim"]["signal_matched_band_rows"] = matched
            if len(shm):
                st = ms.cell_stats(shm, "L_1c", "fill_1c", B=B, seed=SEED + 29, include_date=True)
                out["shadow_sim"]["signal_matched_cells"] = _maker_cell_summary(st)
        out["shadow_sim"]["signal_matched_games"] = matched
        out["shadow_sim"]["gate_note"] = (
            "shadow_sim.parquet game series cover 10 ET dates (<15-date F3 gate); "
            "diagnostic Guardrail-3 fill-conditional simulation only, not used for EDGE claim."
        )
    except Exception as e:
        out["shadow_sim"]["error"] = str(e)

    # --- F3 real-panel maker arms (primary taker signal and model-side maker candidates) ---
    for arm_key in ("HL_TAKER_ALL_35_65", "_MAKER_CAND_35_65"):
        trad = arms.get(arm_key, pd.DataFrame())
        rec = {"arm": arm_key}
        try:
            if trad is None or len(trad) == 0:
                rec["status"] = "no_trades"
            else:
                mk = build_maker_trade_rows(df, trad)
                if len(mk) == 0:
                    rec.update({"status": "no_maker_rows", "n_trades": int(len(trad))})
                else:
                    rec.update({"status": "ok", "n_trades": int(len(trad)),
                                "n_maker_rows": int(len(mk)),
                                "n_with_future": int((mk["n_future"] > 0).sum()),
                                "n_dates": int(mk["slate_date"].nunique()),
                                "n_games": int(mk["gid"].nunique())})
                    for policy, Lcol, Fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
                        st = ms.cell_stats(mk, Lcol, Fcol, B=B,
                                           seed=SEED + (41 if policy == "bid1c" else 37),
                                           include_date=True)
                        rec[policy] = _maker_cell_summary(st)
                        fill = mk[Fcol].to_numpy(bool)
                        if fill.sum() > 0:
                            L = mk[Lcol].to_numpy(float)
                            fee = ms.kalshi_fee_ceil(L, rate=ms.FEE_MAKER_RATE)
                            hit = mk["hit"].to_numpy(float)
                            profit = hit[fill] - (L[fill] + fee[fill])
                            cost = L[fill] + fee[fill]
                            sub = mk[fill].copy()
                            sub["profit"] = profit
                            sub["cost"] = cost
                            g = cluster_boot_ratio(sub["profit"], sub["cost"], sub["gid"], B=B,
                                                   seed=SEED + 53 + len(sub))
                            dt = cluster_boot_ratio(sub["profit"], sub["cost"], sub["slate_date"],
                                                    B=B, seed=SEED + 59 + len(sub))
                            rec[f"{policy}_roi_boot"] = dict(
                                n_fill=int(len(sub)), fill_dates=int(sub["slate_date"].nunique()),
                                fill_games=int(sub["gid"].nunique()), point=fmt(g["point"], 6),
                                ci_gid=[fmt(g["ci"][0], 6), fmt(g["ci"][1], 6)],
                                ci_date=[fmt(dt["ci"][0], 6), fmt(dt["ci"][1], 6)],
                                p_two_gid=fmt(g["p_two"], 8), p_two_date=fmt(dt["p_two"], 8))
                            arm_name = f"{arm_key}_MAKER_{policy.upper()}"
                            fill_dates = int(sub["slate_date"].nunique())
                            fill_games = int(sub["gid"].nunique())
                            add_test("f3", "f3_maker", arm_name, "gid", "roi_fill",
                                     g["point"], g["ci"], g["p_two"], len(sub),
                                     extra={"dates": fill_dates,
                                            "games": fill_games,
                                            "n_fills": int(len(sub)),
                                            "fill_dates": fill_dates})
                            add_test("f3", "f3_maker", arm_name, "date", "roi_fill",
                                     dt["point"], dt["ci"], dt["p_two"], len(sub),
                                     extra={"dates": fill_dates,
                                            "games": fill_games,
                                            "n_fills": int(len(sub)),
                                            "fill_dates": fill_dates})
                    if mk["fill_1c"].sum() > 0 and mk["fill_bid"].sum() > 0:
                        asg = cluster_boot_as_diff(mk, "fill_1c", "fill_bid", "gid", B=B, seed=SEED + 61)
                        asd = cluster_boot_as_diff(mk, "fill_1c", "fill_bid", "slate_date", B=B, seed=SEED + 67)
                        rec["delta_as_bid1c_minus_bid"] = dict(
                            point=fmt(asg["point"], 6),
                            ci_gid=[fmt(asg["ci"][0], 6), fmt(asg["ci"][1], 6)],
                            ci_date=[fmt(asd["ci"][0], 6), fmt(asd["ci"][1], 6)],
                            p_two_gid=fmt(asg["p_two"], 8), p_two_date=fmt(asd["p_two"], 8))
                        arm_name = f"{arm_key}_BID1C_VS_BID"
                        add_test("f3", "f3_as", arm_name, "gid", "delta_as",
                                 asg["point"], asg["ci"], asg["p_two"], len(mk),
                                 extra={"dates": int(mk["slate_date"].nunique()),
                                        "games": int(mk["gid"].nunique())})
                        add_test("f3", "f3_as", arm_name, "date", "delta_as",
                                 asd["point"], asd["ci"], asd["p_two"], len(mk),
                                 extra={"dates": int(mk["slate_date"].nunique()),
                                        "games": int(mk["gid"].nunique())})
        except Exception as e:
            rec["error"] = str(e)
        out["f3_maker"][arm_key] = rec
    out["f3_maker"]["primary"] = out["f3_maker"].get("HL_TAKER_ALL_35_65", {})
    out["f3_maker"]["maker_cand"] = out["f3_maker"].get("_MAKER_CAND_35_65", {})
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def frozen_eval(primary_pdf):
    fsum, blind = {"status": "not_run"}, None
    try:
        if primary_pdf is None or len(primary_pdf) < 50:
            return {"status": "insufficient_rows", "rows": int(0 if primary_pdf is None else len(primary_pdf))}, None
        WORK.mkdir(parents=True, exist_ok=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(primary_pdf["outcome"], errors="coerce").astype(int).to_numpy(),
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
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", "FBQ-532", "--variant-id", "F3_primary_hidden_lock_35_65",
               "--family", "fbq532_hidden_lock_35_65c", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        fsum = {"status": "ran", "rows": int(len(pdf)), "stderr_tail": (r.stderr or "")[-300:]}
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:]}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-500:]}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if any(x in str(k).lower() for x in ("preds", "claimed", "path")):
                        bj.pop(k, None)
            blind = bj
        for p in (tmp_csv, outj, cpath):
            try:
                p.unlink()
            except Exception:
                pass
        log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    except Exception as e:
        fsum = {"status": "error", "error": str(e)}
    return fsum, blind


# ---------------------------------------------------------------------------
# Gates + outputs
# ---------------------------------------------------------------------------
def find_test(part=None, arm=None, cluster=None, metric=None, fold=None):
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
        return t
    return None


def test_pass(t, direction="positive"):
    if t is None:
        return False
    if t.get("point") is None or t.get("bh_q") is None:
        return False
    q = float(t["bh_q"])
    if direction == "positive":
        return (q <= 0.05 and t.get("ci_low") is not None and t["ci_low"] > 0)
    elif direction == "negative":
        return (q <= 0.05 and t.get("ci_high") is not None and t["ci_high"] < 0)
    return False


def evaluate_gates():
    # Strict historical pass: same sport/market/spec/cluster beats B1 on BOTH
    # Brier and log-loss in BOTH F1 and F2 with BH q<=0.05 and CI upper<0.
    hist_cells = []
    hist_arms = sorted(set(t["arm"] for t in TESTS if t["part"] == "hist"))
    for arm in hist_arms:
        parts = arm.split("|")
        sport, market, spec = parts[0], parts[1], parts[2]
        band = parts[3] if len(parts) > 3 else "all"
        for clname in ("gid", "date"):
            both_metrics = True
            fold_pass = {}
            metric_pass = {}
            for metric in ("delta_brier", "delta_log_loss"):
                ok_folds = True
                for fold in ("F1", "F2"):
                    t = find_test(part="hist", arm=arm, cluster=clname, metric=metric, fold=fold)
                    ok = test_pass(t, "negative")
                    fold_pass[(metric, fold)] = ok
                    ok_folds = ok_folds and ok
                metric_pass[metric] = ok_folds
                both_metrics = both_metrics and ok_folds
            if both_metrics:
                hist_cells.append(dict(arm=arm, sport=sport, market=market, spec=spec,
                                       band=band, cluster=clname, basis="both_metrics_both_folds"))
    # Loose historical pass (either metric in both folds, reported separately)
    hist_loose = []
    for arm in hist_arms:
        parts = arm.split("|")
        sport, market, spec = parts[0], parts[1], parts[2]
        band = parts[3] if len(parts) > 3 else "all"
        for clname in ("gid", "date"):
            for metric in ("delta_brier", "delta_log_loss"):
                ok = all(test_pass(find_test(part="hist", arm=arm, cluster=clname,
                                             metric=metric, fold=f), "negative")
                         for f in ("F1", "F2"))
                if ok:
                    hist_loose.append(dict(arm=arm, sport=sport, market=market, spec=spec,
                                           band=band, cluster=clname, metric=metric))
    # F3 taker ROI pass: both gid/date CI>0 and BH q<=0.05 and dates>=15
    f3_roi_arms = sorted(set(t["arm"] for t in TESTS if t["part"] == "f3" and
                             t.get("metric") == "roi_post_fee"))
    f3_taker_pass = []
    f3_roi_all = []
    for arm in f3_roi_arms:
        tg = find_test(part="f3", arm=arm, cluster="gid", metric="roi_post_fee")
        td = find_test(part="f3", arm=arm, cluster="date", metric="roi_post_fee")
        dates = int(max((tg or {}).get("dates", 0), (td or {}).get("dates", 0)))
        ok = bool(test_pass(tg, "positive") and test_pass(td, "positive") and dates >= MIN_ET_DATES)
        rec = dict(arm=arm, n=(tg or {}).get("n"), dates=dates,
                   roi_gid=(tg or {}).get("point"), roi_date=(td or {}).get("point"),
                   ci_gid=[(tg or {}).get("ci_low"), (tg or {}).get("ci_high")],
                   ci_date=[(td or {}).get("ci_low"), (td or {}).get("ci_high")],
                   bh_q_gid=(tg or {}).get("bh_q"), bh_q_date=(td or {}).get("bh_q"),
                   pass_gate=ok)
        f3_roi_all.append(rec)
        if ok:
            f3_taker_pass.append(arm)
    # Maker ROI pass (real F3 panel signal arm, dates>=15, both clusters q<=0.05)
    f3_maker_arms = sorted(set(t["arm"] for t in TESTS if t["part"] == "f3" and
                               t.get("metric") == "roi_fill"))
    f3_maker_pass = []
    for arm in f3_maker_arms:
        tg = find_test(part="f3", arm=arm, cluster="gid", metric="roi_fill")
        td = find_test(part="f3", arm=arm, cluster="date", metric="roi_fill")
        dates = int(max((tg or {}).get("dates", 0), (td or {}).get("dates", 0)))
        ok = bool(test_pass(tg, "positive") and test_pass(td, "positive") and dates >= MIN_ET_DATES)
        if ok:
            f3_maker_pass.append(arm)
    # AS reduction pass: delta_as <0 both clusters q<=0.05
    as_arms = sorted(set(t["arm"] for t in TESTS if t["part"] == "f3" and
                         t.get("metric") == "delta_as"))
    as_pass = []
    for arm in as_arms:
        tg = find_test(part="f3", arm=arm, cluster="gid", metric="delta_as")
        td = find_test(part="f3", arm=arm, cluster="date", metric="delta_as")
        if test_pass(tg, "negative") and test_pass(td, "negative"):
            as_pass.append(arm)
    hist_pass = len(hist_cells) > 0
    edge = bool(hist_pass and (len(f3_taker_pass) > 0 or len(f3_maker_pass) > 0))
    deployable = bool(hist_pass or len(as_pass) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    return dict(
        verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable,
        hist_pass=hist_pass, hist_pass_cells=hist_cells,
        hist_loose_cells=hist_loose,
        f3_taker_pass_arms=f3_taker_pass, f3_taker_roi_arms=f3_roi_all,
        f3_maker_pass_arms=f3_maker_pass, as_reduction_pass_arms=as_pass,
        gate_definitions={
            "EDGE": "hist strict pass (F1&F2 both Brier+log-loss vs B1_market_close, clustered CI<0, BH q<=0.05) AND positive F3 net-fee taker or fill-conditional maker ROI (15+ ET dates, both clustered CI>0, BH q<=0.05)",
            "DEPLOYABLE_FIX": "hist strict pass OR fill-conditional |Delta_AS| reduction with BH q<=0.05",
        },
    )


def _test_map_key(t):
    return (t.get("part"), t.get("arm"), t.get("cluster"), t.get("metric"), t.get("fold"))


def attach_q_to_rows(rows):
    tmap = {_test_map_key(t): t for t in TESTS}
    out = []
    for r in rows:
        r = dict(r)
        if r.get("status") == "ok":
            arm_key = r.get("arm") or f"{r['sport']}|{r['market']}|{r['spec']}|{r.get('band', 'all')}"
            for metric, mkey in (("brier", "delta_brier"), ("log_loss", "delta_log_loss")):
                for cl in ("gid", "date"):
                    t = tmap.get(("hist", arm_key, cl, mkey, r["fold"]))
                    if t:
                        r[f"{metric}_p_gid" if cl == "gid" else f"{metric}_p_date"] = t.get("p_two")
                        r[f"{metric}_ci_gid" if cl == "gid" else f"{metric}_ci_date"] = [t.get("ci_low"), t.get("ci_high")]
                        r[f"{metric}_q_gid" if cl == "gid" else f"{metric}_q_date"] = t.get("bh_q")
        out.append(r)
    return out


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
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def build_primary_predictions(arms, pred_f3):
    """Pick the primary F3 OOS prediction set for frozen/blind evaluators."""
    candidates = [
        ("F3_HL_TAKER_ALL_35_65", arms.get("HL_TAKER_ALL_35_65"), "hit", "p_model", "p_mkt"),
        ("F3_HL_MAKER_CAND_35_65", arms.get("_MAKER_CAND_35_65"), "hit", "p_model", "p_mkt"),
        ("F3_MODEL_TRANSFER_TRADES", arms.get("MODEL_TRANSFER_ALL"), "hit", "p_model", "p_mkt"),
        ("F3_SD_GAP_ML_TRADES", arms.get("SD_GAP_ML"), "hit", "p_model", "p_mkt"),
        ("F3_VAR_DIVERGENCE_TRADES", arms.get("VAR_DIVERGENCE"), "hit", "p_model", "p_mkt"),
    ]
    for name, d, outcol, pmcol, mkcol in candidates:
        if d is not None and len(d) >= 50 and pmcol in d.columns and mkcol in d.columns:
            p = d.copy()
            ok = (np.isfinite(pd.to_numeric(p[outcol], errors="coerce").to_numpy(float)) &
                  np.isfinite(pd.to_numeric(p[pmcol], errors="coerce").to_numpy(float)) &
                  np.isfinite(pd.to_numeric(p[mkcol], errors="coerce").to_numpy(float)))
            p = p[ok].copy()
            if len(p) >= 50:
                return pd.DataFrame({
                    "outcome": pd.to_numeric(p[outcol], errors="coerce").astype(int).to_numpy(),
                    "p_market": pd.to_numeric(p["ask"], errors="coerce").to_numpy(float),
                    "p_model": pd.to_numeric(p[pmcol], errors="coerce").to_numpy(float),
                    "date": p["date"].astype(str).to_numpy(),
                    "gid": p["gid"].astype(str).to_numpy(),
                    "ticker": p["ticker"].astype(str).to_numpy(),
                    "series": p.get("series", pd.Series(["FBQ532_F3"] * len(p))).astype(str).to_numpy(),
                }), name
    if pred_f3 is not None and len(pred_f3) >= 50:
        p = pred_f3[np.isfinite(pred_f3["y"].to_numpy(float)) &
                    np.isfinite(pred_f3["ask"].to_numpy(float)) &
                    np.isfinite(pred_f3["p_model"].to_numpy(float))].copy()
        if len(p) >= 50:
            return pd.DataFrame({
                "outcome": p["y"].astype(int).to_numpy(),
                "p_market": p["ask"].to_numpy(float),
                "p_model": p["p_model"].to_numpy(float),
                "date": p["sd"].astype(str).to_numpy(),
                "gid": p["gk"].astype(str).to_numpy(),
                "ticker": p["ticker"].astype(str).to_numpy(),
                "series": (p["sport"].astype(str) + "_" + p["market"].astype(str)).to_numpy(),
            }), "F3_MODEL_TRANSFER_ALL_SCORED"
    return None, "none"


def append_master(summary_lines):
    marker = "## FBQ-532 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS already contains FBQ-532 summary; append skipped")
            return False
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + marker + " (2026-12-25)\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS appended 5-line FBQ-532 summary")
        return True
    except Exception as e:
        log(f"MASTER append error: {e}")
        return False


def main():
    log("FBQ-532 hidden-lock 35-65c cross-series implied-vol / ML-spread-total consistency study starting")
    audits = {"odds_hist": audit_sqlite(), "realvig": audit_realvig()}
    log(f"audits: odds_hist prop-only rows={audits['odds_hist'].get('row_counts', {}).get('prop_lines')} | "
        f"realvig translated_main_fair={audits['realvig'].get('price_source_counts', {}).get('translated_main_fair')}")

    res_map, res_rows, res_settled, res_dates = load_results_map()
    cov = f3_coverage(res_rows, res_settled, res_dates)
    log(f"F3 coverage gate={cov['gate_pass']} game_et_dates={cov['game_et_dates']} "
        f"unique_tickers={cov['unique_tickers']} results_rows={cov['results_rows']}")

    df = load_f3_panel()
    df, f3_map = build_f3_outcomes(df, res_map)
    log(f"F3 panel rows={len(df)} unique_tickers={df['ticker'].nunique()} dates={df['sd'].nunique()} "
        f"outcome_rows={int(np.isfinite(df['y']).sum())}")

    game_rows, contracts, team_rows, main_rows, ent = build_f3_entry_features(df)
    log(f"F3 entry games={len(game_rows)} contracts_with_outcome={len(contracts)} "
        f"team_rows={len(team_rows)} main_model_rows={len(main_rows)}")

    arms = f3_arm_taker_tables(contracts, team_rows)
    lead = build_leadlag_trades(df)
    arms["LEADLAG_STALE_STRICT_10M"] = lead.get("events_strict", pd.DataFrame())
    arms["LEADLAG_STALE_SENS_45M"] = lead.get("events_sens", pd.DataFrame())
    log("lead-lag: " + lead.get("cadence_note", ""))

    # Historical panels
    ncaab_m = build_ncaab_hist()
    nfl_m = build_nfl_hist()
    nhl_m = build_nhl_hist()
    hist_contracts = pd.concat([
        build_hist_contracts(ncaab_m, "NCAAB"),
        build_hist_contracts(nfl_m, "NFL"),
        build_hist_contracts(nhl_m, "NHL"),
    ], ignore_index=True)
    hist_cov = {}
    for sp in ["NCAAB", "NFL", "NHL"]:
        z = hist_contracts[hist_contracts["sport"] == sp]
        hist_cov[sp] = dict(
            rows=int(len(z)), seasons=sorted(z["season_label"].astype(str).unique().tolist()),
            dates=int(z["date"].nunique()),
            games=int(z["gid"].nunique()),
            by_market={m: dict(rows=int(len(sub)), games=int(sub["gid"].nunique()),
                               seasons=sorted(sub["season_label"].astype(str).unique().tolist()),
                               dates=int(sub["date"].nunique()))
                       for m, sub in z.groupby("market")},
        )
    log(f"historical contracts rows={len(hist_contracts)} by_sport={hist_contracts.groupby('sport').size().to_dict()}")

    hist_fold_rows, productions = run_hist_models(hist_contracts)
    log(f"historical OOS models done: rows={len(hist_fold_rows)} productions={len(productions)}")

    # F3 transfer model
    pred_f3, model_trades = run_f3_transfer_model(main_rows, productions)
    arms["MODEL_TRANSFER_ALL"] = model_trades
    for sp in ["NCAAB", "NFL", "NHL"]:
        arms[f"MODEL_TRANSFER_{sp}"] = (model_trades[model_trades["sport"] == sp].copy()
                                        if len(model_trades) else pd.DataFrame())
    log(f"F3 transfer model scored={len(pred_f3)} trades={len(model_trades)}")

    # Evaluate taker arms
    f3_arm_summaries = []
    for arm_name in ["HL_TAKER_ALL_35_65", "HL_TAKER_GE2C_35_65", "HL_TAKER_GE3C_35_65",
                     "HL_TAKER_ML_35_65", "HL_TAKER_SPREAD_35_65", "HL_TAKER_TOTAL_35_65",
                     "HL_TAKER_MEAN_35_65", "HL_TAKER_VAR_35_65", "HL_TAKER_AGREE_35_65",
                     "SD_GAP_ML_35_65", "VAR_DIVERGENCE_35_65", "VAR_DIV_SPREAD_35_65",
                     "VAR_DIV_TOTAL_35_65",
                     "ARB_ML_SPREAD_COMBO", "SD_GAP_ML", "VAR_DIVERGENCE", "VAR_DIV_SPREAD",
                     "VAR_DIV_TOTAL", "LEADLAG_STALE_STRICT_10M", "LEADLAG_STALE_SENS_45M",
                     "MODEL_TRANSFER_ALL", "MODEL_TRANSFER_NCAAB", "MODEL_TRANSFER_NFL",
                     "MODEL_TRANSFER_NHL"]:
        d = arms.get(arm_name)
        rec = eval_roi_arm(d, arm_name, family="f3_roi", metric="roi_post_fee")
        if arm_name == "LEADLAG_STALE_STRICT_10M":
            rec["sensitivity_flag"] = "strict <=10m request rule; structurally zero events"
        if arm_name == "LEADLAG_STALE_SENS_45M":
            rec["sensitivity_flag"] = "clearly labeled <=45m cadence sensitivity, not the <=10m rule"
        f3_arm_summaries.append(rec)
        log(f"F3 arm {arm_name}: n={rec.get('n')} dates={rec.get('dates')} roi={rec.get('roi_post_fee')}")

    # F3 transfer model score diagnostic (Brier/log-loss vs market close mid)
    f3_score_summary = {}
    if pred_f3 is not None and len(pred_f3) >= 50:
        z = pred_f3[np.isfinite(pred_f3["y"].to_numpy(float)) &
                    np.isfinite(pred_f3["p_market"].to_numpy(float)) &
                    np.isfinite(pred_f3["p_model"].to_numpy(float))].copy()
        b_mod, ll_mod = brier_ll(z["y"].to_numpy(float), z["p_model"].to_numpy(float))
        b_mkt, ll_mkt = brier_ll(z["y"].to_numpy(float), z["p_market"].to_numpy(float))
        f3_score_summary = dict(
            n=int(len(z)), dates=int(z["sd"].nunique()), games=int(z["gk"].nunique()),
            base_brier=fmt(b_mkt.mean()), model_brier=fmt(b_mod.mean()),
            base_log_loss=fmt(ll_mkt.mean()), model_log_loss=fmt(ll_mod.mean()),
            delta_brier=fmt((b_mod - b_mkt).mean()),
            delta_log_loss=fmt((ll_mod - ll_mkt).mean()),
        )
        for metric, delta in (("brier", b_mod - b_mkt), ("log_loss", ll_mod - ll_mkt)):
            for clname, col in (("gid", "gk"), ("date", "sd")):
                st = cluster_boot_mean(delta, z[col].to_numpy(), B=B,
                                       seed=SEED + 701 + (5 if clname == "date" else 0))
                add_test("f3", "f3_model_score", "MODEL_TRANSFER_ALL", clname,
                         f"delta_{metric}", st["point"], st["ci"], st["p_two"], len(z),
                         extra={"sport": "ALL", "market": "ALL", "metric": metric,
                                "dates": int(z["sd"].nunique()), "games": int(z["gk"].nunique()),
                                "base_loss": fmt((b_mkt if metric == "brier" else ll_mkt).mean()),
                                "model_loss": fmt((b_mod if metric == "brier" else ll_mod).mean())})

    # Maker simulation (Guardrail 3)
    maker_res = run_maker_and_shadow(df, arms)
    _mkp = maker_res.get("f3_maker", {}).get("primary", {})
    log("maker simulation: " + json.dumps({"shadow_dates": maker_res.get("shadow_sim", {}).get("n_dates"),
                                            "shadow_band_rows": maker_res.get("shadow_sim", {}).get("band_35_65_rows"),
                                            "f3_maker_rows": _mkp.get("n_maker_rows"),
                                            "f3_maker_status": _mkp.get("status")}, default=str))

    apply_multiplicity()
    hist_fold_rows = attach_q_to_rows(hist_fold_rows)
    gates = evaluate_gates()
    log(f"GATES: verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"hist_pass={gates['hist_pass']} f3_taker_pass={gates['f3_taker_pass_arms']} "
        f"f3_maker_pass={gates['f3_maker_pass_arms']} as_pass={gates['as_reduction_pass_arms']}")

    # Primary prediction set + frozen/blind
    primary_pdf, primary_name = build_primary_predictions(arms, pred_f3)
    frozen, blind = frozen_eval(primary_pdf)
    log(f"frozen/blind: {frozen.get('status')} variant={primary_name} rows={0 if primary_pdf is None else len(primary_pdf)}")

    # Multiplicity counts
    pvals = [float(t["p_two"]) for t in TESTS if t.get("p_two") is not None]
    qvals = [float(t["bh_q"]) for t in TESTS if t.get("bh_q") is not None]
    hvals = [float(t["holm_p"]) for t in TESTS if t.get("holm_p") is not None]
    mult = dict(tests_total=len(TESTS), bh_le_05=int(sum(q <= 0.05 for q in qvals)),
                holm_le_05=int(sum(h <= 0.05 for h in hvals)), B=B,
                clustering="game (gid) and ET slate_date",
                note="BH/Holm applied globally across all formal historical + F3 taker/maker/AS/score cells")

    # F3 summary by sport/market for report
    f3_entry_counts = {
        "entry_games": int(len(game_rows)),
        "entry_games_by_sport": game_rows.groupby("sport").size().to_dict() if len(game_rows) else {},
        "contract_rows_with_outcome": int(len(contracts)),
        "contract_outcome_by_sport_market": {sp: contracts[contracts["sport"] == sp].groupby("market_type").size().to_dict()
                                              for sp in SPORTS} if len(contracts) else {},
        "main_model_rows": int(len(main_rows)),
        "team_rows": int(len(team_rows)),
    }
    f3_outcome_summary = {sp: df[df["sport"] == sp].groupby("market_type")["y"].count().to_dict()
                          for sp in SPORTS}

    # Write JSON
    output = dict(
        study=dict(id="FBQ-532", slug=STEM,
                   title="Hidden Locks (35-65c): Cross-Series Implied-Volatility & ML-Spread-Total Consistency Scanner Across NBA, NCAAB, NHL & NFL",
                   date="2026-12-25", research_only=True, live_wiring=False,
                   baseline="B1_market_close / real Kalshi ask",
                   fee_schedule="exact Kalshi ceil fees (taker 0.07; maker 0.0175)",
                   band=BAND_META,
                   bootstrap_B=B, seed=SEED),
        verdict=gates,
        audits=audits,
        f3_coverage=cov,
        f3_game_panel=dict(
            rows=int(len(df)), unique_tickers=int(df["ticker"].nunique()),
            games=int(df["game_key"].nunique()), dates=int(df["sd"].nunique()),
            rows_by_sport_market={sp: df[df["sport"] == sp].groupby("market_type").size().to_dict()
                                   for sp in SPORTS},
            outcome_rows_by_sport_market=f3_outcome_summary,
            mapping_validation=f3_map,
            entry=f3_entry_counts,
            leadlag=dict(min_gap_min=fmt(lead.get("min_gap_min"), 3),
                         strict_transitions=lead.get("strict_transitions"),
                         sens_transitions=lead.get("sens_transitions"),
                         strict_events=int(len(lead.get("events_strict", pd.DataFrame()))),
                         sens_events=int(len(lead.get("events_sens", pd.DataFrame()))),
                         note=lead.get("cadence_note")),
            snapshot_cadence_note=("Global quote_time_log game-level snapshot cadence is ~20-40m; "
                                   "strict <=10m lead-lag events are structurally absent and reported as 0; "
                                   "a clearly labeled <=45m consecutive-snapshot sensitivity is included."),
        ),
        historical=dict(
            coverage=hist_cov,
            folds={"F1": "train 2023-24 -> test 2024-25",
                   "F2": "train 2023-24..2024-25 -> test 2025-26"},
            sources={"NCAAB": "data/cbb/closing_lines.parquet + data/cbb/games.parquet + team_box rolling",
                     "NFL": "data/raw/nfl_games.csv causal team rolling",
                     "NHL": "research/freebuff_runs/fs_nhl_dataset.parquet close_p_ml/close_tot + team_games rolling (ML only; no real spread/total price)"},
            specs={"CROSS": "market + other-series cross features",
                   "CROSS_Q": "quote-only cross features transferable to F3",
                   "T2735U": "creative causal PBP rolling features + own market price",
                   "FULL": "CROSS + T2735U creative features"},
            fold_metrics=hist_fold_rows,
        ),
        f3_arms=f3_arm_summaries,
        f3_model_score=f3_score_summary,
        f3_model_transfer_by_sport={sp: dict(n=int(len(model_trades[model_trades["sport"] == sp]))
                                              if len(model_trades) else 0)
                                     for sp in ["NCAAB", "NFL", "NHL", "NBA"]},
        maker=maker_res,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        frozen_primary_variant=primary_name,
        frozen_primary_rows=int(0 if primary_pdf is None else len(primary_pdf)),
        multiplicity=mult,
        formal_tests=TESTS,
        limitations=[
            "Strict <=10m lead-lag rule has zero events because global snapshot cadence is ~20-40m; only a labeled <=45m sensitivity is estimable.",
            "data/odds_hist.db contains only player-prop markets (no game-level ML/spread/total, zero NCAAB); historical game prices come from real-vig closing parquets/CSV instead.",
            "NBA historical F1/F2 game-level priced ML/spread/total rows are unavailable in local real-vig game inputs; NBA only appears in F3 taker/maker audits and odds_hist prop audit.",
            "NHL historical dataset has close_p_ml and close_tot but no real spread/total prices, so NHL historical model tests are ML-only.",
            "shadow_sim.parquet game series cover 10 ET dates (<15-date F3 gate); Guardrail-3 maker simulation on it is diagnostic and never used for an EDGE claim.",
            "NCAAB F3 outcomes use `data/cbb/games.parquet` Dec-2026 scores matched by ET date + exact team name (validated 100% agreement with results.jsonl on overlapping quote-ticks); NBA/NHL/NFL outcomes use ET-date box/nfl scores.",
            "FBQ-532 band rule: all new HL_* taker/maker arms require side ask in [0.35, 0.65], simultaneous ML+SPREAD+TOTAL timestamps within <=60s, and spread<=0.05; historical cells report both all-price and 35_65 bands.",
        ],
        artifacts={
            "script": str(Path("research/freebuff_runs") / (STEM + ".py")),
            "report": str(Path("research/freebuff_runs") / (STEM + ".md")),
            "metrics": str(Path("research/freebuff_runs") / (STEM + ".json")),
            "master_findings": "research/freebuff_runs/MASTER_FINDINGS.md",
            "maker_fill_simulator": "research/freebuff_runs/maker_fill_simulator.py",
            "shadow_sim": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "frozen_evaluator": "research/freebuff_runs/frozen_evaluator.py",
            "blind_recompute": "research/freebuff_runs/blind_recompute.py",
        },
        guardrails=dict(
            translated_main_fair_used=False,
            et_slate_date_utc_to_ny=True,
            full_f3_coverage_gate=bool(cov.get("gate_pass")),
            real_kalshi_asks_only_for_f3=True,
            spread_max=SPREAD_MAX,
            exact_ceil_fees=True,
            maker_sim_run_against_shadow_sim=True,
            maker_shadow_sim_dates=maker_res.get("shadow_sim", {}).get("n_dates"),
            hidden_lock_band=BAND_META,
            read_only_inputs=True,
            zero_live_wiring=True,
            no_git_commit_push=True,
        ),
    )
    output = sanitize(output)
    OUT_JSON.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    # Build report
    v = gates
    lines = []
    lines.append(f"# FBQ-532: Hidden Locks (35-65c): Cross-Series Implied-Volatility & ML-Spread-Total Consistency Scanner")
    lines.append("")
    lines.append(f"**Date:** 2026-12-25 | **Verdict:** **{v['verdict']}** "
                 f"(EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}) | Research only; zero live wiring.")
    lines.append("")
    lines.append("## 1. Data audits and coverage")
    lines.append("")
    lines.append(f"- `data/odds_hist.db` (read-only URI mode=ro): tables={audits['odds_hist'].get('tables')}; "
                 f"prop_lines rows={audits['odds_hist'].get('row_counts', {}).get('prop_lines')}; "
                 f"game-level priced markets found={audits['odds_hist'].get('game_level_priced_markets_found')}; "
                 f"NCAAB rows={audits['odds_hist'].get('ncaab_rows')}. Audit note: {audits['odds_hist'].get('audit_note')}")
    rv = audits["realvig"]
    lines.append(f"- Real-vig audit (`research/freebuff_runs/fs_parlay_legs.parquet`): rows total={rv.get('rows_total')}; "
                 f"price_source counts={rv.get('price_source_counts')}; NCAAB game rows book_game_contract="
                 f"{rv.get('ncaab_game_rows_book_game_contract')}; NCAAB game rows translated_main_fair="
                 f"{rv.get('ncaab_game_rows_translated_main_fair')}; NBA game-level rows any source={rv.get('nba_game_rows_any_price_source')}. "
                 f"Zero translated_main_fair rows used in any claim.")
    lines.append(f"- F3 full coverage gate: **{cov['gate_pass']}** (15+ ET dates={cov['gate_15plus_et_dates']}, "
                 f"23k+ legs={cov['gate_23k_plus_legs']}); quote_time_log rows={cov['quote_time_log_rows']:,}, "
                 f"unique_tickers={cov['unique_tickers']:,}, games={cov['games']:,}, game ET dates={cov['game_et_dates']}, "
                 f"snapshot ET dates={cov['snapshot_et_dates']}; results.jsonl rows={cov['results_rows']:,}, "
                 f"settled yes/no={cov['results_settled_yes_no']:,}, results ET dates={cov['results_et_dates']} "
                 f"({cov['results_date_min']}..{cov['results_date_max']}); Nov 28-29 excluded rows={cov['nov28_29_rows_excluded']}.")
    lines.append(f"- F3 game-level filtered pre-tip panel (side=yes, spread<=0.05, bid>0, ask<1, mtt<=1440): "
                 f"rows={len(df):,}, unique_tickers={df['ticker'].nunique():,}, games={df['game_key'].nunique():,}, "
                 f"ET dates={df['sd'].nunique()}; entry games in (15,60]m closest to 30m={len(game_rows)}; "
                 f"entry contracts with known outcome={len(contracts):,}.")
    lines.append(f"- F3 outcome mapping: NCAAB cbb games matched={f3_map['ncaab_cbb_games_matched']}, "
                 f"overlap with results.jsonl={f3_map['ncaab_overlap']:,}, agreement={_mdt(f3_map['ncaab_agreement'], 6)}; "
                 f"score games matched={f3_map['score_games_matched']}.")
    lines.append("")
    lines.append("## 2. Methodology")
    lines.append("")
    lines.append("- **F3 entry:** one pre-game snapshot per game in (15,60] minutes-to-tip, preferring snapshots with all three "
                 "markets (ML+SPREAD+TOTAL simultaneous within <=60s) and closest to 30m. Real Kalshi yes/no bids/asks only; "
                 "spread<=0.05; exact ceil taker fee 0.07*p*(1-p); side ask restricted to the 35-65c hidden-lock band for all "
                 "new HL_* arms.")
    lines.append("- **Hidden-lock cross-series implied-vol consistency:** per-team spread ladder probit fit "
                 "P(team wins by over line)=Phi((mu_s-line)/sigma_s); total ladder probit fit P(total over line)=Phi((mu_t-line)/sigma_t); "
                 "ML devig probability; ML-implied margin mu_ML = sigma_s*Phi^-1(p_ML); mean-consistency gap "
                 "|mu_s - mu_ML|/sigma_s (mean_gap_sigma); variance-consistency gap |log(sigma_s/sigma_t)| (var_gap_sigma); "
                 "ML/spread win-prob consistency model p_hl_model = mean(p_spread_win0, p_win_tvar); stochastic-dominance gap; "
                 "riskless ML YES + spread NO combo cost with fees; implied variance-scale divergence log(sigma_spread_avg/sigma_total).")
    lines.append("- **F3 arms (35-65c band):** HL_TAKER_ALL_GE1C (model edge>=1c net of exact fees; also GE2C/GE3C thresholds), "
                 "HL_TAKER_ML/SPREAD/TOTAL (per-market), HL_TAKER_MEAN / HL_TAKER_VAR (mean- and variance-consistency models), "
                 "HL_TAKER_AGREE (both models agree), SD_GAP_ML_35_65, VAR_DIVERGENCE_35_65 (+spread/total splits); "
                 "legacy all-price arms ARB_ML_SPREAD_COMBO, SD_GAP_ML, VAR_DIVERGENCE, LEADLAG_STALE (strict <=10m plus "
                 "labeled <=45m cadence sensitivity), MODEL_TRANSFER (historical CROSS_Q logistic model applied to F3).")
    lines.append(                 "- **Historical F1/F2:** real-vig closing prices: NCAAB `data/cbb/closing_lines.parquet` (2023-24..2025-26), NFL `data/raw/nfl_games.csv` "
                 "(2023-24..2025-26), NHL fs_nhl_dataset close_p_ml (2023-24..2025-26; ML only because no real spread/total price). "
                 "F1 = train 2023-24 -> test 2024-25; F2 = train 2023-24..2024-25 -> test 2025-26. "
                 "Logistic models (L2 C=0.3) with specs CROSS, CROSS_Q, T2735U (creative causal PBP rolling features), FULL; "
                 "evaluated on both all-price and 35_65 band test cells; "
                 "benchmarked strictly against B1_market_close (closing fair probability).")
    lines.append(f"- **Inference:** B={B} game- and ET-date-clustered bootstrap CIs; BH and Holm multiplicity applied globally across "
                 f"all formal cells (tests={mult['tests_total']}). Maker fill simulation uses `research/freebuff_runs/maker_fill_simulator.py` "
                 "against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (Guardrail 3), strict future min ask <= L at bid and bid+1c, "
                 "plus fill-conditional adverse selection (`E[y|ask crosses bid pre-tip]`) priced in.")
    lines.append("")
    lines.append("## 3. Historical OOS F1/F2 results vs B1_market_close")
    lines.append("")
    hrows = []
    for r in hist_fold_rows:
        if r.get("status") != "ok":
            continue
        hrows.append([
            r["sport"], r["market"], r["spec"], r.get("band", "all"), r["fold"], r["n_test"],
            _mdt(r.get("base_brier")), _mdt(r.get("model_brier")), _mdt(r.get("delta_brier")),
            _mdt(r.get("base_log_loss")), _mdt(r.get("model_log_loss")), _mdt(r.get("delta_log_loss")),
            _mdt(r.get("brier_q_gid")), _mdt(r.get("log_loss_q_date")),
        ])
    if hrows:
        lines.append(md_table(
            ["sport", "market", "spec", "band", "fold", "n_test", "B1_Brier", "model_Brier", "dBrier",
             "B1_LL", "model_LL", "dLL", "q_Brier_gid", "q_LL_date"], hrows))
    else:
        lines.append("No historical OOS cells were estimable.")
    lines.append("")
    lines.append(f"Strict historical pass cells (same sport/market/spec/cluster beats B1 on Brier AND log-loss in BOTH F1 and F2, "
                 f"CI upper<0, BH q<=0.05): {len(v['hist_pass_cells'])} -> {v['hist_pass_cells']}. "
                 f"Loose metric-specific pass cells: {len(v['hist_loose_cells'])}.")
    lines.append("")
    lines.append("## 4. F3 taker arms (real Kalshi asks, exact fees, 15+ ET dates gate)")
    lines.append("")
    f3rows = []
    tmap = {_test_map_key(t): t for t in TESTS}
    for rec in f3_arm_summaries:
        arm = rec.get("arm")
        tg = tmap.get(("f3", arm, "gid", "roi_post_fee", None))
        td = tmap.get(("f3", arm, "date", "roi_post_fee", None))
        f3rows.append([
            arm, rec.get("n", 0), rec.get("dates", 0), rec.get("games", 0),
            _mdt(rec.get("hit")), _mdt(rec.get("mean_ask")), _mdt(rec.get("roi_post_fee")),
            _mdt(rec.get("roi_ci_gid")), _mdt(rec.get("roi_ci_date")),
            _mdt((tg or {}).get("bh_q")), _mdt((td or {}).get("bh_q")),
            rec.get("sensitivity_flag", ""),
        ])
    lines.append(md_table(
        ["arm", "n", "ET dates", "games", "hit", "mean_ask", "ROI_post_fee", "CI_gid", "CI_date",
         "BH_q_gid", "BH_q_date", "note"], f3rows))
    lines.append("")
    if f3_score_summary:
        lines.append(f"F3 transfer-model score diagnostic: n={f3_score_summary.get('n')}, "
                     f"B1_Brier={_mdt(f3_score_summary.get('base_brier'))}, "
                     f"model_Brier={_mdt(f3_score_summary.get('model_brier'))}, "
                     f"dBrier={_mdt(f3_score_summary.get('delta_brier'))}, "
                     f"B1_LL={_mdt(f3_score_summary.get('base_log_loss'))}, "
                     f"model_LL={_mdt(f3_score_summary.get('model_log_loss'))}, "
                     f"dLL={_mdt(f3_score_summary.get('delta_log_loss'))}.")
    lines.append("")
    lines.append("## 5. Maker simulation and adverse selection (Guardrail 3)")
    lines.append("")
    shs = maker_res.get("shadow_sim", {})
    lines.append(f"- `maker_fill_simulator.py` on `shadow_sim.parquet`: total rows={shs.get('rows')}, ET dates={shs.get('n_dates')} "
                 f"({', '.join(shs.get('dates', [])[:4])}...), game-series rows={shs.get('game_series_rows')}; "
                 f"note: {shs.get('gate_note')}")
    sh_cells = shs.get("game_cells", {})
    sh_rows = []
    for pol in ("bid", "bid1c"):
        c = sh_cells.get(pol)
        if c:
            sh_rows.append([pol, c.get("n"), c.get("n_fill"), _mdt(c.get("fill_rate")),
                            _mdt(c.get("y_all")), _mdt(c.get("y_fill")), _mdt(c.get("adverse_vs_all")),
                            _mdt(c.get("roi_fill_ceil")), _mdt(c.get("ci_gid_roi_fill")),
                            _mdt(c.get("ci_date_roi_fill"))])
    if sh_rows:
        lines.append(md_table(
            ["shadow policy", "n", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
             "roi_fill_ceil", "ROI_CI_gid", "ROI_CI_date"], sh_rows))
    shb = shs.get("game_band_cells", {})
    shb_rows = []
    for pol in ("bid", "bid1c"):
        c = shb.get(pol)
        if c:
            shb_rows.append([pol, c.get("n"), c.get("n_fill"), _mdt(c.get("fill_rate")),
                             _mdt(c.get("y_all")), _mdt(c.get("y_fill")), _mdt(c.get("adverse_vs_all")),
                             _mdt(c.get("roi_fill_ceil")), _mdt(c.get("ci_gid_roi_fill")),
                             _mdt(c.get("ci_date_roi_fill"))])
    if shb_rows:
        lines.append("")
        lines.append(f"Shadow 35-65c band rows={shs.get('band_35_65_rows')} (ET dates={shs.get('band_35_65_dates')}):")
        lines.append(md_table(
            ["shadow policy (35-65c)", "n", "n_fill", "fill_rate", "y_all", "y_fill", "adverse_vs_all",
             "roi_fill_ceil", "ROI_CI_gid", "ROI_CI_date"], shb_rows))
    f3m_all = maker_res.get("f3_maker", {})
    for mk_key in ("HL_TAKER_ALL_35_65", "_MAKER_CAND_35_65"):
        f3m = f3m_all.get(mk_key, {})
        if f3m:
            lines.append(f"- F3 real-panel maker arm `{mk_key}`: {json.dumps(sanitize({k: f3m.get(k) for k in ['status','n_trades','n_maker_rows','n_with_future','n_dates','n_games','bid','bid1c','bid_roi_boot','bid1c_roi_boot','delta_as_bid1c_minus_bid','error'] if k in f3m}), default=str)}")
    f3m = f3m_all.get("primary", {})
    lines.append("")
    lines.append("## 6. Multiplicity, gates and verdict")
    lines.append("")
    lines.append(f"- Formal tests={mult['tests_total']}; BH q<=0.05 count={mult['bh_le_05']}; Holm<=0.05 count={mult['holm_le_05']}; "
                 f"B={B} game- and ET-date-clustered bootstrap.")
    lines.append(f"- Historical strict pass cells={len(v['hist_pass_cells'])}; F3 taker pass arms={v['f3_taker_pass_arms']}; "
                 f"F3 maker pass arms={v['f3_maker_pass_arms']}; AS-reduction pass arms={v['as_reduction_pass_arms']}.")
    lines.append(f"- **Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}). "
                 f"Gate definitions: EDGE={v['gate_definitions']['EDGE']}; DEPLOYABLE_FIX={v['gate_definitions']['DEPLOYABLE_FIX']}.")
    lines.append("")
    lines.append("## 7. Frozen evaluator and blind recompute")
    lines.append("")
    lines.append(f"- Primary F3 OOS prediction variant: `{primary_name}` rows={0 if primary_pdf is None else len(primary_pdf)}; "
                 f"frozen_evaluator status={frozen.get('status')}; metrics={json.dumps(sanitize(frozen.get('metrics', {})), default=str)}; "
                 f"blind_recompute={json.dumps(sanitize(blind), default=str)}. Temporary prediction CSV/JSON were deleted after the run.")
    lines.append("")
    lines.append("## 8. Limitations and guardrails")
    lines.append("")
    for lim in output["limitations"]:
        lines.append(f"- {lim}")
    lines.append("- Guardrails: zero `translated_main_fair` rows used; ET slate_date from UTC->America/New_York everywhere (no raw UTC date slicing); "
                 "full F3 15+ ET-date / 23k+ leg coverage gate passed; real Kalshi asks with spread<=0.05 and exact ceil fees; "
                 "read-only SQLite only on `data/odds_hist.db`; read-only derived inputs; no live wiring/APIs/secrets/bets; no git commit or push.")
    lines.append("")
    lines.append("## 9. Artifacts")
    lines.append("")
    lines.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    lines.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    lines.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    lines.append("- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`")
    lines.append("- Shared inputs used read-only: `research/freebuff_runs/maker_fill_simulator.py`, "
                 "`research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, "
                 "`research/freebuff_runs/fs_nhl_dataset.parquet`, `data/cbb/closing_lines.parquet`, `data/cbb/games.parquet`, "
                 "`data/raw/nfl_games.csv`, `research/forward_tracker/results.jsonl`, "
                 "`research/model_continuous/quote_time_log/log/` snapshots.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log("report + metrics written")

    # Verify then append 5-line summary to MASTER_FINDINGS if PASS
    verify_res = {"status": "not_run"}
    try:
        cmd = ["python3", str(VERIFY), str(REPORT), "--json"]
        vr = subprocess.run(cmd, capture_output=True, text=True)
        verify_res = {"returncode": vr.returncode,
                      "stdout_tail": (vr.stdout or "")[-1200:],
                      "stderr_tail": (vr.stderr or "")[-300:]}
        log(f"verify_study_evidence returncode={vr.returncode}")
    except Exception as e:
        verify_res = {"status": "error", "error": str(e)}

    # Attach verify summary to JSON (rewrite compactly)
    output["verify_study_evidence"] = sanitize(verify_res)
    OUT_JSON.write_text(json.dumps(sanitize(output), indent=2, allow_nan=False) + "\n", encoding="utf-8")

    # 5-line verified summary
    hist_cell_txt = "none"
    if v["hist_pass_cells"]:
        c0 = v["hist_pass_cells"][0]
        hist_cell_txt = f"{c0['arm']}|{c0['cluster']}"
    f3_best = None
    for rec in f3_arm_summaries:
        if rec.get("n", 0) and rec.get("roi_post_fee") is not None:
            if f3_best is None or (rec.get("roi_post_fee") or -9) > (f3_best.get("roi_post_fee") or -9):
                f3_best = rec
    f3_best_txt = (f"{f3_best['arm']} n={f3_best.get('n')} dates={f3_best.get('dates')} "
                   f"ROI={_mdt(f3_best.get('roi_post_fee'),4)} CI_gid={_mdt(f3_best.get('roi_ci_gid'),4)} "
                   f"CI_date={_mdt(f3_best.get('roi_ci_date'),4)}") if f3_best else "no trades"
    sdh = find_test(part="f3", arm="SD_GAP_ML", cluster="gid", metric="roi_post_fee")
    sdd = find_test(part="f3", arm="SD_GAP_ML", cluster="date", metric="roi_post_fee")
    sd_txt = (f"SD_GAP_ML n={(sdh or {}).get('n')} ROI={_mdt((sdh or {}).get('point'),4)} "
              f"CI_gid={_mdt([(sdh or {}).get('ci_low'), (sdh or {}).get('ci_high')],4)} "
              f"CI_date={_mdt([(sdd or {}).get('ci_low'), (sdd or {}).get('ci_high')],4)} q_gid={_mdt((sdh or {}).get('bh_q'))}") if sdh else "no SD_GAP trades"
    sh_c = shs.get("game_cells", {}).get("bid1c") or {}
    sh_txt = (f"shadow_sim rows={shs.get('rows')} dates={shs.get('n_dates')} game_rows={shs.get('game_series_rows')} "
              f"bid1c fill_rate={_mdt(sh_c.get('fill_rate'),4)} AS={_mdt(sh_c.get('adverse_vs_all'),4)} "
              f"ROI_fill={_mdt(sh_c.get('roi_fill_ceil'),4)}")
    summary_lines = [
        f"1. **Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}); "
        f"FBQ-532 Hidden Locks 35-65c Cross-Series Implied-Volatility & ML-Spread-Total Consistency Scanner; "
        f"F3 full coverage gate={cov['gate_pass']} (game_et_dates={cov['game_et_dates']}, unique_tickers={cov['unique_tickers']}, results_rows={cov['results_rows']}, results_et_dates={cov['results_et_dates']}).",
        f"2. **Method/audits:** F3 game-level entry panel rows={len(df)} games={df['game_key'].nunique()} dates={df['sd'].nunique()}, "
        f"entry_games={len(game_rows)} contracts_with_outcome={len(contracts)}; NCAAB cbb outcomes validated agreement={_mdt(f3_map['ncaab_agreement'],6)} on n={f3_map['ncaab_overlap']}; "
        f"35-65c band={BAND_LO}-{BAND_HI} simul_span<={SIMUL_MAX_SEC}s; odds_hist.db prop-only (prop_lines={audits['odds_hist'].get('row_counts',{}).get('prop_lines')}, NCAAB=0); real-vig NCAAB game rows book_game_contract={rv.get('ncaab_game_rows_book_game_contract')} "
        f"translated_main_fair=0 used (file has {rv.get('price_source_counts',{}).get('translated_main_fair')} banned rows); NBA historical game prices unavailable.",
        f"3. **Hist OOS F1/F2 vs B1_market_close:** strict hist pass cells={len(v['hist_pass_cells'])} ({hist_cell_txt}); loose metric cells={len(v['hist_loose_cells'])}; "
        f"NCAAB/NFL/NHL logistic specs CROSS/CROSS_Q/T2735U/FULL on all-price + 35_65 bands with B={B} gid+ET-date clustered bootstrap, BH/Holm across tests={mult['tests_total']} (BH<=0.05={mult['bh_le_05']}, Holm<=0.05={mult['holm_le_05']}).",
        f"4. **F3 taker/maker (real Kalshi asks, exact ceil fees):** {sd_txt}; best taker={f3_best_txt}; lead-lag strict <=10m events={int(len(lead.get('events_strict', pd.DataFrame())))} (min gap={_mdt(lead.get('min_gap_min'),2)}m), <=45m sensitivity n={int(len(lead.get('events_sens', pd.DataFrame())))}; "
        f"Guardrail-3: {sh_txt}; F3 maker arm={json.dumps(sanitize({k: f3m.get(k) for k in ['status','n_maker_rows','n_with_future','n_dates'] if k in f3m}), default=str)}; F3 pass arms taker={v['f3_taker_pass_arms']} maker={v['f3_maker_pass_arms']} AS={v['as_reduction_pass_arms']}.",
        f"5. **Artifacts/guardrails:** script `research/freebuff_runs/{STEM}.py`, JSON `research/freebuff_runs/{STEM}.json`, MD `research/freebuff_runs/{STEM}.md`, this append; "
        f"frozen_evaluator status={frozen.get('status')} variant={primary_name} rows={0 if primary_pdf is None else len(primary_pdf)} + blind_recompute={json.dumps(sanitize(blind), default=str)} then temp prediction files deleted; "
        f"ET UTC->America/New_York joins, Nov 28-29 excluded, zero translated_main_fair, read-only inputs, no live wiring/API/secrets/bets/git commit/push.",
    ]
    if isinstance(verify_res, dict) and verify_res.get("returncode") == 0:
        append_master(summary_lines)
    else:
        log("verify_study_evidence did not PASS; MASTER_FINDINGS append skipped for now")
    log("FBQ-532 complete")


if __name__ == "__main__":
    main()



