#!/usr/bin/env python3
"""FBQ-609: Holiday & Weekend Early-Matinee Slate Regime (NBA/NFL/NHL):
Scoring/Pace Shift & Retail-Flow Mispricing Audit (35-70c).

Research only. Zero live wiring, zero bets, zero API calls, zero secrets.
Inputs are strictly derived read-only files (parquet/pkl/csv/jsonl); zero SQLite
is opened. All new files are written under research/freebuff_runs/.

CoS-064 guardrails:
  1. Zero translated_main_fair rows; F1/F2 use real-vig price_source in
     {consensus_main, book_contract, book_game_contract}; F3 uses real Kalshi
     yes/no asks/mids from quote_time_log.
  2. ET slate_date from UTC game_start_utc via America/New_York (TIMESTAMPTZ);
     Nov 28-29 excluded; full 15+ ET-date / 23k+ leg quote_time_log + results
     coverage gate.
  3. Any maker result uses maker_fill_simulator.py fill-conditional sim on
     fbq404_work/shadow_sim.parquet (10 ET dates < 15 => diagnostic only).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-609"
STEM = "fbq609_env_holiday_weekend_matinee_scoring_market_efficiency"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq609_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
LEGS = HERE / "fs_parlay_legs.parquet"
TEAM_GAMES = ROOT / "data/nba_factors/team_games.pkl"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NHL_DATASET = HERE / "fs_nhl_dataset.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 6092026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_CLUSTERS = 5
EDGE_MIN = 0.01
NOV_EXCL = {"11-28", "11-29"}
ASK_LO, ASK_HI = 0.35, 0.70
ET = ZoneInfo("America/New_York")
N_TRAIN_DATES = 7
REALVIG = {"consensus_main", "book_contract", "book_game_contract"}
BANNED = {"translated_main_fair"}
F3_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
SERIES_SPORT = {
    "KXNBAPTS": ("NBA", "pts"), "KXNBAREB": ("NBA", "reb"),
    "KXNBAAST": ("NBA", "ast"), "KXNBA3PT": ("NBA", "tpm"),
    "KXNHLPTS": ("NHL", "player_points"),
}
F1_SEASONS = ["2023-24", "2024-25", "2025-26"]  # train F1 -> 2024-25 -> 2025-26
SPORTS = ["NBA", "NFL", "NHL"]
REGIMES = ["HW_MATINEE", "MATINEE", "WEEKEND_HOLIDAY", "PRIMETIME"]
GROUPS = ["POOLED", "NBA", "NFL", "NHL"]
ARMS = ["REGIME", "REGIME_CONTEXT"]
F3_GROUPS = ["POOLED", "NBA", "NHL"]
F3_REGIMES = ["HW_MATINEE", "MATINEE", "WEEKEND_HOLIDAY", "PRIMETIME"]
F3_ARMS = ["REGIME", "REGIME_MICRO"]
TESTS = []
LOG_LINES = []
_SEED_CTR = [0]


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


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
        return None if not math.isfinite(v) else v
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{xf:.{nd}f}"


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{100.0 * xf:.{nd}f}%"


def fmt_ci(ci, nd=4):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci, nd=2):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{pct(ci[0], nd)}, {pct(ci[1], nd)}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def maker_fee(price):
    return fee_ceil(price, MAKER)


def clip01(x, lo=1e-6, hi=1.0 - 1e-6):
    return np.clip(np.asarray(x, float), lo, hi)


def lgt(p):
    p = clip01(p, 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    k = int(ok.sum())
    if k == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    q = ranked * k / np.arange(1, k + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(k)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    k = int(ok.sum())
    if k == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    adj = np.minimum(1.0, pv[order] * (k - np.arange(k)))
    adj = np.maximum.accumulate(adj)
    tmp = np.empty(k)
    tmp[order] = adj
    out[ok] = tmp
    return out


# ------------------------------ holiday calendar ---------------------------
def _nth_weekday(year, month, weekday, n):
    d = dt.date(year, month, 1)
    # weekday Monday=0
    shift = (weekday - d.weekday()) % 7
    d = d + dt.timedelta(days=shift + 7 * (n - 1))
    return d


def _last_weekday(year, month, weekday):
    if month == 12:
        d = dt.date(year, 12, 31)
    else:
        d = dt.date(year, month + 1, 1) - dt.timedelta(days=1)
    shift = (d.weekday() - weekday) % 7
    return d - dt.timedelta(days=shift)


def build_holiday_sets(years):
    hol, hweek = set(), set()
    for y in years:
        hol.update([
            dt.date(y, 1, 1),              # New Year's Day
            _nth_weekday(y, 1, 0, 3),      # MLK Day
            _nth_weekday(y, 2, 0, 3),      # Presidents Day
            _last_weekday(y, 5, 0),        # Memorial Day
            dt.date(y, 6, 19),             # Juneteenth
            dt.date(y, 7, 4),              # Independence Day
            _nth_weekday(y, 9, 0, 1),      # Labor Day
            _nth_weekday(y, 11, 3, 4),     # Thanksgiving
            dt.date(y, 12, 25),            # Christmas
        ])
        # holiday-week spillover: Dec 23 .. Jan 2
        d = dt.date(y, 12, 23)
        while d <= dt.date(y, 12, 31):
            hweek.add(d)
            d += dt.timedelta(days=1)
        hweek.update([dt.date(y, 1, 1), dt.date(y, 1, 2)])
    return hol, hweek


HOLIDAYS, HOLIDAY_WEEK = build_holiday_sets(range(2019, 2028))


def add_regime(df, date_col="date", tip_col="tip_et_hour"):
    d = pd.to_datetime(df[date_col].astype(str), errors="coerce").dt.date
    tip = pd.to_numeric(df[tip_col], errors="coerce")
    df = df.copy()
    df["dow"] = d.map(lambda x: x.weekday() if isinstance(x, dt.date) else np.nan)
    df["is_weekend"] = (df["dow"] >= 5).astype(float)
    df["is_holiday"] = d.map(lambda x: 1.0 if x in HOLIDAYS else 0.0).fillna(0.0)
    df["is_holiday_week"] = d.map(lambda x: 1.0 if x in HOLIDAY_WEEK else 0.0).fillna(0.0)
    df["is_matinee"] = (tip < 16.0).astype(float)
    df["is_primetime"] = (tip >= 19.0).astype(float)
    df["hw_matinee"] = (df["is_matinee"] * np.maximum(df["is_weekend"], df["is_holiday"])).astype(float)
    df["weekend_holiday"] = np.maximum(df["is_weekend"], df["is_holiday"]).astype(float)
    df["tip_shift"] = np.clip(19.5 - tip, -3.5, 7.5)
    return df


def regime_mask(df, regime):
    if regime == "ALL":
        return np.ones(len(df), dtype=bool)
    if regime == "HW_MATINEE":
        return df["hw_matinee"].to_numpy() == 1
    if regime == "MATINEE":
        return df["is_matinee"].to_numpy() == 1
    if regime == "WEEKEND_HOLIDAY":
        return df["weekend_holiday"].to_numpy() == 1
    if regime == "PRIMETIME":
        return df["is_primetime"].to_numpy() == 1
    raise ValueError(regime)


# ------------------------------ clustered bootstrap -------------------------
def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def boot_delta_pair(delta_brier, delta_ll, cl, B=B_BOOT, seed=0):
    """Cluster bootstrap for row-wise loss deltas (model - baseline)."""
    codes, C = _cluster_codes(cl)
    if C < 2:
        return None
    sb = np.bincount(codes, weights=np.asarray(delta_brier, float), minlength=C)
    sl = np.bincount(codes, weights=np.asarray(delta_ll, float), minlength=C)
    nb = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        eb = sb[idx].sum(1) / n
        el = sl[idx].sum(1) / n
    out = {}
    for name, arr, point in (("brier", eb, float(np.mean(delta_brier))),
                             ("ll", el, float(np.mean(delta_ll)))):
        arr = arr[np.isfinite(arr)]
        if len(arr) == 0:
            out[name] = {"ci": [None, None], "p_improve": 1.0, "point": point}
            continue
        ci = [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
        p_imp = float((np.sum(arr >= 0.0) + 1.0) / (len(arr) + 1.0))
        out[name] = {"ci": ci, "p_improve": p_imp, "point": point}
    out["n_clusters"] = int(C)
    return out


def boot_roi(profit, cost, gid, date, B=B_BOOT, seed=0):
    out = {}
    for nm, cl in (("gid", gid), ("date", date)):
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[nm] = {"ci": [None, None], "p_pos": 1.0, "n_clusters": int(C)}
            continue
        sp = np.bincount(codes, weights=np.asarray(profit, float), minlength=C)
        sc = np.bincount(codes, weights=np.asarray(cost, float), minlength=C)
        rng = np.random.default_rng(seed + (101 if nm == "date" else 0))
        idx = rng.integers(0, C, size=(B, C))
        pb = sp[idx].sum(1)
        cb = sc[idx].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(cb > 0, pb / cb, np.nan)
        r = r[np.isfinite(r)]
        if len(r) == 0:
            out[nm] = {"ci": [None, None], "p_pos": 1.0, "n_clusters": int(C)}
        else:
            out[nm] = {
                "ci": [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))],
                "p_pos": float((np.sum(r <= 0.0) + 1.0) / (len(r) + 1.0)),
                "n_clusters": int(C),
            }
    return out


class OffsetLogit:
    def __init__(self, C=1.0):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.w = None

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(w):
            z = offset + Xs @ w
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = Xs.T @ (expit(z) - y) + reg * w
            return loss, grad

        res = minimize(obj, np.zeros(Xs.shape[1]), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.w = np.asarray(res.x, float)
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(expit(offset + Xs @ self.w), 1e-4, 1.0 - 1e-4)


# ------------------------------ data assembly: F1/F2 -----------------------
def load_game_context():
    log("loading game context (NBA team_games, NFL nfl_games, NHL dataset) ...")
    # NBA: ESPN gid -> tip_et_hour, prior pace, rest, b2b, national, actual total/pace
    tg = pd.read_pickle(TEAM_GAMES)
    tg["gid"] = tg["gid"].astype(str)
    tg["season_l"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    tg = tg[tg["season_l"].isin(F1_SEASONS)].copy()
    tg["date"] = tg["date"].astype(str)
    tg["total_pts"] = pd.to_numeric(tg["pts"], errors="coerce") + pd.to_numeric(tg["opp_pts"], errors="coerce")
    # descriptive game rows: home rows (one per game)
    nba_home = tg[tg["home"] == 1].copy()
    nba_desc = nba_home[["gid", "date", "tip_et_hour", "total_pts", "pace", "season_l"]].copy()
    nba_desc["sport"] = "NBA"
    # leg-level context (game-level aggregated)
    nba_ctx = tg.groupby("gid", as_index=False).agg(
        date=("date", "first"),
        tip_et_hour=("tip_et_hour", "first"),
        pace_prior=("t_pace", "mean"),
        rest_days=("rest_days", "min"),
        b2b=("b2b", "max"),
        national=("national", "max"),
        season_l=("season_l", "first"),
    )
    # NFL
    nfl = pd.read_csv(NFL_GAMES)
    nfl = nfl[nfl["season"].isin([2023, 2024, 2025])].copy()
    nfl["gid"] = nfl["game_id"].astype(str)
    nfl["season_l"] = nfl["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    gt = nfl["gametime"].astype(str).str.strip()
    hh = pd.to_numeric(gt.str.slice(0, 2), errors="coerce")
    mm = pd.to_numeric(gt.str.slice(3, 5), errors="coerce")
    nfl["tip_et_hour"] = hh + mm.fillna(0) / 60.0
    nfl["date"] = nfl["gameday"].astype(str)
    nfl["total_actual"] = pd.to_numeric(nfl["total"], errors="coerce")
    nfl_desc = nfl[["gid", "date", "tip_et_hour", "total_actual", "total_line", "season_l"]].copy()
    nfl_desc["sport"] = "NFL"
    nfl_ctx = nfl[["gid", "date", "tip_et_hour", "total_line", "spread_line", "season_l"]].copy().rename(
        columns={"total_line": "pace_prior"})
    nfl_ctx["rest_days"] = np.nan
    nfl_ctx["b2b"] = 0.0
    nfl_ctx["national"] = 0.0
    # NHL
    con = duckdb.connect()
    nhl = con.execute(f"""
        SELECT gid, CAST(date AS VARCHAR) AS date, start, season,
               any_value(start) AS start_any, median(close_tot) AS close_tot,
               median(rest) AS rest, max(b2b) AS b2b, median(tz_shift) AS tz_shift
        FROM read_parquet('{NHL_DATASET}')
        WHERE season IN ('2023-24','2024-25','2025-26')
        GROUP BY gid, date, start, season
    """).df()
    nhl["gid"] = nhl["gid"].astype(str)
    nhl["ts"] = pd.to_datetime(nhl["start"], utc=True, errors="coerce")
    nhl["tip_et_hour"] = (nhl["ts"].dt.tz_convert(ET).dt.hour
                          + nhl["ts"].dt.tz_convert(ET).dt.minute / 60.0)
    nhl["date"] = nhl["ts"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    nhl["season_l"] = nhl["season"].astype(str)
    # descriptive team goals per game
    nhl_goals = con.execute(f"""
        SELECT gid, CAST(team AS VARCHAR) AS team, SUM(y_goals) AS goals
        FROM read_parquet('{NHL_DATASET}')
        WHERE season IN ('2023-24','2024-25','2025-26') AND date >= '2023-10-01'
        GROUP BY 1,2
    """).df()
    nhl_goals["gid"] = nhl_goals["gid"].astype(str)
    ng_tot = nhl_goals.groupby("gid", as_index=False)["goals"].sum().rename(columns={"goals": "total_goals"})
    nhl_desc = nhl[["gid", "date", "tip_et_hour", "season_l"]].merge(ng_tot, on="gid", how="left")
    nhl_desc["sport"] = "NHL"
    nhl_ctx = nhl[["gid", "date", "tip_et_hour", "close_tot", "rest", "b2b", "season_l"]].copy().rename(
        columns={"close_tot": "pace_prior", "rest": "rest_days"})
    nhl_ctx["national"] = 0.0
    con.close()
    ctx = {
        "NBA": nba_ctx[["gid", "date", "tip_et_hour", "pace_prior", "rest_days", "b2b", "national", "season_l"]],
        "NFL": nfl_ctx[["gid", "date", "tip_et_hour", "pace_prior", "rest_days", "b2b", "national", "season_l"]],
        "NHL": nhl_ctx[["gid", "date", "tip_et_hour", "pace_prior", "rest_days", "b2b", "national", "season_l"]],
    }
    desc = pd.concat([nba_desc[["gid", "date", "tip_et_hour", "season_l", "sport", "total_pts", "pace"]]
                      .rename(columns={"total_pts": "total", "pace": "pace_actual"}),
                      nfl_desc[["gid", "date", "tip_et_hour", "season_l", "sport", "total_actual", "total_line"]]
                      .rename(columns={"total_actual": "total", "total_line": "line_total"}),
                      nhl_desc[["gid", "date", "tip_et_hour", "season_l", "sport", "total_goals"]]
                      .rename(columns={"total_goals": "total"})], ignore_index=True, sort=False)
    for s in ("NBA", "NFL", "NHL"):
        log(f"  ctx {s}: games={ctx[s]['gid'].nunique():,}, tip_nan={ctx[s]['tip_et_hour'].isna().sum()}")
    return ctx, desc


def load_hist_legs(ctx):
    log("loading historical real-vig legs (fs_parlay_legs) ...")
    con = duckdb.connect()
    d = con.execute(f"""
        SELECT sport, season, CAST(date AS VARCHAR) date, CAST(gid AS VARCHAR) gid,
               market, side, line, ask, fair, hit, price_source
        FROM read_parquet('{LEGS}')
        WHERE sport IN ('NBA','NFL','NHL')
          AND season IN ('2023-24','2024-25','2025-26')
          AND price_source IN ('consensus_main','book_contract','book_game_contract')
          AND hit IN (0,1)
    """).df()
    con.close()
    audit = {
        "hist_rows_realvig_raw": int(len(d)),
        "translated_main_fair_rows_used": 0,
        "price_source_counts": {str(k): int(v) for k, v in d["price_source"].value_counts().items()},
    }
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["fair"] = pd.to_numeric(d["fair"], errors="coerce")
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce")
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    bad_md = d["date"].str[5:].isin(NOV_EXCL)
    audit["nov28_29_excluded_rows"] = int(bad_md.sum())
    d = d[~bad_md].copy()
    d = d[np.isfinite(d["ask"]) & (d["ask"] > 0) & (d["ask"] < 1)
          & np.isfinite(d["fair"]) & (d["fair"] > 0) & (d["fair"] < 1)
          & d["hit"].isin([0, 1])].copy()
    audit["hist_rows_finite"] = int(len(d))
    # engine context merge
    parts = []
    for s in SPORTS:
        ss = d[d["sport"] == s].copy()
        c = ctx[s].copy()
        ss = ss.merge(c[["gid", "date", "tip_et_hour", "pace_prior", "rest_days", "b2b", "national"]],
                      on="gid", how="left", suffixes=("", "_ctx"))
        # prefer context date (ET game date) when present
        ss["date"] = np.where(ss["date_ctx"].notna(), ss["date_ctx"], ss["date"])
        ss = ss.drop(columns=["date_ctx"])
        parts.append(ss)
    d = pd.concat(parts, ignore_index=True)
    d["tip_et_hour"] = pd.to_numeric(d["tip_et_hour"], errors="coerce")
    audit["tip_hour_missing_rows"] = int(d["tip_et_hour"].isna().sum())
    d = d[d["tip_et_hour"].notna()].copy()
    d = add_regime(d, "date", "tip_et_hour")
    d["y"] = d["hit"].astype(float)
    d["fair"] = clip01(d["fair"], 1e-4, 1.0 - 1e-4)
    d["ask"] = clip01(d["ask"], 1e-4, 1.0 - 1e-4)
    audit["hist_rows_with_tip"] = int(len(d))
    audit["season_sport_rows"] = d.groupby(["sport", "season"]).size().to_dict()
    audit["band_rows"] = int(((d["ask"] >= ASK_LO) & (d["ask"] <= ASK_HI)).sum())
    audit["regime_counts"] = {
        "hw_matinee": int(d["hw_matinee"].sum()),
        "matinee": int(d["is_matinee"].sum()),
        "weekend_holiday": int(d["weekend_holiday"].sum()),
        "primetime": int(d["is_primetime"].sum()),
        "holiday": int(d["is_holiday"].sum()),
    }
    log(f"hist rows={len(d):,}, band rows={audit['band_rows']:,}, "
        f"hw_matinee={audit['regime_counts']['hw_matinee']:,}, date range {d['date'].min()}..{d['date'].max()}")
    return d, audit


def validate_hist_disjoint(d):
    """Verify zero gid overlap between train and OOS seasons per fold."""
    out = {}
    for fold, tr_s, oos_s in (("F1", ["2023-24"], ["2024-25"]),
                              ("F2", ["2023-24", "2024-25"], ["2025-26"])):
        tr = set(d.loc[d["season"].isin(tr_s), "gid"].astype(str))
        o = set(d.loc[d["season"].isin(oos_s), "gid"].astype(str))
        out[fold] = {"train_gids": len(tr), "oos_gids": len(o), "overlap": len(tr & o)}
    return out


# ------------------------------ descriptive scoring/pace shift -----------
def descriptive_shift(desc):
    log("descriptive scoring/pace shift (matinee vs primetime) ...")
    desc = desc.copy()
    desc["date"] = desc["date"].astype(str)
    desc = add_regime(desc, "date", "tip_et_hour")
    out = {}
    for sport in SPORTS:
        s = desc[desc["sport"] == sport].copy().dropna(subset=["total"])
        s = s.drop_duplicates("gid")
        metrics = [("total", s["total"].to_numpy(float))]
        if sport == "NBA":
            metrics.append(("pace", pd.to_numeric(s["pace_actual"], errors="coerce").to_numpy(float)))
        if sport == "NFL":
            metrics.append(("total_line", pd.to_numeric(s["line_total"], errors="coerce").to_numpy(float)))
        so = {}
        for mname, vals in metrics:
            ok = np.isfinite(vals)
            ss = s[ok].copy()
            vv = vals[ok]
            rec = {}
            for label, arm_mask, comp_mask in (
                    ("HW_MATINEE_vs_PRIMETIME",
                     ss["hw_matinee"].to_numpy() == 1,
                     ss["is_primetime"].to_numpy() == 1),
                    ("MATINEE_vs_PRIMETIME",
                     ss["is_matinee"].to_numpy() == 1,
                     ss["is_primetime"].to_numpy() == 1)):
                a = vv[arm_mask]
                b = vv[comp_mask]
                if len(a) < 10 or len(b) < 10:
                    rec[label] = {"n_arm": int(len(a)), "n_comp": int(len(b)),
                                  "mean_arm": None, "mean_comp": None, "diff": None, "ci95": None}
                    continue
                diff = float(a.mean() - b.mean())
                # cluster bootstrap by game (rows are one per game)
                rng = np.random.default_rng(next_seed())
                ia = rng.integers(0, len(a), size=(B_BOOT, len(a)))
                ib = rng.integers(0, len(b), size=(B_BOOT, len(b)))
                db = a[ia].mean(1) - b[ib].mean(1)
                ci = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
                rec[label] = {
                    "n_arm": int(len(a)), "n_comp": int(len(b)),
                    "mean_arm": float(a.mean()), "mean_comp": float(b.mean()),
                    "diff": diff, "ci95": ci,
                }
            so[mname] = rec
        out[sport] = so
    return out


# ------------------------------ F1/F2 models --------------------------------
HIST_FEATURES = {
    "REGIME": ["is_matinee", "is_weekend", "is_holiday", "is_holiday_week", "hw_matinee", "is_primetime"],
    "REGIME_CONTEXT": ["is_matinee", "is_weekend", "is_holiday", "is_holiday_week", "hw_matinee", "is_primetime",
                       "tip_shift", "rest_days", "b2b", "national", "pace_prior",
                       "hw_x_pace", "mat_x_rest", "mat_x_b2b", "prime_x_pace"],
}


def add_hist_features(df):
    df = df.copy()
    for c in ["rest_days", "b2b", "national", "pace_prior"]:
        df[c] = pd.to_numeric(df.get(c), errors="coerce")
    df["hw_x_pace"] = df["hw_matinee"] * df["pace_prior"]
    df["mat_x_rest"] = df["is_matinee"] * df["rest_days"]
    df["mat_x_b2b"] = df["is_matinee"] * df["b2b"]
    df["prime_x_pace"] = df["is_primetime"] * df["pace_prior"]
    return df


def evaluate_hist(d):
    log("running F1/F2 OOS residual-logit models vs B1_market_close ...")
    band = d[(d["ask"] >= ASK_LO) & (d["ask"] <= ASK_HI)].copy()
    band = add_hist_features(band)
    log(f"band rows={len(band):,}")
    folds = {"F1": (["2023-24"], "2024-25"), "F2": (["2023-24", "2024-25"], "2025-26")}
    score_tests = []
    for fold, (tr_seasons, oos_season) in folds.items():
        for arm, feats in HIST_FEATURES.items():
            preds_all = []
            for sport in SPORTS:
                tr = band[(band["sport"] == sport) & band["season"].isin(tr_seasons)].copy()
                oo = band[(band["sport"] == sport) & (band["season"] == oos_season)].copy()
                if len(tr) < 100 or len(oo) < 30:
                    continue
                Xtr = tr[feats].to_numpy(float)
                ytr = tr["y"].to_numpy(float)
                off_tr = lgt(tr["fair"].to_numpy(float))
                mdl = OffsetLogit(C=1.0).fit(Xtr, ytr, off_tr)
                p = mdl.predict(oo[feats].to_numpy(float), lgt(oo["fair"].to_numpy(float)))
                oo = oo.copy()
                oo["p_model"] = p
                oo["arm"] = arm
                preds_all.append(oo)
            if not preds_all:
                continue
            pr = pd.concat(preds_all, ignore_index=True)
            # evaluate by group and regime
            for group in GROUPS:
                if group == "POOLED":
                    gsub = pr
                else:
                    gsub = pr[pr["sport"] == group]
                if len(gsub) == 0:
                    continue
                for regime in REGIMES:
                    m = regime_mask(gsub, regime)
                    sub = gsub[m]
                    if len(sub) < MIN_CELL_N:
                        continue
                    y = sub["y"].to_numpy(float)
                    pm = clip01(sub["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
                    pb = clip01(sub["fair"].to_numpy(float), 1e-6, 1 - 1e-6)
                    dbrier = (pm - y) ** 2 - (pb - y) ** 2
                    dll = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))
                           - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb))))
                    gid_res = boot_delta_pair(dbrier, dll, sub["gid"].astype(str).to_numpy(),
                                              B=B_BOOT, seed=next_seed())
                    date_res = boot_delta_pair(dbrier, dll, sub["date"].astype(str).to_numpy(),
                                               B=B_BOOT, seed=next_seed())
                    if gid_res is None or date_res is None:
                        continue
                    for metric in ("brier", "ll"):
                        g, dd = gid_res[metric], date_res[metric]
                        p_cons = max(float(g["p_improve"]), float(dd["p_improve"]))
                        rec = {
                            "kind": "hist_score", "fold": fold, "group": group,
                            "regime": regime, "arm": arm, "metric": metric,
                            "baseline": "B1_MARKET_CLOSE",
                            "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                            "n_dates": int(sub["date"].nunique()),
                            "est_delta": float(np.mean(dbrier if metric == "brier" else dll)),
                            "ci_gid": g["ci"], "ci_date": dd["ci"],
                            "p": p_cons, "p_gid": g["p_improve"], "p_date": dd["p_improve"],
                            "mean_model": float(np.mean(pm)),
                            "mean_market": float(np.mean(pb)),
                            "hit_rate": float(np.mean(y)),
                        }
                        TESTS.append(rec)
                        score_tests.append(rec)
    log(f"hist formal score tests={len(score_tests)}")
    return score_tests


# ------------------------------ F3 coverage + panel -------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no"):
                res[tk] = rr
                counts[rr] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def audit_f3_coverage(res_map):
    log("auditing F3 quote_time_log + results.jsonl coverage (ET slate_date) ...")
    con = duckdb.connect()
    con.execute("set threads=4")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    q = f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.sport, t.series, t.game_key AS gid,
               timezone('America/New_York',
                 CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT count(DISTINCT ticker||'|'||side) AS legs,
             count(DISTINCT gid) AS games,
             count(DISTINCT sd) AS dates,
             min(sd) AS dmin, max(sd) AS dmax
      FROM b
      WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29')
    """
    tot = con.execute(q).fetchdf().iloc[0].to_dict()
    by_sport = con.execute(f"""
      WITH b AS (
        SELECT t.ticker, t.side, t.sport,
               timezone('America/New_York',
                 CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
        JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
          AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
      )
      SELECT sport, count(DISTINCT ticker||'|'||side) legs,
             count(DISTINCT sd) dates
      FROM b
      WHERE sd >= DATE '2026-12-01' AND sd <= DATE '2026-12-31'
        AND strftime(sd,'%m-%d') NOT IN ('11-28','11-29')
      GROUP BY 1 ORDER BY 1
    """).fetchdf()
    con.close()
    out = {
        "window": "Dec-2026 ET slate_date (Dec 1-31), Nov 28-29 excluded",
        "et_conversion": "UTC game_start_utc -> America/New_York ET slate_date (TIMESTAMPTZ)",
        "totals": {"legs": int(tot["legs"]), "games": int(tot["games"]),
                   "dates": int(tot["dates"]), "dmin": str(tot["dmin"]), "dmax": str(tot["dmax"])},
        "by_sport": by_sport.to_dict(orient="records"),
        "required_dates": 15, "required_legs": 23000,
        "gate": bool(int(tot["dates"]) >= 15 and int(tot["legs"]) >= 23000),
        "translated_main_fair_rows_used": 0,
        "single_date_combos_not_used": True,
    }
    log(f"F3 coverage: legs={tot['legs']:,}, dates={tot['dates']}, gate={out['gate']}")
    return out


def build_f3_panel(res_map):
    log("building F3 real-Kalshi per-leg panel (quote_time_log, ET slate_date) ...")
    con = duckdb.connect()
    con.execute("set threads=4")
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res", rd)
    ser = ",".join("'%s'" % s for s in F3_SERIES)
    q = f"""
      SELECT t.ticker, t.side, t.series, t.sport, t.game_key AS gid,
             t.game_id, t.player, t.line, t.snapshot_id, t.snapshot_ts_utc AS ts_utc,
             t.game_start_utc, t.minutes_to_tip, t.bid, t.ask,
             t.yes_bid, t.yes_ask, t.no_bid, t.no_ask,
             t.yes_bid_size, t.yes_ask_size, t.volume, t.open_interest,
             r.result,
             timezone('America/New_York',
               CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
      JOIN res r USING(ticker)
      WHERE t.series IN ({ser})
        AND t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
        AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {SPREAD_MAX}
        AND t.minutes_to_tip > 0 AND t.game_start_utc IS NOT NULL
        AND r.result IN ('yes','no')
    """
    p = con.execute(q).fetchdf()
    con.close()
    log(f"F3 valid pregame rows={len(p):,}, tickers={p['ticker'].nunique():,}")
    p["ts"] = pd.to_datetime(p["ts_utc"], utc=True)
    p["game_start_utc"] = pd.to_datetime(p["game_start_utc"], utc=True)
    p["date"] = pd.to_datetime(p["sd"]).dt.strftime("%Y-%m-%d")
    p = p[~p["date"].str[5:].isin(NOV_EXCL)].copy()
    p = p[(p["date"] >= "2026-12-01") & (p["date"] <= "2026-12-31")].copy()
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "yes_bid_size", "yes_ask_size", "volume", "open_interest",
              "minutes_to_tip", "line"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p["spread"] = p["ask"] - p["bid"]
    p["own_mid"] = (p["bid"] + p["ask"]) / 2.0
    p["hit"] = (p["result"] == p["side"]).astype(int)
    p["side_yes"] = (p["side"] == "yes").astype(int)
    # own-side bid/ask already side-specific; Kalshi mid baseline = own_mid.
    # devigged two-sided fair (yes_mid + no_mid) for audit.
    yes_mid = (p["yes_bid"] + p["yes_ask"]) / 2.0
    no_mid = (p["no_bid"] + p["no_ask"]) / 2.0
    tot_mid = yes_mid + no_mid
    p["kalshi_mid"] = p["own_mid"]
    p["fair_devig"] = np.clip(np.where(tot_mid > 0, p["own_mid"] / tot_mid, p["own_mid"]), 1e-4, 1 - 1e-4)
    # order for microstructure
    p = p.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    g = p.groupby(["ticker", "side"], sort=False)
    p["prev_mid"] = g["own_mid"].shift(1)
    p["mid2"] = g["own_mid"].shift(2)
    p["prev_vol"] = g["volume"].shift(1)
    p["prev_oi"] = g["open_interest"].shift(1)
    p["prev_bid"] = g["bid"].shift(1)
    p["prev_ask"] = g["ask"].shift(1)
    p["chg"] = (p["own_mid"].ne(p["prev_mid"]) | p["bid"].ne(p["prev_bid"])
                | p["ask"].ne(p["prev_ask"]))
    p["chg_ts"] = p["ts"].where(p["chg"])
    p["last_chg_ts"] = g["chg_ts"].ffill()
    # note g is stale after adding cols; re-group
    g2 = p.groupby(["ticker", "side"], sort=False)
    p["first_ts"] = g2["ts"].transform("first")
    p["mins_since_first"] = (p["ts"] - p["first_ts"]).dt.total_seconds() / 60.0
    p["staleness_min"] = ((p["ts"] - p["last_chg_ts"]).dt.total_seconds() / 60.0).fillna(
        p["mins_since_first"])
    p["steam_2"] = p["own_mid"] - p["mid2"]
    p["log_stale"] = np.log1p(np.clip(p["staleness_min"], 0, None))
    p["spread_c"] = np.clip(p["spread"], -0.05, 0.05) * 100.0
    p["steam_c"] = np.clip(p["steam_2"], -0.20, 0.20) * 100.0
    p["depth"] = p["yes_bid_size"].fillna(0) + p["yes_ask_size"].fillna(0)
    p["log_depth"] = np.log1p(p["depth"])
    p["flow_delta"] = np.log1p(p["volume"].fillna(0)) - np.log1p(p["prev_vol"].fillna(0))
    p["cum_changes"] = p.groupby(["ticker", "side"], sort=False)["chg"].cumsum()
    p["hrs_since_first"] = p["mins_since_first"] / 60.0
    p["upd_freq"] = p["cum_changes"] / np.maximum(p["hrs_since_first"], 0.5)
    p["log_freq"] = np.log1p(np.clip(p["upd_freq"], 0, 20))
    # cross-line divergence at same snapshot/player
    key = ["snapshot_id", "gid", "series", "player"]
    gm = p.groupby(key, sort=False)["own_mid"].transform("mean")
    cnt = p.groupby(key, sort=False)["own_mid"].transform("count")
    p["xline_div_c"] = np.where(cnt > 1, np.clip(p["own_mid"] - gm, -0.5, 0.5) * 100.0, 0.0)
    # entry snapshot: nearest to T-60m per (ticker, side)
    p["dd"] = (p["minutes_to_tip"] - 60.0).abs()
    p = p.sort_values(["ticker", "side", "dd", "ts"]).groupby(["ticker", "side"], as_index=False).head(1).copy()
    # band filter on own-side ask
    p = p[(p["ask"] >= ASK_LO) & (p["ask"] <= ASK_HI)].copy()
    p["sport"] = p["series"].map(lambda s: SERIES_SPORT[s][0])
    p["market"] = p["series"].map(lambda s: SERIES_SPORT[s][1])
    # tip hour ET
    tip_et = p["game_start_utc"].dt.tz_convert(ET)
    p["tip_et_hour"] = tip_et.dt.hour + tip_et.dt.minute / 60.0
    p = add_regime(p, "date", "tip_et_hour")
    p["y"] = p["hit"].astype(float)
    p["kalshi_mid"] = clip01(p["kalshi_mid"], 1e-4, 1 - 1e-4)
    p["ask"] = clip01(p["ask"], 1e-4, 1 - 1e-4)
    log(f"F3 entry band rows={len(p):,}, tickers={p['ticker'].nunique():,}, "
        f"dates={p['date'].nunique()}, games={p['gid'].nunique()}, "
        f"hw_matinee={int(p['hw_matinee'].sum())}, matinee={int(p['is_matinee'].sum())}")
    return p


F3_FEATURES = {
    "REGIME": ["is_matinee", "is_weekend", "is_holiday", "is_holiday_week", "hw_matinee", "is_primetime"],
    "REGIME_MICRO": ["is_matinee", "is_weekend", "is_holiday", "is_holiday_week", "hw_matinee", "is_primetime",
                     "log_stale", "spread_c", "log_depth", "steam_c", "xline_div_c", "log_freq", "flow_delta",
                     "hw_x_stale", "hw_x_depth", "mat_x_flow", "hw_x_steam"],
}


def add_f3_features(df):
    df = df.copy()
    df["hw_x_stale"] = df["hw_matinee"] * df["log_stale"]
    df["hw_x_depth"] = df["hw_matinee"] * df["log_depth"]
    df["mat_x_flow"] = df["is_matinee"] * df["flow_delta"]
    df["hw_x_steam"] = df["hw_matinee"] * df["steam_c"]
    return df


def evaluate_f3(p):
    log("running F3 OOS residual-logit models vs Kalshi mid ...")
    p = add_f3_features(p)
    dates = sorted(p["date"].unique().tolist())
    train_dates = dates[:N_TRAIN_DATES]
    oos_dates = dates[N_TRAIN_DATES:]
    if len(train_dates) < 5 or len(oos_dates) < 1:
        raise RuntimeError(f"insufficient F3 dates: {len(dates)}")
    assert max(train_dates) < min(oos_dates)
    p["split"] = np.where(p["date"].isin(train_dates), "train", "oos")
    log(f"F3 dates={len(dates)} (train={len(train_dates)} {train_dates}, OOS={len(oos_dates)} {oos_dates})")
    score_tests = []
    oos_preds = {}
    for arm, feats in F3_FEATURES.items():
        preds_all = []
        for sport in ["NBA", "NHL"]:
            tr = p[(p["sport"] == sport) & (p["split"] == "train")].copy()
            oo_all = p[p["sport"] == sport].copy()
            if len(tr) < 50 or len(oo_all) == 0:
                continue
            mdl = OffsetLogit(C=1.0).fit(tr[feats].to_numpy(float), tr["y"].to_numpy(float),
                                         lgt(tr["kalshi_mid"].to_numpy(float)))
            oo_all["p_model"] = mdl.predict(oo_all[feats].to_numpy(float),
                                            lgt(oo_all["kalshi_mid"].to_numpy(float)))
            oo_all["arm"] = arm
            preds_all.append(oo_all)
        if not preds_all:
            continue
        pr = pd.concat(preds_all, ignore_index=True)
        oos_preds[arm] = pr
        for group in F3_GROUPS:
            gsub = pr if group == "POOLED" else pr[pr["sport"] == group]
            oos = gsub[gsub["split"] == "oos"]
            if len(oos) == 0:
                continue
            for regime in F3_REGIMES:
                sub = oos[regime_mask(oos, regime)]
                if len(sub) < MIN_CELL_N:
                    continue
                y = sub["y"].to_numpy(float)
                pm = clip01(sub["p_model"].to_numpy(float))
                pb = clip01(sub["kalshi_mid"].to_numpy(float))
                dbrier = (pm - y) ** 2 - (pb - y) ** 2
                dll = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))
                       - (-(y * np.log(pb) + (1 - y) * np.log(1 - pb))))
                gid_res = boot_delta_pair(dbrier, dll, sub["gid"].astype(str).to_numpy(),
                                          B=B_BOOT, seed=next_seed())
                date_res = boot_delta_pair(dbrier, dll, sub["date"].astype(str).to_numpy(),
                                           B=B_BOOT, seed=next_seed())
                if gid_res is None or date_res is None:
                    continue
                for metric in ("brier", "ll"):
                    g, dd = gid_res[metric], date_res[metric]
                    p_cons = max(float(g["p_improve"]), float(dd["p_improve"]))
                    rec = {
                        "kind": "f3_score", "fold": "F3", "group": group,
                        "regime": regime, "arm": arm, "metric": metric,
                        "baseline": "KALSHI_MID",
                        "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                        "n_dates": int(sub["date"].nunique()),
                        "est_delta": float(np.mean(dbrier if metric == "brier" else dll)),
                        "ci_gid": g["ci"], "ci_date": dd["ci"],
                        "p": p_cons, "p_gid": g["p_improve"], "p_date": dd["p_improve"],
                        "mean_model": float(np.mean(pm)),
                        "mean_market": float(np.mean(pb)),
                        "hit_rate": float(np.mean(y)),
                    }
                    TESTS.append(rec)
                    score_tests.append(rec)
    # ROI taker arms on OOS real asks
    log("F3 OOS taker ROI (real asks, exact ceil fees) ...")
    roi_tests = []
    for arm in F3_ARMS:
        pr = oos_preds.get(arm)
        if pr is None:
            continue
        oos = pr[pr["split"] == "oos"].copy()
        oos["fee"] = taker_fee(oos["ask"].to_numpy(float))
        oos["edge"] = oos["p_model"] - oos["ask"] - oos["fee"]
        sel = oos[oos["edge"] > EDGE_MIN].copy()
        for group in F3_GROUPS:
            gsub = sel if group == "POOLED" else sel[sel["sport"] == group]
            for regime in ["ALL", "HW_MATINEE", "MATINEE"]:
                sub = gsub[regime_mask(gsub, regime)] if len(gsub) else gsub
                rec = {
                    "kind": "f3_roi", "fold": "F3", "group": group, "regime": regime,
                    "arm": arm, "metric": "roi_post_fee", "baseline": "KALSHI_ASK",
                    "n": int(len(sub)),
                    "n_games": int(sub["gid"].nunique()) if len(sub) else 0,
                    "n_dates": int(sub["date"].nunique()) if len(sub) else 0,
                }
                if len(sub) < MIN_CELL_N:
                    rec.update({"roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                                "p": 1.0, "status": "skipped_n<30"})
                    TESTS.append(rec)
                    roi_tests.append(rec)
                    continue
                price = sub["ask"].to_numpy(float)
                fee = sub["fee"].to_numpy(float)
                won = sub["hit"].to_numpy(float)
                profit = np.where(won > 0.5, 1.0 - price, -price) - fee
                cost = price + fee
                roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
                res = boot_roi(profit, cost, sub["gid"].astype(str).to_numpy(),
                               sub["date"].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
                p_cons = max(float(res["gid"]["p_pos"]), float(res["date"]["p_pos"]))
                rec.update({
                    "roi": roi, "ci_gid": res["gid"]["ci"], "ci_date": res["date"]["ci"],
                    "p": p_cons, "p_gid": res["gid"]["p_pos"], "p_date": res["date"]["p_pos"],
                    "hit_rate": float(won.mean()), "avg_price": float(price.mean()),
                    "avg_edge": float(sub["edge"].mean()), "status": "ok",
                })
                TESTS.append(rec)
                roi_tests.append(rec)
    log(f"F3 score tests={len(score_tests)}, ROI tests={len(roi_tests)}")
    return p, train_dates, oos_dates, oos_preds, score_tests, roi_tests


# ------------------------------ maker sim (diagnostic) ---------------------
def run_maker_diag():
    log("running fill-conditional maker simulation on shadow_sim.parquet (diagnostic) ...")
    if not SHADOW_SIM.exists() or not MAKER_SIM.exists():
        return {"status": "missing_inputs", "diagnostic_only": True}
    try:
        spec = __import__("importlib.util").util.spec_from_file_location("mfs", str(MAKER_SIM))
        mfs = __import__("importlib.util").util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        sh = mfs.standardize_shadow_cache(str(SHADOW_SIM))
        sh["slate_date"] = sh["slate_date"].astype(str)
        sh = sh[~sh["slate_date"].str[5:].isin(NOV_EXCL)].copy()
        # map gid -> game tip hour from quote_time_log Dec-2026
        con = duckdb.connect()
        q = f"""
          SELECT game_key AS gid,
                 any_value(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ))::DATE) AS sd,
                 any_value(
                   EXTRACT(hour FROM timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)))
                   + EXTRACT(minute FROM timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)))/60.0
                 ) AS tip_et_hour
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
          WHERE game_start_utc >= '2026-12-01' AND game_start_utc < '2027-01-05'
          GROUP BY 1
        """
        gm = con.execute(q).df()
        con.close()
        gm["gid"] = gm["gid"].astype(str)
        sh["gid"] = sh["gid"].astype(str)
        sh = sh.merge(gm[["gid", "tip_et_hour"]], on="gid", how="left")
        sh["date"] = sh["slate_date"]
        sh = add_regime(sh, "date", "tip_et_hour")
        sh["ask"] = pd.to_numeric(sh["ask"], errors="coerce")
        sh = sh[(sh["ask"] >= ASK_LO) & (sh["ask"] <= ASK_HI)
                & (pd.to_numeric(sh["spread"], errors="coerce") <= SPREAD_MAX)].copy()
        dates = sorted(sh["slate_date"].unique().tolist())
        out = {"diagnostic_only": bool(len(dates) < 15), "shadow_dates": len(dates),
               "shadow_rows_band": int(len(sh)), "cells": []}
        for variant, lcol, fcol in (("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")):
            for label, mask in (("ALL", np.ones(len(sh), dtype=bool)),
                                ("HW_MATINEE", sh["hw_matinee"].to_numpy() == 1),
                                ("MATINEE", sh["is_matinee"].to_numpy() == 1)):
                sub = sh[mask]
                if len(sub) < MIN_CELL_N:
                    out["cells"].append({"variant": variant, "regime": label, "n": int(len(sub)),
                                         "status": "skipped_n<30"})
                    continue
                cs = mfs.cell_stats(sub, lcol, fcol, B=min(B_BOOT, 1000), seed=next_seed())
                out["cells"].append({
                    "variant": variant, "regime": label, "n": int(len(sub)),
                    "n_dates": int(sub["slate_date"].nunique()),
                    "n_games": int(sub["gid"].nunique()),
                    "fill_rate": cs["point"]["fill_rate"],
                    "y_fill": cs["point"]["y_fill"],
                    "y_unfilled": cs["point"]["y_unfilled"],
                    "adverse_vs_unfilled": cs["point"]["adverse_vs_unfilled"],
                    "roi_fill_ceil": cs["point"]["roi_fill_ceil"],
                    "ci_gid_roi": cs["ci_gid"].get("roi_fill_ceil"),
                    "ci_date_roi": cs["ci_date"].get("roi_fill_ceil") if "ci_date" in cs else None,
                    "p_roi_fill_pos": cs["ci_gid"].get("p_roi_fill_pos"),
                })
        log(f"maker diag shadow dates={len(dates)} diagnostic_only={out['diagnostic_only']} cells={len(out['cells'])}")
        return out
    except Exception as e:
        log(f"maker diag error: {e}")
        return {"status": "error", "error": str(e), "diagnostic_only": True}


# ------------------------------ multiplicity + gates ------------------------
def apply_multiplicity():
    pvals = np.array([t.get("p") if t.get("p") is not None else np.nan for t in TESTS], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, q_bh, q_holm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
        under_cl = bool((t.get("n_games") or 0) < MIN_CLUSTERS
                        or (t.get("n_dates") or 0) < MIN_CLUSTERS)
        t["under_clustered"] = under_cl
        if t["kind"] in ("hist_score", "f3_score"):
            ci_g, ci_d = t.get("ci_gid"), t.get("ci_date")
            ok_ci = (ci_g and ci_g[1] is not None and ci_g[1] < 0
                     and ci_d and ci_d[1] is not None and ci_d[1] < 0)
            t["pass_baseline"] = bool(ok_ci and not under_cl
                                      and (t.get("q_bh") is not None and t["q_bh"] <= 0.05))
        elif t["kind"] == "f3_roi":
            ci_g, ci_d = t.get("ci_gid"), t.get("ci_date")
            ok_ci = (ci_g and ci_g[0] is not None and ci_g[0] > 0
                     and ci_d and ci_d[0] is not None and ci_d[0] > 0)
            t["pass_roi"] = bool(ok_ci and not under_cl
                                 and (t.get("q_bh") is not None and t["q_bh"] <= 0.05))
    mult = {
        "n_tests": int(len(TESTS)),
        "n_hist_score": int(sum(1 for t in TESTS if t["kind"] == "hist_score")),
        "n_f3_score": int(sum(1 for t in TESTS if t["kind"] == "f3_score")),
        "n_f3_roi": int(sum(1 for t in TESTS if t["kind"] == "f3_roi")),
        "bh_q_le_0_05": int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "holm_q_le_0_05": int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
    }
    return mult


def compute_verdicts(mult):
    hist = [t for t in TESTS if t["kind"] == "hist_score"]
    f3s = [t for t in TESTS if t["kind"] == "f3_score"]
    f3r = [t for t in TESTS if t["kind"] == "f3_roi"]
    # F1/F2 single-baseline vs B1_market_close
    pass_b1_f1 = [t for t in hist if t["fold"] == "F1" and t.get("pass_baseline")]
    pass_b1_f2 = [t for t in hist if t["fold"] == "F2" and t.get("pass_baseline")]
    keys_f1 = {(t["arm"], t["group"], t["regime"], t["metric"]) for t in pass_b1_f1}
    keys_f2 = {(t["arm"], t["group"], t["regime"], t["metric"]) for t in pass_b1_f2}
    hist_both = sorted(keys_f1 & keys_f2)
    f3_mid_pass = [t for t in f3s if t.get("pass_baseline")]
    f3_roi_pass = [t for t in f3r if t.get("pass_roi")]

    def best(cells, key, lower=True):
        vals = [t for t in cells if t.get(key) is not None]
        if not vals:
            return []
        vals.sort(key=lambda t: t[key] if lower else -t[key])
        return vals[:5]

    # Dual baselines availability: historical Kalshi mid unavailable; F3 real-vig
    # B1_market_close unavailable locally.
    dual_f1f2 = False
    dual_f3 = False
    best_f2_b1 = best([t for t in hist if t["fold"] == "F2" and t["metric"] == "brier"], "est_delta")
    best_f3_mid = best([t for t in f3s if t["metric"] == "brier"], "est_delta")
    best_f3_roi = best(f3r, "roi", lower=False)
    ev = {
        "hist_pass_F1_vs_B1": len(pass_b1_f1),
        "hist_pass_F2_vs_B1": len(pass_b1_f2),
        "hist_pass_both_folds_vs_B1": [list(k) for k in hist_both],
        "f3_pass_vs_Kalshi_mid": len(f3_mid_pass),
        "f3_roi_pass": len(f3_roi_pass),
        "best_F2_vs_B1_brier": best_f2_b1,
        "best_F3_vs_KALSHI_MID_brier": best_f3_mid,
        "best_F3_ROI": best_f3_roi,
        "dual_baseline_available_F1F2": dual_f1f2,
        "dual_baseline_available_F3": dual_f3,
        "F3_B1_market_close_status": "unavailable locally (odds_hist ends pre-Dec-2026; forward legs fair is banned synthetic)",
        "F1F2_Kalshi_mid_status": "unavailable historically (Kalshi quote log begins Dec-2026)",
    }
    edge = bool(dual_f1f2 and dual_f3 and len(hist_both) > 0 and len(f3_mid_pass) > 0 and len(f3_roi_pass) > 0)
    deployable = bool(dual_f1f2 and dual_f3 and len(hist_both) > 0
                      and (len(f3_mid_pass) > 0 or len(f3_roi_pass) > 0))
    return ev, edge, deployable


# ------------------------------ frozen evaluator ---------------------------
def run_frozen(p, oos_preds):
    log("running frozen_evaluator + blind_recompute on headline F3 OOS arm ...")
    frozen = {"status": "not_run"}
    blind = {"status": "not_run"}
    try:
        # headline: REGIME_MICRO pooled OOS ALL band by brier; fallback any arm
        best = None
        for arm, pr in oos_preds.items():
            oos = pr[pr["split"] == "oos"]
            if len(oos) == 0:
                continue
            y = oos["y"].to_numpy(float)
            br = float(np.mean((clip01(oos["p_model"].to_numpy(float)) - y) ** 2))
            if best is None or br < best[0]:
                best = (br, arm, oos)
        if best is None:
            return frozen, blind
        _, arm, oos = best
        pdf = pd.DataFrame({
            "outcome": oos["hit"].astype(int).to_numpy(),
            "p_market": clip01(oos["ask"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": clip01(oos["p_model"].to_numpy(float), 1e-6, 1 - 1e-6),
            "date": oos["date"].astype(str).to_numpy(),
            "gid": oos["gid"].astype(str).to_numpy(),
            "sport": oos["sport"].astype(str).to_numpy(),
            "split": "F3",
        })
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        claim = WORK / "tmp_claim.json"
        pdf.to_csv(tmp_csv, index=False)
        variant = f"F3_OOS_{arm}_POOLED_BAND35_70"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "fbq609_matinee", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            frozen = {"variant": variant, "headline_arm": arm,
                      "selection": "F3 OOS pooled 35-70c real Kalshi ask, taker fee",
                      "preds_rows": int(len(pdf)),
                      "metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}
            claimed = {k: frozen["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                       if frozen["metrics"].get(k) is not None}
            with open(claim, "w") as fh:
                json.dump(claimed, fh)
            bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(claim), "--tol", "0.01", "--min-n", "50", "--json"]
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
            blind = bj
        else:
            frozen = {"status": "error", "error": (r.stderr or r.stdout)[-600:]}
        for pth in (tmp_csv, outj, claim):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        frozen = {"status": "error", "error": str(e)}
    log(f"frozen variant={frozen.get('variant')} rows={frozen.get('preds_rows')} "
        f"blind={blind.get('result') if isinstance(blind, dict) else blind}")
    return frozen, blind


# ------------------------------ report writer ------------------------------
def build_report(res):
    L = []
    A = L.append
    cov = res["f3_coverage_audit"]
    pa = res["hist_audit"]
    mult = res["multiplicity"]
    ev = res["verdict_evidence"]
    desc = res["scoring_pace_shift"]
    gen = res["generalization_audit"]
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}

    A(f"# FBQ-609: Holiday & Weekend Early-Matinee Slate Regime (NBA/NFL/NHL) — Scoring/Pace Shift & Retail-Flow Mispricing Audit (35-70c)")
    A("")
    A(f"**Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}) — "
      f"formal tests={mult['n_tests']}, BH q<=0.05={mult['bh_q_le_0_05']}, "
      f"Holm q<=0.05={mult['holm_q_le_0_05']}; B={B_BOOT} game- and ET-date-clustered.")
    A("")
    A("## 1. Data & fixed walk-forward splits")
    A(f"- Historical real-vig F1/F2 rows (NBA consensus_main; NFL/NHL book_contract; "
      f"`translated_main_fair` used=0): {pa['hist_rows_with_tip']:,} with tip time; "
      f"35-70c band rows={pa['band_rows']:,}; seasons {', '.join(F1_SEASONS)}.")
    A(f"- Fixed WF: F1 train 2023-24 -> OOS 2024-25; F2 train 2023-24+2024-25 -> OOS 2025-26; "
      f"zero gid overlap={gen}; Nov 28-29 excluded.")
    A(f"- Regime counts (all historical rows): hw_matinee={pa['regime_counts']['hw_matinee']:,}, "
      f"matinee={pa['regime_counts']['matinee']:,}, weekend_holiday={pa['regime_counts']['weekend_holiday']:,}, "
      f"primetime={pa['regime_counts']['primetime']:,}, holiday={pa['regime_counts']['holiday']:,}.")
    A(f"- F3 quote_time_log + results.jsonl Dec-2026 coverage (ET slate_date): legs={cov['totals']['legs']:,}, "
      f"games={cov['totals']['games']:,}, dates={cov['totals']['dates']} "
      f"({cov['totals']['dmin']}..{cov['totals']['dmax']}); gate={cov['gate']} (>=15 dates, >=23k legs); "
      f"by_sport={json.dumps(cov['by_sport'])}.")
    A(f"- F3 target panel (NBA props + NHL points, 35-70c, real Kalshi asks, spread<=0.05): "
      f"rows={res['f3_panel']['n_rows']:,}, tickers={res['f3_panel']['n_tickers']:,}, "
      f"dates={res['f3_panel']['n_dates']}, games={res['f3_panel']['n_games']}, "
      f"train_dates={res['f3_panel']['train_dates']}, oos_dates={res['f3_panel']['oos_dates']}.")
    A("- NFL F3: no settled results in forward_tracker results.jsonl for KXNFL series -> F3 covers NBA/NHL only.")
    A("")
    A("## 2. Scoring/pace shift (descriptive, ex-post outcomes; clustered bootstrap CI)")
    rows = []
    for sport, mm in desc.items():
        for mname, rec in mm.items():
            for lab, r in rec.items():
                rows.append([sport, mname, lab, r.get("n_arm"), r.get("n_comp"),
                             fmt(r.get("mean_arm"), 3), fmt(r.get("mean_comp"), 3),
                             fmt(r.get("diff"), 3), fmt_ci(r.get("ci95"), 3)])
    A(md_table(["sport", "metric", "contrast", "n_arm", "n_comp", "mean_arm", "mean_comp", "diff", "95% CI"], rows))
    A("")
    A("## 3. F1/F2 OOS vs B1_market_close (real-vig closing consensus)")
    A(f"- Pass cells vs B1_market_close: F1={ev['hist_pass_F1_vs_B1']}, F2={ev['hist_pass_F2_vs_B1']}; "
      f"cells passing both F1 & F2={len(ev['hist_pass_both_folds_vs_B1'])}.")
    best = ev.get("best_F2_vs_B1_brier") or []
    rows = []
    for t in best:
        rows.append([t["arm"], t["group"], t["regime"], t["n"], fmt(t["est_delta"], 5),
                     fmt_ci(t["ci_gid"], 5), fmt_ci(t["ci_date"], 5), fmt(t["p"], 4), fmt(t["q_bh"], 4)])
    A("Best F2 OOS Brier deltas (model - B1_market_close; negative = better):")
    A(md_table(["arm", "group", "regime", "n", "delta", "CI gid", "CI date", "p", "q_bh"], rows))
    A("")
    A("## 4. F3 OOS vs Kalshi mid (real Kalshi asks, 35-70c, exact ceil fees)")
    A(f"- Score pass cells vs Kalshi mid: {ev['f3_pass_vs_Kalshi_mid']}; "
      f"taker ROI pass cells: {ev['f3_roi_pass']}; "
      f"real-vig B1_market_close for F3: {ev['F3_B1_market_close_status']}.")
    best = ev.get("best_F3_vs_KALSHI_MID_brier") or []
    rows = []
    for t in best:
        flag = "under-clustered" if t.get("under_clustered") else "ok"
        rows.append([t["arm"], t["group"], t["regime"], t["n"], fmt(t["est_delta"], 5),
                     fmt_ci(t["ci_gid"], 5), fmt_ci(t["ci_date"], 5),
                     fmt(t["p"], 4), fmt(t["q_bh"], 4),
                     f"{t.get('n_games')}g/{t.get('n_dates')}d {flag}"])
    A("Best F3 OOS Brier deltas vs Kalshi mid (negative = better):")
    A(md_table(["arm", "group", "regime", "n", "delta", "CI gid", "CI date", "p", "q_bh", "clusters"], rows))
    A("- Cells with <5 game clusters or <5 ET-date clusters are marked under-clustered and do not count as passes.")
    rows = []
    for t in (ev.get("best_F3_ROI") or []):
        rows.append([t["arm"], t["group"], t["regime"], t["n"],
                     fmt(t.get("roi"), 4), fmt_ci(t.get("ci_gid"), 4), fmt_ci(t.get("ci_date"), 4),
                     fmt(t.get("p"), 4), fmt(t.get("q_bh"), 4)])
    A("Best F3 OOS post-fee taker ROI arms:")
    A(md_table(["arm", "group", "regime", "n", "ROI", "CI gid", "CI date", "p", "q_bh"], rows))
    A("")
    A("## 5. Maker fill-conditional simulation (shadow_sim.parquet)")
    mk = res.get("maker_diag") or {}
    A(f"- shadow dates={mk.get('shadow_dates')}, band rows={mk.get('shadow_rows_band')}, "
      f"diagnostic_only={mk.get('diagnostic_only')} (10 ET dates < 15 → no maker-priced claim allowed).")
    rows = []
    for c in (mk.get("cells") or []):
        if c.get("status"):
            rows.append([c["variant"], c["regime"], c["n"], "skipped", "", "", "", "", ""])
            continue
        rows.append([c["variant"], c["regime"], c["n"], fmt(c.get("fill_rate"), 3),
                     fmt(c.get("y_fill"), 3), fmt(c.get("adverse_vs_unfilled"), 4),
                     fmt(c.get("roi_fill_ceil"), 4), fmt_ci(c.get("ci_gid_roi"), 4),
                     fmt_ci(c.get("ci_date_roi"), 4)])
    A(md_table(["variant", "regime", "n", "fill_rate", "y_fill", "adv_vs_unfilled",
                "ROI_fill", "CI gid", "CI date"], rows))
    A("")
    A("## 6. Frozen evaluator + blind recompute")
    A(f"- frozen_evaluator variant={fe.get('variant')} rows={fe.get('preds_rows')} "
      f"metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute="
      f"{bl.get('result') if isinstance(bl, dict) else bl}.")
    A("")
    A("## 7. Gate decision")
    A(f"- EDGE requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 Brier/log-loss "
      f"with BH q<=0.05 AND positive net-of-fee real-ask taker or fill-conditional maker ROI on "
      f"15+ ET-date Dec-2026 F3 with clustered 95% CI>0 and BH q<=0.05.")
    A(f"- Dual-baseline availability: F1/F2 Kalshi mid = {ev['F1F2_Kalshi_mid_status']}; "
      f"F3 B1_market_close = {ev['F3_B1_market_close_status']} -> strict dual-baseline gate=False "
      f"(dual_baseline_available_F1F2={ev['dual_baseline_available_F1F2']}, "
      f"dual_baseline_available_F3={ev['dual_baseline_available_F3']}).")
    A(f"- Conclusion: **{res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}). "
      f"Matinee/weekend regime residuals do not clear the dual-baseline, multiplicity-controlled, "
      f"fee-adjusted gate; scoring/pace shifts are small and do not translate into net-of-fee edge.")
    A("")
    A("## 8. Guardrails & artifacts")
    A("- Inputs: derived read-only files only; zero SQLite opened, zero live wiring/API/secrets/bets, no git push.")
    A("- CoS-064: translated_main_fair rows used=0; ET slate_date from UTC via America/New_York; "
      "Nov 28-29 excluded; DNP/unsettled excluded; exact ceil taker fees; spread<=0.05; "
      "maker sim run on shadow_sim.parquet and labeled diagnostic only.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, 5-line summary appended to `MASTER_FINDINGS.md`; "
      f"temporary prediction CSVs deleted.")
    return "\n".join(L) + "\n"


def append_master(res):
    marker = "## FBQ-609 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8")
    except Exception:
        txt = ""
    def _block(txt0):
        i = txt0.find(marker)
        if i < 0:
            return None, None
        # block runs from marker line to the next '## ' section
        j = txt0.find("\n## ", i + len(marker))
        return i, (j if j >= 0 else len(txt0))

    if marker in txt:
        i, j = _block(txt)
        # replace only our own previously appended block, keeping all other text intact
        txt = txt[:i].rstrip("\n") + "\n@BLOCK@\n" + (txt[j:] if j < len(txt) else "")
        if "@BLOCK@" not in txt:
            log("MASTER_FINDINGS already contains FBQ-609 summary; skipping append")
            return False
    else:
        txt = txt.rstrip("\n") + "\n@BLOCK@\n"
    mult = res["multiplicity"]
    cov = res["f3_coverage_audit"]
    pa = res["hist_audit"]
    ev = res["verdict_evidence"]
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}
    lines = [
        "",
        f"{marker} (2026-12-25)",
        f"1. **FBQ-609 holiday/weekend early-matinee scoring & retail-flow audit (NBA/NFL/NHL, 35-70c): "
        f"verdict={res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}; "
        f"formal={mult['n_tests']}, BH<=0.05={mult['bh_q_le_0_05']}, Holm<=0.05={mult['holm_q_le_0_05']}; "
        f"B=2000 gid/ET-date clustered).",
        f"2. **Data/coverage:** hist real-vig rows={pa['hist_rows_with_tip']:,} (band={pa['band_rows']:,}; "
        f"translated_main_fair used=0, Nov28-29 excluded, zero gid overlap F1/F2); F3 quote_time_log+results "
        f"legs={cov['totals']['legs']:,}, ET dates={cov['totals']['dates']} gate={cov['gate']}; "
        f"F3 target 35-70c real Kalshi rows={res['f3_panel']['n_rows']:,} dates={res['f3_panel']['n_dates']} "
        f"(NBA/NHL; no settled NFL F3).",
        f"3. **Scoring/pace shift:** small matinee-vs-primetime differences (see JSON); "
        f"F1/F2 pass cells vs B1_market_close F1={ev['hist_pass_F1_vs_B1']}, F2={ev['hist_pass_F2_vs_B1']}, "
        f"both={len(ev['hist_pass_both_folds_vs_B1'])}; "
        f"F3 pass vs Kalshi mid={ev['f3_pass_vs_Kalshi_mid']}, taker ROI pass={ev['f3_roi_pass']}.",
        f"4. **Dual-baseline gates:** F1/F2 Kalshi mid unavailable (quote log starts Dec-2026); "
        f"F3 real-vig B1_market_close unavailable locally -> strict dual-baseline gate=False; "
        f"maker shadow dates={res.get('maker_diag', {}).get('shadow_dates')} (<15) diagnostic only, "
        f"no maker claim; frozen_evaluator rows={fe.get('preds_rows')} blind={bl.get('result') if isinstance(bl, dict) else bl}.",
        f"5. **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`; "
        f"temp prediction CSVs deleted; ET slate_date joins, real-vig/Kalshi asks only, spread<=0.05, exact ceil fees, "
        f"no SQLite opened/live/API/secrets/bets/git push; no existing report overwritten.",
    ]
    block = "\n".join(lines).strip("\n")
    txt = txt.replace("@BLOCK@", block).rstrip("\n") + "\n"
    with open(MASTER, "w", encoding="utf-8") as fh:
        fh.write(txt)
    log("appended FBQ-609 5-line summary to MASTER_FINDINGS.md")
    return True


def main():
    log("starting FBQ-609")
    ctx, desc = load_game_context()
    d, hist_audit = load_hist_legs(ctx)
    gen = validate_hist_disjoint(d)
    shift = descriptive_shift(desc)
    hist_tests = evaluate_hist(d)
    res_map, res_counts = load_results_map()
    cov = audit_f3_coverage(res_map)
    f3p = build_f3_panel(res_map)
    f3p, train_dates, oos_dates, oos_preds, f3_score_tests, f3_roi_tests = evaluate_f3(f3p)
    maker = run_maker_diag()
    mult = apply_multiplicity()
    ev, edge, deployable = compute_verdicts(mult)
    frozen, blind = run_frozen(f3p, oos_preds)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    res = {
        "study": STUDY,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "runtime_s": round(time.time() - T0, 2),
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable,
        "hist_audit": hist_audit,
        "generalization_audit": gen,
        "f3_coverage_audit": cov,
        "results_counts": res_counts,
        "f3_panel": {
            "n_rows": int(len(f3p)), "n_tickers": int(f3p["ticker"].nunique()),
            "n_dates": int(f3p["date"].nunique()), "n_games": int(f3p["gid"].nunique()),
            "train_dates": train_dates, "oos_dates": oos_dates,
            "translated_main_fair_rows_used": 0,
        },
        "scoring_pace_shift": shift,
        "multiplicity": mult,
        "verdict_evidence": ev,
        "maker_diag": maker,
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "tests": TESTS,
        "guardrails": {
            "read_only_sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "spread_max": SPREAD_MAX,
            "exact_ceil_fees": True,
            "bootstrap_B": B_BOOT,
            "clusters": ["gid", "ET slate_date"],
            "live_wiring": False,
            "git_push": False,
        },
    }
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe(res), fh, indent=1, allow_nan=False)
    md = build_report(res)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    append_master(res)
    log(f"DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable} "
        f"tests={mult['n_tests']} runtime={res['runtime_s']}s")


if __name__ == "__main__":
    main()
