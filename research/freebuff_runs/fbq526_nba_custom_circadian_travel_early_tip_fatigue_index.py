#!/usr/bin/env python3
"""FBQ-526: NBA Circadian Jet-Lag, Cross-Country Travel & Early-Tip Fatigue
Index -> 1Q/1H Scoring Drop & Veteran 2H Fade.

Research only. Read-only derived inputs (parquet/pkl/csv/json); no SQLite
writes, no live APIs, no bets, no secrets, no git push. All outputs inside
research/freebuff_runs/.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: F1/F2 use real-vig closing lines / consensus_main
     (translated_main_fair rows used=0). F3 uses real Kalshi asks
     (quote_time_log + forward live files), spread<=0.05, exact ceil taker
     fees, ET slate_date, DNP excluded.
  2. ET slate_date joins everywhere (UTC timestamps converted to
     America/New_York); Nov 28-29 excluded; full 15+ ET-date / 23k+ leg
     Dec-2026 quote_time_log + results.jsonl coverage gate audited.
  3. Maker arms only via maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (diagnostic; 10 dates < 15-date gate).

Outputs:
  fbq526_nba_custom_circadian_travel_early_tip_fatigue_index.json
  fbq526_nba_custom_circadian_travel_early_tip_fatigue_index.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import gc
import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats as sstats

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq526_nba_custom_circadian_travel_early_tip_fatigue_index"
WORK = os.path.join(RUN, "fbq526_work")
os.makedirs(WORK, exist_ok=True)
JSON_PATH = os.path.join(RUN, STEM + ".json")
MD_PATH = os.path.join(RUN, STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")
PRED_PATH = os.path.join(WORK, "fbq526_f3_preds.csv")
FROZEN_EVAL = os.path.join(RUN, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(RUN, "blind_recompute.py")

FBQ472_SCRIPT = os.path.join(RUN, "fbq472_env_nba_fatigue_altitude_second_half_fade_tails.py")
FBQ513_SCRIPT = os.path.join(RUN, "fbq513_fbq472_c1_nba_2h_vs_1h_live_fatigue_altitude_decay.py")
EMBED = os.path.join(RUN, "fbq526_embed")
os.makedirs(EMBED, exist_ok=True)
EMBED_JSON = os.path.join(EMBED, "fbq526_intermediate_summary.json")  # compact only

SEED = 5262026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
EDGE_TH = 0.02
T0 = time.time()


def log(msg):
    print(f"[FBQ-526 {time.time() - T0:7.1f}s] {msg}", flush=True)


class _Dummy:
    pass


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


log("loading reusable FBQ-472 + FBQ-513 helper modules ...")
m472 = load_module("fbq526_m472", FBQ472_SCRIPT)
m513 = load_module("fbq526_m513", FBQ513_SCRIPT)


# ---------------------------------------------------------------------------
# Generic helpers (fixed-seed clustered bootstrap)
# ---------------------------------------------------------------------------
def fmt(x, nd=4, pct=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{v * 100:+.2f}%"
    return f"{v:.{nd}f}"


def fmt_d(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    return f"{v:+.6f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], nd, pct)}, {fmt(ci[1], nd, pct)}]"


def _logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))


def fit_logistic(X, y, C=1.0):
    from sklearn.linear_model import LogisticRegression
    try:
        clf = LogisticRegression(C=C, max_iter=300, solver="lbfgs")
        clf.fit(X, y)
        return clf, True
    except Exception:
        return None, False


def pred_logistic(clf, X):
    if clf is None:
        return np.full(len(X), 0.5, dtype=np.float64)
    return np.clip(clf.predict_proba(X)[:, 1], 1e-6, 1.0 - 1e-6)


def t_fit_residual(resid):
    r = np.asarray(resid, dtype=np.float64)
    r = r[np.isfinite(r)]
    if len(r) < 30:
        return 0.0, 12.0, 8.0
    mu = float(np.mean(r))
    sd = float(np.std(r))
    if not np.isfinite(sd) or sd <= 1e-6:
        sd = 1.0
    best = None
    for df in (3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 25.0):
        ll = float(np.sum(sstats.t.logpdf(r, df, loc=mu, scale=sd)))
        if best is None or ll > best[0]:
            best = (ll, df)
    return mu, sd, float(best[1])


def t_sf(threshold, mu, sigma, df):
    return sstats.t.sf((np.asarray(threshold, dtype=np.float64) - mu) / sigma, df)


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


_BOOT_RNG = {}


def boot_mean(vals, clusters, seed_i, direction="lt0"):
    v = np.asarray(vals, dtype=np.float64)
    ok = np.isfinite(v)
    v = v[ok]
    n = len(v)
    if n == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "p": None, "n_clusters": 0}
    cl = np.asarray(clusters, dtype=object)[ok]
    codes, uniq = pd.factorize(cl.astype(str), sort=False)
    C = len(uniq)
    mean = float(v.mean())
    if C < 2:
        return {"n": n, "mean": mean, "ci95": [None, None], "p": None, "n_clusters": C}
    key = f"m|{seed_i}|{C}"
    if key not in _BOOT_RNG:
        rng = np.random.default_rng(SEED + int(seed_i))
        _BOOT_RNG[key] = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
    idx = _BOOT_RNG[key]
    sum_c = np.bincount(codes, weights=v, minlength=C)
    cnt_c = np.bincount(codes, minlength=C).astype(np.float64)
    num = sum_c[idx].sum(axis=1)
    den = cnt_c[idx].sum(axis=1)
    draws = np.where(den > 0, num / den, 0.0)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1) / (B_BOOT + 1))
    elif direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
    else:
        pl = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
        p = float(min(1.0, 2.0 * min(pl, 1.0 - pl + 1.0 / (B_BOOT + 1))))
    return {"n": n, "mean": mean, "ci95": [float(lo), float(hi)], "p": p, "n_clusters": C}


def boot_ratio(y, cost, clusters, seed_i):
    y = np.asarray(y, dtype=np.float64)
    c = np.asarray(cost, dtype=np.float64)
    ok = np.isfinite(y) & np.isfinite(c)
    y, c = y[ok], c[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    n = len(y)
    if n == 0:
        return {"n": 0, "roi": None, "ci95": [None, None], "p_le0": None, "n_clusters": 0}
    tot_c = float(c.sum())
    roi = float((y.sum() - tot_c) / tot_c) if tot_c > 0 else None
    codes, uniq = pd.factorize(cl.astype(str), sort=False)
    C = len(uniq)
    if C < 2 or tot_c <= 0:
        return {"n": n, "roi": roi, "ci95": [None, None], "p_le0": None, "n_clusters": C}
    key = f"r|{seed_i}|{C}"
    if key not in _BOOT_RNG:
        rng = np.random.default_rng(SEED + 100000 + int(seed_i))
        _BOOT_RNG[key] = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
    idx = _BOOT_RNG[key]
    prof_c = np.bincount(codes, weights=(y - c), minlength=C)
    cost_c = np.bincount(codes, weights=c, minlength=C)
    den = cost_c[idx].sum(axis=1)
    num = prof_c[idx].sum(axis=1)
    draws = np.where(den > 0, num / den, 0.0)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
    return {"n": n, "roi": roi, "ci95": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": C}


def ols_cluster_boot_coef(X, y, clusters, col_idx, expected_sign, seed_i=0):
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1)
    X = X[ok]; y = y[ok]
    cl = np.asarray(clusters, dtype=object)[ok]
    n = len(y)
    if n < 30:
        return {"n": n, "coef": None, "ci95": [None, None], "p": None}
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    coef = float(beta[col_idx])
    codes, uniq = pd.factorize(cl.astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": n, "coef": coef, "ci95": [None, None], "p": None}
    rng = np.random.default_rng(SEED + seed_i)
    idx = rng.integers(0, C, size=(B_BOOT, C), dtype=np.int32)
    p = X.shape[1]
    XtX = np.zeros((C, p, p)); Xty = np.zeros((C, p))
    for c in range(C):
        m = codes == c
        Xc = X[m]; yc = y[m]
        XtX[c] = Xc.T @ Xc
        Xty[c] = Xc.T @ yc
    counts = np.zeros((B_BOOT, C))
    rows = np.repeat(np.arange(B_BOOT), C)
    np.add.at(counts, (rows, idx.ravel()), 1.0)
    XtX_b = np.einsum("bc,cij->bij", counts, XtX, optimize=True)
    Xty_b = counts @ Xty
    XtX_b += 1e-9 * np.eye(p)[None, :, :]
    draws = np.linalg.solve(XtX_b, Xty_b[:, :, None])[:, col_idx, 0]
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if expected_sign < 0:
        pv = float((np.sum(draws >= 0.0) + 1) / (B_BOOT + 1))
    elif expected_sign > 0:
        pv = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
    else:
        pl = float((np.sum(draws <= 0.0) + 1) / (B_BOOT + 1))
        pv = float(min(1.0, 2.0 * min(pl, 1.0 - pl + 1.0 / (B_BOOT + 1))))
    return {"n": n, "coef": coef, "ci95": [float(lo), float(hi)], "p": pv, "n_clusters": C}


FORMAL = []


def add_formal(id_, family, fold, task, feature, metric, cluster, n, val, bootres, extra=None):
    rec = {"id": id_, "family": family, "fold": fold, "task": task, "feature": feature,
           "metric": metric, "cluster": cluster, "n": int(n), "val": val,
           "ci95": None if bootres is None else bootres.get("ci95"),
           "p": None if bootres is None else (bootres.get("p") if "p" in (bootres or {})
                                                else bootres.get("p_le0"))}
    if extra:
        rec.update(extra)
    FORMAL.append(rec)
    return rec


def et_hour_from_utc(s):
    try:
        dt = pd.to_datetime(s, utc=True, errors="coerce")
        if pd.isna(dt):
            return np.nan
        dt = dt.tz_convert("America/New_York")
        return float(dt.hour) + float(dt.minute) / 60.0
    except Exception:
        return np.nan


# ---------------------------------------------------------------------------
# Circadian & travel fatigue index
# ---------------------------------------------------------------------------
NBA = m472.NBA_ARENA


def _team_off(x):
    return NBA.get(x, (np.nan, np.nan, np.nan, np.nan))[2]


def add_circadian_team(t, tip_col="tip_et_hour"):
    """Add FBQ-526 circadian/jet-lag/early-tip/veteran features to a team table."""
    t = t.copy()
    if tip_col not in t.columns:
        t[tip_col] = np.nan
    for c in ["home", "tz_shift", "tz_abs", "three_in_four", "four_in_six", "altitude_visitor",
              "b2b", "rest_days", "travel_miles", "age30_starter_share10", "veteran_team"]:
        if c in t.columns:
            t[c] = pd.to_numeric(t[c], errors="coerce")
        else:
            t[c] = np.nan
    tip_et = pd.to_numeric(t[tip_col], errors="coerce")
    off = t["team"].map(_team_off).astype(float)
    venue = t["team"].where(t["home"] == 1, t["opp"])
    voff = venue.map(_team_off).astype(float)
    body = tip_et + (off + 5.0)
    t["tip_body_clock_hour"] = body
    t["body_clock_shift"] = body - 19.5
    t["early_body_shift_hours"] = np.clip(19.5 - body, 0.0, 10.0)
    t["early_body_clock"] = np.where(tip_et.notna(), (body <= 15.5).astype(float), np.nan)
    t["very_early_body_clock"] = np.where(tip_et.notna(), (body <= 13.5).astype(float), np.nan)
    t["late_body_clock"] = np.where(tip_et.notna(), (body >= 21.5).astype(float), np.nan)
    t["eastward_travel"] = np.clip(t["tz_shift"].fillna(0.0), 0.0, None)
    t["west_early_east"] = np.where(
        tip_et.notna() & (off <= -7) & (t["home"] == 0) & (voff >= -6),
        (tip_et <= 15.5).astype(float), 0.0)
    t["east_tz2"] = np.where(t["tz_shift"].notna(), (t["tz_shift"] >= 2).astype(float), np.nan)
    t["circadian_index"] = (
        t["early_body_shift_hours"].fillna(0.0)
        + 0.75 * t["eastward_travel"]
        + 0.5 * t["three_in_four"].fillna(0.0)
        + 0.5 * t["four_in_six"].fillna(0.0)
        + 1.0 * t["altitude_visitor"].fillna(0.0)
        + 0.5 * t["b2b"].fillna(0.0)
    )
    t["circ_x_3in4"] = t["circadian_index"] * t["three_in_four"].fillna(0.0)
    t["circ_x_alt"] = t["circadian_index"] * t["altitude_visitor"].fillna(0.0)
    t["veteran_x_circadian"] = t["age30_starter_share10"].fillna(0.0) * t["circadian_index"]
    t["veteran_x_early"] = t["veteran_team"].fillna(0.0) * t["early_body_clock"].fillna(0.0)
    t["veteran_x_3in4"] = t["veteran_team"].fillna(0.0) * t["three_in_four"].fillna(0.0)
    t["veteran_x_alt"] = t["veteran_team"].fillna(0.0) * t["altitude_visitor"].fillna(0.0)
    t["early_x_3in4"] = t["early_body_clock"].fillna(0.0) * t["three_in_four"].fillna(0.0)
    return t


def build_age30_prior():
    """Strictly prior-10-game age>=30 starter-minute share per team (from player_features)."""
    pf = pd.read_pickle(os.path.join(ROOT, "data", "nba_factors", "player_features.pkl"))
    need = ["gid", "team", "date", "season", "min", "starter", "dob"]
    pf = pf[[c for c in need if c in pf.columns]].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["team"] = pf["team"].map(m472.norm_team)
    pf["date"] = pd.to_datetime(pf["date"], errors="coerce")
    pf["dob"] = pd.to_datetime(pf["dob"], errors="coerce", utc=True).dt.tz_localize(None)
    pf["min"] = pd.to_numeric(pf["min"], errors="coerce")
    pf["age"] = (pf["date"] - pf["dob"]).dt.days / 365.25
    pf["starter"] = pd.to_numeric(pf["starter"], errors="coerce").fillna(0)
    st = pf[(pf["starter"] == 1) & pf["min"].notna() & (pf["min"] > 0)].copy()
    st["age30"] = (st["age"] >= 30).astype(float)
    st["s30_min"] = st["min"] * st["age30"]
    g = st.groupby(["gid", "team", "season"], as_index=False).agg(
        st_min=("min", "sum"), s30_min=("s30_min", "sum"),
        n_starters_age30=("age30", "sum"), n_starters=("starter", "sum"),
        date=("date", "first"))
    g["age30_share_cur"] = np.where(g["st_min"] > 0, g["s30_min"] / g["st_min"], np.nan)
    g = g.sort_values(["team", "season", "date", "gid"]).reset_index(drop=True)
    g["age30_starter_share10"] = (g.groupby(["team", "season"], sort=False)["age30_share_cur"]
                                  .transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean()))
    g["veteran_team"] = np.where(g["age30_starter_share10"].notna(),
                                 (g["age30_starter_share10"] >= 0.30).astype(float), np.nan)
    log(f"age30 prior rows={len(g):,}; share10 mean={fmt(g['age30_starter_share10'].mean(),3)} "
        f"cov={fmt(g['age30_starter_share10'].notna().mean(),3)}")
    return g[["gid", "team", "age30_starter_share10", "veteran_team", "age30_share_cur",
              "n_starters_age30"]].copy()


# ---------------------------------------------------------------------------
# Coverage audit + data
# ---------------------------------------------------------------------------
def audit_coverage():
    cov = m513.audit_coverage()
    return cov


def load_tip_map():
    """ESPN gid -> ET tip hour from quote_time_log game_start_utc (NBA all series)."""
    import duckdb
    con = duckdb.connect()
    q = """
    SELECT game_id, min(game_start_utc) AS gsu
    FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
    WHERE sport='NBA' AND game_start_utc >= '2026-11-01' AND game_start_utc < '2027-01-05'
    GROUP BY 1
    """
    df = con.sql(q).df()
    con.close()
    df["gid"] = df["game_id"].astype(str)
    df["tip_et_hour_q"] = df["gsu"].map(et_hour_from_utc)
    return df[["gid", "tip_et_hour_q"]].drop_duplicates("gid")


# ---------------------------------------------------------------------------
# Historical game panel
# ---------------------------------------------------------------------------
def build_hist_game_panel(espn, team_hist, halves25, q1_team):
    th = team_hist.copy()
    th["gid"] = th["gid"].astype(str)
    keep = ["b2b", "three_in_four", "four_in_six", "rest_days", "travel_miles", "tz_shift", "tz_abs",
            "altitude_visitor", "east_tz2", "tip_et_hour", "tip_body_clock_hour", "body_clock_shift",
            "early_body_clock", "very_early_body_clock", "late_body_clock", "west_early_east",
            "circadian_index", "circ_x_3in4", "circ_x_alt", "early_x_3in4",
            "age30_starter_share10", "veteran_team", "veteran_x_circadian", "veteran_x_early",
            "veteran_x_3in4", "veteran_x_alt",
            "t_q4_fade10", "t_q4_fade_trend", "t_3p_trend", "t_starter_trunc", "t_pace10", "t_bench_share10"]
    keep = [c for c in keep if c in th.columns]
    hr = th[th["home"] == 1][["gid"] + keep].drop_duplicates("gid").copy()
    ar = th[th["home"] == 0][["gid"] + keep].drop_duplicates("gid").copy()
    hr.columns = ["gid"] + ["home_" + c for c in keep]
    ar.columns = ["gid"] + ["away_" + c for c in keep]
    g = espn.merge(hr, on="gid", how="left").merge(ar, on="gid", how="left")
    g["away_fatigue_stack"] = (g["away_three_in_four"].fillna(0) + g["away_altitude_visitor"].fillna(0)
                               + g["away_east_tz2"].fillna(0) + g["away_b2b"].fillna(0))
    g["home_fatigue_stack"] = (g["home_three_in_four"].fillna(0) + g["home_altitude_visitor"].fillna(0)
                               + g["home_east_tz2"].fillna(0) + g["home_b2b"].fillna(0))
    g["away_two_plus_fatigue"] = (g["away_fatigue_stack"] >= 2).astype(float)
    g["away_stack_travel3"] = g["away_three_in_four"].fillna(0) * g["away_east_tz2"].fillna(0)
    g["away_stack_alt30"] = g["away_altitude_visitor"].fillna(0)
    g["rest_adv"] = g["home_rest_days"] - g["away_rest_days"]
    g["away_alt_x_q4_fade"] = g["away_altitude_visitor"].fillna(0) * g["away_t_q4_fade10"].fillna(0)
    g["away_east2_x_q4_fade"] = g["away_east_tz2"].fillna(0) * g["away_t_q4_fade10"].fillna(0)
    g["away_three_in4_x_starter_trunc"] = g["away_three_in_four"].fillna(0) * g["away_t_starter_trunc"].fillna(0)
    g["away_fatigue_x_3p_trend"] = g["away_fatigue_stack"] * g["away_t_3p_trend"].fillna(0)
    g["circ_diff"] = g["away_circadian_index"] - g["home_circadian_index"]
    g["total_circadian_index"] = g["away_circadian_index"] + g["home_circadian_index"]
    g["away_travel_x_3in4"] = g["away_travel_miles"].fillna(0) * g["away_three_in_four"].fillna(0)
    # Q1 outcomes (validated against 2025-26 linescores r=0.99998)
    g["gid"] = g["gid"].astype(str)
    q1 = q1_team.rename(columns={"game_id": "gid"})
    if len(q1):
        q1 = q1.drop_duplicates("gid")
        g = g.merge(q1[["gid", "q1_total", "q1_margin"]], on="gid", how="left")
    else:
        g["q1_total"] = np.nan; g["q1_margin"] = np.nan
    # 1H game-level outcomes (2025-26 only)
    if halves25 is not None and len(halves25):
        hv = halves25.copy()
        hv["gid"] = hv["gid"].astype(str)
        hh = hv[hv["home"] == 1].drop_duplicates("gid")
        h1 = hh.assign(h1_total=hh["h1_for"] + hh["h1_opp"],
                       h1_margin=hh["h1_for"] - hh["h1_opp"],
                       h2_total=hh["h2_for"] + hh["h2_opp"],
                       h2_margin=hh["h2_for"] - hh["h2_opp"])
        g = g.merge(h1[["gid", "h1_total", "h1_margin", "h2_total", "h2_margin"]], on="gid", how="left")
    else:
        for c in ("h1_total", "h1_margin", "h2_total", "h2_margin"):
            g[c] = np.nan
    g["home_spread"] = pd.to_numeric(g["home_spread"], errors="coerce")
    g["total"] = pd.to_numeric(g["total"], errors="coerce")
    return g


def load_q1_team():
    q1 = pd.read_pickle(os.path.join(ROOT, "data", "nba_1q", "player_q1.pkl"))
    q1["date"] = q1["date"].astype(str)
    q1["valid_game"] = q1["valid_game"].astype(bool)
    tq = q1[q1["valid_game"]].groupby(["game_id", "team", "home"])["points"].sum().reset_index()
    tq["game_id"] = tq["game_id"].astype(str)
    rows = []
    for gid, g in tq.groupby("game_id"):
        if len(g) != 2:
            continue
        h = g[g["home"] == 1]
        a = g[g["home"] == 0]
        if len(h) != 1 or len(a) != 1:
            continue
        rows.append({"gid": gid, "q1_total": float(h["points"].iloc[0] + a["points"].iloc[0]),
                     "q1_margin": float(h["points"].iloc[0] - a["points"].iloc[0])})
    out = pd.DataFrame(rows)
    log(f"Q1 team outcomes: games={len(out):,}, mean_total={fmt(out['q1_total'].mean(),2)}")
    return out


HIST_FEATURES = [
    # FBQ-526 circadian / travel / early-tip core
    "away_tip_body_clock_hour", "away_body_clock_shift", "away_early_body_clock",
    "away_very_early_body_clock", "away_late_body_clock", "away_west_early_east",
    "away_circadian_index", "away_circ_x_3in4", "away_circ_x_alt", "away_early_x_3in4",
    "away_age30_starter_share10", "away_veteran_team", "away_veteran_x_circadian",
    "away_veteran_x_early", "away_veteran_x_3in4", "away_veteran_x_alt",
    "away_travel_x_3in4", "home_early_body_clock", "home_west_early_east", "home_circadian_index",
    "circ_diff", "total_circadian_index",
    # legacy schedule / density / altitude
    "away_b2b", "away_three_in_four", "away_four_in_six", "away_rest_days", "away_travel_miles",
    "away_tz_shift", "away_tz_abs", "away_altitude_visitor", "away_east_tz2",
    "away_fatigue_stack", "away_two_plus_fatigue", "away_stack_travel3", "away_stack_alt30",
    "home_b2b", "home_three_in_four", "home_fatigue_stack", "rest_adv",
    # historical PBP rolling fade
    "away_t_q4_fade10", "away_t_q4_fade_trend", "away_t_3p_trend", "away_t_starter_trunc",
    "away_t_pace10", "away_t_bench_share10", "home_t_q4_fade10", "home_t_3p_trend",
    "away_alt_x_q4_fade", "away_east2_x_q4_fade", "away_three_in4_x_starter_trunc",
]

TASKS = {
    "q1_total": {"y": "q1_total", "base": "total", "scale": True,
                 "offsets": [-4.0, -2.0, 0.0, 2.0, 4.0], "mode": "total_anchor"},
    "total": {"y": "final_total", "base": "total", "scale": False,
              "offsets": [-6.0, -3.0, 0.0, 3.0, 6.0], "mode": "total_anchor"},
    "spread": {"y": "final_margin", "base": "home_spread", "scale": False,
               "offsets": [-6.0, -3.0, 0.0, 3.0, 6.0], "mode": "spread_anchor"},
    "h1_total": {"y": "h1_total", "base": "total", "scale": True,
                 "offsets": [-5.0, -2.5, 0.0, 2.5, 5.0], "mode": "total_anchor"},
}


def eval_hist_alt_var(hist_g, fk, train_mask, test_mask, task, feats, seed_base, chain="F1/F2"):
    spec = TASKS[task]
    ycol, bcol = spec["y"], spec["base"]
    res = {}
    tr0 = hist_g[train_mask].copy()
    te0 = hist_g[test_mask].copy()
    tr0 = tr0[pd.to_numeric(tr0[ycol], errors="coerce").notna() & pd.to_numeric(tr0[bcol], errors="coerce").notna()]
    te0 = te0[pd.to_numeric(te0[ycol], errors="coerce").notna() & pd.to_numeric(te0[bcol], errors="coerce").notna()]
    if len(tr0) < 100 or len(te0) < 100:
        log(f"hist task={task} fold={fk}: too few games train={len(tr0)} test={len(te0)}")
        return None
    if spec["mode"] == "spread_anchor":
        base_tr = -pd.to_numeric(tr0[bcol], errors="coerce").to_numpy(float)
        base_te = -pd.to_numeric(te0[bcol], errors="coerce").to_numpy(float)
    else:
        base_tr = pd.to_numeric(tr0[bcol], errors="coerce").to_numpy(float)
        base_te = pd.to_numeric(te0[bcol], errors="coerce").to_numpy(float)
    y_tr_full = pd.to_numeric(tr0[ycol], errors="coerce").to_numpy(float)
    y_te_full = pd.to_numeric(te0[ycol], errors="coerce").to_numpy(float)
    ratio = float(np.sum(y_tr_full) / np.sum(base_tr)) if spec["scale"] else 1.0
    anchor_tr = base_tr * ratio
    anchor_te = base_te * ratio
    mu_r, sd_r, df_t = t_fit_residual(y_tr_full - anchor_tr)

    def make_rows(zdf, yv, anchor):
        out = []
        for off in spec["offsets"]:
            thr = anchor + off
            yv2 = (yv > thr).astype(float)
            push = np.abs(yv - thr) < 1e-9
            p_mkt = np.clip(t_sf(thr - anchor, mu_r, sd_r, df_t), 1e-6, 1.0 - 1e-6)
            z = zdf.copy()
            z["threshold"] = thr
            z["y"] = yv2
            z["push"] = push
            z["p_market"] = p_mkt
            z["offset"] = off
            out.append(z[~push])
        o = pd.concat(out, ignore_index=True)
        return o

    tr = make_rows(tr0, y_tr_full, anchor_tr)
    te = make_rows(te0, y_te_full, anchor_te)
    ztr = _logit(tr["p_market"].to_numpy(float)).reshape(-1, 1)
    zte = _logit(te["p_market"].to_numpy(float)).reshape(-1, 1)
    clf_b, ok_b = fit_logistic(ztr, tr["y"].to_numpy(int))
    p_base = pred_logistic(clf_b, zte)
    yte = te["y"].to_numpy(float)

    def losses(p):
        p = np.clip(p, 1e-6, 1.0 - 1e-6)
        return (p - yte) ** 2, -(yte * np.log(p) + (1 - yte) * np.log(1 - p))

    br_b, ll_b = losses(p_base)
    res[fk] = {"n_train": int(len(tr0)), "n_train_rows": int(len(tr)),
               "n_test": int(len(te0)), "n_test_rows": int(len(te)),
               "n_test_games": int(te0["gid"].nunique()), "n_test_dates": int(te0["date"].nunique()),
               "brier_base": float(br_b.mean()), "logloss_base": float(ll_b.mean()),
               "anchor_ratio": ratio, "b1_mu_resid": mu_r, "b1_sigma": sd_r, "b1_df": df_t}
    gids = te["gid"].astype(str).to_numpy()
    dates = te["date"].astype(str).to_numpy()
    uni = {}
    for j, f in enumerate(feats):
        if f not in tr.columns or f not in te.columns:
            continue
        x_tr = pd.to_numeric(tr[f], errors="coerce")
        x_te = pd.to_numeric(te[f], errors="coerce")
        mu = float(np.nanmean(x_tr)); sd = float(np.nanstd(x_tr))
        if not np.isfinite(sd) or sd <= 1e-9:
            continue
        A = np.where(np.isfinite(x_tr), (x_tr.to_numpy(float) - mu) / sd, 0.0).reshape(-1, 1)
        Bz = np.where(np.isfinite(x_te), (x_te.to_numpy(float) - mu) / sd, 0.0).reshape(-1, 1)
        Xtr = np.column_stack([ztr, A]); Xte = np.column_stack([zte, Bz])
        clf, ok = fit_logistic(Xtr, tr["y"].to_numpy(int))
        if not ok:
            continue
        p_mod = pred_logistic(clf, Xte)
        br_m, ll_m = losses(p_mod)
        dbr = br_m - br_b; dll = ll_m - ll_b
        rec = {"feature": f, "n": int(len(te)), "n_games": int(te["gid"].nunique()),
               "brier_model": float(br_m.mean()), "logloss_model": float(ll_m.mean()),
               "delta_brier": float(dbr.mean()), "delta_logloss": float(dll.mean()),
               "coef": float(clf.coef_[0, 1]) if clf is not None else None}
        for metric, arr in (("delta_brier", dbr), ("delta_logloss", dll)):
            rg = boot_mean(arr, gids, seed_base + j * 20 + 1, direction="lt0")
            rd = boot_mean(arr, dates, seed_base + j * 20 + 2, direction="lt0")
            rec[f"{metric}_gid"] = rg; rec[f"{metric}_date"] = rd
            add_formal(f"{chain}|{fk}|{task}|{f}|{metric}|gid", "hist", fk, task, f, metric, "gid",
                       len(te), float(arr.mean()), rg, {"coef": rec["coef"], "n_games": rec["n_games"]})
            add_formal(f"{chain}|{fk}|{task}|{f}|{metric}|date", "hist", fk, task, f, metric, "date",
                       len(te), float(arr.mean()), rd, {"coef": rec["coef"], "n_games": rec["n_games"]})
        uni[f] = rec
    order = sorted(uni.items(), key=lambda kv: (kv[1]["delta_brier"] if math.isfinite(kv[1]["delta_brier"]) else 1e9))
    res[fk]["top"] = [{"feature": f, **{k: v[k] for k in ["n", "delta_brier", "delta_logloss", "coef"]}}
                      for f, v in order[:10]]
    res[fk]["all_features"] = uni
    log(f"hist {chain} fold={fk} task={task}: train_g={len(tr0)} test_g={len(te0)} "
        f"base_brier={fmt(br_b.mean())} best={order[0][0] if order else 'NA'} "
        f"dBrier={fmt_d(order[0][1]['delta_brier']) if order else 'NA'}")
    return res


# ---------------------------------------------------------------------------
# Mechanism regressions
# ---------------------------------------------------------------------------
MECH_FEATS_2H = [
    ("circadian_index", -1), ("early_body_clock", -1), ("very_early_body_clock", -1),
    ("west_early_east", -1), ("tip_body_clock_hour", 1), ("body_clock_shift", 1),
    ("three_in_four", -1), ("four_in_six", -1), ("altitude_visitor", -1),
    ("age30_starter_share10", -1), ("veteran_team", -1), ("veteran_x_circadian", -1),
    ("veteran_x_early", -1), ("late_body_clock", 1),
]
MECH_OUTCOMES_2H = ["fade_total", "fade_margin", "fade_for"]


def run_mechanism_2h(tp25):
    out = {"n_games": int(tp25["gid"].nunique()), "cells": [], "top": []}
    d = tp25.copy()
    for c in ["h1_total", "h1_pace", "home", "fade_total", "fade_margin", "fade_for"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d["home"] = d["home"].fillna(0)
    for oc in MECH_OUTCOMES_2H:
        if oc not in d.columns:
            continue
        for f, sign in MECH_FEATS_2H:
            if f not in d.columns:
                continue
            cols = ["gid", "h1_total", "h1_pace", "home", f]
            sub = d[cols + [oc]].replace([np.inf, -np.inf], np.nan).dropna()
            if len(sub) < 100:
                continue
            X = np.column_stack([
                np.ones(len(sub)),
                pd.to_numeric(sub["h1_total"], errors="coerce").fillna(0).to_numpy(float),
                pd.to_numeric(sub["h1_pace"], errors="coerce").fillna(0).to_numpy(float),
                pd.to_numeric(sub["home"], errors="coerce").fillna(0).to_numpy(float),
                pd.to_numeric(sub[f], errors="coerce").to_numpy(float),
            ])
            yv = pd.to_numeric(sub[oc], errors="coerce").to_numpy(float)
            r = ols_cluster_boot_coef(X, yv, sub["gid"].astype(str).to_numpy(), 4, sign,
                                      seed_i=400 + len(out["cells"]))
            rec = {"outcome": oc, "feature": f, **r}
            out["cells"].append(rec)
            add_formal(f"MECH2H|{oc}|{f}|gid", "mech2h", "2025-26", oc, f, "coef", "gid",
                       r["n"], r["coef"], r, {"expected_sign": sign})
    cells = sorted(out["cells"], key=lambda x: (x["p"] if x["p"] is not None else 9.0))
    out["top"] = cells[:15]
    out["n_neg_sig"] = int(sum(1 for c in cells if c["coef"] is not None and c["coef"] < 0
                               and c["ci95"][1] is not None and c["ci95"][1] < 0))
    out["n_cells"] = len(cells)
    log(f"mechanism 2H: cells={len(cells)} neg_sig={out['n_neg_sig']}")
    return out


MECH_FEATS_Q1 = ["away_circadian_index", "away_early_body_clock", "away_very_early_body_clock",
                 "away_west_early_east", "away_tip_body_clock_hour", "away_three_in_four",
                 "away_four_in_six", "away_altitude_visitor", "away_age30_starter_share10",
                 "away_veteran_team", "away_veteran_x_circadian", "away_veteran_x_early", "circ_diff"]


def run_mechanism_q1(hist_g):
    out = {"cells": [], "top": []}
    d = hist_g[hist_g["q1_total"].notna() & hist_g["total"].notna()].copy()
    for oc, ctrl in (("q1_total", "total"), ("q1_margin", "home_spread")):
        for f in MECH_FEATS_Q1:
            if f not in d.columns:
                continue
            cols = ["gid", ctrl, f]
            sub = d[cols + [oc]].replace([np.inf, -np.inf], np.nan).dropna()
            if len(sub) < 100:
                continue
            X = np.column_stack([
                np.ones(len(sub)),
                pd.to_numeric(sub[ctrl], errors="coerce").to_numpy(float),
                pd.to_numeric(sub[f], errors="coerce").to_numpy(float),
            ])
            yv = pd.to_numeric(sub[oc], errors="coerce").to_numpy(float)
            r = ols_cluster_boot_coef(X, yv, sub["gid"].astype(str).to_numpy(), 2, -1,
                                      seed_i=800 + len(out["cells"]))
            rec = {"outcome": oc, "feature": f, **r}
            out["cells"].append(rec)
            add_formal(f"MECHQ1|{oc}|{f}|gid", "mechq1", "2024-26", oc, f, "coef", "gid",
                       r["n"], r["coef"], r, {"expected_sign": -1})
    cells = sorted(out["cells"], key=lambda x: (x["p"] if x["p"] is not None else 9.0))
    out["top"] = cells[:15]
    out["n_cells"] = len(cells)
    out["n_neg_sig"] = int(sum(1 for c in cells if c["coef"] is not None and c["coef"] < 0
                               and c["ci95"][1] is not None and c["ci95"][1] < 0))
    log(f"mechanism Q1: cells={len(cells)} neg_sig={out['n_neg_sig']}")
    return out


# ---------------------------------------------------------------------------
# Historical player-prop (veteran 2H fade) panel: real-vig consensus_main
# ---------------------------------------------------------------------------
PROP_FEATS = ["age30_starter", "early_body_clock", "very_early_body_clock", "west_early_east",
              "tip_body_clock_hour", "body_clock_shift", "circadian_index", "three_in_four",
              "four_in_six", "altitude_visitor", "veteran_x_early", "veteran_x_3in4",
              "veteran_x_alt", "veteran_x_circadian", "late_body_clock"]


def eval_hist_props(hp):
    res = {}
    feats = [f for f in PROP_FEATS if f in hp.columns]
    folds = {"F1": {"train": ["2023-24"], "test": ["2024-25"]},
             "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]}}
    for fk, spec in folds.items():
        tr = hp[hp["season"].isin(spec["train"])].copy()
        te = hp[hp["season"].isin(spec["test"])].copy()
        tr = tr[pd.to_numeric(tr["fair"], errors="coerce").between(0.005, 0.995)
                & tr["y"].notna() & tr["date"].notna()]
        te = te[pd.to_numeric(te["fair"], errors="coerce").between(0.005, 0.995)
                & te["y"].notna() & te["date"].notna()]
        if len(tr) < 100 or len(te) < 100:
            continue
        ztr = _logit(tr["fair"].to_numpy(float)).reshape(-1, 1)
        zte = _logit(te["fair"].to_numpy(float)).reshape(-1, 1)
        clf_b, ok_b = fit_logistic(ztr, tr["y"].to_numpy(int))
        p_base = pred_logistic(clf_b, zte)
        yte = te["y"].to_numpy(float)

        def losses(p):
            p = np.clip(p, 1e-6, 1.0 - 1e-6)
            return (p - yte) ** 2, -(yte * np.log(p) + (1 - yte) * np.log(1 - p))

        br_b, ll_b = losses(p_base)
        res[fk] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                   "n_test_games": int(te["gid"].nunique()), "n_test_dates": int(te["date"].nunique()),
                   "brier_base": float(br_b.mean()), "logloss_base": float(ll_b.mean())}
        gids = te["gid"].astype(str).to_numpy()
        dates = te["date"].astype(str).to_numpy()
        uni = {}
        for j, f in enumerate(feats):
            x_tr = pd.to_numeric(tr[f], errors="coerce")
            x_te = pd.to_numeric(te[f], errors="coerce")
            mu = float(np.nanmean(x_tr)); sd = float(np.nanstd(x_tr))
            if not np.isfinite(sd) or sd <= 1e-9:
                continue
            A = np.where(np.isfinite(x_tr), (x_tr.to_numpy(float) - mu) / sd, 0.0).reshape(-1, 1)
            Bz = np.where(np.isfinite(x_te), (x_te.to_numpy(float) - mu) / sd, 0.0).reshape(-1, 1)
            clf, ok = fit_logistic(np.column_stack([ztr, A]), tr["y"].to_numpy(int))
            if not ok:
                continue
            p_mod = pred_logistic(clf, np.column_stack([zte, Bz]))
            br_m, ll_m = losses(p_mod)
            dbr = br_m - br_b; dll = ll_m - ll_b
            rec = {"feature": f, "n": int(len(te)), "delta_brier": float(dbr.mean()),
                   "delta_logloss": float(dll.mean()), "coef": float(clf.coef_[0, 1])}
            for metric, arr in (("delta_brier", dbr), ("delta_logloss", dll)):
                rg = boot_mean(arr, gids, 20000 + j * 20 + 1, direction="lt0")
                rd = boot_mean(arr, dates, 20000 + j * 20 + 2, direction="lt0")
                rec[f"{metric}_gid"] = rg; rec[f"{metric}_date"] = rd
                add_formal(f"HISTPROP|{fk}|{f}|{metric}|gid", "hist_prop", fk, "props", f, metric, "gid",
                           len(te), float(arr.mean()), rg, {"coef": rec["coef"]})
                add_formal(f"HISTPROP|{fk}|{f}|{metric}|date", "hist_prop", fk, "props", f, metric, "date",
                           len(te), float(arr.mean()), rd, {"coef": rec["coef"]})
            uni[f] = rec
        order = sorted(uni.items(), key=lambda kv: kv[1]["delta_brier"])
        res[fk]["top"] = [{"feature": f, **{k: v[k] for k in ["n", "delta_brier", "delta_logloss", "coef"]}}
                          for f, v in order[:8]]
        res[fk]["all_features"] = uni
        log(f"hist props fold={fk}: test_rows={len(te)} base_brier={fmt(br_b.mean())} "
            f"best={order[0][0] if order else 'NA'} dBrier={fmt_d(order[0][1]['delta_brier']) if order else 'NA'}")
    return res


def hist_prop_roi_arms(hp):
    out = []
    d = hp.copy()
    d["cost"] = pd.to_numeric(d["ask"], errors="coerce") + fee_taker_ceil(pd.to_numeric(d["ask"], errors="coerce").fillna(0).to_numpy(float))
    d["under"] = (pd.to_numeric(d["side_yes"], errors="coerce").fillna(1) == 0).astype(int)
    d["vet"] = pd.to_numeric(d["age30_starter"], errors="coerce").fillna(0) >= 1
    defs = {
        "vet_starter_under_all": (d["under"] == 1) & d["vet"],
        "vet_starter_under_early_body": (d["under"] == 1) & d["vet"] & (pd.to_numeric(d.get("early_body_clock"), errors="coerce").fillna(0) == 1),
        "vet_starter_under_3in4": (d["under"] == 1) & d["vet"] & (pd.to_numeric(d.get("three_in_four"), errors="coerce").fillna(0) == 1),
        "vet_starter_under_altitude": (d["under"] == 1) & d["vet"] & (pd.to_numeric(d.get("altitude_visitor"), errors="coerce").fillna(0) == 1),
        "vet_starter_under_fatigue_stack>=1": (d["under"] == 1) & d["vet"] & (pd.to_numeric(d.get("three_in_four"), errors="coerce").fillna(0) + pd.to_numeric(d.get("altitude_visitor"), errors="coerce").fillna(0) >= 1),
        "under_all": (d["under"] == 1),
    }
    for name, mask in defs.items():
        z = d[mask.fillna(False)].dropna(subset=["y", "cost"])
        if len(z) < 20:
            continue
        rg = boot_ratio(z["y"].to_numpy(float), z["cost"].to_numpy(float),
                        z["gid"].astype(str).to_numpy(), 31000 + len(out) * 7)
        rd = boot_ratio(z["y"].to_numpy(float), z["cost"].to_numpy(float),
                        z["date"].astype(str).to_numpy(), 31001 + len(out) * 7)
        out.append({"arm": name, "n": int(len(z)), "n_games": int(z["gid"].nunique()),
                    "n_dates": int(z["date"].nunique()), "hit_rate": float(z["y"].mean()),
                    "mean_ask": float(pd.to_numeric(z["ask"], errors="coerce").mean()),
                    "roi": rg.get("roi"), "ci_gid": rg.get("ci95"), "ci_date": rd.get("ci95")})
    return out


# ---------------------------------------------------------------------------
# F3 real-ask quote loader (quote_time_log; ET dates; spread<=0.05)
# ---------------------------------------------------------------------------
def load_quotes(series_list, start_utc="2026-12-01", end_utc="2027-01-02"):
    import duckdb
    con = duckdb.connect()
    ser_sql = ",".join([f"'{s}'" for s in series_list])
    q = f"""
    SELECT ticker, series, game_id, event_ticker, game_key, game_start_utc, game_date_pt,
           minutes_to_tip, player, team, line, side, bid, ask, ask_valid, volume
    FROM read_parquet('{os.path.join(ROOT, 'research/model_continuous/quote_time_log/log/*.parquet')}', union_by_name=true)
    WHERE series IN ({ser_sql}) AND pregame = true AND minutes_to_tip >= 5
      AND game_start_utc >= '{start_utc}' AND game_start_utc < '{end_utc}'
      AND bid >= 0.01 AND bid <= 0.99 AND ask >= 0.01 AND ask <= 0.99
      AND (ask - bid) >= -1e-9 AND (ask - bid) <= 0.05 AND ask_valid = true
    """
    df = con.sql(q).df()
    con.close()
    for c in ["minutes_to_tip", "line", "bid", "ask", "volume"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("minutes_to_tip").drop_duplicates(["ticker", "side"], keep="first").reset_index(drop=True)
    gs = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce")
    et_date = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    fallback = df["game_date_pt"].astype(str).str[:10]
    df["date"] = et_date.where(et_date.notna() & (et_date != "None"), fallback)
    df = df[~df["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    df = df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-31")].copy()
    df["side_l"] = df["side"].astype(str).str.lower()
    df["gid"] = df["game_id"].astype(str)
    df["mid"] = np.clip((df["ask"] + df["bid"]) / 2.0, 0.005, 0.995)
    df["tip_et_hour_q"] = df["game_start_utc"].map(et_hour_from_utc)
    return df


def build_f3_team_features(team_f3, box_t_26, box_p_26, bio, tip_map):
    """F3 team-level circadian features (Dec-2026), age30 from box starters."""
    tf = team_f3.copy()
    tf["gid"] = tf["gid"].astype(str)
    tf = tf.merge(tip_map, on="gid", how="left")
    if "tip_et_hour" not in tf.columns:
        tf["tip_et_hour"] = np.nan
    tf["tip_et_hour"] = pd.to_numeric(tf["tip_et_hour"], errors="coerce").fillna(tf["tip_et_hour_q"])
    # age30 starters from union box
    try:
        b = box_p_26.copy()
        b["pid"] = b["pid"].astype(str)
        b = b.merge(bio[["pid", "dob_bio"]], on="pid", how="left")
        dob = pd.to_datetime(b["dob_bio"], errors="coerce")
        gd = pd.to_datetime(b["date"], errors="coerce")
        b["age"] = (gd - dob).dt.days / 365.25
        st = b[b["starter"] == 1].copy()
        st["is30"] = (st["age"] >= 30).astype(float)
        t30 = st.groupby(["gid", "team"], as_index=False).agg(
            team_n_age30_starters=("is30", "sum"), team_n_starters=("starter", "sum"))
        t30["gid"] = t30["gid"].astype(str)
        t30["team"] = t30["team"].map(m472.norm_team)
        tf["gid"] = tf["gid"].astype(str)
        tf["team"] = tf["team"].map(m472.norm_team)
        tf["opp"] = tf["opp"].map(m472.norm_team)
        tf = tf.merge(t30, on=["gid", "team"], how="left")
    except Exception as e:
        log(f"F3 age30 box merge error: {e}")
        tf["team_n_age30_starters"] = np.nan
        tf["team_n_starters"] = np.nan
    tf["age30_share_cur_f3"] = np.where(pd.to_numeric(tf["team_n_starters"], errors="coerce") > 0,
                                        pd.to_numeric(tf["team_n_age30_starters"], errors="coerce") /
                                        pd.to_numeric(tf["team_n_starters"], errors="coerce"), np.nan)
    tf["age30_starter_share10"] = tf["age30_share_cur_f3"]
    tf["veteran_team"] = np.where(tf["age30_starter_share10"].notna(),
                                  (tf["age30_starter_share10"] >= 0.30).astype(float), np.nan)
    tf = add_circadian_team(tf)
    return tf


def f3_team_pair(tf):
    """Return gid-level home/away circadian feature frame."""
    cols = ["three_in_four", "four_in_six", "b2b", "rest_days", "travel_miles", "tz_shift", "tz_abs",
            "altitude_visitor", "east_tz2", "tip_et_hour", "tip_body_clock_hour", "body_clock_shift",
            "early_body_clock", "very_early_body_clock", "late_body_clock", "west_early_east",
            "circadian_index", "age30_starter_share10", "veteran_team", "veteran_x_circadian",
            "veteran_x_early", "t_q4_fade10", "t_3p_trend", "t_starter_trunc", "team_n_age30_starters"]
    cols = [c for c in cols if c in tf.columns]
    h = tf[tf["home"] == 1][["gid"] + cols].drop_duplicates("gid").copy()
    a = tf[tf["home"] == 0][["gid"] + cols].drop_duplicates("gid").copy()
    h.columns = ["gid"] + ["home_" + c for c in cols]
    a.columns = ["gid"] + ["away_" + c for c in cols]
    out = h.merge(a, on="gid", how="outer")
    out["circ_diff"] = out.get("away_circadian_index", np.nan) - out.get("home_circadian_index", np.nan)
    out["total_circadian_index"] = out.get("away_circadian_index", 0).fillna(0) + out.get("home_circadian_index", 0).fillna(0)
    out["away_fatigue_stack"] = (out.get("away_three_in_four", 0).fillna(0) + out.get("away_altitude_visitor", 0).fillna(0)
                                 + out.get("away_east_tz2", 0).fillna(0) + out.get("away_b2b", 0).fillna(0))
    out["home_fatigue_stack"] = (out.get("home_three_in_four", 0).fillna(0) + out.get("home_altitude_visitor", 0).fillna(0)
                                 + out.get("home_east_tz2", 0).fillna(0) + out.get("home_b2b", 0).fillna(0))
    out["away_fatigue_stack_count"] = out["away_fatigue_stack"]
    return out


# ---------------------------------------------------------------------------
# F3 pregame TOTAL / SPREAD real-ask panels
# ---------------------------------------------------------------------------
def _outcome_maps(box_t):
    bt = box_t.copy()
    bt["gid"] = bt["gid"].astype(str)
    bt["team"] = bt["team"].map(m472.norm_team)
    bt["pts"] = pd.to_numeric(bt["pts"], errors="coerce")
    out = {}
    for gid, g in bt.groupby("gid"):
        if len(g) != 2:
            continue
        rows = list(g.itertuples(index=False))
        pts = {m472.norm_team(r.team): float(r.pts) for r in rows if np.isfinite(r.pts)}
        if len(pts) != 2:
            continue
        teams = list(pts.keys())
        home = None
        for r in rows:
            if int(getattr(r, "home", 0) or 0) == 1:
                home = m472.norm_team(r.team)
        if home is None:
            home = teams[1]
        away = [t for t in teams if t != home][0]
        out[gid] = {"total": pts[home] + pts[away], "home": home, "away": away,
                    "home_pts": pts[home], "away_pts": pts[away],
                    "home_margin": pts[home] - pts[away]}
    return out


def build_f3_total_panel(tpairs, outmap):
    q = load_quotes(["KXNBATOTAL"])
    q["gid"] = q["gid"].astype(str)
    q = q[q["gid"].isin(set(outmap.keys()))].copy()
    q["total_pts"] = q["gid"].map(lambda g: outmap[g]["total"])
    q["y_yes"] = (q["total_pts"] > q["line"]).astype(int)
    q["y"] = np.where(q["side_l"] == "yes", q["y_yes"], 1 - q["y_yes"]).astype(int)
    q["ask"] = pd.to_numeric(q["ask"], errors="coerce")
    q["cost"] = q["ask"] + fee_taker_ceil(q["ask"].fillna(0).to_numpy(float))
    q["fee"] = q["cost"] - q["ask"]
    q["market_u"] = "TOTAL"
    q = q.merge(tpairs, on="gid", how="left")
    meta = {"n_legs": int(len(q)), "n_games": int(q["gid"].nunique()),
            "n_dates": int(q["date"].nunique()), "n_lines": int(q["ticker"].nunique())}
    log(f"F3 TOTAL real-ask panel: legs={meta['n_legs']:,} lines={meta['n_lines']:,} "
        f"games={meta['n_games']} dates={meta['n_dates']}")
    return q, meta


def build_f3_spread_panel(tpairs, outmap):
    q = load_quotes(["KXNBASPREAD"])
    q["gid"] = q["gid"].astype(str)
    q = q[q["gid"].isin(set(outmap.keys()))].copy()
    suf = q["ticker"].astype(str).str.rsplit("-", n=1).str[-1]
    mm = suf.str.extract(r"^([A-Z]+)(\d+)$")
    q["team_code"] = mm[0].map(lambda x: m472.norm_team(x) if isinstance(x, str) else "")
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    recs = []
    for r in q.itertuples(index=False):
        om = outmap.get(str(r.gid))
        if om is None:
            continue
        tc = r.team_code
        if tc not in (om["home"], om["away"]):
            continue
        opp = om["away"] if tc == om["home"] else om["home"]
        margin = om["home_pts"] - om["away_pts"] if tc == om["home"] else om["away_pts"] - om["home_pts"]
        y_yes = int(margin > float(r.line))
        y = y_yes if str(r.side).lower() == "yes" else 1 - y_yes
        recs.append((r.ticker, r.gid, r.event_ticker, r.date, r.minutes_to_tip, tc, opp,
                     float(r.line), str(r.side).lower(), float(r.ask), float(r.bid),
                     float(r.mid), y, margin, r.tip_et_hour_q))
    sp = pd.DataFrame(recs, columns=["ticker", "gid", "event_ticker", "date", "minutes_to_tip",
                                     "team_code", "opp", "line", "side_l", "ask", "bid", "mid",
                                     "y", "team_margin", "tip_et_hour_q"])
    if len(sp) == 0:
        log("F3 SPREAD panel empty")
        return sp, {"n_legs": 0}
    sp["ask"] = pd.to_numeric(sp["ask"], errors="coerce")
    sp["cost"] = sp["ask"] + fee_taker_ceil(sp["ask"].fillna(0).to_numpy(float))
    sp["fee"] = sp["cost"] - sp["ask"]
    sp["market_u"] = "SPREAD"
    sp["is_away_team"] = 0
    sp = sp.merge(tpairs, on="gid", how="left")
    # attach own-team (t_*) and opp-team (o_*) circadian features
    tfcols = [c for c in tpairs.columns if c.startswith("away_") or c.startswith("home_")]
    # build team-level frame from tfpairs? simpler: re-merge from team_f3_circ passed through caller
    meta = {"n_legs": int(len(sp)), "n_games": int(sp["gid"].nunique()),
            "n_dates": int(sp["date"].nunique()), "n_lines": int(sp["ticker"].nunique())}
    log(f"F3 SPREAD real-ask panel: legs={meta['n_legs']:,} lines={meta['n_lines']:,} "
        f"games={meta['n_games']} dates={meta['n_dates']}")
    return sp, meta


def add_f3_spread_team_feats(sp, tf):
    """Attach t_ (ticker team) and o_ (opponent) circadian features to spread legs."""
    cols = ["gid", "team", "three_in_four", "four_in_six", "b2b", "rest_days", "travel_miles",
            "tz_shift", "tz_abs", "altitude_visitor", "east_tz2", "tip_body_clock_hour",
            "body_clock_shift", "early_body_clock", "very_early_body_clock", "late_body_clock",
            "west_early_east", "circadian_index", "age30_starter_share10", "veteran_team",
            "veteran_x_circadian", "veteran_x_early"]
    cols = [c for c in cols if c in tf.columns]
    base = tf[cols].drop_duplicates(["gid", "team"]).copy()
    own = base.copy(); own.columns = ["gid", "team_code"] + ["t_" + c for c in cols[2:]]
    opp = base.copy(); opp.columns = ["gid", "opp"] + ["o_" + c for c in cols[2:]]
    sp = sp.merge(own, on=["gid", "team_code"], how="left").merge(opp, on=["gid", "opp"], how="left")
    sp["is_away_team"] = (sp["team_code"] == sp.get("away_team", "")).astype(int) if "away_team" in sp.columns else 0
    return sp


def fit_transfer_model(hist_g, task, feats):
    """Fit circadian incremental model on all prior-season hist alt rows (F3 train)."""
    spec = TASKS[task]
    ycol, bcol = spec["y"], spec["base"]
    tr0 = hist_g[pd.to_numeric(hist_g[ycol], errors="coerce").notna()
                 & pd.to_numeric(hist_g[bcol], errors="coerce").notna()].copy()
    if spec["mode"] == "spread_anchor":
        base = -pd.to_numeric(tr0[bcol], errors="coerce").to_numpy(float)
    else:
        base = pd.to_numeric(tr0[bcol], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(tr0[ycol], errors="coerce").to_numpy(float)
    ratio = float(np.sum(yv) / np.sum(base)) if spec["scale"] else 1.0
    anchor = base * ratio
    mu_r, sd_r, df_t = t_fit_residual(yv - anchor)
    rows = []
    for off in spec["offsets"]:
        thr = anchor + off
        push = np.abs(yv - thr) < 1e-9
        z = tr0.copy()
        z["y"] = (yv > thr).astype(float)
        z["p_market"] = np.clip(t_sf(thr - anchor, mu_r, sd_r, df_t), 1e-6, 1 - 1e-6)
        rows.append(z[~push])
    tr = pd.concat(rows, ignore_index=True)
    ztr = _logit(tr["p_market"].to_numpy(float)).reshape(-1, 1)
    # choose best single circadian feature by train logloss improvement
    best = None
    for f in feats:
        if f not in tr.columns:
            continue
        x = pd.to_numeric(tr[f], errors="coerce")
        mu = float(np.nanmean(x)); sd = float(np.nanstd(x))
        if not np.isfinite(sd) or sd <= 1e-9:
            continue
        z = np.where(np.isfinite(x), (x.to_numpy(float) - mu) / sd, 0.0).reshape(-1, 1)
        clf, ok = fit_logistic(np.column_stack([ztr, z]), tr["y"].to_numpy(int))
        if not ok:
            continue
        p = pred_logistic(clf, np.column_stack([ztr, z]))
        yv2 = tr["y"].to_numpy(float)
        ll = float(-np.mean(yv2 * np.log(p) + (1 - yv2) * np.log(1 - p)))
        if best is None or ll < best["logloss"]:
            best = {"feature": f, "coef": float(clf.coef_[0, 1]), "mu": mu, "sd": sd, "logloss": ll}
    return best


def apply_transfer_model(df, best, feat_prefix_map=None):
    """Compute p_model = sigmoid(logit(mid) + coef*z(feature))."""
    p = np.full(len(df), np.nan)
    if best is None:
        return p
    f = best["feature"] or ""
    if feat_prefix_map:
        f_use = feat_prefix_map.get(f, f)
    else:
        f_use = f
    if f_use not in df.columns:
        return p
    x = pd.to_numeric(df[f_use], errors="coerce")
    z = np.where(np.isfinite(x), (x.to_numpy(float) - best["mu"]) / best["sd"], 0.0)
    mid = pd.to_numeric(df["mid"], errors="coerce").to_numpy(float)
    p = _sigmoid(_logit(mid) + best["coef"] * z)
    return p


SPREAD_TEAM_MAP = {
    "away_circadian_index": "t_circadian_index", "away_early_body_clock": "t_early_body_clock",
    "away_west_early_east": "t_west_early_east", "away_three_in_four": "t_three_in_four",
    "away_altitude_visitor": "t_altitude_visitor", "away_veteran_team": "t_veteran_team",
    "away_age30_starter_share10": "t_age30_starter_share10",
    "away_tip_body_clock_hour": "t_tip_body_clock_hour",
    "home_circadian_index": "o_circadian_index", "home_early_body_clock": "o_early_body_clock",
}


# ---------------------------------------------------------------------------
# F3 player props panel + arms
# ---------------------------------------------------------------------------
def build_f3_props_panel(team_hist, team_f3, box_p_cur, box_p_26, tf_circ, plog=None, bio=None):
    res_map, res_audit = m472.load_results_map()
    if bio is None:
        bio = m472.load_bio()
    if plog is None:
        plog = m472.build_player_log(team_hist, team_f3, box_p_26, bio)
    gc.collect()
    f3, f3_meta = m472.build_f3_player_panel(res_map, box_p_cur, plog, team_f3, bio)
    log("F3 props baseline build done; adding circadian features ...")
    # circadian by ESPN gid + team
    tcols = ["gid", "team", "three_in_four", "four_in_six", "b2b", "rest_days", "travel_miles",
             "tz_shift", "tz_abs", "altitude_visitor", "east_tz2", "tip_body_clock_hour",
             "body_clock_shift", "early_body_clock", "very_early_body_clock", "late_body_clock",
             "west_early_east", "circadian_index", "age30_starter_share10", "veteran_team",
             "veteran_x_circadian", "veteran_x_early"]
    tcols = [c for c in tcols if c in tf_circ.columns]
    sub = tf_circ[tcols].drop_duplicates(["gid", "team"]).copy()
    sub = sub[[c for c in sub.columns if c in ("gid", "team") or c not in f3.columns]]
    sub["gid"] = sub["gid"].astype(str)
    f3["b_gid"] = f3["b_gid"].astype(str)
    f3 = f3.merge(sub.rename(columns={"gid": "b_gid"}), on=["b_gid", "team"], how="left")
    # player-level veteran flags
    f3["cur_age"] = pd.to_numeric(f3["cur_age"], errors="coerce")
    f3["cur_starter"] = pd.to_numeric(f3["cur_starter"], errors="coerce")
    f3["vet_starter"] = ((f3["cur_age"] >= 30) & (f3["cur_starter"] == 1)).astype(float)
    f3["vet_x_early"] = f3["vet_starter"] * pd.to_numeric(f3["early_body_clock"], errors="coerce").fillna(0)
    f3["vet_x_3in4"] = f3["vet_starter"] * pd.to_numeric(f3["three_in_four"], errors="coerce").fillna(0)
    f3["vet_x_alt"] = f3["vet_starter"] * pd.to_numeric(f3["altitude_visitor"], errors="coerce").fillna(0)
    f3["vet_x_circadian"] = f3["vet_starter"] * pd.to_numeric(f3["circadian_index"], errors="coerce").fillna(0)
    f3_meta.update({"circadian_join_cov": float(pd.to_numeric(f3["circadian_index"], errors="coerce").notna().mean()),
                    "vet_starter_rows": int((f3["vet_starter"] == 1).sum()),
                    "under_rows": int((f3["side_l"] == "no").sum())})
    log(f"F3 props circadian join cov={fmt(f3_meta['circadian_join_cov'],3)}, "
        f"vet_starter rows={f3_meta['vet_starter_rows']:,}, under rows={f3_meta['under_rows']:,}")
    return f3, f3_meta, res_audit


def eval_taker_arm(FORMAL_OUT, name, z, family, meta=None, task=None):
    if z is None or len(z) < 20:
        return None
    y = pd.to_numeric(z["y"], errors="coerce").to_numpy(float)
    cost = pd.to_numeric(z["cost"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(cost)
    z = z[ok]; y = y[ok]; cost = cost[ok]
    if len(z) < 20:
        return None
    gids = z["gid"].astype(str).to_numpy()
    dates = z["date"].astype(str).to_numpy()
    rg = boot_ratio(y, cost, gids, 50000 + len(FORMAL_OUT) * 13)
    rd = boot_ratio(y, cost, dates, 50001 + len(FORMAL_OUT) * 13)
    rec = {"arm": name, "n": int(len(z)), "n_games": int(pd.Series(gids).nunique()),
           "n_dates": int(pd.Series(dates).nunique()),
           "hit_rate": float(np.nanmean(y)), "mean_ask": float(pd.to_numeric(z["ask"], errors="coerce").mean()),
           "roi": rg.get("roi"), "ci_gid": rg.get("ci95"), "p_gid": rg.get("p_le0"),
           "ci_date": rd.get("ci95"), "p_date": rd.get("p_le0")}
    if meta:
        rec.update(meta)
    FORMAL_OUT.append(rec)
    add_formal(f"F3|{family}|{name}|gid", family, "F3", task or family, name, "roi", "gid",
               int(len(z)), rec["roi"], rg, {"n_dates": rec["n_dates"]})
    add_formal(f"F3|{family}|{name}|date", family, "F3", task or family, name, "roi", "date",
               int(len(z)), rec["roi"], rd, {"n_dates": rec["n_dates"]})
    return rec


def _fatigue_masks_away(d):
    out = {}
    ci = pd.to_numeric(d.get("away_circadian_index"), errors="coerce")
    if ci is not None:
        q80 = float(np.nanquantile(ci, 0.80)) if np.isfinite(ci).sum() > 20 else np.nan
        out["circ_top20"] = ci >= q80
        out["circ_ge3"] = ci >= 3.0
    for c, op in [("away_early_body_clock", "eq1"), ("away_west_early_east", "eq1"),
                  ("away_three_in_four", "eq1"), ("away_altitude_visitor", "eq1"),
                  ("away_veteran_team", "eq1")]:
        v = pd.to_numeric(d.get(c), errors="coerce")
        if v is not None:
            out[c] = (v >= 1) if op == "eq1" else (v > 0)
    fs = pd.to_numeric(d.get("away_fatigue_stack"), errors="coerce")
    if fs is not None:
        out["away_fatigue_stack>=1"] = fs >= 1
        out["away_fatigue_stack>=2"] = fs >= 2
    return out


def run_f3_market_arms(panel, family, task, model_best=None, model_apply=None, is_spread=False):
    out = {"arms": [], "uncond": {}}
    if panel is None or len(panel) == 0:
        return out
    d = panel.copy()
    d["y"] = pd.to_numeric(d["y"], errors="coerce")
    d["cost"] = pd.to_numeric(d["cost"], errors="coerce")
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    # uncond
    rg = boot_ratio(d["y"].to_numpy(float), d["cost"].to_numpy(float),
                    d["gid"].astype(str).to_numpy(), 60000 + len(FORMAL) * 11)
    rd = boot_ratio(d["y"].to_numpy(float), d["cost"].to_numpy(float),
                    d["date"].astype(str).to_numpy(), 60001 + len(FORMAL) * 11)
    out["uncond"] = {"n": int(len(d)), "n_games": int(d["gid"].nunique()),
                     "n_dates": int(d["date"].nunique()), "hit_rate": float(d["y"].mean()),
                     "mean_ask": float(d["ask"].mean()), "roi": rg.get("roi"),
                     "ci_gid": rg.get("ci95"), "ci_date": rd.get("ci95")}
    # model transfer arms if available
    if model_best is not None and model_apply is not None:
        d["p_model"] = model_apply(d)
        d["edge"] = d["p_model"] - d["cost"]
        d = d[np.isfinite(d["p_model"])].copy()
        key_c = "ticker" if "ticker" in d.columns else "gid"
        ds = d.sort_values(["gid", "line", "side_l"], ascending=[True, True, True])
        bests = d.sort_values(["gid", "ticker", "edge"], ascending=[True, True, False]).drop_duplicates(["gid", "ticker"])
        for tau_name, tau in (("tau00", 0.0), ("tau02", EDGE_TH)):
            z = bests[bests["edge"] >= tau]
            r = eval_taker_arm(out["arms"], f"model_best_{tau_name}", z, family, task=task,
                               meta={"model_feature": model_best.get("feature")})
        # conditioned model arms
        masks = _fatigue_masks_away(d)
        for nm, mask in masks.items():
            z = bests[(bests["gid"].map(mask.groupby(d["gid"]).first()).fillna(False)) & (bests["edge"] >= 0.0)]
            if len(z) >= 20:
                eval_taker_arm(out["arms"], f"model_fat_{nm}_best_tau00", z, family, task=task)
    # fixed fatigue-conditioned arms
    masks = _fatigue_masks_away(d)
    under = d["side_l"] == "no"
    if not is_spread:
        for nm, mask in masks.items():
            m = mask.reindex(d.index).fillna(False)
            eval_taker_arm(out["arms"], f"under_fat_{nm}", d[under & m], family, task=task)
    else:
        for nm, mask in masks.items():
            m = mask.reindex(d.index).fillna(False)
            # ticker team == away team (away-side fixture) and fade away (side_l == 'no')
            away_side = d.get("team_code") == d.get("away_team")
            if away_side is not None:
                eval_taker_arm(out["arms"], f"fade_away_fat_{nm}", d[under & m & away_side.fillna(False)],
                               family, task=task)
    log(f"F3 {family} arms={len(out['arms'])}, uncond n={out['uncond'].get('n')} "
        f"roi={fmt(out['uncond'].get('roi'),4,True)}")
    return out


# ---------------------------------------------------------------------------
# F3 props arms
# ---------------------------------------------------------------------------
def run_f3_prop_arms(f3):
    out = {"arms": [], "meta_tail": {}}
    if f3 is None or len(f3) == 0:
        return out
    d = f3.copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["cost"] = d["ask"] + fee_taker_ceil(d["ask"].fillna(0).to_numpy(float))
    d["under"] = (d["side_l"] == "no")
    d["vet"] = pd.to_numeric(d.get("vet_starter"), errors="coerce").fillna(0) >= 1
    out["meta_tail"] = {"n_prop_legs": int(len(d)), "n_dates": int(d["date"].nunique()),
                        "n_vet_starter_under": int((d["under"] & d["vet"]).sum())}
    eval_taker_arm(out["arms"], "all_props", d, "f3_props", task="props")
    eval_taker_arm(out["arms"], "under_all", d[d["under"]], "f3_props", task="props")
    eval_taker_arm(out["arms"], "vet_starter_under_all", d[d["under"] & d["vet"]], "f3_props", task="props")
    vdu = d[d["under"] & d["vet"]].copy()
    cond = {
        "early_body_clock": pd.to_numeric(vdu.get("early_body_clock"), errors="coerce") == 1,
        "very_early_body_clock": pd.to_numeric(vdu.get("very_early_body_clock"), errors="coerce") == 1,
        "west_early_east": pd.to_numeric(vdu.get("west_early_east"), errors="coerce") == 1,
        "three_in_four": pd.to_numeric(vdu.get("three_in_four"), errors="coerce") == 1,
        "altitude_visitor": pd.to_numeric(vdu.get("altitude_visitor"), errors="coerce") == 1,
        "b2b": pd.to_numeric(vdu.get("b2b"), errors="coerce") == 1,
        "fatigue_stack>=1": (pd.to_numeric(vdu.get("three_in_four"), errors="coerce").fillna(0)
                             + pd.to_numeric(vdu.get("altitude_visitor"), errors="coerce").fillna(0)
                             + pd.to_numeric(vdu.get("b2b"), errors="coerce").fillna(0)) >= 1,
    }
    ci = pd.to_numeric(vdu.get("circadian_index"), errors="coerce")
    if np.isfinite(ci).sum() > 20:
        cond["circ_top20"] = ci >= float(np.nanquantile(ci, 0.80))
    for nm, m in cond.items():
        if m is not None:
            z = vdu[m.fillna(False)]
            if len(z) >= 20:
                eval_taker_arm(out["arms"], f"vet_starter_under_{nm}", z, "f3_props", task="props")
    # all-player under in fatigued games (context)
    for nm in ("three_in_four", "altitude_visitor", "early_body_clock"):
        m = pd.to_numeric(d.get(nm), errors="coerce") == 1
        z = d[d["under"] & m.fillna(False)]
        if len(z) >= 20:
            eval_taker_arm(out["arms"], f"under_all_{nm}", z, "f3_props", task="props")
    log(f"F3 prop arms={len(out['arms'])}, legs={len(d):,}, vet_starter_under={out['meta_tail']['n_vet_starter_under']:,}")
    return out


# ---------------------------------------------------------------------------
# F3 live halftime (2H) arms: circadian/veteran conditioned
# ---------------------------------------------------------------------------
def run_f3_live_arms(live_legs, tpairs):
    out = {"arms": [], "uncond": {}}
    if live_legs is None or len(live_legs) == 0:
        return out
    d = live_legs.copy()
    d["gid"] = d["gid"].astype(str)
    circ_cols = ["away_circadian_index", "away_early_body_clock", "away_very_early_body_clock",
                 "away_west_early_east", "away_three_in_four", "away_altitude_visitor",
                 "away_veteran_team", "away_age30_starter_share10", "away_fatigue_stack",
                 "away_tip_body_clock_hour", "home_circadian_index", "home_early_body_clock",
                 "home_west_early_east", "home_three_in_four", "home_altitude_visitor",
                 "home_veteran_team", "away_team", "home_team"]
    circ_cols = [c for c in circ_cols if c in tpairs.columns]
    add = tpairs[["gid"] + circ_cols].drop_duplicates("gid").copy()
    d = d.merge(add, on="gid", how="left", suffixes=("", "_c"))
    for c in ["cost", "ask", "y", "edge", "p_model"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    rg = boot_ratio(d["y"].to_numpy(float), d["cost"].to_numpy(float),
                    d["gid"].astype(str).to_numpy(), 70000 + len(FORMAL) * 11)
    rd = boot_ratio(d["y"].to_numpy(float), d["cost"].to_numpy(float),
                    d["date"].astype(str).to_numpy(), 70001 + len(FORMAL) * 11)
    out["uncond"] = {"n": int(len(d)), "n_games": int(d["gid"].nunique()),
                     "n_dates": int(d["date"].nunique()), "hit_rate": float(d["y"].mean()),
                     "mean_ask": float(d["ask"].mean()), "roi": rg.get("roi"),
                     "ci_gid": rg.get("ci95"), "ci_date": rd.get("ci95")}
    if "p_model" in d.columns:
        d["edge"] = pd.to_numeric(d["p_model"], errors="coerce") - d["cost"]
        bests = d.sort_values(["gid", "market_u", "line", "edge"], ascending=[True, True, True, False]) \
                 .drop_duplicates(["gid", "market_u", "line"])
        eval_taker_arm(out["arms"], "best_side_tau00", bests[bests["edge"] >= 0.0], "f3_live", task="live_2h")
        eval_taker_arm(out["arms"], "best_side_tau02", bests[bests["edge"] >= EDGE_TH], "f3_live", task="live_2h")
        for mk in ("TOTAL", "SPREAD"):
            bz = bests[bests["market_u"] == mk]
            eval_taker_arm(out["arms"], f"{mk.lower()}_best_tau00", bz[bz["edge"] >= 0.0], "f3_live", task="live_2h")
            eval_taker_arm(out["arms"], f"{mk.lower()}_best_tau02", bz[bz["edge"] >= EDGE_TH], "f3_live", task="live_2h")
        masks = _fatigue_masks_away(d)
        for nm, mask in masks.items():
            m = mask.reindex(d.index).fillna(False)
            bz = bests[(bests["gid"].map(d.assign(_m=m).groupby("gid")["_m"].first()).fillna(False))
                       & (bests["edge"] >= 0.0)]
            if len(bz) >= 20:
                eval_taker_arm(out["arms"], f"fat_{nm}_best_tau00", bz, "f3_live", task="live_2h")
        for nm, mask in masks.items():
            m = mask.reindex(d.index).fillna(False)
            ut = d[(d["market_u"] == "TOTAL") & (d["side"].astype(str).str.upper() == "NO") & m]
            if len(ut) >= 20:
                eval_taker_arm(out["arms"], f"fat_{nm}_under_total", ut, "f3_live", task="live_2h")
    log(f"F3 live arms={len(out['arms'])}, uncond n={out['uncond'].get('n')} "
        f"roi={fmt(out['uncond'].get('roi'),4,True)}")
    return out


# ---------------------------------------------------------------------------
# Guardrail-3 shadow maker diagnostic
# ---------------------------------------------------------------------------
def run_shadow_maker():
    try:
        return m513.run_shadow_maker()
    except Exception as e:
        return {"shadow_cache_rows": 0, "shadow_dates": 0, "ok": False, "error": str(e)}


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp prediction CSV deleted after)
# ---------------------------------------------------------------------------
def choose_primary_pred_df(live_legs, total_panel):
    if live_legs is not None and len(live_legs) >= 200 and "p_model" in live_legs.columns:
        return live_legs, "f3_live_halftime_fade_model"
    if total_panel is not None and len(total_panel) >= 200 and "p_model" in total_panel.columns:
        p = total_panel[np.isfinite(pd.to_numeric(total_panel["p_model"], errors="coerce"))].copy()
        if len(p) >= 200:
            return p, "f3_total_circadian_model"
    return None, None


def run_frozen_eval(pred_df, variant_id):
    out = {"variant_id": variant_id, "metrics": {}, "blind_result": "not_run"}
    if pred_df is None or len(pred_df) == 0:
        out["error"] = "empty predictions"
        return out
    tmp = pd.DataFrame({
        "date": pred_df["date"].astype(str).to_numpy(),
        "gid": pred_df["gid"].astype(str).to_numpy(),
        "outcome": pd.to_numeric(pred_df["y"], errors="coerce").astype(int).to_numpy(),
        "p_market": pd.to_numeric(pred_df["ask"], errors="coerce").to_numpy(float),
        "p_model": pd.to_numeric(pred_df["p_model"], errors="coerce").to_numpy(float),
        "fee_type": "taker", "split": "test", "fold": "NBA_F3",
        "cluster": "gid",
    })
    tmp = tmp[np.isfinite(tmp["p_market"]) & np.isfinite(tmp["p_model"])].reset_index(drop=True)
    tmp.to_csv(PRED_PATH, index=False)
    try:
        fe_out = os.path.join(WORK, "frozen_eval.json")
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", PRED_PATH,
               "--study-id", "FBQ-526", "--variant-id", out["variant_id"],
               "--family", "fbq526_circadian_fatigue", "--status", "discard",
               "--liquidity", "taker", "--stake", "contract", "--bootstrap", str(B_BOOT),
               "--out", fe_out, "--no-log"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(fe_out):
            fe_json = json.load(open(fe_out))
            met = fe_json.get("metrics", fe_json)
            keys_keep = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss", "log_loss_market", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "ci_roi_post_fee",
                         "cluster_col", "n_clusters"]
            out["metrics"] = {k: met.get(k) for k in keys_keep if k in met}
            out["raw_rc"] = 0
        else:
            out["raw_rc"] = r.returncode
            out["raw_err"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    claim_path = os.path.join(WORK, "claims.json")
    try:
        json.dump({"frozen_eval_claim": out["metrics"]}, open(claim_path, "w"))
        cmd = [sys.executable, BLIND_RECOMPUTE, "--preds", PRED_PATH,
               "--claimed", claim_path, "--claims-path", "frozen_eval_claim", "--tol", "0.01",
               "--min-n", "40", "--stake", "contract", "--liquidity", "taker", "--json"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out["blind_rc"] = r.returncode
        try:
            bj = json.loads(r.stdout)
            out["blind_result"] = bj.get("result", "UNKNOWN")
        except Exception:
            out["blind_result"] = (r.stdout or r.stderr)[-300:]
    except Exception as e:
        out["blind_result"] = f"error: {type(e).__name__}: {e}"
    log(f"frozen_eval rc={out.get('raw_rc')} brier={out['metrics'].get('brier_model')} "
        f"roi={out['metrics'].get('roi_post_fee')} blind={out.get('blind_result')}")
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("FBQ-526 start")
    cov = audit_coverage()
    espn, n_miss = m513.load_espn_games()
    halves25 = m513.parse_slim_halves()
    q1_team = load_q1_team()

    log("building reusable FBQ-472 team tables (2023-26 team_hist + 2026-27 team_f3) ...")
    team_hist, team_f3_r, box_p_cur_r, box_t_cur_r, box_p_26_r, box_t_26_r = m472.build_team_tables()
    team_hist["gid"] = team_hist["gid"].astype(str)
    team_f3_r["gid"] = team_f3_r["gid"].astype(str)
    bio = m472.load_bio()

    # attach circadian inputs to team_hist (historical)
    tg_raw = pd.read_pickle(os.path.join(ROOT, "data", "nba_factors", "team_games.pkl"))
    tg_raw["gid"] = tg_raw["gid"].astype(str)
    tg_raw["team"] = tg_raw["team"].map(m472.norm_team)
    tcols = [c for c in ["gid", "team", "tip_et_hour", "early_tip", "tip_body_hour"] if c in tg_raw.columns]
    tg_tip = tg_raw[tcols].drop_duplicates(["gid", "team"])
    team_hist = team_hist.drop(columns=["tip_et_hour", "early_tip", "tip_body_hour"], errors="ignore")
    team_hist = team_hist.merge(tg_tip, on=["gid", "team"], how="left")
    age30 = build_age30_prior()
    age30["gid"] = age30["gid"].astype(str)
    team_hist = team_hist.merge(age30, on=["gid", "team"], how="left")
    team_hist = add_circadian_team(team_hist)
    hist_tip_cov = float(pd.to_numeric(team_hist["tip_et_hour"], errors="coerce").notna().mean())
    log(f"team_hist circadian: tip_et_hour cov={fmt(hist_tip_cov,3)}; "
        f"early_body_clock rate={fmt(pd.to_numeric(team_hist['early_body_clock'], errors='coerce').mean(),3)}; "
        f"west_early_east rate={fmt(pd.to_numeric(team_hist['west_early_east'], errors='coerce').mean(),4)}; "
        f"age30 share10 cov={fmt(pd.to_numeric(team_hist['age30_starter_share10'], errors='coerce').notna().mean(),3)}")

    # F3 tip map + team circadian
    tip_map = load_tip_map()
    tf_circ = build_f3_team_features(team_f3_r, box_t_26_r, box_p_26_r, bio, tip_map)
    tpairs = f3_team_pair(tf_circ)
    log(f"F3 team circadian: rows={len(tf_circ)}, tip cov="
        f"{fmt(pd.to_numeric(tf_circ['tip_et_hour'], errors='coerce').notna().mean(),3)}, "
        f"gids={tf_circ['gid'].nunique()}")

    # historical game panel and alt tests
    hist_g = build_hist_game_panel(espn, team_hist, halves25, q1_team)
    hist_g["season"] = hist_g["season"].astype(str)
    q1_by_season = {s: int(g["q1_total"].notna().sum()) for s, g in hist_g.groupby("season")}
    h1_by_season = {s: int(g["h1_total"].notna().sum()) for s, g in hist_g.groupby("season")}
    log(f"hist games={len(hist_g):,} seasons={hist_g['season'].value_counts().sort_index().to_dict()} "
        f"q1_cov={q1_by_season} h1_split_cov={h1_by_season}")

    hist_res = {}
    folds = {"F1": {"train": ["2023-24"], "test": ["2024-25"]},
             "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]}}
    for task in ("q1_total", "total", "spread"):
        hist_res[task] = {}
        for fk, spec in folds.items():
            trm = hist_g["season"].isin(spec["train"]).to_numpy()
            tem = hist_g["season"].isin(spec["test"]).to_numpy()
            sb = 526000 + (0 if fk == "F1" else 20000) + {"q1_total": 0, "total": 5000, "spread": 10000}[task]
            r = eval_hist_alt_var(hist_g, fk, trm, tem, task, HIST_FEATURES, sb, chain="F1/F2")
            if r:
                hist_res[task].update(r)

    # supplementary 2025-26 chronological split for 1H total (and q1_total)
    h25 = hist_g[hist_g["season"] == "2025-26"].copy()
    h25 = h25[h25["date"].notna()].sort_values(["date", "gid"])
    udates = sorted(h25["date"].astype(str).unique())
    cut = udates[int(len(udates) * 0.6)] if udates else None
    supp_res = {}
    if cut is not None:
        trm = (hist_g["season"] == "2025-26").to_numpy() & (hist_g["date"].astype(str) < cut).to_numpy()
        tem = (hist_g["season"] == "2025-26").to_numpy() & (hist_g["date"].astype(str) >= cut).to_numpy()
        for task in ("h1_total", "q1_total"):
            r = eval_hist_alt_var(hist_g, "S25", trm, tem, task, HIST_FEATURES, 526500, chain="SUPP25")
            if r:
                supp_res[task] = r
        log(f"supplementary 2025-26 split cut={cut} dates={len(udates)} tasks={list(supp_res.keys())}")

    # mechanism: 2H fade (2025-26) + 1Q (2024-26)
    tp = m513.build_team_panel(team_hist, halves25)
    del halves25, espn, q1_team, tg_raw, age30
    gc.collect()
    tp25 = tp[tp["season_s"] == "2025-26"].copy()
    circ_cols_t = [c for c in ["circadian_index", "early_body_clock", "very_early_body_clock",
                               "late_body_clock", "west_early_east", "tip_body_clock_hour",
                               "body_clock_shift", "age30_starter_share10", "veteran_team",
                               "veteran_x_circadian", "veteran_x_early"] if c in team_hist.columns]
    # tp25 already has those cols from team_hist; ensure present
    for c in circ_cols_t:
        if c not in tp25.columns:
            tp25 = tp25.merge(team_hist[["gid", "team", c]], on=["gid", "team"], how="left")
    mech2h = run_mechanism_2h(tp25)
    mechq1 = run_mechanism_q1(hist_g)

    # historical props panel (real-vig consensus_main): veteran starter fade
    log("building historical player-prop consensus_main panel ...")
    duck = m472.load_duck_hist_features()
    plog = m472.build_player_log(team_hist, team_f3_r, box_p_26_r, bio)
    hp, n_bad_hp = m472.build_hist_panel(team_hist, plog, duck)
    hp["gid"] = hp["gid"].astype(str)
    circ_join_cols = [c for c in ["three_in_four", "four_in_six", "b2b", "rest_days", "tz_shift", "tz_abs",
                                  "altitude_visitor", "east_tz2", "tip_body_clock_hour", "body_clock_shift",
                                  "early_body_clock", "very_early_body_clock", "late_body_clock",
                                  "west_early_east", "circadian_index", "age30_starter_share10",
                                  "veteran_team", "veteran_x_circadian", "veteran_x_early"] if c in team_hist.columns]
    cj = team_hist[["gid", "team"] + circ_join_cols].drop_duplicates(["gid", "team"]).copy()
    drop_overlap = [c for c in circ_join_cols if c in hp.columns]
    hp = hp.drop(columns=drop_overlap, errors="ignore").merge(cj, on=["gid", "team"], how="left")
    hp["vet_starter"] = pd.to_numeric(hp.get("age30_starter"), errors="coerce").fillna(0)
    hp["veteran_x_early"] = hp["vet_starter"] * pd.to_numeric(hp.get("early_body_clock"), errors="coerce").fillna(0)
    hp["veteran_x_3in4"] = hp["vet_starter"] * pd.to_numeric(hp.get("three_in_four"), errors="coerce").fillna(0)
    hp["veteran_x_alt"] = hp["vet_starter"] * pd.to_numeric(hp.get("altitude_visitor"), errors="coerce").fillna(0)
    hp["veteran_x_circadian"] = hp["vet_starter"] * pd.to_numeric(hp.get("circadian_index"), errors="coerce").fillna(0)
    hp_prop_meta = {"n_rows": int(len(hp)), "seasons": hp["season"].value_counts().sort_index().to_dict(),
                    "n_dates": int(hp["date"].nunique()), "n_games": int(hp["gid"].nunique()),
                    "price_source": hp["price_source"].value_counts().to_dict() if "price_source" in hp.columns else {}}
    log(f"hist props panel rows={len(hp):,} seasons={hp_prop_meta['seasons']} "
        f"circadian_cov={fmt(pd.to_numeric(hp['circadian_index'], errors='coerce').notna().mean(),3)}")
    hist_props_res = eval_hist_props(hp)
    hist_props_roi = hist_prop_roi_arms(hp)
    del hp, duck
    gc.collect()

    # ---------------- F3 real Kalshi asks ----------------
    outmap = _outcome_maps(box_t_26_r)
    del box_t_26_r, box_p_26_r
    gc.collect()
    log(f"F3 box outcome map games={len(outmap)}")
    total_panel, total_meta = build_f3_total_panel(tpairs, outmap)
    spread_panel, spread_meta = build_f3_spread_panel(tpairs, outmap)
    # attach away/home team codes to spread panel & team features
    if len(spread_panel):
        gmap = {gid: {"home": v["home"], "away": v["away"]} for gid, v in outmap.items()}
        spread_panel["home_team"] = spread_panel["gid"].map(lambda g: gmap.get(g, {}).get("home", ""))
        spread_panel["away_team"] = spread_panel["gid"].map(lambda g: gmap.get(g, {}).get("away", ""))
        spread_panel = add_f3_spread_team_feats(spread_panel, tf_circ)
        spread_panel["is_away_team"] = (spread_panel["team_code"] == spread_panel["away_team"]).astype(int)

    # transfer models trained on all historical seasons (F3 train spec)
    transfer_models = {}
    for task, feats in (
        ("total", ["away_circadian_index", "away_early_body_clock", "away_west_early_east",
                   "away_very_early_body_clock", "away_three_in_four", "away_altitude_visitor",
                   "away_veteran_team", "away_age30_starter_share10", "away_tip_body_clock_hour",
                   "home_circadian_index", "circ_diff", "away_veteran_x_circadian",
                   "away_veteran_x_early", "away_late_body_clock"]),
        ("spread", ["away_circadian_index", "away_early_body_clock", "away_west_early_east",
                    "away_very_early_body_clock", "away_three_in_four", "away_altitude_visitor",
                    "away_veteran_team", "away_age30_starter_share10", "away_tip_body_clock_hour",
                    "home_circadian_index", "circ_diff", "away_veteran_x_circadian",
                    "away_veteran_x_early", "away_late_body_clock"]),
    ):
        best = fit_transfer_model(hist_g, task, feats)
        transfer_models[task] = best
        log(f"transfer model task={task}: {best}")

    total_arms = {"arms": [], "uncond": {}}
    if len(total_panel):
        apply_tot = lambda df: apply_transfer_model(df, transfer_models.get("total"))
        total_panel["p_model"] = apply_tot(total_panel)
        total_arms = run_f3_market_arms(total_panel, "f3_total", "total",
                                        model_best=transfer_models.get("total"), model_apply=apply_tot,
                                        is_spread=False)
    spread_arms = {"arms": [], "uncond": {}}
    if len(spread_panel):
        apply_spr = lambda df: apply_transfer_model(df, transfer_models.get("spread"), SPREAD_TEAM_MAP)
        spread_panel["p_model"] = apply_spr(spread_panel)
        spread_arms = run_f3_market_arms(spread_panel, "f3_spread", "spread",
                                         model_best=transfer_models.get("spread"), model_apply=apply_spr,
                                         is_spread=True)

    # F3 pregame props
    log("building F3 pregame props panel ...")
    _hist_n = int(len(hist_g))
    _hist_by_season = hist_g["season"].value_counts().sort_index().to_dict()
    del hist_g
    gc.collect()
    f3_props, f3_props_meta, res_audit = build_f3_props_panel(
        team_hist, team_f3_r, box_p_cur_r, None, tf_circ, plog=plog, bio=bio)
    props_arms = run_f3_prop_arms(f3_props)

    # F3 live halftime (2H) legs
    log("building F3 live halftime panel + 2H fade model (FBQ-513 reusable) ...")
    models, game25 = m513.fit_2h_models(tp25)
    f3_halves = m513.parse_2026_halves()
    f3_piv, f3_meta = m513.build_f3_live(f3_halves, team_f3_r)
    live_legs = m513.build_live_legs(f3_piv, models) if len(f3_piv) else pd.DataFrame()
    live_arms = run_f3_live_arms(live_legs, tpairs)

    # shadow maker diagnostic (guardrail 3)
    shadow = run_shadow_maker()

    # frozen eval on primary F3 prediction table
    primary_df, primary_variant = choose_primary_pred_df(live_legs, total_panel if len(total_panel) else None)
    frozen = run_frozen_eval(primary_df, primary_variant or "f3_circadian_model")

    # multiplicity
    ps = [c["p"] for c in FORMAL]
    bh, holm = m472.bh_holm(ps)
    for c, q, h in zip(FORMAL, bh, holm):
        c["q_bh"] = q
        c["p_holm"] = h
    finite_p = sum(1 for p in ps if p is not None and np.isfinite(p))
    n_sig_bh = sum(1 for q in bh if q is not None and np.isfinite(q) and q <= 0.05)
    n_sig_holm = sum(1 for p in holm if p is not None and np.isfinite(p) and p <= 0.05)

    # verdict gate computation
    hist_cells = [c for c in FORMAL if c["family"] in ("hist", "hist_prop")]

    def hist_pass_for(fk):
        out = {}
        for metric in ("delta_brier", "delta_logloss"):
            for cluster in ("gid", "date"):
                cands = [c for c in hist_cells if c["fold"] == fk and c["metric"] == metric
                         and c["cluster"] == cluster and c.get("q_bh") is not None
                         and c["q_bh"] <= 0.05 and c["ci95"] and c["ci95"][1] is not None
                         and c["ci95"][1] < 0.0 and c["val"] < 0.0]
                out[f"{metric}|{cluster}"] = bool(cands)
        # strict same (task,feature) passes all 4 checks
        strict = False
        for c in hist_cells:
            if c["fold"] != fk or c.get("q_bh") is None:
                continue
            key = (c["family"], c["task"], c["feature"])
            sub = [x for x in hist_cells if (x["family"], x["task"], x["feature"]) == key and x["fold"] == fk]
            ok = True
            for metric in ("delta_brier", "delta_logloss"):
                for cluster in ("gid", "date"):
                    m = [x for x in sub if x["metric"] == metric and x["cluster"] == cluster
                         and x.get("q_bh") is not None and x["q_bh"] <= 0.05
                         and x["ci95"] and x["ci95"][1] is not None and x["ci95"][1] < 0.0
                         and x["val"] < 0.0]
                    if not m:
                        ok = False
            if ok:
                strict = True
                break
        out["strict_same_task_feature"] = strict
        return out

    hist_f1 = hist_pass_for("F1")
    hist_f2 = hist_pass_for("F2")
    hist_score_pass = bool(all(hist_f1[k] for k in ("delta_brier|gid", "delta_brier|date",
                                                    "delta_logloss|gid", "delta_logloss|date"))
                           and all(hist_f2[k] for k in ("delta_brier|gid", "delta_brier|date",
                                                        "delta_logloss|gid", "delta_logloss|date")))
    f3_arms = [c for c in FORMAL if c["family"] in ("f3_total", "f3_spread", "f3_props", "f3_live")
               and c["metric"] == "roi"]
    f3_pass_arms = []
    arm_keys = sorted(set((c["family"], c["feature"]) for c in f3_arms))
    for fam, feat in arm_keys:
        sub = [c for c in f3_arms if c["family"] == fam and c["feature"] == feat]
        cl = {c["cluster"]: c for c in sub}
        g = cl.get("gid"); dcell = cl.get("date")
        if not g or not dcell:
            continue
        if (g["n"] >= 20 and (g.get("n_dates") or 0) >= 15 and g["val"] is not None and g["val"] > 0
                and g.get("q_bh") is not None and g["q_bh"] <= 0.05
                and g["ci95"] and g["ci95"][0] is not None and g["ci95"][0] > 0
                and dcell["val"] is not None and dcell["val"] > 0
                and dcell.get("q_bh") is not None and dcell["q_bh"] <= 0.05
                and dcell["ci95"] and dcell["ci95"][0] is not None and dcell["ci95"][0] > 0):
            f3_pass_arms.append(f"{fam}|{feat}")
    f3_roi_pass = len(f3_pass_arms) > 0
    edge = bool(hist_score_pass and f3_roi_pass)
    deploy = bool(hist_score_pass or False)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deploy else "NO EDGE")

    best_hist = None
    for c in hist_cells:
        if c["metric"] == "delta_brier" and c["cluster"] == "gid" and c["val"] is not None:
            if best_hist is None or c["val"] < best_hist[0]:
                best_hist = (c["val"], c["id"], c["q_bh"], c["n"])
    best_f3 = None
    for c in f3_arms:
        if c["val"] is not None and c["cluster"] == "gid":
            if best_f3 is None or c["val"] > best_f3[0]:
                best_f3 = (c["val"], c["id"], c["n"], c.get("n_dates"), c["q_bh"])

    verdict_obj = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy,
        "hist_score_pass": hist_score_pass,
        "hist_f1_checks": hist_f1, "hist_f2_checks": hist_f2,
        "f3_roi_pass": f3_roi_pass, "f3_pass_arms": f3_pass_arms,
        "best_hist_dbrier": None if best_hist is None else best_hist[0],
        "best_hist_cell": None if best_hist is None else best_hist[1],
        "best_hist_q_bh": None if best_hist is None else best_hist[2],
        "best_hist_n": None if best_hist is None else best_hist[3],
        "best_f3_roi": None if best_f3 is None else best_f3[0],
        "best_f3_arm": None if best_f3 is None else best_f3[1],
        "best_f3_n": None if best_f3 is None else best_f3[2],
        "best_f3_n_dates": None if best_f3 is None else best_f3[3],
        "best_f3_q_bh": None if best_f3 is None else best_f3[4],
        "f3_coverage_gate": cov["full_f3_coverage_gate"],
        "data_limit": ("Historical 1H team scores only exist locally for 2025-26 (2023-24/2024-25 absent); "
                       "1Q team outcomes are available for all 3 seasons via player_q1 PBP (validated "
                       "r=0.99998 vs 2025-26 Q1 linescores; 2023-24 1205/1216, 2024-25 1214/1220, 2025-26 1118/1212 games). "
                       "Q1 alt-total WF tests on F1/F2 + supplementary 2025-26 chronological 1H; "
                       "2H fade mechanism on 2025-26 + Dec-2026 F3 live halftime lines."),
    }

    results = {
        "study": "FBQ-526",
        "timestamp_utc": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_sources": "ESPN/DraftKings closing lines, fs_parlay_legs consensus_main, quote_time_log real Kalshi asks, live forward real Kalshi asks",
            "et_slate_date_joins": True,
            "nov_28_29_excluded": True,
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic only, <15 dates)",
            "sqlite_read_only": True,
        },
        "coverage": {
            "global": cov,
            "hist_games": {"n": _hist_n,
                           "by_season": _hist_by_season,
                           "dropped_missing_close": int(n_miss),
                           "q1_cov_by_season": q1_by_season,
                           "h1_split_by_season": h1_by_season,
                           "tip_et_hour_cov": hist_tip_cov,
                           "age30_share10_cov": float(pd.to_numeric(team_hist["age30_starter_share10"], errors="coerce").notna().mean())},
            "hist_props": hp_prop_meta,
            "f3_total": total_meta,
            "f3_spread": spread_meta,
            "f3_props": f3_props_meta,
            "f3_live": f3_meta,
            "results_audit": res_audit,
        },
        "circadian_index": {
            "definition": ("circadian_index = max(0, 19.5 - tip_body_clock_hour)_hours + 0.75*eastward_tz + "
                           "0.5*three_in_four + 0.5*four_in_six + 1.0*altitude_visitor + 0.5*b2b; "
                           "tip_body_clock_hour = tip ET hour shifted to the team's home timezone; "
                           "west_early_east = West/Mountain home team on road tipping <=15.5 ET in East; "
                           "age30_starter_share10 = prior-10-game share of starter minutes by age>=30 players."),
        },
        "historical_oos": hist_res,
        "supplementary_2025_26": supp_res,
        "mechanism_2h": mech2h,
        "mechanism_q1": mechq1,
        "historical_props_oos": hist_props_res,
        "historical_props_roi_descriptive": hist_props_roi,
        "transfer_models": transfer_models,
        "f3_total_arms": total_arms,
        "f3_spread_arms": spread_arms,
        "f3_props_arms": props_arms,
        "f3_live_arms": live_arms,
        "two_h_train_game_n": int(len(game25)),
        "shadow_maker": shadow,
        "frozen_eval": frozen,
        "formal_summary": {"n_tests": len(FORMAL), "n_finite_p": finite_p,
                           "n_sig_bh_005": n_sig_bh, "n_sig_holm_005": n_sig_holm},
        "verdict": verdict_obj,
        "formal_tests": FORMAL,
    }
    results = m472.safe(results)
    with open(JSON_PATH, "w") as fh:
        json.dump(results, fh, indent=1)
    write_md(results)
    append_master(results)
    cleanup_work()
    log(f"DONE verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deploy} "
        f"formal={len(FORMAL)} bh={n_sig_bh} frozen={frozen.get('blind_result')}")
    print(json.dumps({"verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy,
                      "formal_tests": len(FORMAL), "n_sig_bh_005": n_sig_bh,
                      "f3_cov_gate": cov["full_f3_coverage_gate"],
                      "f3_total_lines": total_meta.get("n_legs"),
                      "f3_spread_lines": spread_meta.get("n_legs"),
                      "f3_props_legs": f3_props_meta.get("n_legs_settled"),
                      "f3_live_lines": f3_meta.get("n_lines_after_join", f3_meta.get("n_lines")),
                      "f3_live_dates": f3_meta.get("n_dates_final"),
                      "best_hist_dbrier": verdict_obj["best_hist_dbrier"],
                      "best_hist_cell": verdict_obj["best_hist_cell"],
                      "best_f3_roi": verdict_obj["best_f3_roi"],
                      "best_f3_arm": verdict_obj["best_f3_arm"],
                      "blind_result": frozen.get("blind_result")}, indent=1))


# ---------------------------------------------------------------------------
# Report writers
# ---------------------------------------------------------------------------
def write_md(r):
    cov = r["coverage"]
    v = r["verdict"]
    L = []
    L.append("# FBQ-526: NBA Circadian Jet-Lag, Cross-Country Travel & Early-Tip Fatigue Index -> 1Q/1H Scoring Drop & Veteran 2H Fade")
    L.append("")
    L.append(f"**Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}). "
             "Engineered a causal Circadian & Travel Fatigue Index (tip hour in the team's home timezone / body clock, "
             "eastward timezone shift, West-team early East tip, 3-in-4 / 4-in-6 density, altitude Denver/Utah, "
             "prior-10-game age>=30 starter-minute share) and tested it strictly vs B1_market_close / real Kalshi asks "
             "on 1Q/1H alt-totals, full-game alt-totals/spreads, and veteran starter fade props on F1/F2/F3.")
    L.append("")
    L.append("Artifacts: `fbq526_nba_custom_circadian_travel_early_tip_fatigue_index.py`, "
             "`fbq526_nba_custom_circadian_travel_early_tip_fatigue_index.json`, this report, "
             "and a 5-line verified summary in `MASTER_FINDINGS.md`.")
    L.append("")
    L.append("## 1. Coverage and data audit")
    g = cov["global"]
    L.append(f"- **F3 coverage gate:** quote_time_log unique legs={g['quote_time_log']['unique_legs']:,}, "
             f"ET dates={g['quote_time_log']['et_dates']} ({g['quote_time_log']['date_min']}..{g['quote_time_log']['date_max']}); "
             f"results.jsonl rows={g['results_jsonl']['n_rows']:,}, settled binary={g['results_jsonl']['n_settled_binary']:,}, "
             f"settled ET dates={g['results_jsonl']['unique_settled_dates']}; gate={g['full_f3_coverage_gate']}.")
    L.append(f"- **Guardrail 1 (real-vig):** fs_parlay_legs NBA audit `{g.get('fs_parlay_legs_audit')}`; "
             "translated_main_fair rows used=0. F1/F2 use real ESPN/DraftKings closing lines and real-vig "
             "consensus_main props; F3 uses real Kalshi asks only.")
    hg = cov["hist_games"]
    L.append(f"- **Historical games:** n={hg['n']:,} by season {hg['by_season']}; dropped missing close={hg['dropped_missing_close']}; "
             f"Q1 outcome coverage by season {hg['q1_cov_by_season']}; 1H split coverage by season {hg['h1_split_by_season']}; "
             f"tip_et_hour cov={hg['tip_et_hour_cov']:.3f}; age30 share10 cov={hg['age30_share10_cov']:.3f}.")
    L.append(f"- **Q1 data validation:** team Q1 points summed from `player_q1.pkl` match 2025-26 summary linescores "
             f"r=0.99998 (pre-validated offline); Q1 coverage by season {hg['q1_cov_by_season']}.")
    hp = cov["hist_props"]
    L.append(f"- **Historical consensus_main player props:** rows={hp['n_rows']:,}, seasons={hp['seasons']}, "
             f"dates={hp['n_dates']}, games={hp['n_games']}, price_source={hp['price_source']}.")
    L.append(f"- **F3 pregame real-ask panels:** TOTAL legs={cov['f3_total'].get('n_legs')} "
             f"(games={cov['f3_total'].get('n_games')}, dates={cov['f3_total'].get('n_dates')}); "
             f"SPREAD legs={cov['f3_spread'].get('n_legs')} "
             f"(games={cov['f3_spread'].get('n_games')}, dates={cov['f3_spread'].get('n_dates')}).")
    fp = cov["f3_props"]
    L.append(f"- **F3 pregame player props:** n={fp.get('n_legs_settled')}, dates={fp.get('n_dates')}, games={fp.get('n_games')}, "
             f"dnp_dropped={fp.get('n_dnp_dropped')}, box_cov={fmt(fp.get('box_covered'),3)}, "
             f"circadian_join_cov={fmt(fp.get('circadian_join_cov'),3)}, vet_starter_rows={fp.get('vet_starter_rows')}.")
    fl = cov["f3_live"]
    L.append(f"- **F3 live halftime panel:** earliest period==3 snapshot per event; lines={fl.get('n_lines_after_join', fl.get('n_lines'))}, "
             f"events={fl.get('n_events_final')}, ET dates={fl.get('n_dates_final')}, markets={fl.get('markets')}, "
             f"h1_join_cov={fmt(fl.get('h1_join_cov'),3)}.")
    L.append("- **Guardrail 2 (ET):** all UTC timestamps converted to America/New_York ET `slate_date`; Nov 28-29 excluded.")
    L.append(f"- **Circadian index definition:** {r['circadian_index']['definition']}")
    L.append("")
    L.append("## 2. Mechanism tests")
    m2 = r["mechanism_2h"]
    L.append(f"### 2.1 2025-26 2H-minus-1H fade (games={m2['n_games']})")
    L.append(f"- Conditional fade cells={m2['n_cells']}; negative-and-significant fade cells={m2['n_neg_sig']}.")
    L.append("| outcome | feature | n | coef | CI95 (gid) | p |")
    L.append("|---|---|---|---|---|---|")
    for c in m2["top"][:12]:
        L.append(f"| {c['outcome']} | {c['feature']} | {c['n']} | {fmt_d(c['coef'])} | {ci_str(c['ci95'])} | {fmt(c['p'],3)} |")
    mq = r["mechanism_q1"]
    L.append("")
    L.append(f"### 2.2 2024-26 1Q scoring drop (games with Q1 outcome)")
    L.append(f"- Q1 mechanism cells={mq['n_cells']}; negative-and-significant drop cells={mq['n_neg_sig']}.")
    L.append("| outcome | feature | n | coef | CI95 (gid) | p |")
    L.append("|---|---|---|---|---|---|")
    for c in mq["top"][:12]:
        L.append(f"| {c['outcome']} | {c['feature']} | {c['n']} | {fmt_d(c['coef'])} | {ci_str(c['ci95'])} | {fmt(c['p'],3)} |")
    L.append("")
    L.append("## 3. Historical F1/F2 OOS vs B1_market_close")
    for task in ("q1_total", "total", "spread"):
        res = r["historical_oos"].get(task, {})
        L.append(f"### {task}")
        L.append("| Fold | n_train_g | n_test_g | test dates | B1 Brier | B1 logloss | sigma | df |")
        L.append("|---|---|---|---|---|---|---|---|")
        for fk in ("F1", "F2"):
            z = res.get(fk)
            if not z:
                continue
            L.append(f"| {fk} | {z['n_train']} | {z['n_test']} | {z['n_test_dates']} | {fmt(z['brier_base'])} | "
                     f"{fmt(z['logloss_base'])} | {fmt(z['b1_sigma'],3)} | {fmt(z['b1_df'],1)} |")
        tops = []
        for fk in ("F1", "F2"):
            z = res.get(fk)
            if z and z.get("top"):
                for t in z["top"][:6]:
                    tops.append((fk, t))
        if tops:
            L.append("| Fold | Feature | dBrier | dLogLoss | coef |")
            L.append("|---|---|---|---|---|")
            for fk, t in tops:
                L.append(f"| {fk} | {t['feature']} | {fmt_d(t['delta_brier'])} | {fmt_d(t['delta_logloss'])} | {fmt_d(t['coef'])} |")
        L.append("")
    supp = r.get("supplementary_2025_26", {})
    if supp:
        L.append("### Supplementary 2025-26 chronological split (1H total / Q1 total)")
        for task, byfk in supp.items():
            for fk, z in byfk.items():
                L.append(f"- **{task}** ({fk}): n_test={z['n_test']} games={z['n_test_games']} dates={z['n_test_dates']} "
                         f"B1 Brier={fmt(z['brier_base'])} logloss={fmt(z['logloss_base'])}; top={[(t['feature'], round(t['delta_brier'],6)) for t in z['top'][:5]]}")
        L.append("")
    L.append("## 4. Historical consensus_main veteran fade props (F1/F2)")
    hpr = r.get("historical_props_oos", {})
    for fk in ("F1", "F2"):
        z = hpr.get(fk)
        if not z:
            continue
        L.append(f"- **{fk}:** n_test={z['n_test']} games={z['n_test_games']} dates={z['n_test_dates']} "
                 f"B1 Brier={fmt(z['brier_base'])} logloss={fmt(z['logloss_base'])}; "
                 f"top={[(t['feature'], round(t['delta_brier'],6)) for t in z['top'][:5]]}")
    hroi = r.get("historical_props_roi_descriptive", [])
    if hroi:
        L.append("")
        L.append("Descriptive F1-F2 consensus_main under-side ROI (real-vig closing ask, exact ceil fee):")
        L.append("| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for a in hroi:
            L.append(f"| {a['arm']} | {a['n']} | {a['n_games']} | {a['n_dates']} | {fmt(a['hit_rate'],3)} | "
                     f"{fmt(a['mean_ask'],3)} | {fmt(a['roi'],4,True)} | {ci_str(a['ci_gid'],4,True)} | {ci_str(a['ci_date'],4,True)} |")
    L.append("")
    L.append("## 5. F3 Dec-2026 real-ask taker arms (exact ceil 0.07 fee)")
    for key, title in (("f3_total_arms", "Pregame KXNBATOTAL"),
                       ("f3_spread_arms", "Pregame KXNBASPREAD"),
                       ("f3_props_arms", "Pregame player props (veteran starter fade)"),
                       ("f3_live_arms", "Live halftime (2H) TOTAL/SPREAD")):
        o = r.get(key, {})
        u = o.get("uncond", {})
        L.append(f"### {title}")
        if u:
            L.append(f"- Unconditional: n={u.get('n')}, games={u.get('n_games')}, dates={u.get('n_dates')}, "
                     f"hit={fmt(u.get('hit_rate'),3)}, mean_ask={fmt(u.get('mean_ask'),3)}, "
                     f"ROI={fmt(u.get('roi'),4,True)} gidCI={ci_str(u.get('ci_gid'),4,True)} dateCI={ci_str(u.get('ci_date'),4,True)}.")
        arms = o.get("arms", [])
        if arms:
            L.append("| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI |")
            L.append("|---|---|---|---|---|---|---|---|---|")
            for a in arms:
                L.append(f"| {a['arm']} | {a['n']} | {a['n_games']} | {a['n_dates']} | {fmt(a['hit_rate'],3)} | "
                         f"{fmt(a['mean_ask'],3)} | {fmt(a['roi'],4,True)} | {ci_str(a['ci_gid'],4,True)} | {ci_str(a['ci_date'],4,True)} |")
        L.append("")
    sh = r.get("shadow_maker", {})
    L.append("## 6. Guardrail-3 shadow maker diagnostic")
    L.append(f"- No maker-priced ROI or |Delta_AS| gate claim is made: shadow_sim cache has "
             f"{sh.get('shadow_dates')} ET dates (<15-date gate), so maker fill-conditional cells are diagnostic only.")
    L.append(f"- ok={sh.get('ok')}, shadow_cache_rows={sh.get('shadow_cache_rows')}, shadow ET dates={sh.get('shadow_dates')}, "
             f"NBA rows={sh.get('nba_rows')}, NBA dates={sh.get('nba_dates')}.")
    for nm, val in (sh.get("cells") or {}).items() if isinstance(sh.get("cells"), dict) else []:
        pass
    if isinstance(sh.get("cells"), dict):
        for nm, c in sh["cells"].items():
            if not c:
                continue
            L.append(f"- **{nm}**: n={c.get('n')}, dates={c.get('n_dates')}, fills(bid)={c.get('n_fill_bid')}, "
                     f"fill_rate={fmt(c.get('fill_rate_bid'),3)}, y_all={fmt(c.get('y_all'),4)}, y_fill={fmt(c.get('y_fill_bid'),4)}, "
                     f"AS={fmt(c.get('adverse_vs_all_bid'),4)}, ROI_fill={fmt(c.get('roi_fill_bid'),4,True)} "
                     f"gidCI={ci_str(c.get('ci_gid_bid'),4,True)}; 1c fills={c.get('n_fill_1c')} ROI_fill_1c={fmt(c.get('roi_fill_1c'),4,True)}.")
    L.append("")
    fe = r.get("frozen_eval", {})
    L.append("## 7. Frozen evaluator + blind recompute")
    L.append(f"- Primary F3 prediction table: variant={fe.get('variant_id')}, raw_rc={fe.get('raw_rc')}, "
             f"blind_result={fe.get('blind_result')}, metrics={json.dumps(fe.get('metrics', {}))}.")
    L.append("- Temp prediction CSV/claims deleted after evaluation; only compact JSON/MD/scripts remain.")
    L.append("")
    L.append("## 8. Multiplicity and gate verdict")
    fs = r["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']} (finite p={fs['n_finite_p']}); BH q<=0.05={fs['n_sig_bh_005']}; "
             f"Holm p<=0.05={fs['n_sig_holm_005']}; B={r['bootstrap_B']} gid/ET-date clustered bootstrap.")
    L.append(f"- Hist F1 checks={v['hist_f1_checks']}; F2 checks={v['hist_f2_checks']}; hist_score_pass={v['hist_score_pass']}.")
    L.append(f"- F3 ROI pass={v['f3_roi_pass']}; pass arms={v['f3_pass_arms']}.")
    L.append(f"- Best F1/F2 dBrier={fmt_d(v['best_hist_dbrier'])} ({v['best_hist_cell']}, q_BH={fmt(v['best_hist_q_bh'],3)}, n={v['best_hist_n']}); "
             f"best F3 ROI={fmt(v['best_f3_roi'],4,True)} ({v['best_f3_arm']}, n={v['best_f3_n']}, dates={v['best_f3_n_dates']}, q_BH={fmt(v['best_f3_q_bh'],3)}).")
    L.append(f"- **EDGE={v['EDGE']}**, **DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}**, **Verdict={v['verdict']}**.")
    L.append(f"- Diagnosis: {v['data_limit']}")
    L.append("")
    L.append("Guardrails: read-only derived inputs; odds_hist.db opened read-only via DuckDB; no live wiring/API/secrets/bets/git push.")
    L.append("")
    with open(MD_PATH, "w") as fh:
        fh.write("\n".join(L))


def append_master(r):
    v = r["verdict"]
    cov = r["coverage"]
    fs = r["formal_summary"]
    lines = [
        f"## FBQ-526 verified summary ({datetime.utcnow().strftime('%Y-%m-%d')})",
        f"1. **Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}; formal={fs['n_tests']}, "
        f"BH q<=0.05={fs['n_sig_bh_005']}, Holm p<=0.05={fs['n_sig_holm_005']}; B={r['bootstrap_B']} gid/ET-date clustered bootstrap; "
        f"F3 coverage gate={v['f3_coverage_gate']}).",
        f"2. **Data/guardrails:** historical games n={cov['hist_games']['n']} (Q1 outcomes via player_q1 PBP validated r=0.99998; "
        f"Q1 cov by season {cov['hist_games']['q1_cov_by_season']}; 1H splits 2025-26 only {cov['hist_games']['h1_split_by_season']}); "
        f"F3 real-ask panels TOTAL legs={cov['f3_total'].get('n_legs')}, SPREAD legs={cov['f3_spread'].get('n_legs')}, "
        f"props legs={cov['f3_props'].get('n_legs_settled')}, live halftime lines={cov['f3_live'].get('n_lines_after_join')}; "
        "translated_main_fair used=0, ET slate_date joins, Nov 28-29 excluded.",
        f"3. **F1/F2 OOS vs B1_market_close (circadian index):** hist_score_pass={v['hist_score_pass']}; "
        f"F1 checks={v['hist_f1_checks']}; F2 checks={v['hist_f2_checks']}; best dBrier={fmt_d(v['best_hist_dbrier'])} "
        f"({v['best_hist_cell']}, q_BH={fmt(v['best_hist_q_bh'],3)}); 2025-26 1H/2H mechanism neg-sig fade cells="
        f"{r['mechanism_2h'].get('n_neg_sig')} of {r['mechanism_2h'].get('n_cells')}; Q1 mechanism neg-sig="
        f"{r['mechanism_q1'].get('n_neg_sig')} of {r['mechanism_q1'].get('n_cells')}.",
        f"4. **F3 Dec-2026 real Kalshi asks & maker:** f3_roi_pass={v['f3_roi_pass']}, pass_arms={v['f3_pass_arms']}; "
        f"best F3 ROI={fmt(v['best_f3_roi'],4,True)} ({v['best_f3_arm']}, n={v['best_f3_n']}, dates={v['best_f3_n_dates']}); "
        f"shadow maker diagnostic ok={r.get('shadow_maker',{}).get('ok')} ET dates={r.get('shadow_maker',{}).get('shadow_dates')} (<15) "
        "=> no maker claim.",
        f"5. **Artifacts/guardrails:** `fbq526_nba_custom_circadian_travel_early_tip_fatigue_index.py`, "
        f"`fbq526_nba_custom_circadian_travel_early_tip_fatigue_index.json`, `.md`; frozen_evaluator+blind_recompute="
        f"{r.get('frozen_eval',{}).get('blind_result')} (n={r.get('frozen_eval',{}).get('metrics',{}).get('n')}) with temp prediction dumps deleted; "
        "read-only SQLite/parquet only; no live wiring/API/secrets/bets/git push.",
    ]
    try:
        text = open(MASTER_PATH).read() if os.path.exists(MASTER_PATH) else ""
        pat = re.compile(r"\n?## FBQ-526 verified summary \([^)]*\)\n(?:[1-5]\.[^\n]*\n){5}")
        text = pat.sub("", text).rstrip() + "\n"
        tmp = MASTER_PATH + ".fbq526.tmp"
        with open(tmp, "w") as fh:
            fh.write(text + "\n" + "\n".join(lines) + "\n")
        os.replace(tmp, MASTER_PATH)
    except Exception as e:
        log(f"MASTER_FINDINGS append failed: {e}")


def cleanup_work():
    try:
        for p in [PRED_PATH, os.path.join(WORK, "frozen_eval.json"), os.path.join(WORK, "claims.json")]:
            if os.path.exists(p):
                os.remove(p)
        for p in glob.glob(os.path.join(WORK, "*")):
            try:
                os.remove(p)
            except Exception:
                pass
        try:
            os.rmdir(WORK)
        except Exception:
            pass
        # remove empty helper work dirs created by module imports
        for d in ("fbq513_work", "fbq472_work", "fbq526_embed"):
            dd = os.path.join(RUN, d)
            try:
                if os.path.isdir(dd) and len(os.listdir(dd)) == 0:
                    os.rmdir(dd)
            except Exception:
                pass
    except Exception:
        pass


if __name__ == "__main__":
    main()
