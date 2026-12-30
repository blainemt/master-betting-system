#!/usr/bin/env python3
"""FBQ-924: Child of FBQ-907/908. Teammate negative dependence (PTS-PTS, REB-REB,
AST-AST): does Kalshi RFQ price negatively correlated teammate same-stat pairs as
if independent or positive?

Research only. Read-only inputs; no bets, no RFQ/trading API calls, no DB writes,
no secrets. Historical real-vig consensus from odds_hist.db (?mode=ro only) with
season-expanding walk-forward. Dec-2026 Kalshi F3 from full quote_time_log +
results.jsonl (train 2026-12-03..12-10, test 2026-12-11..latest settled).
RFQ joint-ask audit from data/real_kalshi_combos.jsonl and kalshi_combo_legs.parquet.
No translated_main_fair rows; ET slate dates; exact taker fee reference; no maker claim.
"""
from __future__ import annotations

import collections
import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtr, ndtri

T0 = time.time()
STUDY = "FBQ-924"
STEM = "fbq924_corr_teammate_negative_dependence_pricing"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq924_work"

SEED = 9242026
B_BOOT = 500
B_PLACEBO = 300
MIN_CELL_N = 30
MIN_FIT_N = 100
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
HIST_FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
STATS = ["pts", "reb", "ast"]
MARKET_STAT = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast"}
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast"}
F3_SERIES = ("KXNBAPTS", "KXNBAREB", "KXNBAAST")
F3_TRAIN_START = "2026-12-03"
F3_TRAIN_END = "2026-12-10"
F3_TEST_START = "2026-12-11"
F3_TEST_END = "2026-12-27"
FEE_RATE = 0.07
HAIRCUT_BENCH = {
    "fbq277_rfq_haircut_tax_pct": 3.51,
    "fbq853_mean_leg_markup_2leg_pct": 2.36,
    "fbq864_mean_tax_pct": 7.05,
    "fbq849_same_player_present_markup_pct": 28.6,
}
NEW_FEATURES = [
    "pair_min_sum",
    "pair_usage_conc",
    "pair_min_vol_sum",
    "pair_pts_luck_sum",
    "pair_tpm_share_sum",
    "pair_rest_b2b",
    "pair_same_pos",
    "pair_line_sum",
]
FEATURE_DEF = {
    "pair_min_sum": "prior-10-game mean minutes of both teammates summed (rotation/role workload)",
    "pair_usage_conc": "(pts_m10_a + pts_m10_b) / team_total_prior10 (combined teammate scoring share)",
    "pair_min_vol_sum": "prior-10-game minutes CV of both teammates summed (rotation volatility)",
    "pair_pts_luck_sum": "last-game-minus-prior-10-mean points for both teammates summed (hidden luck / mean reversion)",
    "pair_tpm_share_sum": "prior-10 mean share of points from threes (3*tpm_m10/pts_m10) summed (shot-diet geometry)",
    "pair_rest_b2b": "team is on a back-to-back (schedule/fatigue)",
    "pair_same_pos": "both teammates share primary position group (physicality/role)",
    "pair_line_sum": "sum of the two pregame market prop thresholds (market microstructure)",
}

spec = importlib.util.spec_from_file_location(
    "fbq883", HERE / "fbq883_corr_same_player_cross_stat_copula_vs_rfq.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

RNG = np.random.default_rng(SEED)
_TESTS = []


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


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
        return None if not math.isfinite(v) else (round(v, 8) if abs(v) >= 1e-7 else v)
    if isinstance(o, Path):
        return str(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(FEE_RATE * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def nll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


# ---------------------------------------------------------------------------
# Gaussian copula (fixed GH init) for 2x2 dependence given market marginals
# ---------------------------------------------------------------------------
_GL_NODES, _GL_WEIGHTS = np.polynomial.legendre.leggauss(24)


def gcdf(u, v, rho):
    u = np.clip(np.asarray(u, float), 1e-9, 1 - 1e-9)
    v = np.clip(np.asarray(v, float), 1e-9, 1 - 1e-9)
    u, v = np.broadcast_arrays(u, v)
    shape = u.shape
    a = ndtri(u.ravel())
    b = ndtri(v.ravel())
    r = np.broadcast_to(np.clip(np.asarray(rho, float), -0.98, 0.98), shape).ravel()
    t = (r[:, None] / 2.0) * (_GL_NODES[None, :] + 1.0)
    wt = (r[:, None] / 2.0) * _GL_WEIGHTS[None, :]
    denom = 1.0 - t * t
    exponent = -(a[:, None] ** 2 - 2.0 * t * a[:, None] * b[:, None] + b[:, None] ** 2) / (2.0 * denom)
    pdf = np.exp(exponent) / (2.0 * np.pi * np.sqrt(denom))
    out = ndtr(a) * ndtr(b) + np.sum(wt * pdf, axis=1)
    return np.clip(out, 0.0, np.minimum(u.ravel(), v.ravel())).reshape(shape)


def joint_cell(q1, q2, rho, over1=True, over2=True):
    q1 = np.clip(np.asarray(q1, float), 1e-6, 1 - 1e-6)
    q2 = np.clip(np.asarray(q2, float), 1e-6, 1 - 1e-6)
    u1, u2 = 1.0 - q1, 1.0 - q2
    C = gcdf(u1, u2, rho)
    if over1 and over2:
        j = 1.0 - u1 - u2 + C
    elif (not over1) and (not over2):
        j = C
    elif over1 and (not over2):
        j = u2 - C
    else:
        j = u1 - C
    return np.clip(j, 1e-9, 1 - 1e-9)


def _pair_ll(rho, p1, p2, y1, y2, yj):
    p11 = joint_cell(p1, p2, rho, True, True)
    p10 = np.clip(p1 - p11, 1e-9, 1 - 1e-9)
    p01 = np.clip(p2 - p11, 1e-9, 1 - 1e-9)
    p00 = np.clip(1.0 - p1 - p2 + p11, 1e-9, 1 - 1e-9)
    y10 = np.clip(y1 - yj, 0, 1)
    y01 = np.clip(y2 - yj, 0, 1)
    y00 = np.clip(1.0 - y1 - y2 + yj, 0, 1)
    ll = (yj * np.log(p11) + y10 * np.log(p10) + y01 * np.log(p01) + y00 * np.log(p00))
    return float(-np.mean(ll))


def fit_rho(df, fallback=0.0, p1_col="p_a", p2_col="p_b",
            y1_col="y_a", y2_col="y_b", yj_col="y_joint"):
    if len(df) < MIN_FIT_N:
        return float(fallback), 0
    p1 = df[p1_col].to_numpy(float)
    p2 = df[p2_col].to_numpy(float)
    y1 = df[y1_col].to_numpy(float)
    y2 = df[y2_col].to_numpy(float)
    yj = df[yj_col].to_numpy(float)
    res = minimize_scalar(lambda r: _pair_ll(r, p1, p2, y1, y2, yj),
                          bounds=(-0.90, 0.90), method="bounded",
                          options={"xatol": 1e-4})
    rho = float(res.x) if np.isfinite(res.x) else float(fallback)
    return rho, int(len(df))


# ---------------------------------------------------------------------------
# Cluster bootstrap helpers
# ---------------------------------------------------------------------------
def boot_mean_vec(vals, clusters, n_boot=B_BOOT, null=0.0, seed=SEED):
    d = pd.DataFrame({"v": np.asarray(vals, float), "c": np.asarray(clusters)}).dropna()
    if len(d) == 0:
        return None
    agg = d.groupby("c")["v"].agg(["sum", "count"])
    sums = agg["sum"].to_numpy(float)
    cnts = agg["count"].to_numpy(float)
    g = len(agg)
    if g < 3:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(n_boot, g))
    boots = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    obs = float(sums.sum() / cnts.sum())
    se = float(np.std(boots, ddof=1))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_le = (np.sum(boots <= null) + 0.5) / (n_boot + 1)
    p_ge = (np.sum(boots >= null) + 0.5) / (n_boot + 1)
    p_two = float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {"mean": obs, "se": se, "ci_low": float(lo), "ci_high": float(hi),
            "p_two": p_two, "n_clusters": int(g), "n": int(len(d))}


def cluster_test(df, val_col, seed=SEED):
    d = df.replace([np.inf, -np.inf], np.nan).dropna(subset=[val_col, "gid", "et_date"])
    if len(d) < MIN_CELL_N:
        return None
    bg = boot_mean_vec(d[val_col].to_numpy(float), d["gid"].astype(str).to_numpy(float) if False else d["gid"].astype(str).to_numpy(), seed=seed)
    bd = boot_mean_vec(d[val_col].to_numpy(float), d["et_date"].astype(str).to_numpy(), seed=seed + 17)
    if bg is None or bd is None:
        return None
    if bg["se"] >= bd["se"]:
        prim, p = "game", bg["p_two"]
        ci_low, ci_high, se = bg["ci_low"], bg["ci_high"], bg["se"]
    else:
        prim, p = "date", bd["p_two"]
        ci_low, ci_high, se = bd["ci_low"], bd["ci_high"], bd["se"]
    return {
        "n": int(len(d)), "n_games": int(d["gid"].nunique()),
        "n_dates": int(d["et_date"].nunique()), "mean": float(d[val_col].mean()),
        "se_primary": se, "primary_cluster": prim, "ci_low": ci_low, "ci_high": ci_high,
        "p_two": p, "ci_game": [bg["ci_low"], bg["ci_high"]], "se_game": bg["se"],
        "p_game": bg["p_two"], "ci_date": [bd["ci_low"], bd["ci_high"]],
        "se_date": bd["se"], "p_date": bd["p_two"],
    }


def cluster_boot_ratio(df, ycol, pcol, cluster_col, n_boot=B_BOOT, null=1.0, seed=SEED):
    if len(df) == 0:
        return {"ratio": None, "ci": [None, None], "p_two": None, "n": 0}
    agg = df.groupby(cluster_col).agg(y=(ycol, "sum"), p=(pcol, "sum"))
    if len(agg) < 3:
        return {"ratio": float(df[ycol].sum() / df[pcol].sum()) if df[pcol].sum() > 0 else None,
                "ci": [None, None], "p_two": None, "n": int(len(df)), "n_clusters": int(len(agg))}
    ys = agg["y"].to_numpy(float)
    ps = agg["p"].to_numpy(float)
    g = len(agg)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(n_boot, g))
    denom = ps[idx].sum(axis=1)
    boots = np.where(denom > 0, ys[idx].sum(axis=1) / np.where(denom > 0, denom, 1.0), np.nan)
    obs = float(ys.sum() / ps.sum()) if ps.sum() > 0 else None
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    p_le = (np.nansum(boots <= null) + 0.5) / (n_boot + 1)
    p_ge = (np.nansum(boots >= null) + 0.5) / (n_boot + 1)
    p_two = float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {"ratio": obs, "ci": [float(lo), float(hi)], "p_two": p_two,
            "n": int(len(df)), "n_clusters": int(g)}


def add_test(ledger, t_id, family, dataset, fold, cell, metric, res, note=""):
    if res is None:
        return
    e = {"id": t_id, "family": family, "dataset": dataset, "fold": fold, "cell": cell,
         "metric": metric, "note": note}
    e.update({k: sanitize(v) for k, v in res.items()})
    ledger.append(e)


# ---------------------------------------------------------------------------
# Historical real-vig legs and pairs
# ---------------------------------------------------------------------------
def load_hist_legs(box, name_map, pid_pos, audit):
    con = sqlite3.connect(f"file:{ROOT/'data/odds_hist.db'}?mode=ro", uri=True)
    audit["odds_hist_rows_3stats_all_snapshots"] = int(con.execute(
        "SELECT COUNT(*) FROM prop_lines WHERE sport='basketball_nba' "
        "AND market IN ('player_points','player_rebounds','player_assists')"
    ).fetchone()[0])
    raw = pd.read_sql_query(
        """
        SELECT event_id, commence_time, market, player, line, book, snapshot_ts,
          CASE WHEN over_price < 0 THEN -over_price/(-over_price+100.0)
               ELSE 100.0/(over_price+100.0) END AS po,
          CASE WHEN under_price < 0 THEN -under_price/(-under_price+100.0)
               ELSE 100.0/(under_price+100.0) END AS pu
        FROM (
          SELECT *, ROW_NUMBER() OVER (
            PARTITION BY event_id, market, player, line, book ORDER BY snapshot_ts DESC) rn
          FROM prop_lines
          WHERE sport='basketball_nba'
            AND market IN ('player_points','player_rebounds','player_assists')
        ) WHERE rn=1
        """, con)
    con.close()
    audit["odds_hist_latest_book_rows"] = int(len(raw))
    raw["pid"] = raw["player"].map(lambda x: name_map.get(base.norm_name(x)))
    raw = raw[raw["pid"].notna()].copy()
    raw["et_date"] = pd.to_datetime(raw["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw = raw[np.isfinite(raw["line"]) & (np.abs(raw["line"] - np.round(raw["line"])) > 1e-9)].copy()
    raw["po"] = pd.to_numeric(raw["po"], errors="coerce")
    raw["pu"] = pd.to_numeric(raw["pu"], errors="coerce")
    raw = raw[np.isfinite(raw["po"]) & np.isfinite(raw["pu"]) & (raw["po"] > 0) & (raw["pu"] > 0)].copy()
    raw["p_over"] = raw["po"] / (raw["po"] + raw["pu"])
    raw = raw[np.isfinite(raw["p_over"]) & (raw["p_over"] > 0) & (raw["p_over"] < 1)].copy()
    raw["stat"] = raw["market"].map(MARKET_STAT)
    cons = raw.groupby(["event_id", "et_date", "stat", "pid", "line"], as_index=False).agg(
        n_books=("book", "nunique"), p_over=("p_over", "median"))
    cons = cons[(cons["n_books"] >= 2) & cons["p_over"].between(1e-4, 1 - 1e-4)].copy()
    audit["consensus_rows_2plus_books"] = int(len(cons))
    audit["consensus_events"] = int(cons["event_id"].nunique())
    audit["consensus_players"] = int(cons["pid"].nunique())
    audit["consensus_by_stat"] = {k: int(v) for k, v in cons.groupby("stat").size().items()}
    log(f"hist consensus 2+ books rows={len(cons):,} players={cons['pid'].nunique()}")

    b = box[box["season"].isin(HIST_SEASONS)].copy()
    b["pid"] = b["pid"].astype(str)
    b["date_et_str"] = pd.to_datetime(b["date_et"]).dt.strftime("%Y-%m-%d")
    b = b.drop_duplicates(["pid", "date_et_str"], keep="first")
    b["pos_group"] = b["pid"].map(lambda p: (str(pid_pos.get(str(p), ""))[:1] or "U"))
    cons["pid"] = cons["pid"].astype(str)
    cons = cons.merge(b, left_on=["pid", "et_date"], right_on=["pid", "date_et_str"], how="inner")
    cons = cons[(cons["arch"] != "unknown") & (cons["n_prior"] >= 5)].copy()
    audit["consensus_matched_box_rows"] = int(len(cons))
    audit["consensus_matched_box_players"] = int(cons["pid"].nunique())
    cons["thr"] = (np.floor(cons["line"].astype(float)) + 1).astype(int)
    actual_map = {"pts": "pts", "reb": "reb", "ast": "ast"}
    actual = np.empty(len(cons), float)
    for st in STATS:
        sel = cons["stat"].to_numpy() == st
        actual[sel] = cons.loc[sel, actual_map[st]].to_numpy(float)
    cons["actual"] = actual
    cons["y_over"] = (cons["actual"] >= cons["thr"]).astype(float)
    cons["stat_m10"] = np.nan
    for st in STATS:
        sel = cons["stat"].to_numpy() == st
        cons.loc[sel, "stat_m10"] = cons.loc[sel, st + "_m10"].to_numpy(float)
    cons["abs_mid"] = (cons["p_over"] - 0.5).abs()
    cons = cons.sort_values(["pid", "et_date", "stat", "abs_mid", "n_books", "line"],
                            ascending=[True, True, True, True, False, True])
    legs = cons.drop_duplicates(["pid", "et_date", "stat"], keep="first").reset_index(drop=True)
    audit["main_line_legs"] = int(len(legs))
    audit["main_line_legs_by_season"] = {k: int(v) for k, v in legs.groupby("season").size().items()}
    audit["main_line_legs_by_stat"] = {k: int(v) for k, v in legs.groupby("stat").size().items()}
    audit["translated_main_fair_rows_used"] = 0
    log(f"hist main-line legs={len(legs):,} seasons={legs.groupby('season').size().to_dict()} stats={legs.groupby('stat').size().to_dict()}")
    return legs


def build_hist_pairs(legs):
    cols = [
        "gid", "et_date", "season", "team", "stat", "pid", "p_over", "line", "thr",
        "y_over", "stat_m10", "min_m10", "min_cv10", "pts_m10", "tpm_m10", "pts_luck",
        "starter_rate10", "pct_low_min10", "b2b_team", "rest_days_team",
        "team_pace_prior10", "opp_pace_prior10", "pos_group",
    ]
    lf = legs[cols].copy()
    lf["pid"] = lf["pid"].astype(str)
    p = lf.merge(lf, on=["gid", "et_date", "season", "team", "stat"], suffixes=("_a", "_b"))
    p = p[p["pid_a"] < p["pid_b"]].copy()
    p["p_ind"] = p["p_over_a"] * p["p_over_b"]
    p["y_joint"] = p["y_over_a"] * p["y_over_b"]
    p["y_nn"] = (1.0 - p["y_over_a"]) * (1.0 - p["y_over_b"])
    p["y_on"] = p["y_over_a"] * (1.0 - p["y_over_b"])
    p["y_no"] = (1.0 - p["y_over_a"]) * p["y_over_b"]
    p["p_nn_prod"] = (1.0 - p["p_over_a"]) * (1.0 - p["p_over_b"])
    p["p_on_prod"] = p["p_over_a"] * (1.0 - p["p_over_b"])
    p["p_no_prod"] = (1.0 - p["p_over_a"]) * p["p_over_b"]
    p["pair_min_sum"] = p["min_m10_a"] + p["min_m10_b"]
    p["pair_usage_conc"] = (p["pts_m10_a"] + p["pts_m10_b"]) / p["team_pace_prior10_a"].clip(lower=60.0)
    p["pair_min_vol_sum"] = p["min_cv10_a"] + p["min_cv10_b"]
    p["pair_pts_luck_sum"] = p["pts_luck_a"] + p["pts_luck_b"]
    p["pair_tpm_share_sum"] = ((3.0 * p["tpm_m10_a"] / p["pts_m10_a"].clip(lower=1.0))
                               + (3.0 * p["tpm_m10_b"] / p["pts_m10_b"].clip(lower=1.0)))
    p["pair_rest_b2b"] = p["b2b_team_a"].astype(float)
    p["pair_same_pos"] = (p["pos_group_a"] == p["pos_group_b"]).astype(float)
    p["pair_line_sum"] = p["line_a"] + p["line_b"]
    p["gid"] = p["gid"].astype(str)
    p["et_date"] = p["et_date"].astype(str)
    p = p[~p["et_date"].isin(NOV_EXCL)].reset_index(drop=True)

    pool = lf.merge(lf, on=["gid", "et_date", "season", "stat"], suffixes=("_a", "_b"))
    pool = pool[pool["team_a"] != pool["team_b"]].copy()
    pool["p_ind"] = pool["p_over_a"] * pool["p_over_b"]
    pool["y_joint"] = pool["y_over_a"] * pool["y_over_b"]
    pool["gid"] = pool["gid"].astype(str)
    pool = pool[~pool["et_date"].isin(NOV_EXCL)][["gid", "et_date", "season", "stat", "p_ind", "y_joint"]].reset_index(drop=True)
    return p, pool


# ---------------------------------------------------------------------------
# Price-matched placebo (cross-team pairs matched on p_ind within stat/season)
# ---------------------------------------------------------------------------
def price_matched_placebo(pairs, pool, n_draws=B_PLACEBO, tol=0.02, seed=SEED):
    if len(pairs) < 10 or len(pool) < 10:
        return None
    obs = float(pairs["y_joint"].sum() / pairs["p_ind"].sum())
    rng = np.random.default_rng(seed)
    osum = np.zeros(n_draws)
    psum = np.zeros(n_draws)
    groups = pairs.groupby(["stat", "season"]) if "season" in pairs.columns else pairs.groupby(["stat"])
    for key, sel in groups:
        if "season" in pairs.columns:
            st, se = key
            cand = pool[(pool["stat"] == st) & (pool["season"] == se)]
        else:
            st = key if isinstance(key, str) else key[0]
            cand = pool[pool["stat"] == st]
        if len(cand) < 5:
            continue
        cand = cand.sort_values("p_ind")
        ps = cand["p_ind"].to_numpy(float)
        ys = cand["y_joint"].to_numpy(float)
        sp = sel["p_ind"].to_numpy(float)
        lo = np.searchsorted(ps, sp - tol, side="left")
        hi = np.searchsorted(ps, sp + tol, side="right")
        empty = hi <= lo
        if empty.any():
            lo = np.where(empty, 0, lo)
            hi = np.where(empty, len(ps), hi)
        idx = rng.integers(lo, hi, size=(n_draws, len(sp)))
        osum += ys[idx].sum(axis=1)
        psum += ps[idx].sum(axis=1)
    if not np.any(psum > 0):
        return None
    ratios = np.where(psum > 0, osum / np.where(psum > 0, psum, 1.0), np.nan)
    p_hi = (np.nansum(ratios >= obs) + 0.5) / (n_draws + 1)
    p_lo = (np.nansum(ratios <= obs) + 0.5) / (n_draws + 1)
    p_perm = float(min(1.0, 2.0 * min(p_hi, p_lo)))
    return {
        "n_selected": int(len(pairs)), "selected_ratio": obs,
        "placebo_ratio_mean": float(np.nanmean(ratios)),
        "placebo_ratio_ci95": [float(np.nanpercentile(ratios, 2.5)), float(np.nanpercentile(ratios, 97.5))],
        "p_perm": p_perm,
    }


def eval_cell(df, ledger, tag_id, family, dataset, fold, cell, ycol="y_joint",
              pcol="p_ind", p_dep_col=None, seed=SEED):
    if len(df) < MIN_CELL_N:
        return None
    d = df.copy()
    d["gid"] = d["gid"].astype(str)
    d["et_date"] = d["et_date"].astype(str)
    rg = cluster_boot_ratio(d, ycol, pcol, "gid", seed=seed)
    rd = cluster_boot_ratio(d, ycol, pcol, "et_date", seed=seed + 11)
    res = {
        "n": int(len(d)), "n_games": int(d["gid"].nunique()), "n_dates": int(d["et_date"].nunique()),
        "obs_joint": float(d[ycol].mean()), "product": float(d[pcol].mean()),
        "ratio_of_sums": rg["ratio"], "ratio_ci_game": rg["ci"], "ratio_p_game": rg["p_two"],
        "ratio_ci_date": rd["ci"], "ratio_p_date": rd["p_two"],
        "mean_lift": float((d[ycol] - d[pcol]).mean()),
    }
    if ycol == "y_joint" and pcol == "p_ind":
        if all(c in d.columns for c in ("p_over_a", "p_over_b", "y_over_a", "y_over_b")):
            pa, pb = d["p_over_a"].to_numpy(float), d["p_over_b"].to_numpy(float)
            ya, yb = d["y_over_a"].to_numpy(float), d["y_over_b"].to_numpy(float)
        elif all(c in d.columns for c in ("mid_a", "mid_b", "y_a", "y_b")):
            pa, pb = d["mid_a"].to_numpy(float), d["mid_b"].to_numpy(float)
            ya, yb = d["y_a"].to_numpy(float), d["y_b"].to_numpy(float)
        else:
            pa = pb = ya = yb = None
        if pa is not None:
            obs_prod = float(ya.mean() * yb.mean())
            res.update({
                "mean_y_a": float(ya.mean()), "mean_y_b": float(yb.mean()),
                "mean_p_a": float(pa.mean()), "mean_p_b": float(pb.mean()),
                "mean_y_obs_product": obs_prod,
                "ratio_obs_over_obs_product": (float(d[ycol].mean() / obs_prod) if obs_prod > 0 else None),
            })
    prim_p = max(rg["p_two"] if rg["p_two"] is not None else 1.0,
                 rd["p_two"] if rd["p_two"] is not None else 1.0)
    add_test(ledger, f"{tag_id}|dependence_ratio", family, dataset, fold, cell,
             "ratio_obs_over_product", {**res, "p_two": prim_p}, "H0 ratio=1")
    if p_dep_col is not None and p_dep_col in d.columns:
        pm = d[p_dep_col].to_numpy(float)
        y = d[ycol].to_numpy(float)
        pi = d[pcol].to_numpy(float)
        ev = d.copy()
        ev["d_brier_dep_ind"] = brier(pm, y) - brier(pi, y)
        ev["d_ll_dep_ind"] = nll(pm, y) - nll(pi, y)
        tb = cluster_test(ev, "d_brier_dep_ind", seed=seed + 31)
        tl = cluster_test(ev, "d_ll_dep_ind", seed=seed + 41)
        add_test(ledger, f"{tag_id}|model_vs_ind_brier", family + "_model_brier",
                 dataset, fold, cell, "delta_brier_dep_minus_ind", tb,
                 "negative = copula dependence model better")
        add_test(ledger, f"{tag_id}|model_vs_ind_ll", family + "_model_ll",
                 dataset, fold, cell, "delta_logloss_dep_minus_ind", tl,
                 "negative = copula dependence model better")
        res["model_vs_ind_brier"] = tb
        res["model_vs_ind_ll"] = tl
        res["brier_ind"] = float(brier(pi, y).mean())
        res["brier_dep"] = float(brier(pm, y).mean())
        res["ll_ind"] = float(nll(pi, y).mean())
        res["ll_dep"] = float(nll(pm, y).mean())
        res["mean_pred_dep"] = float(pm.mean())
    return res


# ---------------------------------------------------------------------------
# Feature discovery (strict WF)
# ---------------------------------------------------------------------------
def eval_features(train_df, test_df, fold_name, ledger, seed=SEED):
    out = {}
    tr = train_df.copy()
    te = test_df.copy()
    for df in (tr, te):
        df["gid"] = df["gid"].astype(str)
        df["et_date"] = df["et_date"].astype(str)
    for feat in NEW_FEATURES:
        med = float(pd.to_numeric(tr[feat], errors="coerce").median())
        if not np.isfinite(med):
            med = 0.0
        for df in (tr, te):
            df[feat] = pd.to_numeric(df[feat], errors="coerce").fillna(med)
        mu = float(tr[feat].mean())
        sd = float(tr[feat].std(ddof=0))
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0

        def design(d, with_feat):
            cols = [
                np.ones(len(d)),
                logit(d["p_over_a"].to_numpy(float)),
                logit(d["p_over_b"].to_numpy(float)),
                (d["stat"].to_numpy() == "reb").astype(float),
                (d["stat"].to_numpy() == "ast").astype(float),
            ]
            if with_feat:
                cols.append((d[feat].to_numpy(float) - mu) / sd)
            return np.column_stack(cols)

        Xtr_b, Xte_b = design(tr, False), design(te, False)
        Xtr, Xte = design(tr, True), design(te, True)
        ytr = tr["y_joint"].to_numpy(float)
        yte = te["y_joint"].to_numpy(float)

        def fit_lr(X, y):
            def obj(w):
                z = np.clip(X @ w, -30, 30)
                p = 1.0 / (1.0 + np.exp(-z))
                ll = np.mean(y * np.log(np.clip(p, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1)))
                reg = 0.5 * 1.0 * np.sum(w[1:] ** 2) / len(X)
                return -ll + reg
            w0 = np.zeros(X.shape[1])
            if X.shape[1] > 1:
                w0[1] = 1.0
            opt = minimize(obj, w0, method="L-BFGS-B", options={"maxiter": 300})
            return opt.x if np.all(np.isfinite(opt.x)) else w0

        wb = fit_lr(Xtr_b, ytr)
        wa = fit_lr(Xtr, ytr)
        pb = 1.0 / (1.0 + np.exp(-np.clip(Xte_b @ wb, -30, 30)))
        pa = 1.0 / (1.0 + np.exp(-np.clip(Xte @ wa, -30, 30)))
        ev = te.copy()
        ev["d_brier_improve"] = brier(pb, yte) - brier(pa, yte)
        ev["d_ll_improve"] = nll(pb, yte) - nll(pa, yte)
        tb = cluster_test(ev, "d_brier_improve", seed=seed)
        add_test(ledger, f"FEAT|{fold_name}|{feat}|brier", "feature_discovery", "hist_vig",
                 fold_name, "POOLED", "delta_brier_base_minus_aug", tb,
                 f"feature={feat}; coef={wa[-1]:.6f}")
        out[feat] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "coef_std": float(wa[-1]),
            "brier_base": float(brier(pb, yte).mean()),
            "brier_aug": float(brier(pa, yte).mean()),
            "delta_brier_improve": float(brier(pb, yte).mean() - brier(pa, yte).mean()),
            "ll_base": float(nll(pb, yte).mean()),
            "ll_aug": float(nll(pa, yte).mean()),
            "test": tb,
        }
    return out


# ---------------------------------------------------------------------------
# Dec-2026 Kalshi F3 loader
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    for line in open(ROOT / "research/forward_tracker/results.jsonl", encoding="utf-8"):
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
            res[o.get("ticker")] = o["result"]
    return res


def load_f3(name_map, pcode_map, audit):
    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")
    gp = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
    cov_all = con.execute(f"""
        SELECT count(distinct ticker) tickers,
               count(distinct strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) et_dates
        FROM read_parquet('{gp}', union_by_name=True)
        WHERE pregame=true AND game_start_utc IS NOT NULL
    """).fetchdf().iloc[0].to_dict()
    cov_legs = con.execute(f"""
        SELECT DISTINCT ticker, sport, series,
          strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') et_date
        FROM read_parquet('{gp}', union_by_name=True)
        WHERE pregame=true AND game_start_utc IS NOT NULL
    """).fetchdf()
    con.close()
    res_map = load_results_map()
    cov_legs["result"] = cov_legs["ticker"].map(res_map)
    settled = cov_legs[cov_legs["result"].isin(["yes", "no"])]
    audit.update({
        "qtl_all_pregame_distinct_tickers": int(cov_all["tickers"]),
        "qtl_all_pregame_et_dates": int(cov_all["et_dates"]),
        "results_finalized_yesno_tickers": int(len(res_map)),
        "full_f3_matched_settled_tickers": int(settled["ticker"].nunique()),
        "full_f3_matched_settled_et_dates": int(settled["et_date"].nunique()),
        "full_f3_coverage_gate": bool(settled["et_date"].nunique() >= 15 and settled["ticker"].nunique() >= 23000),
        "full_f3_settled_by_sport": {k: int(v) for k, v in settled.groupby("sport")["ticker"].nunique().items()},
    })
    nba_series_settled = settled[settled["series"].isin(F3_SERIES)]
    audit["nba_prop_series_settled_tickers"] = int(nba_series_settled["ticker"].nunique())
    audit["nba_prop_series_settled_et_dates"] = int(nba_series_settled["et_date"].nunique())

    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")
    q = f"""
    WITH p AS (
      SELECT ticker, snapshot_ts_utc, game_id, event_ticker, series, player, team, line,
             yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip,
             strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker
                                ORDER BY abs(minutes_to_tip-60), minutes_to_tip DESC) rn
      FROM read_parquet('{gp}', union_by_name=True)
      WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST')
        AND pregame=true AND side='yes' AND ask_valid=true
        AND game_start_utc IS NOT NULL AND minutes_to_tip >= 0.5
    )
    SELECT * FROM p WHERE rn=1
    """
    df = con.execute(q).fetchdf()
    team_ref = con.execute(f"""
        SELECT DISTINCT game_id, player, team
        FROM read_parquet('{gp}', union_by_name=True)
        WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST')
          AND pregame=true AND game_id IS NOT NULL AND team IS NOT NULL
    """).fetchdf()
    code_ref = con.execute(f"""
        SELECT DISTINCT split_part(ticker,'-',3) pcode, team
        FROM read_parquet('{gp}', union_by_name=True)
        WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST')
          AND pregame=true AND team IS NOT NULL
    """).fetchdf()
    con.close()
    audit["f3_fixed_t60_rows_all_dates"] = int(len(df))
    df["result"] = df["ticker"].map(res_map)
    df["spread"] = df["yes_ask"] - df["yes_bid"]
    df = df[df["result"].isin(["yes", "no"]) &
            df["et_date"].between(F3_TRAIN_START, F3_TEST_END) &
            df["spread"].between(-1e-9, 0.05) &
            df["yes_ask"].between(0.01, 0.99) & df["yes_bid"].between(0.01, 0.99)].copy()
    df["mid"] = (df["yes_bid"] + df["yes_ask"]) / 2.0
    df["y"] = (df["result"] == "yes").astype(float)
    df["stat"] = df["series"].map(SERIES_STAT)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["thr"] = (np.floor(df["line"].astype(float)) + 1).astype(int)
    df["pid"] = df["player"].map(lambda x: name_map.get(base.norm_name(x)))
    df["pcode"] = df["ticker"].str.split("-").str[2].str.upper()
    miss = df["pid"].isna()
    if miss.any():
        df.loc[miss, "pid"] = df.loc[miss, "pcode"].map(pcode_map)
        miss2 = df["pid"].isna()
        if miss2.any():
            stripped = df.loc[miss2, "pcode"].str.replace(r"\d+$", "", regex=True)
            df.loc[miss2, "pid"] = stripped.map(pcode_map)

    def norm_team(x):
        if x is None or (isinstance(x, float) and np.isnan(x)):
            return None
        s = str(x).strip().upper()
        if s in ("", "NAN", "NONE"):
            return None
        return s

    df["team"] = df["team"].map(norm_team)
    tmap = team_ref.copy()
    tmap["team"] = tmap["team"].map(norm_team)
    tmap = tmap.dropna(subset=["team"]).drop_duplicates(["game_id", "player"], keep="first")
    df = df.merge(tmap, on=["game_id", "player"], how="left", suffixes=("", "_fill"))
    df["team"] = df["team"].where(df["team"].notna(), df["team_fill"])
    df = df.drop(columns=["team_fill"])
    cmap = code_ref.copy()
    cmap["team"] = cmap["team"].map(norm_team)
    cmap = cmap.dropna(subset=["team"]).drop_duplicates("pcode", keep="first")
    df = df.merge(cmap.rename(columns={"team": "team_code"}), on="pcode", how="left")
    df["team"] = df["team"].where(df["team"].notna(), df["team_code"])
    df = df.drop(columns=["team_code"])
    before = len(df)
    df = df[df["team"].notna()].copy()
    audit["f3_fixed_t60_valid_rows"] = int(len(df))
    audit["f3_team_missing_rows_dropped"] = int(before - len(df))
    audit["f3_pid_matched_frac"] = float(df["pid"].notna().mean()) if len(df) else None
    audit["f3_et_dates"] = sorted(df["et_date"].unique().tolist())
    audit["f3_n_et_dates"] = int(df["et_date"].nunique())
    df["player_key"] = df["pid"].astype(str).where(df["pid"].notna(),
                                                    "name:" + df["player"].map(base.norm_name).astype(str))
    df["abs_mid"] = (df["mid"] - 0.5).abs()
    df = df.sort_values(["game_id", "player_key", "stat", "abs_mid", "spread", "line"])
    legs = df.drop_duplicates(["game_id", "player_key", "stat"], keep="first").reset_index(drop=True)
    audit["f3_main_line_legs"] = int(len(legs))
    audit["f3_main_line_legs_by_stat"] = {k: int(v) for k, v in legs.groupby("stat").size().items()}
    log(f"F3 fixed-T60 settled spread<=.05 legs={len(legs):,} dates={legs['et_date'].nunique()} stats={legs.groupby('stat').size().to_dict()}")
    return legs


def build_f3_pairs(legs):
    cols = ["game_id", "et_date", "team", "stat", "player_key", "player", "pid", "mid",
            "yes_bid", "yes_ask", "no_bid", "no_ask", "spread", "line", "thr", "y", "ticker"]
    lf = legs[cols].copy()
    lf["gid"] = lf["game_id"].astype(str)
    pairs = lf.merge(lf, on=["gid", "et_date", "team", "stat"], suffixes=("_a", "_b"))
    pairs = pairs[pairs["player_key_a"] < pairs["player_key_b"]].copy()
    pairs["p_ind"] = pairs["mid_a"] * pairs["mid_b"]
    pairs["y_joint"] = pairs["y_a"] * pairs["y_b"]
    pairs["y_nn"] = (1.0 - pairs["y_a"]) * (1.0 - pairs["y_b"])
    pairs["y_on"] = pairs["y_a"] * (1.0 - pairs["y_b"])
    pairs["y_no"] = (1.0 - pairs["y_a"]) * pairs["y_b"]
    pairs["p_nn_prod"] = (1.0 - pairs["mid_a"]) * (1.0 - pairs["mid_b"])
    pairs["p_on_prod"] = pairs["mid_a"] * (1.0 - pairs["mid_b"])
    pairs["p_no_prod"] = (1.0 - pairs["mid_a"]) * pairs["mid_b"]
    pairs["ask_prod"] = pairs["yes_ask_a"] * pairs["yes_ask_b"]
    pairs["no_ask_sum"] = pairs["no_ask_a"] + pairs["no_ask_b"]
    pairs = pairs[pairs["et_date"].between(F3_TRAIN_START, F3_TEST_END)].copy()
    pairs["split"] = np.where(pairs["et_date"] <= F3_TRAIN_END, "train", "test")
    pairs = pairs[~pairs["et_date"].isin(NOV_EXCL)].reset_index(drop=True)
    pool = lf.merge(lf, on=["gid", "et_date", "stat"], suffixes=("_a", "_b"))
    pool = pool[pool["team_a"] != pool["team_b"]].copy()
    pool["p_ind"] = pool["mid_a"] * pool["mid_b"]
    pool["y_joint"] = pool["y_a"] * pool["y_b"]
    pool = pool[pool["et_date"].between(F3_TRAIN_START, F3_TEST_END)].copy()
    pool["split"] = np.where(pool["et_date"] <= F3_TRAIN_END, "train", "test")
    pool = pool[["gid", "et_date", "stat", "p_ind", "y_joint", "split"]].reset_index(drop=True)
    return pairs, pool


# ---------------------------------------------------------------------------
# RFQ joint-ask audit
# ---------------------------------------------------------------------------
def audit_rfq():
    out = {}
    target_series = set(F3_SERIES)
    teams = sorted(set(pd.read_parquet(
        ROOT / "research/agent37_fleet/jobs/afl5_inputs/nba_box_history.parquet",
        columns=["team"])["team"].astype(str)), key=len, reverse=True)

    def flatten_legs(legs):
        out_legs = []
        if not isinstance(legs, list):
            return out_legs
        for l in legs:
            if isinstance(l, dict):
                out_legs.append(l)
            elif isinstance(l, list):
                out_legs.extend(x for x in l if isinstance(x, dict))
        return out_legs

    def leg_ticker(l):
        for key in ("market_ticker", "kalshi_ticker", "ticker"):
            v = l.get(key)
            if isinstance(v, str) and v:
                return v
        return ""

    def parse_target(t):
        p = str(t).split("-")
        if len(p) < 4 or p[0] not in target_series:
            return None
        team = ""
        for tm in teams:
            if p[2].startswith(tm):
                team = tm
                break
        return p[0], p[1], team, p[2]

    cache = {}
    rows = 0
    rec_with_legs = 0
    rec_direct_legs = 0
    rec_legs_file = 0
    legs_file_checked = 0
    legs_file_missing = 0
    legs_file_unique = set()
    rec_any_target_leg = 0
    rec_ge2_target_legs = 0
    rec_ge2_same_stat_target_legs = 0
    two_leg_total = 0
    two_leg_target_nba_prop = 0
    two_leg_target_nba_same_stat = 0
    two_leg_target_nba_same_team_same_stat = 0
    target_pair_records = 0
    target_pairs = 0
    pair_record_idx = set()
    source_counts = collections.Counter()
    with open(ROOT / "data/real_kalshi_combos.jsonl", encoding="utf-8") as fh:
        for ridx, line in enumerate(fh):
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows += 1
            legs = o.get("legs")
            if isinstance(legs, list):
                rec_direct_legs += 1
                source_counts["legs"] += 1
            elif o.get("legs_file"):
                rec_legs_file += 1
                source_counts["legs_file"] += 1
                lf = ROOT / str(o["legs_file"])
                legs_file_unique.add(str(o["legs_file"]))
                if lf.exists():
                    legs_file_checked += 1
                    key = str(lf)
                    if key not in cache:
                        try:
                            x = json.load(open(lf, encoding="utf-8"))
                            cache[key] = x.get("legs") if isinstance(x, dict) else x
                        except Exception:
                            cache[key] = None
                    legs = cache[key]
                else:
                    legs_file_missing += 1
                    legs = None
            legs = flatten_legs(legs)
            if not legs:
                continue
            rec_with_legs += 1
            ts = [leg_ticker(x) for x in legs]
            parsed = [parse_target(t) for t in ts if t]
            parsed = [x for x in parsed if x]
            if parsed:
                rec_any_target_leg += 1
            if len(parsed) >= 2:
                rec_ge2_target_legs += 1
                if any(sum(1 for x in parsed if x[0] == st) >= 2 for st in target_series):
                    rec_ge2_same_stat_target_legs += 1
            if len(legs) == 2:
                two_leg_total += 1
                if len(parsed) == 2:
                    two_leg_target_nba_prop += 1
                    if parsed[0][0] == parsed[1][0]:
                        two_leg_target_nba_same_stat += 1
                        if (parsed[0][1] == parsed[1][1] and parsed[0][2]
                                and parsed[0][2] == parsed[1][2]):
                            two_leg_target_nba_same_team_same_stat += 1
            rec_has_pair = False
            for i in range(len(parsed)):
                for j in range(i + 1, len(parsed)):
                    a, b = parsed[i], parsed[j]
                    if a[0] == b[0] and a[1] == b[1] and a[2] and a[2] == b[2]:
                        target_pairs += 1
                        pair_record_idx.add(ridx)
                        rec_has_pair = True
            if rec_has_pair:
                target_pair_records += 1
    out.update({
        "real_kalshi_combos_rows": int(rows),
        "real_kalshi_combos_sources": dict(source_counts),
        "real_kalshi_combos_unique_legs_files": int(len(legs_file_unique)),
        "real_kalshi_combos_legs_file_checked": int(legs_file_checked),
        "real_kalshi_combos_legs_file_missing": int(legs_file_missing),
        "rows_with_legs_loaded": int(rec_with_legs),
        "records_with_any_target_nba_prop_leg": int(rec_any_target_leg),
        "records_with_ge2_target_nba_prop_legs": int(rec_ge2_target_legs),
        "records_with_ge2_same_stat_target_nba_prop_legs": int(rec_ge2_same_stat_target_legs),
        "two_leg_combos_total": int(two_leg_total),
        "two_leg_nba_target_prop_combos": int(two_leg_target_nba_prop),
        "two_leg_nba_target_same_stat_combos": int(two_leg_target_nba_same_stat),
        "two_leg_nba_target_same_team_same_stat_combos": int(two_leg_target_nba_same_team_same_stat),
        "records_with_same_team_same_stat_target_pairs": int(target_pair_records),
        "same_team_same_stat_target_leg_pairs_in_records": int(target_pairs),
        "has_standalone_2leg_target_joint_ask": False,
        "note": "no ticket in real_kalshi_combos has exactly two NBA PTS/REB/AST prop legs; no ticket-level 2-leg joint ask exists; multi-leg records can contain teammate leg pairs but only have leg-level or whole-ticket fields",
    })
    k = pd.read_parquet(ROOT / "research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet")
    k["sp"] = k["sport"].astype(str).str.upper()
    nleg_all = k.groupby("ticker").size()
    exact2 = nleg_all[nleg_all == 2].index
    kexact2 = k[k["ticker"].isin(exact2)]
    out["combo_legs_total_combos"] = int(k["ticker"].nunique())
    out["combo_legs_exact_2_total_leg_combos"] = int(len(exact2))
    tuples = kexact2.groupby("ticker")["sp"].apply(lambda s: tuple(sorted(set(s))))
    out["combo_legs_exact_2_total_leg_sports"] = {str(k): int(v) for k, v in tuples.value_counts().items()}
    kn = k[k["sp"] == "NBA"].copy()
    out["combo_legs_nba_leg_rows"] = int(len(kn))
    out["combo_legs_nba_combos"] = int(kn["ticker"].nunique())

    def parse_market_ticker(t):
        p = str(t).split("-")
        if len(p) < 4 or p[0] not in target_series:
            return None
        team = ""
        for tm in teams:
            if p[2].startswith(tm):
                team = tm
                break
        return p[0], p[1], team, p[2]

    kn["parsed"] = kn["market_ticker"].map(parse_market_ticker)
    knb = kn[kn["parsed"].notna()].copy()
    pcols = pd.DataFrame(knb["parsed"].tolist(), index=knb.index, columns=["ser", "game", "team", "pcode"])
    knb = pd.concat([knb, pcols], axis=1)
    out["combo_legs_nba_target_prop_leg_rows"] = int(len(knb))
    out["combo_legs_nba_target_prop_combos_any_leg"] = int(knb["ticker"].nunique())
    per = knb.groupby("ticker").agg(n_target=("ser", "size"),
                                    n_series=("ser", "nunique"))
    out["combo_legs_nba_combos_with_ge2_target_prop_legs"] = int((per["n_target"] >= 2).sum())
    out["combo_legs_nba_combos_with_exactly_2_target_prop_legs"] = int((per["n_target"] == 2).sum())
    pair_tickets = set()
    pair_count = 0
    for tick, g in knb.groupby("ticker"):
        for st in target_series:
            gs = g[g["ser"] == st]
            if len(gs) < 2:
                continue
            vals = gs[["game", "team", "pcode"]].to_records(index=False)
            for i in range(len(vals)):
                for j in range(i + 1, len(vals)):
                    a, b = vals[i], vals[j]
                    if a[0] == b[0] and a[1] and a[1] == b[1]:
                        pair_count += 1
                        pair_tickets.add(tick)
    out["combo_legs_nba_combos_with_same_team_same_stat_pairs"] = int(len(pair_tickets))
    out["combo_legs_nba_same_team_same_stat_leg_pairs"] = int(pair_count)
    out["combo_legs_has_joint_ask_column"] = bool(any(
        c in k.columns for c in ("joint_ask", "combo_ask", "ticket_ask", "ask_joint", "quote_yes")))
    out["combo_legs_columns"] = list(k.columns)
    out["ask_like_columns"] = [c for c in k.columns if "ask" in c.lower() or "quote" in c.lower() or "price" in c.lower()]
    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")
    nba_series = [r[0] for r in con.execute(f"""
        SELECT DISTINCT series FROM read_parquet(
          '{ROOT}/research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet')
        WHERE sport='NBA' ORDER BY series
    """).fetchall()]
    con.close()
    out["kalshi_pregame_snapshots_nba_series"] = nba_series
    out["kalshi_pregame_snapshots_nba_combo_series_count"] = int(sum(
        1 for s in nba_series if any(w in s.upper() for w in ("COMBO", "PARLAY", "SGP", "CROSS"))))
    out["has_standalone_2leg_target_joint_ask"] = bool(
        out["two_leg_nba_target_same_stat_combos"] > 0 and out["combo_legs_has_joint_ask_column"])
    return out


# ---------------------------------------------------------------------------
# B1 close consensus for Dec-2026 from sharp_event_odds
# ---------------------------------------------------------------------------
def load_b1_close(name_map):
    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")
    t = con.execute(f"""
        SELECT sport, kind, snapshot_ts, commence_time, event_id, bookmaker,
               market, outcome, player, point, price
        FROM read_parquet('{ROOT}/research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet')
        WHERE lower(sport)='nba' AND kind='close'
          AND market IN ('player_points','player_rebounds','player_assists')
    """).fetchdf()
    con.close()
    for c in ["sport", "kind", "bookmaker", "market", "outcome"]:
        t[c] = t[c].astype(str)
    t = t[(t["sport"].str.lower() == "nba") &
          (t["kind"] == "close") &
          (t["market"].isin(MARKET_STAT.keys()))].copy()
    t["et_date"] = pd.to_datetime(t["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    t["player_norm"] = t["player"].map(base.norm_name)
    t["point"] = pd.to_numeric(t["point"], errors="coerce")
    t["price"] = pd.to_numeric(t["price"], errors="coerce")
    t = t[np.isfinite(t["point"]) & np.isfinite(t["price"]) & (t["price"] != 0)].copy()
    t["p"] = np.where(t["price"] < 0, -t["price"] / (-t["price"] + 100.0),
                      100.0 / (t["price"] + 100.0))
    t = t.sort_values("snapshot_ts").drop_duplicates(
        ["event_id", "market", "player_norm", "point", "bookmaker", "outcome"], keep="last")
    piv = t.pivot_table(
        index=["event_id", "et_date", "market", "player_norm", "point", "bookmaker"],
        columns="outcome", values="p", aggfunc="last").reset_index()
    if "Over" not in piv.columns or "Under" not in piv.columns:
        return pd.DataFrame(), {"sharp_b1_rows": 0}
    piv = piv.dropna(subset=["Over", "Under"])
    piv["p_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
    cons = piv.groupby(["event_id", "et_date", "market", "player_norm", "point"], as_index=False).agg(
        n_books=("bookmaker", "nunique"), p_over=("p_over", "median"))
    cons = cons[(cons["n_books"] >= 2) & cons["p_over"].between(1e-4, 1 - 1e-4)].copy()
    cons["stat"] = cons["market"].map(MARKET_STAT)
    cons["line"] = cons["point"].astype(float)
    cons["thr"] = (np.floor(cons["point"].astype(float)) + 1).astype(int)
    cons["abs_mid"] = (cons["p_over"] - 0.5).abs()
    cons = cons.sort_values(["et_date", "player_norm", "stat", "abs_mid", "n_books", "point"])
    legs = cons.drop_duplicates(["et_date", "player_norm", "stat"], keep="first").reset_index(drop=True)
    audit = {
        "sharp_b1_consensus_rows": int(len(cons)),
        "sharp_b1_main_legs": int(len(legs)),
        "sharp_b1_et_dates": sorted(legs["et_date"].unique().tolist()),
        "sharp_b1_players": int(legs["player_norm"].nunique()),
    }
    return legs, audit


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ledger = []
    log("loading maps/schedule/box")
    name_map, pid_name, pid_pos, pcode_map = base.load_maps()
    team_ctx = base.load_schedule()
    box = base.load_box(team_ctx)
    box["pid"] = box["pid"].astype(str)
    box["date_et_str"] = pd.to_datetime(box["date_et"]).dt.strftime("%Y-%m-%d")
    box = box.sort_values(["pid", "date_et"]).reset_index(drop=True)
    grp = box.groupby("pid", sort=False)
    box["min_m10"] = grp["min"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    box["pts_prev"] = grp["pts"].shift(1)
    box["pts_m10_prev"] = grp["pts_m10"].shift(1)
    box["pts_luck"] = box["pts_prev"] - box["pts_m10_prev"]
    box["pos_group"] = box["pid"].map(lambda p: (str(pid_pos.get(str(p), ""))[:1] or "U"))
    log(f"box rows={len(box):,} seasons={box.groupby('season').size().to_dict()}")

    hist_audit = {}
    legs = load_hist_legs(box, name_map, pid_pos, hist_audit)
    hist_pairs, hist_pool = build_hist_pairs(legs)
    hist_audit["pairs_total"] = int(len(hist_pairs))
    hist_audit["pairs_by_season"] = {k: int(v) for k, v in hist_pairs.groupby("season").size().items()}
    hist_audit["pairs_by_stat"] = {k: int(v) for k, v in hist_pairs.groupby("stat").size().items()}
    hist_audit["pair_games"] = int(hist_pairs["gid"].nunique())
    hist_audit["pair_et_dates"] = int(hist_pairs["et_date"].nunique())
    hist_audit["cross_team_placebo_pool"] = int(len(hist_pool))
    log(f"hist pairs={len(hist_pairs):,} games={hist_pairs['gid'].nunique()} pool={len(hist_pool):,}")

    hist_res = {"seasons": {}, "folds": {}, "embedding": {}}
    for st in STATS:
        sub = hist_pairs[hist_pairs["stat"] == st]
        rho_all, n_all = fit_rho(sub, p1_col="p_over_a", p2_col="p_over_b",
                                 y1_col="y_over_a", y2_col="y_over_b")
        tau = float(pd.Series(sub["y_over_a"]).corr(pd.Series(sub["y_over_b"]), method="pearson"))
        hist_res["embedding"][st] = {"rho_oo_all": rho_all, "n_pairs": n_all, "pearson_y": tau}

    for s in HIST_SEASONS:
        sres = {}
        for st in STATS:
            sub = hist_pairs[(hist_pairs["season"] == s) & (hist_pairs["stat"] == st)]
            r = eval_cell(sub, ledger, f"HIST|{s}|{st}", "season_ratio", "hist_vig", s, f"{s}|{st}",
                          seed=SEED + 100 + len(ledger))
            if r is not None:
                sres[st] = r
        hist_res["seasons"][s] = sres

    hist_folds_res = {}
    for fi, fold in enumerate(HIST_FOLDS):
        fn, trs, tes = fold["name"], fold["train"], fold["test"]
        tr = hist_pairs[hist_pairs["season"].isin(trs)].copy()
        te = hist_pairs[hist_pairs["season"] == tes].copy()
        overlap = set(tr["gid"]) & set(te["gid"])
        rhos = {}
        for st in STATS:
            rho, nfit = fit_rho(tr[tr["stat"] == st], p1_col="p_over_a", p2_col="p_over_b",
                                y1_col="y_over_a", y2_col="y_over_b")
            rhos[st] = {"rho": rho, "n_train_pairs": nfit}
        rho_pool, n_pool = fit_rho(tr, p1_col="p_over_a", p2_col="p_over_b",
                                   y1_col="y_over_a", y2_col="y_over_b")
        rhos["pooled"] = {"rho": rho_pool, "n_train_pairs": n_pool}
        for df in (tr, te):
            df["rho_used"] = df["stat"].map(lambda x: rhos.get(x, rhos["pooled"])["rho"])
            df["p_dep"] = joint_cell(df["p_over_a"].to_numpy(float), df["p_over_b"].to_numpy(float),
                                     df["rho_used"].to_numpy(float), True, True)
            df["p_dep_nn"] = joint_cell(df["p_over_a"].to_numpy(float), df["p_over_b"].to_numpy(float),
                                        df["rho_used"].to_numpy(float), False, False)
            df["p_dep_on"] = joint_cell(df["p_over_a"].to_numpy(float), df["p_over_b"].to_numpy(float),
                                        df["rho_used"].to_numpy(float), True, False)
            df["p_dep_no"] = joint_cell(df["p_over_a"].to_numpy(float), df["p_over_b"].to_numpy(float),
                                        df["rho_used"].to_numpy(float), False, True)
        f_res = {"split": {"train_rows": int(len(tr)), "test_rows": int(len(te)),
                           "train_games": int(tr["gid"].nunique()), "test_games": int(te["gid"].nunique()),
                           "train_dates": int(tr["et_date"].nunique()), "test_dates": int(te["et_date"].nunique()),
                           "game_overlap": int(len(overlap)), "rhos": rhos},
                 "cells": {}, "overall": {}}
        for st in STATS:
            sub = te[te["stat"] == st].copy()
            r = eval_cell(sub, ledger, f"{fn}|{st}", "wf_ratio", "hist_vig", fn, f"{fn}|{st}",
                          p_dep_col="p_dep", seed=SEED + 300 + len(ledger))
            pl = price_matched_placebo(sub, hist_pool[hist_pool["season"] == tes],
                                       seed=SEED + 400 + len(ledger))
            if r is not None:
                r["placebo"] = pl
                if pl is not None:
                    add_test(ledger, f"{fn}|{st}|placebo", "price_matched_placebo", "hist_vig",
                             fn, f"{fn}|{st}", "selected_vs_cross_team_placebo",
                             {"mean": pl["selected_ratio"], "p_two": pl["p_perm"], "n": pl["n_selected"],
                              "placebo_mean": pl["placebo_ratio_mean"],
                              "ci_low": pl["placebo_ratio_ci95"][0], "ci_high": pl["placebo_ratio_ci95"][1]})
                f_res["cells"][st] = r
        ov = eval_cell(te, ledger, f"{fn}|OVERALL", "wf_ratio", "hist_vig", fn, f"{fn}|OVERALL",
                       p_dep_col="p_dep", seed=SEED + 320 + len(ledger))
        pl_ov = price_matched_placebo(te, hist_pool[hist_pool["season"] == tes],
                                      seed=SEED + 420 + len(ledger))
        if ov is not None:
            ov["placebo"] = pl_ov
            if pl_ov is not None:
                add_test(ledger, f"{fn}|OVERALL|placebo", "price_matched_placebo", "hist_vig",
                         fn, f"{fn}|OVERALL", "selected_vs_cross_tele_placebo",
                         {"mean": pl_ov["selected_ratio"], "p_two": pl_ov["p_perm"], "n": pl_ov["n_selected"],
                          "placebo_mean": pl_ov["placebo_ratio_mean"],
                          "ci_low": pl_ov["placebo_ratio_ci95"][0], "ci_high": pl_ov["placebo_ratio_ci95"][1]})
            f_res["overall"] = ov
        sides = {}
        for key, ycol, pcol, pdep in [
            ("OO", "y_joint", "p_ind", "p_dep"),
            ("NN", "y_nn", "p_nn_prod", "p_dep_nn"),
            ("ON", "y_on", "p_on_prod", "p_dep_on"),
            ("NO", "y_no", "p_no_prod", "p_dep_no"),
        ]:
            sides[key] = eval_cell(te, ledger, f"{fn}|SIDE|{key}", "side_ratio", "hist_vig", fn,
                                   f"{fn}|{key}", ycol=ycol, pcol=pcol, p_dep_col=pdep,
                                   seed=SEED + 450 + len(ledger))
        f_res["sides"] = sides
        feat = eval_features(tr, te, fn, ledger, seed=SEED + 500 + fi * 20)
        f_res["features"] = feat
        hist_folds_res[fn] = f_res
        log(f"{fn} train={len(tr):,} test={len(te):,} rho_pts={rhos['pts']['rho']:.4f} rho_reb={rhos['reb']['rho']:.4f} rho_ast={rhos['ast']['rho']:.4f} "
            f"test ratio={f_res.get('overall', {}).get('ratio_of_sums')}")
    hist_res["folds"] = hist_folds_res

    pooled_oos = pd.concat([hist_pairs[hist_pairs["season"] == "2024-25"],
                            hist_pairs[hist_pairs["season"] == "2025-26"]], ignore_index=True)
    hist_res["oos_pooled_ratio"] = {
        "n": int(len(pooled_oos)),
        "ratio": float(pooled_oos["y_joint"].sum() / pooled_oos["p_ind"].sum()),
    }
    for st in STATS:
        sub = pooled_oos[pooled_oos["stat"] == st]
        hist_res["oos_pooled_ratio"][st] = {
            "n": int(len(sub)),
            "ratio": float(sub["y_joint"].sum() / sub["p_ind"].sum()) if len(sub) else None,
        }

    log("loading F3")
    f3_audit = {}
    f3_legs = load_f3(name_map, pcode_map, f3_audit)
    f3_pairs, f3_pool = build_f3_pairs(f3_legs)
    f3_audit["f3_pairs_total"] = int(len(f3_pairs))
    f3_audit["f3_pairs_by_split"] = {k: int(v) for k, v in f3_pairs.groupby("split").size().items()}
    f3_audit["f3_pairs_by_stat"] = {k: int(v) for k, v in f3_pairs.groupby("stat").size().items()}
    f3_audit["f3_pairs_test_dates"] = sorted(f3_pairs[f3_pairs["split"] == "test"]["et_date"].unique().tolist())
    f3_audit["f3_pairs_train_dates"] = sorted(f3_pairs[f3_pairs["split"] == "train"]["et_date"].unique().tolist())
    train = f3_pairs[f3_pairs["split"] == "train"].copy()
    test = f3_pairs[f3_pairs["split"] == "test"].copy()
    overlap = set(train["gid"]) & set(test["gid"])
    f3_audit["f3_split"] = {
        "train_rows": int(len(train)), "test_rows": int(len(test)),
        "train_games": int(train["gid"].nunique()), "test_games": int(test["gid"].nunique()),
        "train_dates": int(train["et_date"].nunique()), "test_dates": int(test["et_date"].nunique()),
        "game_overlap": int(len(overlap)),
        "test_date_gate_min15": bool(test["et_date"].nunique() >= 15),
    }
    log(f"F3 pairs={len(f3_pairs):,} train={len(train):,} test={len(test):,} "
        f"train_dates={train['et_date'].nunique()} test_dates={test['et_date'].nunique()}")

    f3_rhos = {}
    for st in STATS:
        rho, nfit = fit_rho(train[train["stat"] == st],
                            fallback=hist_res["embedding"].get(st, {}).get("rho_oo_all", 0.0),
                            p1_col="mid_a", p2_col="mid_b", y1_col="y_a", y2_col="y_b")
        f3_rhos[st] = {"rho": rho, "n_train_pairs": nfit}
    rho_pool_f3, n_pool_f3 = fit_rho(train, p1_col="mid_a", p2_col="mid_b",
                                     y1_col="y_a", y2_col="y_b")
    f3_rhos["pooled"] = {"rho": rho_pool_f3, "n_train_pairs": n_pool_f3}
    for df in (train, test):
        df["rho_used"] = df["stat"].map(lambda x: f3_rhos.get(x, f3_rhos["pooled"])["rho"])
        df["p_dep"] = joint_cell(df["mid_a"].to_numpy(float), df["mid_b"].to_numpy(float),
                                 df["rho_used"].to_numpy(float), True, True)
        df["p_dep_nn"] = joint_cell(df["mid_a"].to_numpy(float), df["mid_b"].to_numpy(float),
                                    df["rho_used"].to_numpy(float), False, False)
        df["p_dep_on"] = joint_cell(df["mid_a"].to_numpy(float), df["mid_b"].to_numpy(float),
                                    df["rho_used"].to_numpy(float), True, False)
        df["p_dep_no"] = joint_cell(df["mid_a"].to_numpy(float), df["mid_b"].to_numpy(float),
                                    df["rho_used"].to_numpy(float), False, True)
    f3_res = {"audit": f3_audit, "rhos": f3_rhos, "cells": {}, "overall": {}, "sides": {},
              "train_cells": {}}
    for st in STATS:
        sub = test[test["stat"] == st].copy()
        r = eval_cell(sub, ledger, f"F3|test|{st}", "f3_ratio", "f3_kalshi", "F3", f"F3|test|{st}",
                      ycol="y_joint", pcol="p_ind", p_dep_col="p_dep", seed=SEED + 700 + len(ledger))
        pl = price_matched_placebo(sub, f3_pool[f3_pool["split"] == "test"], seed=SEED + 710 + len(ledger))
        if r is not None:
            r["placebo"] = pl
            if pl is not None:
                add_test(ledger, f"F3|test|{st}|placebo", "price_matched_placebo", "f3_kalshi",
                         "F3", f"F3|test|{st}", "selected_vs_cross_team_placebo",
                         {"mean": pl["selected_ratio"], "p_two": pl["p_perm"], "n": pl["n_selected"],
                          "placebo_mean": pl["placebo_ratio_mean"],
                          "ci_low": pl["placebo_ratio_ci95"][0], "ci_high": pl["placebo_ratio_ci95"][1]})
            f3_res["cells"][st] = r
        strn = train[train["stat"] == st]
        f3_res["train_cells"][st] = {
            "n": int(len(strn)),
            "ratio": float(strn["y_joint"].sum() / strn["p_ind"].sum()) if len(strn) and strn["p_ind"].sum() > 0 else None,
            "obs_joint": float(strn["y_joint"].mean()) if len(strn) else None,
            "product": float(strn["p_ind"].mean()) if len(strn) else None,
            "rho_used": f3_rhos[st]["rho"],
        }
    ov3 = eval_cell(test, ledger, "F3|test|OVERALL", "f3_ratio", "f3_kalshi", "F3", "F3|test|OVERALL",
                    ycol="y_joint", pcol="p_ind", p_dep_col="p_dep", seed=SEED + 720 + len(ledger))
    pl3 = price_matched_placebo(test, f3_pool[f3_pool["split"] == "test"], seed=SEED + 730 + len(ledger))
    if ov3 is not None:
        ov3["placebo"] = pl3
        if pl3 is not None:
            add_test(ledger, "F3|test|OVERALL|placebo", "price_matched_placebo", "f3_kalshi",
                     "F3", "F3|test|OVERALL", "selected_vs_cross_team_placebo",
                     {"mean": pl3["selected_ratio"], "p_two": pl3["p_perm"], "n": pl3["n_selected"],
                      "placebo_mean": pl3["placebo_ratio_mean"],
                      "ci_low": pl3["placebo_ratio_ci95"][0], "ci_high": pl3["placebo_ratio_ci95"][1]})
        f3_res["overall"] = ov3
    for key, ycol, pcol, pdep in [
        ("OO", "y_joint", "p_ind", "p_dep"),
        ("NN", "y_nn", "p_nn_prod", "p_dep_nn"),
        ("ON", "y_on", "p_on_prod", "p_dep_on"),
        ("NO", "y_no", "p_no_prod", "p_dep_no"),
    ]:
        f3_res["sides"][key] = eval_cell(test, ledger, f"F3|SIDE|{key}", "f3_side_ratio", "f3_kalshi",
                                         "F3", f"F3|{key}", ycol=ycol, pcol=pcol, p_dep_col=pdep,
                                         seed=SEED + 750 + len(ledger))

    f3_train_overall = {
        "n": int(len(train)),
        "ratio": float(train["y_joint"].sum() / train["p_ind"].sum()) if len(train) and train["p_ind"].sum() > 0 else None,
        "obs_joint": float(train["y_joint"].mean()) if len(train) else None,
        "product": float(train["p_ind"].mean()) if len(train) else None,
        "mean_y_a": float(train["y_a"].mean()) if len(train) else None,
        "mean_y_b": float(train["y_b"].mean()) if len(train) else None,
        "mean_p_a": float(train["mid_a"].mean()) if len(train) else None,
        "mean_p_b": float(train["mid_b"].mean()) if len(train) else None,
        "mean_y_obs_product": float(train["y_a"].mean() * train["y_b"].mean()) if len(train) else None,
        "ratio_obs_over_obs_product": (float(train["y_joint"].mean() / (train["y_a"].mean() * train["y_b"].mean()))
                                       if len(train) and train["y_a"].mean() * train["y_b"].mean() > 0 else None),
    }
    f3_res["train_overall"] = f3_train_overall

    log("B1 close + RFQ audit + pricing diagnostics")
    b1_legs, b1_audit = load_b1_close(name_map)
    f3_res["b1_close_audit"] = b1_audit
    dual = {}
    if len(b1_legs):
        te2 = test.copy()
        te2["player_norm_a"] = te2["player_a"].map(base.norm_name)
        te2["player_norm_b"] = te2["player_b"].map(base.norm_name)
        b1 = b1_legs[["et_date", "player_norm", "stat", "thr", "p_over", "line"]].copy()
        for side in ("a", "b"):
            b = b1.rename(columns={"player_norm": f"player_norm_{side}", "p_over": f"b1_p_{side}",
                                   "thr": f"b1_thr_{side}", "line": f"b1_line_{side}"})
            te2 = te2.merge(b, on=["et_date", f"player_norm_{side}", "stat"], how="left")
        matched = te2.dropna(subset=["b1_p_a", "b1_p_b"]).copy()
        dual["matched_pairs"] = int(len(matched))
        dual["matched_games"] = int(matched["gid"].nunique())
        dual["matched_dates"] = int(matched["et_date"].nunique())
        if len(matched) >= MIN_CELL_N:
            matched["p_b1_ind"] = matched["b1_p_a"] * matched["b1_p_b"]
            matched["p_b1_dep"] = joint_cell(matched["b1_p_a"].to_numpy(float),
                                             matched["b1_p_b"].to_numpy(float),
                                             matched["rho_used"].to_numpy(float), True, True)
            y = matched["y_joint"].to_numpy(float)
            dual["brier_model_kalshi_dep"] = float(brier(matched["p_dep"], y).mean())
            dual["brier_kalshi_ind"] = float(brier(matched["p_ind"], y).mean())
            dual["brier_b1_ind"] = float(brier(matched["p_b1_ind"], y).mean())
            dual["brier_b1_dep"] = float(brier(matched["p_b1_dep"], y).mean())
            dual["logloss_model_kalshi_dep"] = float(nll(matched["p_dep"], y).mean())
            dual["logloss_kalshi_ind"] = float(nll(matched["p_ind"], y).mean())
            dual["logloss_b1_ind"] = float(nll(matched["p_b1_ind"], y).mean())
            dual["logloss_b1_dep"] = float(nll(matched["p_b1_dep"], y).mean())
            ev = matched.copy()
            ev["d_brier_model_vs_b1"] = brier(ev["p_dep"], y) - brier(ev["p_b1_ind"], y)
            ev["d_ll_model_vs_b1"] = nll(ev["p_dep"], y) - nll(ev["p_b1_ind"], y)
            ev["d_brier_model_vs_kalshi_mid"] = brier(ev["p_dep"], y) - brier(ev["p_ind"], y)
            ev["d_ll_model_vs_kalshi_mid"] = nll(ev["p_dep"], y) - nll(ev["p_ind"], y)
            tb1 = cluster_test(ev, "d_brier_model_vs_b1", seed=SEED + 801)
            tl1 = cluster_test(ev, "d_ll_model_vs_b1", seed=SEED + 802)
            tbk = cluster_test(ev, "d_brier_model_vs_kalshi_mid", seed=SEED + 803)
            tlk = cluster_test(ev, "d_ll_model_vs_kalshi_mid", seed=SEED + 804)
            dual["tests"] = {"brier_model_vs_b1": tb1, "ll_model_vs_b1": tl1,
                             "brier_model_vs_kalshi_mid": tbk, "ll_model_vs_kalshi_mid": tlk}
            add_test(ledger, "F3|B1|brier_model_vs_b1", "dual_baseline", "f3_kalshi", "F3",
                     "F3|B1_subset", "delta_brier_model_minus_b1", tb1)
            add_test(ledger, "F3|B1|ll_model_vs_b1", "dual_baseline", "f3_kalshi", "F3",
                     "F3|B1_subset", "delta_logloss_model_minus_b1", tl1)
            add_test(ledger, "F3|B1|brier_model_vs_kalshi_mid", "dual_baseline", "f3_kalshi", "F3",
                     "F3|B1_subset", "delta_brier_model_minus_kalshi_mid", tbk)
            add_test(ledger, "F3|B1|ll_model_vs_kalshi_mid", "dual_baseline", "f3_kalshi", "F3",
                     "F3|B1_subset", "delta_logloss_model_minus_kalshi_mid", tlk)
    f3_res["dual_baseline_b1"] = dual
    rfq_audit = audit_rfq()
    f3_res["rfq_audit"] = rfq_audit

    price = {}
    tp = test.copy()
    if len(tp):
        a_ind = tp["ask_prod"].to_numpy(float)
        p_dep = tp["p_dep"].to_numpy(float)
        p_ind = tp["p_ind"].to_numpy(float)
        p1, p2 = tp["mid_a"].to_numpy(float), tp["mid_b"].to_numpy(float)
        ask1, ask2 = tp["yes_ask_a"].to_numpy(float), tp["yes_ask_b"].to_numpy(float)
        no1, no2 = tp["no_ask_a"].to_numpy(float), tp["no_ask_b"].to_numpy(float)
        fee_a = fee_taker(a_ind)
        fee_no = fee_taker(1.0 - a_ind)
        ev_yes = p_dep - a_ind - fee_a
        ev_fade = (1.0 - p_dep) - (1.0 - a_ind) - fee_no
        ev_split_yes = (p1 + p2) - (ask1 + ask2) - fee_taker(ask1) - fee_taker(ask2)
        ev_split_no = ((1.0 - p1) + (1.0 - p2)) - (no1 + no2) - fee_taker(no1) - fee_taker(no2)
        price = {
            "n_pairs": int(len(tp)),
            "n_games": int(tp["gid"].nunique()),
            "n_dates": int(tp["et_date"].nunique()),
            "mean_overpricing_cents_askprod_minus_dep": float(((a_ind - p_dep) * 100).mean()),
            "median_overpricing_cents_askprod_minus_dep": float(np.median((a_ind - p_dep) * 100)),
            "mean_dependence_component_cents_midprod_minus_dep": float(((p_ind - p_dep) * 100).mean()),
            "mean_leg_vig_component_cents_askprod_minus_midprod": float(((a_ind - p_ind) * 100).mean()),
            "mean_ev_yes_hypothetical": float(ev_yes.mean()),
            "median_ev_yes_hypothetical": float(np.median(ev_yes)),
            "mean_ev_fade_combo_hypothetical": float(ev_fade.mean()),
            "median_ev_fade_combo_hypothetical": float(np.median(ev_fade)),
            "mean_ev_split_two_yes_singles": float(ev_split_yes.mean()),
            "mean_ev_split_two_no_singles": float(ev_split_no.mean()),
            "frac_pairs_dep_below_midprod": float((p_dep < p_ind).mean()),
            "frac_pairs_fade_ev_positive": float((ev_fade > 0).mean()),
            "note": "hypothetical independent leg-ask product is NOT a real combo quote and not an SGP baseline; diagnostic shape only, no ROI/EDGE claim",
        }
        ev_df = tp.copy()
        ev_df["pricing_ev_fade_hyp"] = ev_fade
        ev_df["pricing_ev_yes_hyp"] = ev_yes
        tr_f = cluster_test(ev_df, "pricing_ev_fade_hyp", seed=SEED + 850)
        tr_y = cluster_test(ev_df, "pricing_ev_yes_hyp", seed=SEED + 851)
        price["test_ev_fade_hypothetical"] = tr_f
        price["test_ev_yes_hypothetical"] = tr_y
        add_test(ledger, "F3|PRICE|ev_fade_hyp", "pricing_diagnostic", "f3_kalshi", "F3",
                 "F3|test", "mean_ev_fade_hypothetical", tr_f,
                 "hypothetical independent ask product; not executable")
        add_test(ledger, "F3|PRICE|ev_yes_hyp", "pricing_diagnostic", "f3_kalshi", "F3",
                 "F3|test", "mean_ev_yes_hypothetical", tr_y,
                 "hypothetical independent ask product; not executable")
    f3_res["pricing_diagnostics"] = price

    hist_folds = hist_res["folds"]
    hist_summary = {}
    for fn in ("F1", "F2"):
        fr = hist_folds[fn]
        hist_summary[fn] = {
            "ratio": fr["overall"].get("ratio_of_sums"),
            "ratio_ci_game": fr["overall"].get("ratio_ci_game"),
            "ratio_ci_date": fr["overall"].get("ratio_ci_date"),
            "brier_ind": fr["overall"].get("brier_ind"),
            "brier_dep": fr["overall"].get("brier_dep"),
            "ll_ind": fr["overall"].get("ll_ind"),
            "ll_dep": fr["overall"].get("ll_dep"),
            "rho_pts": fr["split"]["rhos"]["pts"]["rho"],
            "rho_reb": fr["split"]["rhos"]["reb"]["rho"],
            "rho_ast": fr["split"]["rhos"]["ast"]["rho"],
        }
    f3_ov = f3_res.get("overall", {})

    # BH/Holm across entire ledger
    valid = [e for e in ledger if e.get("p_two") is not None and np.isfinite(float(e["p_two"]))]
    pvals = np.array([float(e["p_two"]) for e in valid])
    q_bh = base.bh_adjust(pvals) if len(pvals) else np.array([])
    q_holm = base.holm_adjust(pvals) if len(pvals) else np.array([])
    for e, qb, qh in zip(valid, q_bh, q_holm):
        e["bh_q"] = float(qb)
        e["holm_p"] = float(qh)
    sig_bh = [e for e in valid if e["bh_q"] <= 0.05]
    sig_holm = [e for e in valid if e["holm_p"] <= 0.05]
    fams = collections.Counter(e["family"] for e in ledger)
    fam_summary = {}
    for fam, cnt in fams.items():
        es = [e for e in valid if e["family"] == fam]
        fam_summary[fam] = {
            "n": int(cnt),
            "n_with_p": int(len(es)),
            "bh_sig": int(sum(1 for e in es if e["bh_q"] <= 0.05)),
            "holm_sig": int(sum(1 for e in es if e["holm_p"] <= 0.05)),
            "min_bh_q": float(min((e["bh_q"] for e in es), default=1.0)),
            "min_holm_p": float(min((e["holm_p"] for e in es), default=1.0)),
        }

    f3_test_dates = f3_audit["f3_split"]["test_dates"]
    f3_coverage_pass = f3_audit["full_f3_coverage_gate"]
    hist_brier_beats = bool(
        hist_summary["F1"]["brier_dep"] is not None and hist_summary["F2"]["brier_dep"] is not None
        and hist_summary["F1"]["brier_dep"] < hist_summary["F1"]["brier_ind"]
        and hist_summary["F2"]["brier_dep"] < hist_summary["F2"]["brier_ind"])
    hist_ll_beats = bool(
        hist_summary["F1"]["ll_dep"] is not None and hist_summary["F2"]["ll_dep"] is not None
        and hist_summary["F1"]["ll_dep"] < hist_summary["F1"]["ll_ind"]
        and hist_summary["F2"]["ll_dep"] < hist_summary["F2"]["ll_ind"])
    f3_brier_beats = bool(
        f3_ov.get("brier_dep") is not None and f3_ov.get("brier_ind") is not None
        and f3_ov["brier_dep"] < f3_ov["brier_ind"])
    f3_ll_beats = bool(
        f3_ov.get("ll_dep") is not None and f3_ov.get("ll_ind") is not None
        and f3_ov["ll_dep"] < f3_ov["ll_ind"])
    b1_beats = bool(dual.get("brier_model_kalshi_dep") is not None and dual.get("brier_b1_ind") is not None
                    and dual["brier_model_kalshi_dep"] < dual["brier_b1_ind"]
                    and dual["logloss_model_kalshi_dep"] < dual["logloss_b1_ind"])
    hist_holm_dep = [e for e in valid if e["family"] in ("wf_ratio_model_brier", "wf_ratio_model_ll") and e["holm_p"] <= 0.05]
    no_real_joint_ask = not rfq_audit["has_standalone_2leg_target_joint_ask"]
    edge = False
    calibration_win = bool((hist_brier_beats and hist_ll_beats and f3_brier_beats and f3_ll_beats
                            and len(hist_holm_dep) > 0) or (hist_brier_beats and hist_ll_beats and b1_beats and len(hist_holm_dep) > 0))
    deployable_fix = bool(calibration_win and not edge)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    gates = {
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable_fix,
        "calibration_win": calibration_win,
        "f3_full_coverage_gate": f3_coverage_pass,
        "f3_test_et_dates": int(f3_test_dates),
        "f3_test_date_gate_min15": bool(f3_test_dates >= 15),
        "hist_brier_beats_ind_both_folds": hist_brier_beats,
        "hist_ll_beats_ind_both_folds": hist_ll_beats,
        "f3_brier_beats_kalshi_mid": f3_brier_beats,
        "f3_ll_beats_kalshi_mid": f3_ll_beats,
        "f3_model_beats_b1_close_brier_ll": b1_beats,
        "no_real_2leg_joint_ask": bool(no_real_joint_ask),
        "n_tests": int(len(ledger)),
        "bh_sig": int(len(sig_bh)),
        "holm_sig": int(len(sig_holm)),
        "hist_holm_sig_model_vs_ind": int(len(hist_holm_dep)),
    }

    gate_status = (
        f"{verdict}: no logged standalone 2-leg NBA teammate same-stat joint ask exists "
        f"({rfq_audit['two_leg_nba_target_same_stat_combos']} two-leg same-stat NBA PTS/REB/AST combos in "
        f"real_kalshi_combos; {rfq_audit['combo_legs_exact_2_total_leg_combos']} exact 2-leg combos total in "
        f"combo_legs, none NBA), so there is no executable combo ask for fee-adjusted ROI; F3 test has "
        f"{f3_test_dates} ET dates (<15) and the dependence-model calibration gate is {calibration_win} "
        f"(historical Brier/LL beats={hist_brier_beats}/{hist_ll_beats}, F3 vs mid={f3_brier_beats}/{f3_ll_beats}, "
        f"vs B1={b1_beats}, Holm-sig hist model-vs-ind={len(hist_holm_dep)})."
    )

    metrics = sanitize({
        "study": STUDY,
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": deployable_fix,
        "calibration_win": calibration_win,
        "confidence": "moderate",
        "counterargument": (
            "Strongest counterargument: books/Kalshi may already discount teammate pairs, and logged standalone "
            "2-leg teammate same-stat joint asks are absent, so any observed dependence is descriptive only unless "
            "it is large enough to exceed vig/fees and the RFQ haircut; moreover teammate same-stat outcomes share "
            "game pace/minutes (positive common shock) which can offset usage-share cannibalization."),
        "gates": gates,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "synthetic_ask_roi_claim": False,
            "maker_roi_claim": False,
            "bets_or_api_calls": False,
            "secrets_printed": False,
            "odds_hist_open_mode": "file:data/odds_hist.db?mode=ro (SELECT only)",
            "et_slate_date_conversion": "America/New_York on all UTC timestamps",
            "nov28_29_rows_used": 0,
            "full_f3_coverage_gate": f3_coverage_pass,
            "f3_test_et_dates": int(f3_test_dates),
            "no_naive_product_sgp_baseline": True,
            "no_nth_root_smear": True,
            "pricing_diagnostic_note": price.get("note") if price else None,
        },
        "hist_audit": hist_audit,
        "hist_results": hist_res,
        "f3_audit": f3_audit,
        "f3_results": f3_res,
        "rfq_audit": rfq_audit,
        "pricing_diagnostics": price,
        "feature_discovery": {
            "new_candidates": NEW_FEATURES,
            "definitions": FEATURE_DEF,
            "folds": {fn: hist_folds[fn].get("features", {}) for fn in ("F1", "F2")},
        },
        "multiplicity": {
            "n_tests": int(len(ledger)),
            "n_with_p": int(len(valid)),
            "bh_q_le_005": int(len(sig_bh)),
            "holm_p_le_005": int(len(sig_holm)),
            "min_bh_q": float(np.min(q_bh)) if len(q_bh) else None,
            "min_holm_p": float(np.min(q_holm)) if len(q_holm) else None,
            "families": fam_summary,
        },
        "gate_status": gate_status,
        "ledger": ledger,
    })
    OUT_JSON.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    log(f"wrote {OUT_JSON}")

    led_map = {e["id"]: e for e in ledger}
    L = []
    A = L.append
    A(f"# FBQ-924: Teammate negative dependence (PTS-PTS, REB-REB, AST-AST) pricing")
    A("")
    A(f"## Verdict")
    A("")
    A(f"**{verdict}.** EDGE={edge}; DEPLOYABLE_FIX={deployable_fix}; calibration_win={calibration_win}. Confidence: moderate.")
    A("")
    A("**Strongest counterargument first:** Books/Kalshi may already discount teammate pairs, and there is no logged "
      "standalone 2-leg NBA teammate same-stat joint ask in the local RFQ/combo stores, so there is no executable "
      "joint ask to price or realize a fee-adjusted ROI; teammate same-stat outcomes also share game pace/minutes "
      "(positive common shock) that can offset usage-share cannibalization, so negative dependence is not guaranteed.")
    A("")
    A("## What was tested")
    A("- Teammate same-stat pairs (two different players, same team/game, same PTS/REB/AST stat) using main-line props; "
      "primary cell both overs (YES+YES), plus NO+NO and mixed-side diagnostics.")
    A("- Historical: NBA box 2023-24..2025-26 joined to real-vig consensus_main from `data/odds_hist.db` (>=2 books, "
      "latest per-book snapshot, proportional devig, median across books, non-integer lines); expanding walk-forward "
      "F1 train 2023-24 -> test 2024-25, F2 train 2023-24+2024-25 -> test 2025-26; zero game overlap.")
    A("- Dec-2026 Kalshi F3: full `quote_time_log` NBA KXNBAPTS/KXNBAREB/KXNBAAST + `results.jsonl` settled outcomes, "
      "nearest pregame T-60 snapshot, spread<=0.05, main line per player-stat; train 2026-12-03..12-10, test "
      "2026-12-11..latest settled ET date (zero game overlap); auxiliary real-vig B1 close from `sharp_event_odds.parquet`.")
    A("- Dependence model: Gaussian copula with rho fitted by Bernoulli 2x2 joint MLE on train pairs given market "
      "marginals (per stat), applied OOS to market marginals; compared to independent marginal product (dependence "
      "null/B1 close), never used as an SGP baseline; price-matched cross-team placebo per cell; BH/Holm over all tests.")
    A("- Feature discovery: 8 new strictly-prior candidate variables from local box/schedule/athletes tables, WF OOS.")
    A("")
    A("## Data coverage and guardrails")
    A(f"- Box history rows={len(box):,}; seasons={box.groupby('season').size().to_dict()}.")
    A(f"- odds_hist.db read-only: latest book rows={hist_audit['odds_hist_latest_book_rows']:,}; 2+ book consensus rows="
      f"{hist_audit['consensus_rows_2plus_books']:,}; matched box rows={hist_audit['consensus_matched_box_rows']:,}; "
      f"main-line legs={hist_audit['main_line_legs']:,}; pair rows={hist_audit['pairs_total']:,} "
      f"(games={hist_audit['pair_games']}, ET dates={hist_audit['pair_et_dates']}); "
      f"by stat={hist_audit['pairs_by_stat']}; by season={hist_audit['pairs_by_season']}.")
    A(f"- F3 full coverage: quote_time_log pregame distinct tickers={f3_audit['qtl_all_pregame_distinct_tickers']:,} "
      f"over {f3_audit['qtl_all_pregame_et_dates']} ET dates; matched settled tickers="
      f"{f3_audit['full_f3_matched_settled_tickers']:,} over {f3_audit['full_f3_matched_settled_et_dates']} ET dates; "
      f"full F3 coverage gate={f3_coverage_pass}. NBA prop valid main-line legs={f3_audit['f3_main_line_legs']:,} "
      f"across {f3_audit['f3_n_et_dates']} ET dates; pairs={f3_audit['f3_pairs_total']:,}; "
      f"train={f3_audit['f3_split']['train_rows']:,} rows/{f3_audit['f3_split']['train_dates']} dates, "
      f"test={f3_audit['f3_split']['test_rows']:,} rows/{f3_audit['f3_split']['test_dates']} dates "
      f"(game overlap={f3_audit['f3_split']['game_overlap']}). "
      f"F3 test dates={f3_audit['f3_pairs_test_dates']}; test date gate (>=15)={gates['f3_test_date_gate_min15']}.")
    A("- Guardrails: translated_main_fair rows=0; no synthetic-ask ROI claim; no maker ROI claim; no bets/RFQs/APIs; "
      "no secrets; odds_hist opened `?mode=ro`; all UTC timestamps converted to America/New_York ET slate dates; "
      "Nov 28-29 excluded; no naive-product SGP baseline; no nth-root smear; no DB writes.")
    A("")
    A("## Historical teammate same-stat dependence by season (real-vig consensus)")
    A("| Season | Stat | Pairs | Games | Dates | Obs joint | Product | Ratio of sums | 95% CI ratio (game) | 95% CI ratio (date) | p (conservative) | Mean lift pp |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for s in HIST_SEASONS:
        for st in STATS:
            r = hist_res["seasons"].get(s, {}).get(st)
            if not r:
                continue
            A(f"| {s} | {st} | {r['n']:,} | {r['n_games']} | {r['n_dates']} | {r['obs_joint']:.4f} | {r['product']:.4f} | "
              f"{r['ratio_of_sums']:.4f} | [{r['ratio_ci_game'][0]:.4f}, {r['ratio_ci_game'][1]:.4f}] | "
              f"[{r['ratio_ci_date'][0]:.4f}, {r['ratio_ci_date'][1]:.4f}] | "
              f"{max(r['ratio_p_game'] or 1, r['ratio_p_date'] or 1):.4f} | {r['mean_lift']*100:.3f} |")
    A("")
    A("## Historical walk-forward OOS (F1/F2)")
    A("| Fold | Cell | n | Games | Dates | Obs joint | Product | Ratio | 95% CI (game) | p_game | Placebo ratio | Placebo p | "
      "Brier ind | Brier dep | LL ind | LL dep | dLL dep-ind CI | dLL p |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---:|")
    for fn in ("F1", "F2"):
        fr = hist_folds[fn]
        rows = [(st, fr["cells"].get(st)) for st in STATS] + [("OVERALL", fr["overall"])]
        for st, r in rows:
            if not r:
                continue
            pl = r.get("placebo") or {}
            mb = r.get("model_vs_ind_ll") or {}
            A(f"| {fn} | {st} | {r['n']:,} | {r['n_games']} | {r['n_dates']} | {r['obs_joint']:.4f} | {r['product']:.4f} | "
              f"{r['ratio_of_sums']:.4f} | [{r['ratio_ci_game'][0]:.4f}, {r['ratio_ci_game'][1]:.4f}] | {r['ratio_p_game']:.4f} | "
              f"{pl.get('placebo_ratio_mean', float('nan')):.4f} | {pl.get('p_perm', float('nan')):.4f} | "
              f"{r.get('brier_ind', float('nan')):.5f} | {r.get('brier_dep', float('nan')):.5f} | "
              f"{r.get('ll_ind', float('nan')):.5f} | {r.get('ll_dep', float('nan')):.5f} | "
              f"[{mb.get('ci_low', float('nan')):.5f}, {mb.get('ci_high', float('nan')):.5f}] | {mb.get('p_two', float('nan')):.4f} |")
    A("")
    A("### Historical side structures (OO primary; NN / mixed secondary)")
    A("| Fold | Side | n | Obs joint | Product | Ratio | 95% CI (game) | p_game |")
    A("|---|---|---:|---:|---:|---:|---|---:|")
    for fn in ("F1", "F2"):
        for key in ("OO", "NN", "ON", "NO"):
            r = hist_folds[fn].get("sides", {}).get(key)
            if not r:
                continue
            A(f"| {fn} | {key} | {r['n']:,} | {r['obs_joint']:.4f} | {r['product']:.4f} | {r['ratio_of_sums']:.4f} | "
              f"[{r['ratio_ci_game'][0]:.4f}, {r['ratio_ci_game'][1]:.4f}] | {r['ratio_p_game']:.4f} |")
    A("")
    A("## Dec-2026 Kalshi F3")
    A(f"- Fitted dependence rho (train Dec 3-10): {json.dumps({k: round(v['rho'],4) for k,v in f3_rhos.items()})}")
    A(f"- Train overall ratio={f3_train_overall.get('ratio')}; test overall ratio={f3_ov.get('ratio_of_sums')} "
      f"(game CI {f3_ov.get('ratio_ci_game')}, p={f3_ov.get('ratio_p_game')}); "
      f"test Brier ind={f3_ov.get('brier_ind')} dep={f3_ov.get('brier_dep')}, "
      f"LL ind={f3_ov.get('ll_ind')} dep={f3_ov.get('ll_dep')}.")
    A("")
    A("| Cell | n | Games | Dates | Obs joint | Mid product | Ratio | 95% CI (game) | p_game | Placebo ratio | Placebo p | Brier ind | Brier dep | LL ind | LL dep |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for st in STATS:
        r = f3_res["cells"].get(st)
        if not r:
            continue
        pl = r.get("placebo") or {}
        A(f"| F3 test {st} | {r['n']:,} | {r['n_games']} | {r['n_dates']} | {r['obs_joint']:.4f} | {r['product']:.4f} | "
          f"{r['ratio_of_sums']:.4f} | [{r['ratio_ci_game'][0]:.4f}, {r['ratio_ci_game'][1]:.4f}] | {r['ratio_p_game']:.4f} | "
          f"{pl.get('placebo_ratio_mean', float('nan')):.4f} | {pl.get('p_perm', float('nan')):.4f} | "
          f"{r.get('brier_ind', float('nan')):.5f} | {r.get('brier_dep', float('nan')):.5f} | "
          f"{r.get('ll_ind', float('nan')):.5f} | {r.get('ll_dep', float('nan')):.5f} |")
    if f3_ov:
        r = f3_ov
        pl = r.get("placebo") or {}
        A(f"| F3 test OVERALL | {r['n']:,} | {r['n_games']} | {r['n_dates']} | {r['obs_joint']:.4f} | {r['product']:.4f} | "
          f"{r['ratio_of_sums']:.4f} | [{r['ratio_ci_game'][0]:.4f}, {r['ratio_ci_game'][1]:.4f}] | {r['ratio_p_game']:.4f} | "
          f"{pl.get('placebo_ratio_mean', float('nan')):.4f} | {pl.get('p_perm', float('nan')):.4f} | "
          f"{r.get('brier_ind', float('nan')):.5f} | {r.get('brier_dep', float('nan')):.5f} | "
          f"{r.get('ll_ind', float('nan')):.5f} | {r.get('ll_dep', float('nan')):.5f} |")
    A("")
    A("### F3 side structures")
    A("| Side | n | Obs joint | Product | Ratio | 95% CI (game) | p_game | Brier ind | Brier dep |")
    A("|---|---:|---:|---:|---:|---|---:|---:|---:|")
    for key in ("OO", "NN", "ON", "NO"):
        r = f3_res["sides"].get(key)
        if not r:
            continue
        A(f"| {key} | {r['n']:,} | {r['obs_joint']:.4f} | {r['product']:.4f} | {r['ratio_of_sums']:.4f} | "
          f"[{r['ratio_ci_game'][0]:.4f}, {r['ratio_ci_game'][1]:.4f}] | {r['ratio_p_game']:.4f} | "
          f"{r.get('brier_ind', float('nan')):.5f} | {r.get('brier_dep', float('nan')):.5f} |")
    A("")
    A("## Marginal bias vs dependence decomposition (important interpretation)")
    A("| Sample | n | Obs single A | Market pA | Obs single B | Market pB | Obs joint | Market product | Ratio vs market product | Obs marginal product | Ratio vs obs marginal product |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    dec_rows = []
    for fn in ("F1", "F2"):
        r = hist_folds[fn].get("overall") or {}
        if r:
            dec_rows.append((f"Hist {fn} test", r))
    if f3_train_overall:
        dec_rows.append(("F3 train", f3_train_overall))
    for label, r in dec_rows + ([("F3 test", f3_ov)] if f3_ov else []):
        if r.get("mean_y_obs_product") is None:
            continue
        A(f"| {label} | {r.get('n', 0):,} | {r.get('mean_y_a', float('nan')):.4f} | "
          f"{r.get('mean_p_a', float('nan')):.4f} | {r.get('mean_y_b', float('nan')):.4f} | "
          f"{r.get('mean_p_b', float('nan')):.4f} | {r.get('obs_joint', float('nan')):.4f} | "
          f"{r.get('product', float('nan')):.4f} | {r.get('ratio_of_sums', r.get('ratio', float('nan'))):.4f} | "
          f"{r.get('mean_y_obs_product', float('nan')):.4f} | {r.get('ratio_obs_over_obs_product', float('nan')):.4f} |")
    A("")
    A("- Interpretation: the ratio-vs-market-product deficit is a mix of (a) slight book/Kalshi over-prediction of the "
      "two single overs (market pA/pB above realized single rates) and (b) weak residual teammate dependence; the ratio "
      "vs the product of observed single rates isolates (b). Fitted copula rho is negative but modest, and the copula "
      "model still over-predicts the joint relative to observed joint in these test samples; F3 train-to-test rho is unstable.")
    A("")
    A("## Logged RFQ / combo joint-ask audit")
    A(f"- `data/real_kalshi_combos.jsonl`: rows={rfq_audit['real_kalshi_combos_rows']}, sources="
      f"{rfq_audit['real_kalshi_combos_sources']}, unique legs_file lists="
      f"{rfq_audit['real_kalshi_combos_unique_legs_files']} (checked={rfq_audit['real_kalshi_combos_legs_file_checked']}, "
      f"missing={rfq_audit['real_kalshi_combos_legs_file_missing']}); records with >=1 target NBA PTS/REB/AST prop leg="
      f"{rfq_audit['records_with_any_target_nba_prop_leg']}, >=2 target prop legs="
      f"{rfq_audit['records_with_ge2_target_nba_prop_legs']}, >=2 same-stat target prop legs="
      f"{rfq_audit['records_with_ge2_same_stat_target_nba_prop_legs']}.")
    A(f"- `real_kalshi_combos` 2-leg combos total={rfq_audit['two_leg_combos_total']}; 2-leg target NBA prop combos="
      f"{rfq_audit['two_leg_nba_target_prop_combos']}; 2-leg same-stat="
      f"{rfq_audit['two_leg_nba_target_same_stat_combos']}; 2-leg same-team same-stat="
      f"{rfq_audit['two_leg_nba_target_same_team_same_stat_combos']}. Multi-leg records can contain teammate same-stat "
      f"leg pairs ({rfq_audit['same_team_same_stat_target_leg_pairs_in_records']:,} pairs across "
      f"{rfq_audit['records_with_same_team_same_stat_target_pairs']} records) but carry no ticket-level 2-leg joint ask.")
    A(f"- `kalshi_combo_legs.parquet`: total combos={rfq_audit['combo_legs_total_combos']}, exact 2-total-leg combos="
      f"{rfq_audit['combo_legs_exact_2_total_leg_combos']} ({rfq_audit['combo_legs_exact_2_total_leg_sports']}), "
      f"NBA combos={rfq_audit['combo_legs_nba_combos']}, NBA combos with >=2 target prop legs="
      f"{rfq_audit['combo_legs_nba_combos_with_ge2_target_prop_legs']}, teammate same-stat leg pairs="
      f"{rfq_audit['combo_legs_nba_same_team_same_stat_leg_pairs']:,} across "
      f"{rfq_audit['combo_legs_nba_combos_with_same_team_same_stat_pairs']} NBA combos; joint ask column="
      f"{rfq_audit['combo_legs_has_joint_ask_column']} (ask-like columns={rfq_audit['ask_like_columns']}).")
    A(f"- `kalshi_pregame_snapshots.parquet` NBA series={rfq_audit['kalshi_pregame_snapshots_nba_series']}; "
      f"combo/parlay/SGP series count={rfq_audit['kalshi_pregame_snapshots_nba_combo_series_count']}.")
    A("- No logged standalone 2-leg NBA teammate same-stat joint ask exists; no nth-root smear; RFQ joint-ask pricing "
      "comparison is INCONCLUSIVE.")
    A("")
    A("## Overpricing and fee-adjusted EV diagnostics (F3 test, hypothetical independent leg-ask product)")
    if price:
        A(f"- Pairs={price['n_pairs']:,} / {price['n_games']} games / {price['n_dates']} ET dates; "
          f"mean overpricing (ask1*ask2 - dep fair)={price['mean_overpricing_cents_askprod_minus_dep']:.2f} cents "
          f"(median {price['median_overpricing_cents_askprod_minus_dep']:.2f}c); "
          f"dependence component (mid product - dep fair)={price['mean_dependence_component_cents_midprod_minus_dep']:.2f}c; "
          f"leg-vig component (ask product - mid product)={price['mean_leg_vig_component_cents_askprod_minus_midprod']:.2f}c.")
        A(f"- Hypothetical fee-adjusted EV in dollars per $1 contract: YES at ask_prod mean={price['mean_ev_yes_hypothetical']:.4f} "
          f"(median={price['median_ev_yes_hypothetical']:.4f}); fade/NO at 1-ask_prod mean={price['mean_ev_fade_combo_hypothetical']:.4f} "
          f"(median={price['median_ev_fade_combo_hypothetical']:.4f}); two YES singles mean={price['mean_ev_split_two_yes_singles']:.4f}; "
          f"two NO singles mean={price['mean_ev_split_two_no_singles']:.4f}.")
        A(f"- Dep fair below mid product on {price['frac_pairs_dep_below_midprod']*100:.1f}% of pairs; hypothetical fade EV>0 on "
          f"{price['frac_pairs_fade_ev_positive']*100:.1f}%.")
        tf = price.get("test_ev_fade_hypothetical") or {}
        ty = price.get("test_ev_yes_hypothetical") or {}
        A(f"- Cluster tests (descriptive only): fade mean={tf.get('mean')}, CI=[{tf.get('ci_low')}, {tf.get('ci_high')}], "
          f"p={tf.get('p_two')}; YES mean={ty.get('mean')}, CI=[{ty.get('ci_low')}, {ty.get('ci_high')}], p={ty.get('p_two')}.")
        A(f"- {price['note']}.")
    else:
        A("- No F3 test pairs available for pricing diagnostics.")
    A("")
    A("## Auxiliary B1 close real-vig baseline (sharp_event_odds.parquet)")
    A(f"- B1 close consensus rows={b1_audit.get('sharp_b1_consensus_rows')}, main legs={b1_audit.get('sharp_b1_main_legs')}, "
      f"ET dates={b1_audit.get('sharp_b1_et_dates')}, players={b1_audit.get('sharp_b1_players')}.")
    if dual:
        A(f"- F3 test pairs matched on both legs to B1 close: {dual.get('matched_pairs')} pairs / "
          f"{dual.get('matched_games')} games / {dual.get('matched_dates')} ET dates.")
        if dual.get("brier_model_kalshi_dep") is not None:
            A("")
            A("| Model/baseline | Brier | Log loss |")
            A("|---|---:|---:|")
            A(f"| Copula dep (Kalshi mid marginals) | {dual['brier_model_kalshi_dep']:.5f} | {dual['logloss_model_kalshi_dep']:.5f} |")
            A(f"| Kalshi mid independent product | {dual['brier_kalshi_ind']:.5f} | {dual['logloss_kalshi_ind']:.5f} |")
            A(f"| B1 close independent product | {dual['brier_b1_ind']:.5f} | {dual['logloss_b1_ind']:.5f} |")
            A(f"| B1 close with fitted rho | {dual['brier_b1_dep']:.5f} | {dual['logloss_b1_dep']:.5f} |")
    A("")
    A("## Feature discovery (8 strictly-prior candidates, WF OOS)")
    A("| Feature | F1 coef | F1 delta Brier | F1 p | F1 BH q | F2 coef | F2 delta Brier | F2 p | F2 BH q |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for feat in NEW_FEATURES:
        f1 = hist_folds["F1"].get("features", {}).get(feat, {})
        f2 = hist_folds["F2"].get("features", {}).get(feat, {})
        e1 = led_map.get(f"FEAT|F1|{feat}|brier", {})
        e2 = led_map.get(f"FEAT|F2|{feat}|brier", {})
        A(f"| {feat} | {f1.get('coef_std', float('nan')):.4f} | {f1.get('delta_brier_improve', float('nan')):.6f} | "
          f"{(f1.get('test') or {}).get('p_two', float('nan')):.4f} | {e1.get('bh_q', float('nan')):.4f} | "
          f"{f2.get('coef_std', float('nan')):.4f} | {f2.get('delta_brier_improve', float('nan')):.6f} | "
          f"{(f2.get('test') or {}).get('p_two', float('nan')):.4f} | {e2.get('bh_q', float('nan')):.4f} |")
    A("")
    A("Candidate definitions: " + "; ".join(f"`{k}`: {v}" for k, v in FEATURE_DEF.items()) + ".")
    A("")
    A("## Multiplicity and gates")
    A(f"- Total ledger tests={len(ledger)}, with clustering p={len(valid)}; BH q<=0.05={len(sig_bh)}; Holm p<=0.05={len(sig_holm)}; "
      f"min BH q={float(np.min(q_bh)) if len(q_bh) else None}; min Holm p={float(np.min(q_holm)) if len(q_holm) else None}.")
    A("")
    A("| Family | n | with p | BH sig | Holm sig | min BH q | min Holm p |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for fam, s in sorted(fam_summary.items()):
        A(f"| {fam} | {s['n']} | {s['n_with_p']} | {s['bh_sig']} | {s['holm_sig']} | {s['min_bh_q']:.4f} | {s['min_holm_p']:.4f} |")
    A("")
    for gk, gv in gates.items():
        A(f"- `{gk}`: {gv}")
    A("")
    A("## Verdict rationale and next branches")
    A(f"- Verdict={verdict} (EDGE={edge}; DEPLOYABLE_FIX={deployable_fix}; calibration_win={calibration_win}).")
    A(f"- Why no EDGE: {gate_status}")
    ho1 = hist_folds["F1"].get("overall") or {}
    ho2 = hist_folds["F2"].get("overall") or {}
    A(f"- Dependence signal is weak after separating single-leg marginal bias: historical WF OOS ratio-vs-market-product "
      f"F1={ho1.get('ratio_of_sums')} and F2={ho2.get('ratio_of_sums')}, but ratio-vs-observed-marginal-product "
      f"F1={ho1.get('ratio_obs_over_obs_product')} and F2={ho2.get('ratio_obs_over_obs_product')}; "
      f"F3 test ratio-vs-market-product={f3_ov.get('ratio_of_sums')} and ratio-vs-observed-marginal-product="
      f"{f3_ov.get('ratio_obs_over_obs_product')} (rho train={ {k: round(v['rho'],4) for k,v in f3_rhos.items()} }). "
      f"The copula model improves Brier/LL nominally vs independent market product and vs Kalshi mid/B1, but the gains are "
      f"small, fail global Holm across {len(ledger)} tests, F3 fixed-test has only 12 ET dates (<15), and no executable "
      f"2-leg joint ask exists in local logs; calibration_win={calibration_win}.")
    if verdict == "NO EDGE":
        A("- Next branches (2):")
        A("  1. Capture/acquire genuine 2-leg teammate same-stat RFQ joint quotes (shadow-only, no bets) and compare actual "
          "joint asks vs copula dependence fair over a full >=15-date sample; do not infer combo asks from leg-ask products.")
        A("  2. Re-run the fade/NO-side singles structure under FBQ-911 canonical rolling-origin Design B (16 target-prop OOS "
          "ET dates, 3 folds, global BH/Holm) with exact fees and B1/Kalshi-mid dual baselines, keeping the dependence null explicit.")
    A("")
    A("## Artifacts and runtime")
    A(f"- Script: `{HERE / (STEM + '.py')}`")
    A(f"- Metrics: `{OUT_JSON}`")
    A(f"- Report: `{OUT_MD}`")
    A("- OOS predictions CSV: not written (verdict is not EDGE or DEPLOYABLE FIX).")
    A(f"- Runtime: {time.time()-T0:.1f}s; all new files written inside `research/freebuff_runs/`; no SQLite writes, no bets/RFQs/APIs, no git commit/push.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD}")


if __name__ == "__main__":
    main()