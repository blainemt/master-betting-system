#!/usr/bin/env python3
"""FBQ-387 - Cross-Book Opening Dispersion, Sharp-vs-Soft Book Lead-Lag &
Schedule-Regime CLV in odds_hist.db (>6h Open to <1h Close).

Research only. Read-only SQLite URI on data/odds_hist.db. Derived parquet
inputs read-only. No bets, no trading APIs, no live processes, no secrets.
Outputs only under research/freebuff_runs/. No raw prediction dumps retained.
"""
from __future__ import annotations

import json
import math
import os
import sqlite3
import time
import warnings
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

try:
    import lightgbm as lgb
except Exception as exc:  # pragma: no cover
    lgb = None
    print("WARNING: lightgbm unavailable:", exc, flush=True)

warnings.filterwarnings("ignore")

HERE = "/workspace/master-betting/research/freebuff_runs"
ODDS_DB = "/workspace/master-betting/data/odds_hist.db"
STEM = "fbq387_cross_book_open_dispersion_sharp_soft_leadlag_clv_odds_hist"
OUT_JSON = os.path.join(HERE, f"{STEM}.json")
OUT_MD = os.path.join(HERE, f"{STEM}.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
COMBO_JSONL = "/workspace/master-betting/data/real_kalshi_combos.jsonl"
FWD_LEGS = os.path.join(HERE, "fs_parlay_forward_legs.parquet")

STUDY = "FBQ-387"
SEED = 3872026
B_BOOT = 1000
BAD_MMDD = ("11-28", "11-29")
EARLY_H = 6.0
CLOSE_H = 1.0
MIN_NBOOKS = 2
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
SPREAD_MAX = 0.05
SPREAD_STRESS = (0.01, 0.02)
RIDGE_ALPHA = 10.0
L2_LOGIT = 1.0
CLV_DELTA_CLIP = 2.0

SPORT_MAP = {
    "basketball_nba": "NBA",
    "icehockey_nhl": "NHL",
    "americanfootball_nfl": "NFL",
}
MARKETS = {
    "basketball_nba": ["player_points", "player_thresholds", "player_rebounds", "player_assists", "player_threes"],
    "icehockey_nhl": ["player_shots_on_goal", "player_points"],
    "americanfootball_nfl": ["player_reception_yds", "player_receptions", "player_rush_yds"],
}
SEASONS_FIT = ("2024-25", "2025-26")

FEATURES = [
    "logit_p_open", "sharp_minus_consensus", "max_minus_min", "book_iqr",
    "nbooks_open", "nbooks_2", "nbooks_3", "nbooks_ge4",
    "vig_skew_open", "overround_open", "lead_open", "open24_flag",
    "home", "own_b2b", "rest_diff", "opp_b2b",
    "high_total_slate", "env_z", "sport_NBA", "sport_NHL",
]
MONO_CLV = {"sharp_minus_consensus": 1}
MONO_OUT = {"logit_p_open": 1, "sharp_minus_consensus": 1}
ROI_METRICS = [
    "roi_hold_taker", "roi_hold_maker",
    "roi_exit_taker_s1", "roi_exit_taker_s2",
    "roi_exit_maker_s1", "roi_exit_maker_s2",
]
FAMILY_METRICS = [
    "clv_mean_signed", "clv_corr", "brier_delta", "logloss_delta",
] + ROI_METRICS
CANDIDATES = ["RidgeLogistic", "MonoLightGBM"]
FOLDS = ("F1", "F2")
PLANNED_FAMILY_SIZE = len(CANDIDATES) * len(FOLDS) * 2 * len(FAMILY_METRICS)

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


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
        return v if math.isfinite(v) else None
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def american_to_prob(x):
    x = np.asarray(x, float)
    out = np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, -x / (-x + 100.0), np.nan))
    out = np.where(np.isfinite(x) & (x != 0), out, np.nan)
    return out


def logit_clip(p, eps=1e-6):
    p = np.clip(np.asarray(p, float), eps, 1.0 - eps)
    return logit(p)


def sigmoid(z):
    return expit(np.clip(np.asarray(z, float), -30.0, 30.0))


def fee_vec(p, rate):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def taker_fee(p):
    return fee_vec(p, TAKER_RATE)


def maker_fee(p):
    return fee_vec(p, MAKER_RATE)


def brier(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, holm
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(n)
    out[order] = ranked
    q[ok] = out
    vals = pv[order] * (n - np.arange(n))
    vals = np.maximum.accumulate(vals)
    vals = np.minimum(vals, 1.0)
    ho = np.empty(n)
    ho[order] = vals
    holm[ok] = ho
    return q, holm


def boot_two_sided_p(draws):
    draws = np.asarray(draws, float)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return None
    n = len(draws)
    k_ge = int(np.sum(draws >= 0.0))
    k_le = int(np.sum(draws <= 0.0))
    p_ge = (k_ge + 1.0) / (n + 1.0)
    p_le = (k_le + 1.0) / (n + 1.0)
    return float(min(1.0, 2.0 * min(p_ge, p_le)))


def boot_cluster_mean(x, clusters, B=B_BOOT, seed=0):
    x = np.asarray(x, float)
    ok = np.isfinite(x)
    cl = np.asarray(clusters, str)[ok]
    x = x[ok]
    if len(x) == 0:
        return {"n": 0, "n_clusters": 0, "estimate": None, "ci": [None, None], "p": None}
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(x)), "n_clusters": int(C), "estimate": float(x.mean()),
                "ci": [None, None], "p": None}
    sums = np.bincount(codes, weights=x, minlength=C)
    cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ cnt
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, (W @ sums) / np.where(den > 0, den, 1.0), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"n": int(len(x)), "n_clusters": int(C), "estimate": float(x.mean()),
                "ci": [None, None], "p": None}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(len(x)), "n_clusters": int(C), "estimate": float(x.mean()),
            "ci": [float(lo), float(hi)], "p": boot_two_sided_p(draws)}


def boot_cluster_ratio(profit, capital, clusters, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    ok = np.isfinite(profit) & np.isfinite(capital) & (capital > 0)
    cl = np.asarray(clusters, str)[ok]
    profit = profit[ok]
    capital = capital[ok]
    if len(profit) == 0 or capital.sum() <= 0:
        return {"n": 0, "n_clusters": 0, "estimate": None, "ci": [None, None], "p": None}
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(profit)), "n_clusters": int(C),
                "estimate": float(profit.sum() / capital.sum()), "ci": [None, None], "p": None}
    P = np.bincount(codes, weights=profit, minlength=C)
    Cap = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ Cap
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, (W @ P) / np.where(den > 0, den, 1.0), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"n": int(len(profit)), "n_clusters": int(C),
                "estimate": float(profit.sum() / capital.sum()), "ci": [None, None], "p": None}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(len(profit)), "n_clusters": int(C),
            "estimate": float(profit.sum() / capital.sum()),
            "ci": [float(lo), float(hi)], "p": boot_two_sided_p(draws)}


def boot_cluster_corr(x, y, clusters, B=B_BOOT, seed=0):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    cl = np.asarray(clusters, str)[ok]
    x = x[ok]
    y = y[ok]
    if len(x) < 3:
        return {"n": int(len(x)), "n_clusters": 0, "estimate": None, "ci": [None, None], "p": None}
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or x.std() <= 1e-12 or y.std() <= 1e-12:
        return {"n": int(len(x)), "n_clusters": int(C), "estimate": None,
                "ci": [None, None], "p": None}
    cnt = np.bincount(codes, minlength=C).astype(float)
    sx = np.bincount(codes, weights=x, minlength=C)
    sy = np.bincount(codes, weights=y, minlength=C)
    sxx = np.bincount(codes, weights=x * x, minlength=C)
    syy = np.bincount(codes, weights=y * y, minlength=C)
    sxy = np.bincount(codes, weights=x * y, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ cnt
    with np.errstate(divide="ignore", invalid="ignore"):
        mx = (W @ sx) / den
        my = (W @ sy) / den
        vx = (W @ sxx) / den - mx * mx
        vy = (W @ syy) / den - my * my
        cov = (W @ sxy) / den - mx * my
        draws = np.where((vx > 1e-18) & (vy > 1e-18), cov / np.sqrt(vx * vy), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"n": int(len(x)), "n_clusters": int(C), "estimate": None,
                "ci": [None, None], "p": None}
    point = float(np.corrcoef(x, y)[0, 1])
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"n": int(len(x)), "n_clusters": int(C), "estimate": point,
            "ci": [float(lo), float(hi)], "p": boot_two_sided_p(draws)}


def cluster_pair_mean(values, gid, date, B=B_BOOT, seed=0):
    g = boot_cluster_mean(values, gid, B=B, seed=seed + 11)
    d = boot_cluster_mean(values, date, B=B, seed=seed + 23)
    return {"estimate": g["estimate"], "n": g["n"], "gid": g, "date": d,
            "p_cons": max([p for p in (g["p"], d["p"]) if p is not None]) if (g["p"] is not None or d["p"] is not None) else None}


def cluster_pair_ratio(profit, capital, gid, date, B=B_BOOT, seed=0):
    g = boot_cluster_ratio(profit, capital, gid, B=B, seed=seed + 41)
    d = boot_cluster_ratio(profit, capital, date, B=B, seed=seed + 47)
    return {"estimate": g["estimate"], "n": g["n"], "gid": g, "date": d,
            "p_cons": max([p for p in (g["p"], d["p"]) if p is not None]) if (g["p"] is not None or d["p"] is not None) else None}


def cluster_pair_corr(x, y, gid, date, B=B_BOOT, seed=0):
    g = boot_cluster_corr(x, y, gid, B=B, seed=seed + 31)
    d = boot_cluster_corr(x, y, date, B=B, seed=seed + 37)
    return {"estimate": g["estimate"], "n": g["n"], "gid": g, "date": d,
            "p_cons": max([p for p in (g["p"], d["p"]) if p is not None]) if (g["p"] is not None or d["p"] is not None) else None}


# ---------------------------------------------------------------------------
# Data loading and panel construction
# ---------------------------------------------------------------------------
def load_odds():
    uri = f"file:{ODDS_DB}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        q = pd.read_sql_query(
            "select sport,event_id,commence_time,home,away,snapshot_ts,book,market,"
            "player,line,over_price,under_price from prop_lines "
            "where sport in ('basketball_nba','icehockey_nhl','americanfootball_nfl')", con)
    finally:
        con.close()
    raw_n = len(q)
    q["commence_time"] = pd.to_datetime(q["commence_time"], utc=True)
    q["snapshot_ts"] = pd.to_datetime(q["snapshot_ts"], utc=True)
    q["lead_h"] = (q["commence_time"] - q["snapshot_ts"]).dt.total_seconds() / 3600.0
    q["p_over"] = american_to_prob(q["over_price"])
    q["p_under"] = american_to_prob(q["under_price"])
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    valid = (np.isfinite(q["p_over"]) & np.isfinite(q["p_under"]) &
             (q["p_over"] > 0) & (q["p_over"] < 1) &
             (q["p_under"] > 0) & (q["p_under"] < 1) &
             q["line"].notna() & np.isfinite(q["lead_h"]) & (q["lead_h"] >= 0.0))
    q = q[valid].copy()
    q["p_novig"] = q["p_over"] / (q["p_over"] + q["p_under"])
    q["overround"] = q["p_over"] + q["p_under"] - 1.0
    q["vig_skew"] = q["p_over"] - q["p_under"] + 1.0 - 2.0 * q["p_novig"]
    et = q["commence_time"].dt.tz_convert("America/New_York")
    q["date"] = et.dt.tz_localize(None).dt.strftime("%Y-%m-%d")
    q["season"] = np.where(
        et.dt.month >= 7,
        et.dt.year.astype(str) + "-" + ((et.dt.year + 1) % 100).astype(str).str.zfill(2),
        (et.dt.year - 1).astype(str) + "-" + (et.dt.year % 100).astype(str).str.zfill(2))
    bad = q["date"].str.slice(5, 10).isin(BAD_MMDD)
    excluded_bad = int(bad.sum())
    q = q[~bad].copy()
    audit = {
        "raw_rows_selected": int(raw_n),
        "valid_price_line_lead_rows": int(len(q) + excluded_bad),
        "excluded_bad_mmdd_rows": excluded_bad,
        "used_rows": int(len(q)),
    }
    return q, audit


def load_outcomes():
    parts = []
    # NBA
    d = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    d["event_id"] = d["event_id"].astype(str)
    d["market"] = d["market"].astype(str)
    d["player"] = d["player"].astype(str)
    d = d.sort_values(["event_id", "market", "player", "actual"], ascending=[True, True, True, False])
    d = d.drop_duplicates(["event_id", "market", "player"], keep="first")
    p = pd.DataFrame({
        "sport": "basketball_nba", "event_id": d["event_id"], "market": d["market"],
        "player": d["player"], "actual": pd.to_numeric(d["actual"], errors="coerce"),
        "gid": d["gid"].astype(str),
        "player_home": pd.to_numeric(d["home"], errors="coerce"),
        "own_rest": pd.to_numeric(d["rest_days"], errors="coerce"),
        "own_b2b": pd.to_numeric(d["b2b"], errors="coerce"),
        "opp_b2b": pd.to_numeric(d["opp_b2b"], errors="coerce"),
        "opp_rest": pd.to_numeric(d["rest_days"], errors="coerce") - pd.to_numeric(d["rest_adv"], errors="coerce"),
        "env_proxy": pd.to_numeric(d["pace_game"], errors="coerce"),
        "env_proxy_kind": "team_pace_game_rolling",
    })
    parts.append(p)
    # NHL
    d = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"))
    d["event_id"] = d["event_id"].astype(str)
    d["market"] = d["market"].astype(str)
    d["player"] = d["player"].astype(str)
    d = d.sort_values(["event_id", "market", "player", "line", "actual"],
                      ascending=[True, True, True, True, False])
    d = d.drop_duplicates(["event_id", "market", "player"], keep="first")
    env = (pd.to_numeric(d["team_gf10"], errors="coerce") + pd.to_numeric(d["team_ga10"], errors="coerce") +
           pd.to_numeric(d["opp_team_gf10"], errors="coerce") + pd.to_numeric(d["opp_team_ga10"], errors="coerce")) / 4.0
    p = pd.DataFrame({
        "sport": "icehockey_nhl", "event_id": d["event_id"], "market": d["market"],
        "player": d["player"], "actual": pd.to_numeric(d["actual"], errors="coerce"),
        "gid": d["gid"].astype(str),
        "player_home": pd.to_numeric(d["home"], errors="coerce"),
        "own_rest": pd.to_numeric(d["rest"], errors="coerce"),
        "own_b2b": pd.to_numeric(d["b2b"], errors="coerce"),
        "opp_b2b": pd.to_numeric(d["opp_b2b"], errors="coerce"),
        "opp_rest": pd.to_numeric(d["opp_rest"], errors="coerce"),
        "env_proxy": env,
        "env_proxy_kind": "rolling_team_and_opp_gf_ga10",
    })
    parts.append(p)
    # NFL
    d = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"))
    d["event_id"] = d["event_id"].astype(str)
    d["market"] = d["market"].astype(str)
    d["player"] = d["player"].astype(str)
    d = d.sort_values(["event_id", "market", "player", "line", "actual"],
                      ascending=[True, True, True, True, False])
    d = d.drop_duplicates(["event_id", "market", "player"], keep="first")
    home = pd.to_numeric(d["home"], errors="coerce")
    team_rest = pd.to_numeric(d["team_rest"], errors="coerce")
    home_rest = pd.to_numeric(d["home_rest"], errors="coerce")
    away_rest = pd.to_numeric(d["away_rest"], errors="coerce")
    opp_rest = np.where(home.to_numpy(float) == 1.0, away_rest.to_numpy(float), home_rest.to_numpy(float))
    p = pd.DataFrame({
        "sport": "americanfootball_nfl", "event_id": d["event_id"], "market": d["market"],
        "player": d["player"], "actual": pd.to_numeric(d["actual"], errors="coerce"),
        "gid": d["gid"].astype(str),
        "player_home": home,
        "own_rest": team_rest,
        "own_b2b": np.where(team_rest.to_numpy(float) <= 4.0, 1.0, 0.0),
        "opp_b2b": np.where(opp_rest <= 4.0, 1.0, 0.0),
        "opp_rest": opp_rest,
        "env_proxy": pd.to_numeric(d["total_line"], errors="coerce"),
        "env_proxy_kind": "pregame_game_total_line",
    })
    parts.append(p)
    out = pd.concat(parts, ignore_index=True)
    return out


def build_panel(q):
    ek = ["sport", "event_id", "market", "player"]
    early = q[q["lead_h"] > EARLY_H].copy()
    early["leg_max_lead"] = early.groupby(ek)["lead_h"].transform("max")
    eb = early[early["lead_h"] >= early["leg_max_lead"] - 1e-6].copy()
    # main line: line with maximum distinct books at earliest early snapshot; tie by closeness to median line
    med_line = eb.groupby(ek)["line"].transform("median")
    eb["line_dist"] = (eb["line"] - med_line).abs()
    tmp = (eb.groupby(ek + ["line"])
           .agg(nb=("book", "nunique"), medp=("p_novig", "median"),
                line_dist=("line_dist", "first"))
           .reset_index())
    tmp = tmp.sort_values(ek + ["nb", "line_dist", "line"], ascending=[True]*4 + [False, True, True])
    ml = tmp.drop_duplicates(ek, keep="first")[ek + ["line"]].rename(columns={"line": "main_line"})
    eb = eb.merge(ml, on=ek, how="inner")
    em = eb[eb["line"] == eb["main_line"]].copy()
    open_books = em[ek + ["book", "p_novig", "p_over", "p_under", "line", "lead_h"]].copy()

    agg = em.groupby(ek, as_index=False).agg(
        p_open=("p_novig", "mean"),
        nbooks_open=("book", "nunique"),
        ask_over_open=("p_over", "mean"),
        ask_under_open=("p_under", "mean"),
        overround_open=("overround", "mean"),
        vig_skew_open=("vig_skew", "mean"),
        lead_open=("lead_h", "mean"),
        p_max=("p_novig", "max"),
        p_min=("p_novig", "min"),
        q25=("p_novig", lambda s: float(np.percentile(s, 25))),
        q75=("p_novig", lambda s: float(np.percentile(s, 75))),
        p_std=("p_novig", "std"),
    )
    agg["max_minus_min"] = agg["p_max"] - agg["p_min"]
    agg["book_iqr"] = agg["q75"] - agg["q25"]
    agg = agg.merge(ml, on=ek, how="left")
    agg = agg[agg["nbooks_open"] >= MIN_NBOOKS].copy()

    # close same-line consensus (<1h)
    close = q[q["lead_h"] < CLOSE_H].copy()
    close["close_min_lead"] = close.groupby(ek + ["line"])["lead_h"].transform("min")
    cb = close[close["lead_h"] <= close["close_min_lead"] + 1e-6].copy()
    cb = cb.merge(ml, on=ek, how="inner")
    cb = cb[cb["line"] == cb["main_line"]].copy()
    cl = cb.groupby(ek, as_index=False).agg(
        p_close=("p_novig", "mean"),
        nbooks_close=("book", "nunique"),
        ask_over_close=("p_over", "mean"),
        ask_under_close=("p_under", "mean"),
        lead_close=("lead_h", "mean"),
    )
    panel = agg.merge(cl, on=ek, how="left")

    # event metadata
    evmeta = (q[["sport", "event_id", "commence_time", "home", "away", "date", "season"]]
              .drop_duplicates(["sport", "event_id"]))
    panel = panel.merge(evmeta, on=["sport", "event_id"], how="left")

    # outcomes + regimes
    od = load_outcomes()
    panel = panel.merge(od.drop(columns=[c for c in ["env_proxy_kind"] if c in od.columns]),
                        on=ek, how="left")
    panel["line"] = panel["main_line"]
    panel["y_over"] = np.where(panel["actual"].notna() & panel["line"].notna(),
                               np.where(panel["actual"] > panel["line"], 1.0,
                                        np.where(panel["actual"] < panel["line"], 0.0, np.nan)),
                               np.nan)
    coverage = {
        "early_rows_gt6h": int(len(early)),
        "earliest_batch_rows": int(len(eb)),
        "main_line_rows": int(len(em)),
        "main_line_legs": int(em.groupby(ek).ngroups),
        "panel_legs_nbooks_ge2": int(len(agg)),
        "panel_legs_with_close": int(panel["p_close"].notna().sum()),
        "panel_legs_close_pct": float(panel["p_close"].notna().mean() * 100.0) if len(panel) else None,
        "panel_legs_matched_actual": int(panel["actual"].notna().sum()),
        "panel_legs_matched_actual_pct": float(panel["actual"].notna().mean() * 100.0) if len(panel) else None,
        "by_sport_season": {},
    }
    for (sp, seas), g in panel.groupby(["sport", "season"]):
        coverage["by_sport_season"][f"{sp}|{seas}"] = {
            "rows": int(len(g)),
            "games": int(g["event_id"].nunique()),
            "dates": int(g["date"].nunique()),
            "with_close": int(g["p_close"].notna().sum()),
            "matched_actual": int(g["actual"].notna().sum()),
            "nbooks_2": int((g["nbooks_open"] == 2).sum()),
            "nbooks_3": int((g["nbooks_open"] == 3).sum()),
            "nbooks_ge4": int((g["nbooks_open"] >= 4).sum()),
            "lead_open_min": float(g["lead_open"].min()) if len(g) else None,
            "lead_open_max": float(g["lead_open"].max()) if len(g) else None,
            "markets": {str(k): int(v) for k, v in g["market"].value_counts().sort_index().items()},
        }
    return panel, open_books, coverage


# ---------------------------------------------------------------------------
# Feature engineering (train-only book sharpness, scaling, medians)
# ---------------------------------------------------------------------------
def fit_book_sharpness(train_df, open_books, ek):
    tr = train_df[train_df["p_close"].notna()][ek + ["p_close"]].copy()
    if len(tr) == 0:
        return [], []
    ob = open_books.merge(tr, on=ek, how="inner")
    rows = []
    for book, g in ob.groupby("book"):
        if len(g) < 20:
            continue
        x = g["p_novig"].to_numpy(float)
        y = g["p_close"].to_numpy(float)
        if x.std() <= 1e-12 or y.std() <= 1e-12:
            continue
        corr = float(np.corrcoef(x, y)[0, 1])
        mae = float(np.mean(np.abs(x - y)))
        rows.append({"book": str(book), "n": int(len(g)), "closing_line_corr": corr, "close_mae": mae})
    rows = sorted(rows, key=lambda r: (-r["closing_line_corr"], r["close_mae"], r["book"]))
    top = [r["book"] for r in rows[:2]]
    return rows, top


def attach_sharp(df, open_books, sharp_books, ranking, ek):
    out = df.copy()
    if sharp_books:
        sb = open_books[open_books["book"].isin(sharp_books)]
        sh = sb.groupby(ek, as_index=False)["p_novig"].mean().rename(columns={"p_novig": "p_sharp"})
        out = out.merge(sh, on=ek, how="left")
        need = out["p_sharp"].isna()
        if need.any():
            rank_map = {r["book"]: i for i, r in enumerate(ranking)}
            obr = open_books.copy()
            obr["book_rank"] = obr["book"].map(rank_map)
            obr = obr[obr["book_rank"].notna()]
            best = (obr.sort_values(ek + ["book_rank"])
                    .drop_duplicates(ek, keep="first")[ek + ["p_novig"]]
                    .rename(columns={"p_novig": "p_sharp_fb"}))
            out = out.merge(best, on=ek, how="left")
            out["p_sharp"] = out["p_sharp"].fillna(out["p_sharp_fb"])
            out = out.drop(columns=["p_sharp_fb"])
        out["sharp_fallback"] = need
    else:
        out["p_sharp"] = np.nan
        out["sharp_fallback"] = True
    has = out["p_sharp"].notna()
    out["sharp_minus_consensus"] = 0.0
    out.loc[has, "sharp_minus_consensus"] = (
        logit_clip(out.loc[has, "p_sharp"]) - logit_clip(out.loc[has, "p_open"]))
    return out


def make_base_features(df):
    out = df.copy()
    out["logit_p_open"] = logit_clip(out["p_open"])
    out["nbooks_2"] = (out["nbooks_open"] == 2).astype(float)
    out["nbooks_3"] = (out["nbooks_open"] == 3).astype(float)
    out["nbooks_ge4"] = (out["nbooks_open"] >= 4).astype(float)
    out["open24_flag"] = (out["lead_open"] > 12.0).astype(float)
    out["home"] = out["player_home"]
    out["rest_diff"] = out["own_rest"] - out["opp_rest"]
    out["sport_NBA"] = (out["sport"] == "basketball_nba").astype(float)
    out["sport_NHL"] = (out["sport"] == "icehockey_nhl").astype(float)
    return out


def prep_fold_matrices(train, test):
    tr = make_base_features(train)
    te = make_base_features(test)
    # environment proxy: sport-specific train median/std; high-total flag relative to train median
    env_med = {}
    env_mean = {}
    env_std = {}
    for sp_g in sorted(set(tr["sport"])):
        tr_g = tr[tr["sport"] == sp_g]["env_proxy"]
        med = float(tr_g.median()) if tr_g.notna().any() else 0.0
        mean = float(tr_g.mean()) if tr_g.notna().any() else 0.0
        std = float(tr_g.std(ddof=0)) if (tr_g.notna().any() and tr_g.std(ddof=0) > 1e-9) else 1.0
        env_med[sp_g] = med
        env_mean[sp_g] = mean
        env_std[sp_g] = std
    global_med = float(np.median(list(env_med.values()))) if env_med else 0.0
    for d in (tr, te):
        meds = d["sport"].map(env_med).fillna(global_med)
        means = d["sport"].map(env_mean).fillna(global_med)
        stds = d["sport"].map(env_std).fillna(1.0)
        env = d["env_proxy"].fillna(meds)
        d["env_z"] = (env - means) / stds
        d["high_total_slate"] = (env > meds).astype(float)
    # impute with train median, standardize with train stats
    impute = {}
    scaler_mean = {}
    scaler_std = {}
    raw_tr = tr[FEATURES].apply(pd.to_numeric, errors="coerce")
    for c in FEATURES:
        med = float(raw_tr[c].median()) if raw_tr[c].notna().any() else 0.0
        impute[c] = med
        col = raw_tr[c].fillna(med)
        mean = float(col.mean())
        std = float(col.std(ddof=0)) if col.std(ddof=0) > 1e-9 else 1.0
        scaler_mean[c] = mean
        scaler_std[c] = std
    Xtr = np.empty((len(tr), len(FEATURES)), float)
    Xte = np.empty((len(te), len(FEATURES)), float)
    for j, c in enumerate(FEATURES):
        a = pd.to_numeric(tr[c], errors="coerce").fillna(impute[c]).to_numpy(float)
        b = pd.to_numeric(te[c], errors="coerce").fillna(impute[c]).to_numpy(float)
        Xtr[:, j] = (a - scaler_mean[c]) / scaler_std[c]
        Xte[:, j] = (b - scaler_mean[c]) / scaler_std[c]
    meta = {
        "impute_medians": impute,
        "env_medians_by_sport": env_med,
        "feature_mean": scaler_mean,
        "feature_std": scaler_std,
        "sharp_fallback_train": int(tr["sharp_fallback"].sum()),
        "sharp_fallback_test": int(te["sharp_fallback"].sum()),
        "missing_rates_test": {c: float(pd.to_numeric(te[c], errors="coerce").isna().mean()) for c in FEATURES},
    }
    return tr, te, Xtr, Xte, meta


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def fit_offset_logistic(X, y, off, l2=L2_LOGIT):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    Z = np.column_stack([np.ones(len(X)), X])
    k = Z.shape[1]

    def f(b):
        eta = off + Z @ b
        return float(np.mean(np.logaddexp(0.0, eta) - y * eta) + 0.5 * l2 * np.sum(b[1:] ** 2))

    def g(b):
        eta = off + Z @ b
        p = expit(eta)
        gr = Z.T @ (p - y) / len(y)
        gr[1:] += l2 * b[1:]
        return gr

    res = minimize(f, np.zeros(k), jac=g, method="L-BFGS-B", options={"maxiter": 500})
    return res.x


def predict_offset_logistic(b, X, off):
    Z = np.column_stack([np.ones(len(X)), np.asarray(X, float)])
    return expit(np.clip(np.asarray(off, float) + Z @ np.asarray(b, float), -30, 30))


def fit_and_predict_candidate(cand, tr, te, Xtr, Xte):
    out = te.copy()
    y_clv_tr = np.asarray(logit_clip(tr["p_close"]) - logit_clip(tr["p_open"]), float)
    has_clv = np.isfinite(y_clv_tr) & tr["p_close"].notna().to_numpy()
    y_out_tr = tr["y_over"].to_numpy(float)
    has_out = np.isfinite(y_out_tr)
    off_tr = logit_clip(tr["p_open"].to_numpy(float))
    off_te = logit_clip(te["p_open"].to_numpy(float))

    if cand == "RidgeLogistic":
        ridge = Ridge(alpha=RIDGE_ALPHA, random_state=SEED)
        ridge.fit(Xtr[has_clv], y_clv_tr[has_clv])
        delta = np.clip(ridge.predict(Xte), -CLV_DELTA_CLIP, CLV_DELTA_CLIP)
        b = fit_offset_logistic(Xtr[has_out], y_out_tr[has_out], off_tr[has_out], l2=L2_LOGIT)
        p_model = predict_offset_logistic(b, Xte, off_te)
        model_meta = {"clv_model": "Ridge", "ridge_alpha": RIDGE_ALPHA,
                      "outcome_model": "L2 offset logistic", "l2": L2_LOGIT,
                      "n_train_clv": int(has_clv.sum()), "n_train_outcome": int(has_out.sum()),
                      "coef": {c: float(v) for c, v in zip(["intercept"] + FEATURES, b)}}
    else:
        if lgb is None:
            raise RuntimeError("lightgbm required for MonoLightGBM candidate")
        mono_c = [MONO_CLV.get(c, 0) for c in FEATURES]
        mono_o = [MONO_OUT.get(c, 0) for c in FEATURES]
        reg = lgb.LGBMRegressor(
            n_estimators=100, learning_rate=0.05, num_leaves=7, min_child_samples=30,
            subsample=0.8, colsample_bytree=0.8, reg_lambda=5.0, random_state=SEED,
            monotone_constraints=mono_c, verbose=-1, n_jobs=2)
        reg.fit(Xtr[has_clv], y_clv_tr[has_clv])
        delta = np.clip(reg.predict(Xte), -CLV_DELTA_CLIP, CLV_DELTA_CLIP)
        clf = lgb.LGBMClassifier(
            n_estimators=100, learning_rate=0.05, num_leaves=7, min_child_samples=30,
            subsample=0.8, colsample_bytree=0.8, reg_lambda=5.0, random_state=SEED,
            monotone_constraints=mono_o, verbose=-1, n_jobs=2)
        clf.fit(Xtr[has_out], y_out_tr[has_out])
        p_model = clf.predict_proba(Xte)[:, 1]
        model_meta = {"clv_model": "LightGBMRegressor", "outcome_model": "LightGBMClassifier",
                      "mono_constraints_clv": {c: MONO_CLV[c] for c in MONO_CLV},
                      "mono_constraints_outcome": {c: MONO_OUT[c] for c in MONO_OUT},
                      "n_train_clv": int(has_clv.sum()), "n_train_outcome": int(has_out.sum()),
                      "params": {"n_estimators": 100, "learning_rate": 0.05, "num_leaves": 7,
                                 "min_child_samples": 30, "subsample": 0.8,
                                 "colsample_bytree": 0.8, "reg_lambda": 5.0}}
    out["pred_delta_logit"] = delta
    out["p_model"] = np.clip(p_model, 1e-6, 1.0 - 1e-6)
    out["p_pred_close"] = sigmoid(logit_clip(out["p_open"]) + delta)
    return out, model_meta


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------
def select_sides(edge_over, edge_under):
    eo = np.asarray(edge_over, float)
    eu = np.asarray(edge_under, float)
    sel_o = np.isfinite(eo) & (eo > 0.0)
    sel_u = np.isfinite(eu) & (eu > 0.0)
    both = sel_o & sel_u
    take_u = both & (eu > eo)
    sel_o2 = sel_o & ~take_u
    sel_u2 = (sel_u & take_u) | (sel_u & ~sel_o)
    sel = sel_o2 | sel_u2
    return sel, sel_o2[sel]


def roi_record(profit, capital, gid, date, seed, n_sel, n_rows, hit_rate, mean_ask, n_over, n_under, extra=None):
    br = cluster_pair_ratio(profit, capital, gid, date, seed=seed)
    rec = {
        "n_rows": int(n_rows), "n_sel": int(n_sel), "estimate": br["estimate"],
        "gid": br["gid"], "date": br["date"], "p_cons": br["p_cons"],
        "hit_rate": hit_rate, "mean_ask": mean_ask,
        "n_over": int(n_over), "n_under": int(n_under),
    }
    if extra:
        rec.update(extra)
    return rec


def hold_roi(df, fee_fn, seed, n_rows):
    d = df[df["y_over"].notna()].copy()
    if len(d) == 0:
        return roi_record([], [], [], [], seed, 0, 0, None, None, 0, 0)
    p = d["p_model"].to_numpy(float)
    co = d["ask_over_open"].to_numpy(float)
    cu = d["ask_under_open"].to_numpy(float)
    fo = fee_fn(co)
    fu = fee_fn(cu)
    eo = p - (co + fo)
    eu = (1.0 - p) - (cu + fu)
    sel, so = select_sides(eo, eu)
    if sel.sum() == 0:
        return roi_record([], [], d["gid"].to_numpy(str), d["date"].to_numpy(str),
                          seed, 0, len(d), None, None, 0, 0)
    ask = np.where(so, co[sel], cu[sel])
    fee = np.where(so, fo[sel], fu[sel])
    cost = ask + fee
    y = d["y_over"].to_numpy(float)[sel]
    hit = np.where(so, y, 1.0 - y)
    profit = hit - cost
    return roi_record(profit, cost, d["gid"].to_numpy(str)[sel], d["date"].to_numpy(str)[sel],
                      seed, int(sel.sum()), len(d), float(np.mean(hit)), float(np.mean(ask)),
                      int(np.sum(so)), int(np.sum(~so)))


def exit_roi(df, spread, fee_entry_fn, fee_exit_fn, seed, n_rows):
    d = df[df["p_close"].notna()].copy()
    if len(d) == 0:
        return roi_record([], [], [], [], seed, 0, 0, None, None, 0, 0)
    co = d["ask_over_open"].to_numpy(float)
    cu = d["ask_under_open"].to_numpy(float)
    p_open = d["p_open"].to_numpy(float)
    p_pred_close = d["p_pred_close"].to_numpy(float)
    entry_over = co + fee_entry_fn(co)
    entry_under = cu + fee_entry_fn(cu)
    # selection: predicted close probability exceeds opening entry cost (ask + entry fee);
    # actual exit PnL then subtracts spread stress and exit fee.
    eo = p_pred_close - entry_over
    eu = (1.0 - p_pred_close) - entry_under
    sel, so = select_sides(eo, eu)
    if sel.sum() == 0:
        return roi_record([], [], d["gid"].to_numpy(str), d["date"].to_numpy(str),
                          seed, 0, len(d), None, None, 0, 0)
    cost = np.where(so, entry_over[sel], entry_under[sel])
    pc = d["p_close"].to_numpy(float)[sel]
    close_side = np.where(so, pc, 1.0 - pc)
    exit_px = np.clip(close_side - spread, 0.01, 0.99)
    proceeds = exit_px - fee_exit_fn(exit_px)
    profit = proceeds - cost
    return roi_record(profit, cost, d["gid"].to_numpy(str)[sel], d["date"].to_numpy(str)[sel],
                      seed, int(sel.sum()), len(d), float(np.mean(proceeds)),
                      float(np.mean(np.where(so, co[sel], cu[sel]))),
                      int(np.sum(so)), int(np.sum(~so)))


def eval_test(df, seed):
    d = df.copy()
    clv = d[d["p_close"].notna()].copy()
    if len(clv):
        pred_delta = clv["pred_delta_logit"].to_numpy(float)
        move = clv["p_close"].to_numpy(float) - clv["p_open"].to_numpy(float)
        signed = np.sign(pred_delta) * move * 100.0
        clv_mean = cluster_pair_mean(signed, clv["gid"].to_numpy(str), clv["date"].to_numpy(str), seed=seed)
        clv_mean["mean_over_move_cents"] = float(np.mean(move) * 100.0)
        clv_mean["mean_abs_pred_move"] = float(np.mean(np.abs(pred_delta)))
        clv_corr = cluster_pair_corr(pred_delta, move, clv["gid"].to_numpy(str),
                                     clv["date"].to_numpy(str), seed=seed + 100)
    else:
        clv_mean = {"estimate": None, "n": 0, "gid": {"ci": [None, None], "p": None},
                    "date": {"ci": [None, None], "p": None}, "p_cons": None}
        clv_corr = {"estimate": None, "n": 0, "gid": {"ci": [None, None], "p": None},
                    "date": {"ci": [None, None], "p": None}, "p_cons": None}
    sc = d[d["y_over"].notna()].copy()
    if len(sc):
        y = sc["y_over"].to_numpy(float)
        pm = sc["p_model"].to_numpy(float)
        po = sc["p_open"].to_numpy(float)
        db = brier(y, pm) - brier(y, po)
        dl = logloss(y, pm) - logloss(y, po)
        brier_d = cluster_pair_mean(db, sc["gid"].to_numpy(str), sc["date"].to_numpy(str), seed=seed + 200)
        brier_d["brier_model"] = float(np.mean(brier(y, pm)))
        brier_d["brier_p_open"] = float(np.mean(brier(y, po)))
        ll_d = cluster_pair_mean(dl, sc["gid"].to_numpy(str), sc["date"].to_numpy(str), seed=seed + 300)
        ll_d["logloss_model"] = float(np.mean(logloss(y, pm)))
        ll_d["logloss_p_open"] = float(np.mean(logloss(y, po)))
    else:
        brier_d = {"estimate": None, "n": 0, "gid": {"ci": [None, None], "p": None},
                   "date": {"ci": [None, None], "p": None}, "p_cons": None}
        ll_d = dict(brier_d)
    res = {
        "n_rows": int(len(d)), "n_clv_paired": int(len(clv)), "n_scored": int(len(sc)),
        "clv_mean_signed": clv_mean,
        "clv_corr": clv_corr,
        "brier_delta": brier_d,
        "logloss_delta": ll_d,
        "roi_hold_taker": hold_roi(d, taker_fee, seed + 400, len(d)),
        "roi_hold_maker": hold_roi(d, maker_fee, seed + 450, len(d)),
        "roi_exit_taker_s1": exit_roi(d, 0.01, taker_fee, taker_fee, seed + 500, len(d)),
        "roi_exit_taker_s2": exit_roi(d, 0.02, taker_fee, taker_fee, seed + 550, len(d)),
        "roi_exit_maker_s1": exit_roi(d, 0.01, maker_fee, maker_fee, seed + 600, len(d)),
        "roi_exit_maker_s2": exit_roi(d, 0.02, maker_fee, maker_fee, seed + 650, len(d)),
    }
    return res


def metric_ok(rec, direction, q_gid, q_date):
    for cl, q in (("gid", q_gid), ("date", q_date)):
        if q is None or not np.isfinite(q) or q > 0.05:
            return False
        est = rec.get("estimate")
        ci = rec.get(cl, {}).get("ci")
        if est is None or ci is None or ci[0] is None or ci[1] is None:
            return False
        if direction == "pos":
            if not (est > 0 and ci[0] > 0):
                return False
        else:
            if not (est < 0 and ci[1] < 0):
                return False
    return True


# ---------------------------------------------------------------------------
# F3 inventory (zero-refit Dec-2026 real Kalshi check)
# ---------------------------------------------------------------------------
def f3_inventory():
    series_map = {
        "KXNBAPTS": ("NBA", "player_points"),
        "KXNBAREB": ("NBA", "player_rebounds"),
        "KXNBAAST": ("NBA", "player_assists"),
        "KXNBA3PT": ("NBA", "player_threes"),
        "KXNHLPTS": ("NHL", "player_points"),
        "KXNHLGOAL": ("NHL", "player_goals"),
    }
    total = {k: 0 for k in series_map}
    eligible = {k: 0 for k in series_map}
    live_excl = {k: 0 for k in series_map}
    spread_excl = {k: 0 for k in series_map}
    if os.path.exists(COMBO_JSONL):
        with open(COMBO_JSONL) as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if not str(d.get("placed_at", "")).startswith("2026-12"):
                    continue
                for lg in d.get("legs", []) or []:
                    if not isinstance(lg, dict):
                        continue
                    ser = str(lg.get("series", ""))
                    if ser not in series_map:
                        continue
                    total[ser] += 1
                    try:
                        ask = float(lg.get("ask"))
                        bid = float(lg.get("bid"))
                    except Exception:
                        continue
                    live = bool(lg.get("live", False)) or bool(lg.get("is_live", False))
                    if live:
                        live_excl[ser] += 1
                        continue
                    if not (0 < ask < 1 and 0 <= bid <= 1 and ask - bid <= SPREAD_MAX + 1e-9):
                        spread_excl[ser] += 1
                        continue
                    eligible[ser] += 1
    fwd = {}
    if os.path.exists(FWD_LEGS):
        f = pd.read_parquet(FWD_LEGS)
        f = f[(f["sport"].isin(["NBA", "NHL"])) & (f["season"] == "2026-27-Dec")]
        fwd = {f"{k[0]}|{k[1]}": int(v) for k, v in f.groupby(["sport", "market"]).size().items()}
    return {
        "source": "data/real_kalshi_combos.jsonl (read-only) + fs_parlay_forward_legs.parquet",
        "window": "Dec-2026 placed_at / 2026-27-Dec",
        "filters": "single-stat series; non-live; 0<ask<1; 0<=bid<=1; ask-bid<=0.05",
        "combined_fee_note": "taker ceil(0.07*p*(1-p)*100)/100; maker ceil(0.0175*p*(1-p)*100)/100; not used because model features unavailable",
        "total_legs_by_series": total,
        "eligible_nonlive_spread_le_0_05_by_series": eligible,
        "excluded_live_by_series": live_excl,
        "excluded_spread_or_price_by_series": spread_excl,
        "forward_legs_by_sport_market": fwd,
        "zero_refit_model_status": "unavailable",
        "zero_refit_unavailable_reason": (
            "Dec-2026 real Kalshi legs have no opening cross-book snapshots in data/odds_hist.db "
            "(odds_hist NBA ends 2026-04-12; NHL ends 2026-10-21 and only Oct-2026 2026-27 early snapshots exist) "
            "and no pregame B2B/rest/high-total regime columns in real_kalshi_combos/forward legs; the "
            "opening microstructure + schedule regime model cannot be scored zero-refit on F3. "
            "DNP exclusion is also not independently verifiable without a box-score join for these legs."
        ),
        "note": "F3 is documented as unavailable for this study's feature family; no EDGE certification relies on F3.",
    }


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def fmt_num(v, nd=4, pct=False):
    if v is None:
        return "n/a"
    if pct:
        return f"{v * 100:.2f}%"
    return f"{v:.{nd}f}"


def fmt_ci(rec, cl="gid"):
    ci = rec.get(cl, {}).get("ci") if isinstance(rec, dict) else None
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def write_report(res):
    L = []
    L.append("# FBQ-387 — Cross-Book Opening Dispersion, Sharp-vs-Soft Lead-Lag & Schedule-Regime CLV in odds_hist.db")
    L.append("")
    L.append(f"**Verdict: {res['verdict']['overall']}**")
    L.append("")
    L.append("## Scope and design")
    L.append("- Read-only `data/odds_hist.db` (`file:...?mode=ro`) prop_lines for NBA/NHL/NFL; Early >6h pre-commence open batch -> Close <1h same-line consensus; main line = line with most distinct books at earliest >6h batch; require nbooks_open >= 2.")
    L.append("- No 2023-24 early (>6h) snapshots exist in any sport. F1 is therefore chronological 2024-25 first-half (train) -> second-half (test) by unique event date; F2 is 2024-25 train -> 2025-26 test. Zero gid/date overlap; Nov 28-29 excluded everywhere.")
    L.append("- Book sharpness ranking (closing-line correlation corr(p_book_open, p_close_consensus), min 20 train pairs) and all imputation/scaling/env-medians are fit strictly on each fold's train data; top-2 sharp books define sharp_minus_consensus.")
    L.append("- Opening microstructure features: logit_p_open, sharp_minus_consensus, max_minus_min, book_iqr, nbooks_open (plus nbooks 2/3/>=4), over/under vig skew, overround, lead_open/open24. Schedule regime: home, own B2B, rest differential, opp B2B, high-total slate and sport-z environment proxy (NBA rolling pace; NHL rolling team/opp GF+GA10; NFL pregame total line).")
    L.append("- Models: (a) CLV model predicts logit(p_close)-logit(p_open) via Ridge(alpha=10) and monotonic LightGBM; (b) outcome model predicts residual outcome over p_open via L2 offset logistic and monotonic LightGBM. Training rows with p_close for CLV; rows with settled y for outcome.")
    L.append("- Metrics: direct signed CLV = sign(pred_delta)*(p_close-p_open)*100c and pred-vs-move correlation; dBrier/dLogLoss vs consensus p_open; hold-to-settlement post-fee taker/maker ROI; pre-tipoff exit ROI (buy at open ask proxy, exit at close no-vig minus 1c/2c spread stress, round-trip taker or maker fee).")
    L.append("- B=1000 game-clustered and date-clustered bootstrap; pre-registered family = 2 candidates x 2 folds x 2 clusters x 10 metrics = 80 tests with BH and Holm correction. DEPLOYABLE FIX: CLV positive (mean signed and corr) and dBrier/dLogLoss negative vs p_open in both F1/F2 with both cluster CIs and BH q<=0.05. EDGE adds a same-policy positive ROI in both folds with both cluster CIs and BH q<=0.05.")
    L.append("")
    cov = res["coverage"]
    L.append("## Coverage")
    L.append(f"- Valid odds rows: {cov['used_rows']:,}; early >6h rows: {cov['early_rows_gt6h']:,}; earliest-batch rows: {cov['earliest_batch_rows']:,}; main-line rows: {cov['main_line_rows']:,} ({cov['main_line_legs']:,} legs).")
    L.append(f"- nbooks_open>=2 panel legs: {cov['panel_legs_nbooks_ge2']:,}; with same-line close: {cov['panel_legs_with_close']:,} ({fmt_num(cov['panel_legs_close_pct'],2)}%); actual matched: {cov['panel_legs_matched_actual']:,} ({fmt_num(cov['panel_legs_matched_actual_pct'],2)}%).")
    L.append("")
    L.append("| Sport | Season | Rows | Games | Dates | With close | Matched actual | nbooks=2 | nbooks=3 | nbooks>=4 |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k in sorted(cov["by_sport_season"]):
        m = cov["by_sport_season"][k]
        sp, seas = k.split("|")
        L.append(f"| {sp} | {seas} | {m['rows']:,} | {m['games']} | {m['dates']} | {m['with_close']:,} | {m['matched_actual']:,} | {m['nbooks_2']:,} | {m['nbooks_3']:,} | {m['nbooks_ge4']:,} |")
    L.append("")
    L.append("## Fold definitions and book sharpness (train-only)")
    for fn in FOLDS:
        f = res["folds"][fn]
        L.append(f"- **{fn}:** train dates {f['train_date_min']}..{f['train_date_max']} ({f['n_train_rows']:,} panel rows; {f['n_train_scored']:,} settled; {f['n_train_clv']:,} CLV pairs); test dates {f['test_date_min']}..{f['test_date_max']} ({f['n_test_rows']:,} rows; {f['n_test_scored']:,} settled; {f['n_test_clv']:,} CLV pairs); overlap gid={f['overlap_gid']}, date={f['overlap_date']}.")
        top = f["sharp_book_ranking"][:5]
        L.append("  - Train sharpness ranking (closing-line corr): " + ", ".join(
            f"{r['book']}={r['closing_line_corr']:.3f}(n={r['n']})" for r in top) +
            f"; sharp books used: {', '.join(f['sharp_books'])}; test top-2-absent fallback (next-ranked trained book used)={f['sharp_fallback_test']}/{f['n_test_rows']}.")
    L.append("")
    L.append("## Primary walk-forward OOS results")
    L.append("| Candidate | Fold | n test (CLV/scored) | Mean signed CLV c | gid CI | date CI | CLV corr | dBrier | dLogLoss | Hold taker ROI (n) | Hold maker ROI (n) | Exit taker s1 ROI (n) |")
    L.append("|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|---:|")
    for cand in CANDIDATES:
        for fn in FOLDS:
            ev = res["evals"][cand][fn]
            cm = ev["clv_mean_signed"]; cc = ev["clv_corr"]
            bd = ev["brier_delta"]; ld = ev["logloss_delta"]
            ht = ev["roi_hold_taker"]; hm = ev["roi_hold_maker"]; et = ev["roi_exit_taker_s1"]
            L.append(
                f"| {cand} | {fn} | {ev['n_rows']}/{ev['n_scored']} (clv {ev['n_clv_paired']}) | "
                f"{fmt_num(cm.get('estimate'))} | {fmt_ci(cm,'gid')} | {fmt_ci(cm,'date')} | "
                f"{fmt_num(cc.get('estimate'))} | {fmt_num(bd.get('estimate'),5)} | {fmt_num(ld.get('estimate'),5)} | "
                f"{fmt_num(ht.get('estimate'),4)} ({ht.get('n_sel')}) | {fmt_num(hm.get('estimate'),4)} ({hm.get('n_sel')}) | "
                f"{fmt_num(et.get('estimate'),4)} ({et.get('n_sel')}) |")
    L.append("")
    L.append("### Multiplicity and gates")
    mult = res["multiplicity"]
    L.append(f"- Primary family: planned={mult['planned_family_size']}, finite={mult['finite_family_size']}, BH q<=0.05={mult['bh_q_le_0_05']}, Holm p<=0.05={mult['holm_p_le_0_05']}; min BH q={fmt_num(mult['min_bh_q'],5)}, min Holm p={fmt_num(mult['min_holm_p'],5)}.")
    for cand in CANDIDATES:
        vc = res["verdicts"]["candidates"][cand]
        for fn in FOLDS:
            g = vc["folds"][fn]
            L.append(f"- {cand} {fn}: CLV_mean_ok={g['clv_mean_signed_ok']}, CLV_corr_ok={g['clv_corr_ok']}, dBrier_ok={g['brier_delta_ok']}, dLogLoss_ok={g['logloss_delta_ok']}, deployable_fold={g['deployable_fold']}, ROI policies ok={g['roi_ok_by_metric']}.")
        L.append(f"- **{cand} verdict:** deployable_fix={vc['deployable_fix']}, edge_historical={vc['edge_historical']}, edge_with_f3_positive={vc['edge_with_f3_positive']}.")
    L.append("")
    L.append("## F3 zero-refit Dec-2026 real Kalshi inventory")
    f3 = res["f3_dec2026_kalshi"]
    L.append(f"- Source: {f3['source']}; window {f3['window']}; filters: {f3['filters']}.")
    L.append(f"- Total single-stat NBA/NHL legs by series: {f3['total_legs_by_series']}; eligible non-live spread<=0.05: {f3['eligible_nonlive_spread_le_0_05_by_series']}; live excluded: {f3['excluded_live_by_series']}; spread/price excluded: {f3['excluded_spread_or_price_by_series']}.")
    L.append(f"- Forward parquet Dec-2026 NBA/NHL counts: {f3['forward_legs_by_sport_market']}.")
    L.append(f"- **Zero-refit model status: {f3['zero_refit_model_status']}.** {f3['zero_refit_unavailable_reason']}")
    L.append("")
    L.append("## Diagnostics")
    for cand in CANDIDATES:
        for fn in FOLDS:
            diag = res["diagnostics"][cand][fn]
            L.append(f"- {cand} {fn} by sport: " + "; ".join(
                (f"{sp}: n={m['n_rows']} clv={fmt_num(m['clv_mean_signed'].get('estimate'),3)}c dBrier={fmt_num(m['brier_delta'].get('estimate'),4)} hold_taker={fmt_num(m['roi_hold_taker'].get('estimate'),3)}({m['roi_hold_taker'].get('n_sel')}) exit_taker_s1={fmt_num(m['roi_exit_taker_s1'].get('estimate'),3)}({m['roi_exit_taker_s1'].get('n_sel')})"
                 if 'clv_mean_signed' in m else f"{sp}: n={m['n_rows']}")
                for sp, m in diag["by_sport"].items()))
            L.append(f"  - {cand} {fn} by nbooks_open: " + "; ".join(
                (f"{k}: n={m['n_rows']} clv={fmt_num(m['clv_mean_signed'].get('estimate'),3)}c hold_taker={fmt_num(m['roi_hold_taker'].get('estimate'),3)}({m['roi_hold_taker'].get('n_sel')})"
                 if 'clv_mean_signed' in m else f"{k}: n={m['n_rows']}")
                for k, m in diag["by_nbooks"].items()))
    L.append("")
    L.append("## Limitations and verification")
    L.append("- No 2023-24 early (>6h) snapshots exist, so F1 is a within-2024-25 chronological split (documented dates) and not a season transfer; F1 test is small, so clustered CIs are wide.")
    L.append("- Early snapshots exist only for NBA (points/threes), NHL (SOG), and NFL (all 3 early markets); 2026-27 NHL Oct-2026 early snapshots are excluded from F1/F2.")
    L.append("- Historical opening asks are sportsbook-implied proxies (mean vig-inclusive opening price on main line), not real Kalshi asks; exact Kalshi ceil-fee schedules are applied to both taker and maker stress.")
    L.append("- Pre-tipoff exit ROI selects a side only when CLV-model predicted close probability exceeds opening ask + entry fee; when no row clears (common here because predicted close moves are much smaller than opening vig + fee), n_sel=0 and exit ROI is not estimable.")
    L.append("- NFL total_line is a pregame game-total proxy from shared contract features; NBA/NHL environment proxies use rolling pregame team pace/totals. This is a regime control, not an outcome signal.")
    L.append("- Read-only SQLite URI only on data/odds_hist.db; derived parquet/JSONL read-only; no other DB, recorder, live process, secret, bet, or API call; no raw prediction dumps retained.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- `{STEM}.py`")
    L.append(f"- `{STEM}.json`")
    L.append(f"- `{STEM}.md`")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading odds_hist.db read-only")
    q, odds_audit = load_odds()
    log(f"valid odds rows={len(q):,}")
    panel, open_books, coverage = build_panel(q)
    coverage.update(odds_audit)
    log(f"panel legs nbooks>=2={len(panel):,} close={panel['p_close'].notna().sum():,} actual={panel['actual'].notna().sum():,}")

    # primary historical panel: seasons 2024-25 and 2025-26, settled outcome + gid required
    hist = panel[panel["season"].isin(SEASONS_FIT)].copy()
    hist = hist[hist["actual"].notna() & hist["gid"].notna() & hist["y_over"].notna()].copy()
    hist = hist.reset_index(drop=True)
    coverage["historical_panel_rows"] = int(len(hist))
    coverage["historical_panel_by_sport_season"] = {
        f"{k[0]}|{k[1]}": {"rows": int(len(g)), "games": int(g["event_id"].nunique()),
                            "dates": int(g["date"].nunique()),
                            "with_close": int(g["p_close"].notna().sum())}
        for k, g in hist.groupby(["sport", "season"])
    }
    ek = ["sport", "event_id", "market", "player"]

    # F1 chronological within 2024-25 by unique dates; F2 2024-25 -> 2025-26
    d24 = hist[hist["season"] == "2024-25"].copy()
    dates24 = sorted(d24["date"].astype(str).unique().tolist())
    if len(dates24) < 4:
        raise RuntimeError("not enough 2024-25 dates for F1 split")
    cut_idx = len(dates24) // 2  # train = first half dates
    f1_cutoff = dates24[cut_idx - 1]
    f1_train = d24[d24["date"].astype(str) <= f1_cutoff].copy()
    f1_test = d24[d24["date"].astype(str) > f1_cutoff].copy()
    f2_train = hist[hist["season"] == "2024-25"].copy()
    f2_test = hist[hist["season"] == "2025-26"].copy()
    fold_data = {
        "F1": {"train": f1_train, "test": f1_test, "cutoff": f1_cutoff,
               "description": f"F1: train 2024-25 dates <= {f1_cutoff}, test 2024-25 dates > {f1_cutoff}"},
        "F2": {"train": f2_train, "test": f2_test, "cutoff": None,
               "description": "F2: train 2024-25, test 2025-26"},
    }
    log(f"F1 cutoff={f1_cutoff}, train={len(f1_train)}, test={len(f1_test)}; F2 train={len(f2_train)}, test={len(f2_test)}")

    evals = {c: {} for c in CANDIDATES}
    diagnostics = {c: {} for c in CANDIDATES}
    folds_summary = {}
    family_entries = []
    q_lookup = {}

    for fn in FOLDS:
        fd = fold_data[fn]
        tr_raw, te_raw = fd["train"].copy(), fd["test"].copy()
        overlap_gid = len(set(tr_raw["gid"].astype(str)) & set(te_raw["gid"].astype(str)))
        overlap_date = len(set(tr_raw["date"].astype(str)) & set(te_raw["date"].astype(str)))
        if overlap_gid > 0 or overlap_date > 0:
            raise RuntimeError(f"fold {fn} overlap gid={overlap_gid} date={overlap_date}")
        ranking, sharp_books = fit_book_sharpness(tr_raw, open_books, ek)
        tr_sh = attach_sharp(tr_raw, open_books, sharp_books, ranking, ek)
        te_sh = attach_sharp(te_raw, open_books, sharp_books, ranking, ek)
        tr, te, Xtr, Xte, fmeta = prep_fold_matrices(tr_sh, te_sh)
        folds_summary[fn] = {
            "description": fd["description"],
            "cutoff_date": fd["cutoff"],
            "train_date_min": str(tr["date"].min()), "train_date_max": str(tr["date"].max()),
            "test_date_min": str(te["date"].min()), "test_date_max": str(te["date"].max()),
            "n_train_rows": int(len(tr)), "n_test_rows": int(len(te)),
            "n_train_scored": int(tr["y_over"].notna().sum()),
            "n_test_scored": int(te["y_over"].notna().sum()),
            "n_train_clv": int(tr["p_close"].notna().sum()),
            "n_test_clv": int(te["p_close"].notna().sum()),
            "overlap_gid": int(overlap_gid), "overlap_date": int(overlap_date),
            "train_by_sport": {str(k): int(v) for k, v in tr["sport"].value_counts().sort_index().items()},
            "test_by_sport": {str(k): int(v) for k, v in te["sport"].value_counts().sort_index().items()},
            "sharp_book_ranking": ranking,
            "sharp_books": sharp_books,
            "sharp_fallback_train": fmeta["sharp_fallback_train"],
            "sharp_fallback_test": fmeta["sharp_fallback_test"],
            "env_medians_by_sport": fmeta["env_medians_by_sport"],
            "missing_rates_test": fmeta["missing_rates_test"],
        }
        for cand in CANDIDATES:
            log(f"fitting {cand} {fn}")
            te_pred, model_meta = fit_and_predict_candidate(cand, tr, te, Xtr, Xte)
            seed_base = SEED + (1000 if cand == "RidgeLogistic" else 2000) + (0 if fn == "F1" else 100)
            ev = eval_test(te_pred, seed_base)
            evals[cand][fn] = ev
            folds_summary[fn].setdefault("models", {})[cand] = model_meta
            # primary family entries for both clusterings
            for metric in FAMILY_METRICS:
                rec = ev[metric]
                for cl in ("gid", "date"):
                    entry = {
                        "candidate": cand, "fold": fn, "metric": metric, "cluster": cl,
                        "n": rec.get("n_sel", rec.get("n")),
                        "estimate": rec.get("estimate"),
                        "ci": rec.get(cl, {}).get("ci"),
                        "p": rec.get(cl, {}).get("p"),
                    }
                    family_entries.append(entry)
                    q_lookup[(cand, fn, metric, cl)] = entry
            # diagnostics by sport and nbooks regime (not in primary family)
            by_sport = {}
            for sp_code, label in [("basketball_nba", "NBA"), ("icehockey_nhl", "NHL"), ("americanfootball_nfl", "NFL")]:
                sub = te_pred[te_pred["sport"] == sp_code].copy()
                if len(sub) == 0:
                    by_sport[label] = {"n_rows": 0}
                else:
                    dsub = eval_test(sub, seed_base + 7000 + {"NBA": 1, "NHL": 2, "NFL": 3}[label] * 17)
                    by_sport[label] = {
                        "n_rows": dsub["n_rows"], "n_scored": dsub["n_scored"],
                        "clv_mean_signed": dsub["clv_mean_signed"], "clv_corr": dsub["clv_corr"],
                        "brier_delta": dsub["brier_delta"], "logloss_delta": dsub["logloss_delta"],
                        "roi_hold_taker": dsub["roi_hold_taker"], "roi_hold_maker": dsub["roi_hold_maker"],
                        "roi_exit_taker_s1": dsub["roi_exit_taker_s1"],
                    }
            by_nbooks = {}
            for label, mask in [("nbooks_2", te_pred["nbooks_open"] == 2),
                                ("nbooks_3", te_pred["nbooks_open"] == 3),
                                ("nbooks_ge4", te_pred["nbooks_open"] >= 4)]:
                sub = te_pred[mask].copy()
                if len(sub) == 0:
                    by_nbooks[label] = {"n_rows": 0}
                else:
                    dsub = eval_test(sub, seed_base + 8000 + {"nbooks_2": 1, "nbooks_3": 2, "nbooks_ge4": 3}[label] * 19)
                    by_nbooks[label] = {
                        "n_rows": dsub["n_rows"], "n_scored": dsub["n_scored"],
                        "clv_mean_signed": dsub["clv_mean_signed"], "clv_corr": dsub["clv_corr"],
                        "brier_delta": dsub["brier_delta"], "logloss_delta": dsub["logloss_delta"],
                        "roi_hold_taker": dsub["roi_hold_taker"],
                        "roi_exit_taker_s1": dsub["roi_exit_taker_s1"],
                    }
            diagnostics[cand][fn] = {"by_sport": by_sport, "by_nbooks": by_nbooks}
            log(f"done {cand} {fn}: n_test={ev['n_rows']} clv={ev['clv_mean_signed']['estimate']} dBrier={ev['brier_delta']['estimate']} hold_taker={ev['roi_hold_taker']['estimate']}({ev['roi_hold_taker']['n_sel']})")

    # multiplicity BH + Holm over finite p in pre-registered family
    pvals = [e["p"] for e in family_entries]
    bh_q, holm_p = bh_holm(pvals)
    for i, e in enumerate(family_entries):
        e["bh_q"] = float(bh_q[i]) if np.isfinite(bh_q[i]) else None
        e["holm_p"] = float(holm_p[i]) if np.isfinite(holm_p[i]) else None
    finite = [e for e in family_entries if e["p"] is not None and np.isfinite(e["p"])]
    multiplicity = {
        "planned_family_size": int(PLANNED_FAMILY_SIZE),
        "finite_family_size": int(len(finite)),
        "bh_q_le_0_05": int(sum(1 for e in finite if e["bh_q"] is not None and e["bh_q"] <= 0.05)),
        "holm_p_le_0_05": int(sum(1 for e in finite if e["holm_p"] is not None and e["holm_p"] <= 0.05)),
        "min_bh_q": min([e["bh_q"] for e in finite if e["bh_q"] is not None], default=None),
        "min_holm_p": min([e["holm_p"] for e in finite if e["holm_p"] is not None], default=None),
        "family": family_entries,
    }

    def qget(cand, fn, metric, cl):
        e = q_lookup.get((cand, fn, metric, cl))
        return e.get("bh_q") if e else None

    # gates
    verdicts = {"candidates": {}, "overall": None}
    for cand in CANDIDATES:
        cand_v = {"folds": {}}
        policy_fold_ok = {m: {} for m in ROI_METRICS}
        for fn in FOLDS:
            ev = evals[cand][fn]
            g = {
                "clv_mean_signed_ok": metric_ok(ev["clv_mean_signed"], "pos",
                                                qget(cand, fn, "clv_mean_signed", "gid"),
                                                qget(cand, fn, "clv_mean_signed", "date")),
                "clv_corr_ok": metric_ok(ev["clv_corr"], "pos",
                                         qget(cand, fn, "clv_corr", "gid"),
                                         qget(cand, fn, "clv_corr", "date")),
                "brier_delta_ok": metric_ok(ev["brier_delta"], "neg",
                                            qget(cand, fn, "brier_delta", "gid"),
                                            qget(cand, fn, "brier_delta", "date")),
                "logloss_delta_ok": metric_ok(ev["logloss_delta"], "neg",
                                              qget(cand, fn, "logloss_delta", "gid"),
                                              qget(cand, fn, "logloss_delta", "date")),
            }
            g["deployable_fold"] = bool(g["clv_mean_signed_ok"] and g["clv_corr_ok"] and
                                        g["brier_delta_ok"] and g["logloss_delta_ok"])
            g["roi_ok_by_metric"] = {}
            for m in ROI_METRICS:
                ok = metric_ok(ev[m], "pos", qget(cand, fn, m, "gid"), qget(cand, fn, m, "date"))
                g["roi_ok_by_metric"][m] = bool(ok)
                policy_fold_ok[m][fn] = bool(ok)
            g["edge_fold_any_roi"] = bool(g["deployable_fold"] and any(g["roi_ok_by_metric"].values()))
            cand_v["folds"][fn] = g
        cand_v["deployable_fix"] = bool(all(cand_v["folds"][fn]["deployable_fold"] for fn in FOLDS))
        cand_v["edge_policies_both_folds"] = [
            m for m in ROI_METRICS if all(policy_fold_ok[m].get(fn, False) for fn in FOLDS)]
        cand_v["edge_historical"] = bool(cand_v["deployable_fix"] and len(cand_v["edge_policies_both_folds"]) > 0)
        cand_v["edge_with_f3_positive"] = False  # F3 zero-refit model features unavailable
        verdicts["candidates"][cand] = cand_v

    any_deploy = any(verdicts["candidates"][c]["deployable_fix"] for c in CANDIDATES)
    any_edge = any(verdicts["candidates"][c]["edge_historical"] for c in CANDIDATES)
    any_edge_f3 = any(verdicts["candidates"][c]["edge_with_f3_positive"] for c in CANDIDATES)
    overall = "EDGE" if any_edge else ("DEPLOYABLE FIX" if any_deploy else "NO EDGE")
    verdicts["overall"] = overall
    verdicts["any_deployable_fix"] = bool(any_deploy)
    verdicts["any_edge_historical"] = bool(any_edge)
    verdicts["any_edge_with_f3_positive"] = bool(any_edge_f3)
    verdicts["note_f3"] = "F3 zero-refit features unavailable; edge_with_f3_positive=False by construction; F3 inventory documented."

    f3 = f3_inventory()
    log("F3 inventory done")

    result = {
        "study": STUDY,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "config": {
            "odds_db": ODDS_DB, "odds_db_mode": "read_only_uri",
            "early_hours": EARLY_H, "close_hours": CLOSE_H, "min_nbooks_open": MIN_NBOOKS,
            "bad_mmdd": list(BAD_MMDD), "seed": SEED, "B_boot": B_BOOT,
            "taker_rate": TAKER_RATE, "maker_rate": MAKER_RATE,
            "spread_stress": list(SPREAD_STRESS), "spread_max_kalshi": SPREAD_MAX,
            "ridge_alpha": RIDGE_ALPHA, "l2_logit": L2_LOGIT, "clv_delta_clip": CLV_DELTA_CLIP,
            "features": FEATURES, "mono_constraints_clv": MONO_CLV,
            "mono_constraints_outcome": MONO_OUT,
            "candidates": CANDIDATES,
            "folds": {fn: fold_data[fn]["description"] for fn in FOLDS},
            "gate_definition": {
                "deployable": "both folds: mean signed CLV>0 and pred-move corr>0 with gid/date cluster CIs>0 and BH q<=0.05; dBrier<0 and dLogLoss<0 vs p_open with gid/date cluster CIs<0 and BH q<=0.05",
                "edge": "deployable both folds + same ROI policy positive in both folds with gid/date cluster CIs>0 and BH q<=0.05",
                "edge_f3": "F3 Dec-2026 zero-refit check documented; score unavailable for cross-book microstructure features",
            },
            "family_metrics": FAMILY_METRICS,
            "planned_family_size": PLANNED_FAMILY_SIZE,
            "sharpness_definition": "train-only per-book Pearson corr(p_book_open_novig, p_close_consensus_novig), min 20 train pairs; top-2 books averaged for sharp_minus_consensus; fallback 0 if absent",
            "env_proxy_definition": {
                "NBA": "team pace_game rolling (fs_nba_base)",
                "NHL": "mean(team_gf10, team_ga10, opp_team_gf10, opp_team_ga10) rolling (fs_nhl_contracts_features)",
                "NFL": "pregame total_line (fs_nfl_contracts_features)",
            },
            "roi_definitions": {
                "hold_taker": "buy at mean vig-inclusive opening ask, taker fee ceil(0.07*p*(1-p)*100)/100, hold to settlement",
                "hold_maker": "same selection/cost with maker stress ceil(0.0175*p*(1-p)*100)/100",
                "exit_taker_s1/s2": "select side if CLV-model predicted close prob > open ask + taker entry fee; buy at open ask + taker fee; exit at close no-vig minus 1c/2c spread and taker exit fee",
                "exit_maker_s1/s2": "same selection/PnL with maker fee stress on entry and exit and 1c/2c spread",
                "exit_zero_trade_note": "if no row clears predicted close > entry cost, n_sel=0 and ROI is not estimable",
            },
        },
        "coverage": coverage,
        "folds": folds_summary,
        "evals": evals,
        "diagnostics": diagnostics,
        "multiplicity": multiplicity,
        "f3_dec2026_kalshi": f3,
        "verdicts": verdicts,
        "verdict": {
            "overall": overall,
            "deployable_fix": bool(any_deploy),
            "edge_historical": bool(any_edge),
            "edge_with_f3_positive": bool(any_edge_f3),
        },
        "limitations": [
            "No 2023-24 early (>6h) snapshots exist in any sport; F1 is a chronological within-2024-25 split.",
            "Early coverage is limited: NBA points/threes, NHL SOG, NFL all three markets; 2026-27 NHL Oct early snapshots excluded from F1/F2.",
            "Opening asks are sportsbook-implied proxies, not real Kalshi asks; exact Kalshi ceil-fee schedules applied as stress.",
            "F3 Dec-2026 zero-refit scoring is unavailable because no opening cross-book snapshots or pregame regime columns exist for those real Kalshi legs.",
            "NFL total_line is a pregame game-total proxy from shared contract features; NBA/NHL env proxies are rolling team pace/totals.",
        ],
    }
    result = sanitize(result)
    with open(OUT_JSON, "w") as fh:
        json.dump(result, fh, indent=2, allow_nan=False)
    write_report(result)
    log(f"wrote {OUT_JSON} and {OUT_MD}; overall={overall}")

    # 5-line MASTER summary
    def fmt_ci_short(rec, cl):
        ci = rec.get(cl, {}).get("ci") if isinstance(rec, dict) else None
        if not ci or ci[0] is None:
            return "n/a"
        return f"{ci[0]:.4f}..{ci[1]:.4f}"

    def line_metrics(cand, fn):
        ev = evals[cand][fn]
        return (f"{cand} {fn} n={ev['n_rows']}/{ev['n_clv_paired']}clv "
                f"CLVsigned={fmt_num(ev['clv_mean_signed'].get('estimate'),4)}c "
                f"gidCI={fmt_ci_short(ev['clv_mean_signed'],'gid')} dateCI={fmt_ci_short(ev['clv_mean_signed'],'date')} "
                f"corr={fmt_num(ev['clv_corr'].get('estimate'),4)} "
                f"dBrier={fmt_num(ev['brier_delta'].get('estimate'),5)} "
                f"dLogLoss={fmt_num(ev['logloss_delta'].get('estimate'),5)} "
                f"holdT={fmt_num(ev['roi_hold_taker'].get('estimate'),4)}({ev['roi_hold_taker'].get('n_sel')}) "
                f"exitT1={fmt_num(ev['roi_exit_taker_s1'].get('estimate'),4)}({ev['roi_exit_taker_s1'].get('n_sel')})")

    m_r1 = evals["RidgeLogistic"]["F1"]; m_r2 = evals["RidgeLogistic"]["F2"]
    m_l1 = evals["MonoLightGBM"]["F1"]; m_l2 = evals["MonoLightGBM"]["F2"]
    summary = (
        f"## {STUDY} verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})\n"
        f"1. **Verdict: {overall}** (DEPLOYABLE_FIX={verdicts['any_deployable_fix']}, EDGE_historical={verdicts['any_edge_historical']}, EDGE_with_F3_positive={verdicts['any_edge_with_f3_positive']}); read-only odds_hist.db Early>6h->Close<1h same-line main-line (nbooks_open>=2) panel; no 2023-24 early snapshots, so F1=2024-25 chronological first-half->second-half (cutoff {f1_cutoff}) and F2=2024-25->2025-26; Nov 28-29 excluded, B=1000 gid/date clustered bootstrap, BH/Holm over planned {PLANNED_FAMILY_SIZE} tests (finite {multiplicity['finite_family_size']}, BH<=0.05 {multiplicity['bh_q_le_0_05']}, Holm<=0.05 {multiplicity['holm_p_le_0_05']}); sharp-book ranking train-only.\n"
        f"2. **Coverage:** valid odds rows={coverage['used_rows']:,}; early>6h={coverage['early_rows_gt6h']:,}; panel nbooks>=2 legs={coverage['panel_legs_nbooks_ge2']:,}, same-line close={coverage['panel_legs_with_close']:,} ({fmt_num(coverage['panel_legs_close_pct'],1)}%), actual matched={coverage['panel_legs_matched_actual']:,} ({fmt_num(coverage['panel_legs_matched_actual_pct'],1)}%); historical rows={len(hist):,}, F1 train/test={folds_summary['F1']['n_train_rows']}/{folds_summary['F1']['n_test_rows']}, F2={folds_summary['F2']['n_train_rows']}/{folds_summary['F2']['n_test_rows']}.\n"
        f"3. **OOS RidgeLogistic:** {line_metrics('RidgeLogistic','F1')}; {line_metrics('RidgeLogistic','F2')}; **OOS MonoLightGBM:** {line_metrics('MonoLightGBM','F1')}; {line_metrics('MonoLightGBM','F2')}; exact primary BH q min={fmt_num(multiplicity['min_bh_q'],5)}, Holm min={fmt_num(multiplicity['min_holm_p'],5)}.\n"
        f"4. **F3 zero-refit Dec-2026 real Kalshi:** status={f3['zero_refit_model_status']}; eligible non-live spread<=0.05 single-stat NBA/NHL legs={f3['eligible_nonlive_spread_le_0_05_by_series']}; forward Dec-2026 NBA/NHL={f3['forward_legs_by_sport_market']}; opening cross-book snapshots/pregame regime columns unavailable, so zero-refit score cannot be computed and documented as N/A.\n"
        f"5. **Artifacts/hygiene:** `{STEM}.py/.json/.md`; read-only SQLite URI only, derived parquet/JSONL read-only, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.\n\n"
    )
    existing = open(MASTER).read() if os.path.exists(MASTER) else ""
    if f"## {STUDY} verified summary" not in existing:
        with open(MASTER, "a") as fh:
            fh.write(summary)
        log("appended MASTER_FINDINGS summary")
    else:
        log("MASTER_FINDINGS summary already present; not appended")


if __name__ == "__main__":
    main()
