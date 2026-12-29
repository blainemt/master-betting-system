#!/usr/bin/env python3
"""FBQ-FS-20261228-0809-0001: Same-player NBA points + threes joint overs.

Research only. Reads derived files only; no SQLite, no bets/APIs, no live code edits.
All outputs are inside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import gc
import json
import math
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUTDIR = ROOT / "research/freebuff_runs"
WORK = OUTDIR / "fbq_fs_20261228_0809_0001_work"
WORK.mkdir(parents=True, exist_ok=True)

HIST_PTS = ROOT / "data/projection_cache/nba_points_scored.pkl"
HIST_TPM = ROOT / "data/projection_cache/nba_threes_scored.pkl"
F3_QUOTES = OUTDIR / "fbq794_work/agent37_inputs/f3_nba_quotes.parquet"
BOX = ROOT / "research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"

MAX_DATE = "2026-12-26"
B = 2000
SEED = 2026122801
BAD_MMDD = {"11-28", "11-29"}
T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    return o


def devig_p(over_dec, under_dec):
    a = pd.to_numeric(over_dec, errors="coerce").to_numpy(float)
    b = pd.to_numeric(under_dec, errors="coerce").to_numpy(float)
    ok = np.isfinite(a) & np.isfinite(b) & (a > 1) & (b > 1)
    p = np.full(len(a), np.nan)
    inv_a = 1.0 / a[ok]
    inv_b = 1.0 / b[ok]
    p[ok] = inv_a / (inv_a + inv_b)
    return p


def season_of(date_s: str) -> str:
    y = int(date_s[:4])
    m = int(date_s[5:7])
    if m >= 7:
        return f"{y}-{str(y + 1)[-2:]}"
    return f"{y - 1}-{str(y)[-2:]}"


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -40, 40)
    return 1.0 / (1.0 + np.exp(-z))


def brier(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return float(np.mean((y - p) ** 2))


def logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(y, p, n_bins=10):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    bins = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(p, bins[1:-1], right=False), 0, n_bins - 1)
    out = 0.0
    for k in range(n_bins):
        m = idx == k
        if not np.any(m):
            continue
        out += abs(y[m].mean() - p[m].mean()) * m.mean()
    return float(out)


def calib_slope_intercept(y, p):
    y = np.asarray(y, float)
    x = logit(p)
    X = np.column_stack([np.ones(len(x)), x])
    beta = np.zeros(2)
    for _ in range(60):
        z = X @ beta
        pr = sigmoid(z)
        w = np.clip(pr * (1 - pr), 1e-8, None)
        H = X.T @ (w[:, None] * X) + 1e-6 * np.eye(2)
        g = X.T @ (y - pr)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return float(beta[0]), float(beta[1])


def cluster_lift_boot(df, y, a, b, qprod, cluster_col, seed, B=B):
    """Paired cluster bootstrap for lift = joint_mean / (a_mean * b_mean).
    Also returns lift of observed joint over mean market product q1*q2.
    """
    codes, uniq = pd.factorize(df[cluster_col].astype(str), sort=True)
    K = len(uniq)
    if K < 2:
        return None
    y = np.asarray(y, float)
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    qprod = np.asarray(qprod, float)
    ones = np.ones(len(y))
    sums = np.column_stack([
        np.bincount(codes, weights=y, minlength=K),
        np.bincount(codes, weights=a, minlength=K),
        np.bincount(codes, weights=b, minlength=K),
        np.bincount(codes, weights=ones, minlength=K),
        np.bincount(codes, weights=qprod, minlength=K),
    ])
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    agg = counts @ sums
    n_b = agg[:, 3]
    den = agg[:, 1] * agg[:, 2]
    ok = (n_b > 0) & (den > 0)
    lift_obs_b = np.full(B, np.nan)
    lift_obs_b[ok] = agg[ok, 0] * n_b[ok] / den[ok]
    qden = agg[:, 4]
    ok2 = (n_b > 0) & (qden > 0)
    lift_mkt_b = np.full(B, np.nan)
    lift_mkt_b[ok2] = agg[ok2, 0] / qden[ok2]
    return {
        "K": int(K),
        "lift_obs_b": lift_obs_b,
        "lift_mkt_b": lift_mkt_b,
        "n_boot_ok": int(np.isfinite(lift_obs_b).sum()),
    }


def lift_stats(df, y, a, b, q1, q2, direction, test_prefix, seed):
    """Compute observed lift stats plus date- and gid-clustered bootstrap CIs/p."""
    y = np.asarray(y, float)
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    q1 = np.asarray(q1, float)
    q2 = np.asarray(q2, float)
    qprod = q1 * q2
    n = len(y)
    ma, mb = float(a.mean()), float(b.mean())
    mj = float(y.mean())
    mq = float(qprod.mean())
    prod_marg = ma * mb
    lift_obs = mj / prod_marg if prod_marg > 0 else np.nan
    lift_mkt = mj / mq if mq > 0 else np.nan

    out = {
        "n": int(n),
        "n_dates": int(df["date"].astype(str).nunique()) if "date" in df.columns else None,
        "n_gids": int(df["gid"].astype(str).nunique()) if "gid" in df.columns else None,
        "joint_rate": mj,
        "marg_a_rate": ma,
        "marg_b_rate": mb,
        "product_marginals": prod_marg,
        "market_product_mean": mq,
        "lift_obs": lift_obs,
        "lift_vs_market": lift_mkt,
    }
    if n < 30:
        out.update({
            "lift_ci_date": [None, None], "lift_ci_gid": [None, None],
            "lift_mkt_ci_date": [None, None], "lift_mkt_ci_gid": [None, None],
            "p_dir_date": None, "p_dir_gid": None, "p_dir": None,
            "p_two_date": None, "p_two_gid": None, "p_two": None,
            "insufficient_n_lt30": True,
        })
        return out

    p_date = p_gid = None
    ci_obs = {"date": [None, None], "gid": [None, None]}
    ci_mkt = {"date": [None, None], "gid": [None, None]}
    for scheme, col in [("date", "date"), ("gid", "gid")]:
        if col not in df.columns:
            continue
        res = cluster_lift_boot(df, y, a, b, qprod, col, seed + (1 if scheme == "date" else 2))
        if res is None:
            continue
        lo = res["lift_obs_b"][np.isfinite(res["lift_obs_b"])]
        lm = res["lift_mkt_b"][np.isfinite(res["lift_mkt_b"])]
        if len(lo) >= 10:
            ci_obs[scheme] = [float(np.percentile(lo, 2.5)), float(np.percentile(lo, 97.5))]
            p_pos = (1 + np.sum(lo <= 1.0)) / (len(lo) + 1)
            p_neg = (1 + np.sum(lo >= 1.0)) / (len(lo) + 1)
            p_two = min(1.0, 2.0 * min(p_pos, p_neg))
            p_dir = p_pos if direction == "positive" else p_neg
            if scheme == "date":
                p_date, p_two_date = float(p_dir), float(p_two)
            else:
                p_gid, p_two_gid = float(p_dir), float(p_two)
        if len(lm) >= 10:
            ci_mkt[scheme] = [float(np.percentile(lm, 2.5)), float(np.percentile(lm, 97.5))]

    out.update({
        "lift_ci_date": ci_obs["date"],
        "lift_ci_gid": ci_obs["gid"],
        "lift_mkt_ci_date": ci_mkt["date"],
        "lift_mkt_ci_gid": ci_mkt["gid"],
        "p_dir_date": p_date if "p_date" in locals() else None,
        "p_dir_gid": p_gid if "p_gid" in locals() else None,
        "p_dir": max(p_date, p_gid) if (p_date is not None and p_gid is not None) else None,
        "p_two_date": p_two_date if "p_two_date" in locals() else None,
        "p_two_gid": p_two_gid if "p_two_gid" in locals() else None,
        "p_two": max(p_two_date, p_two_gid) if ("p_two_date" in locals() and "p_two_gid" in locals()) else None,
        "insufficient_n_lt30": False,
    })
    return out


def fit_log_lift(p_ind, y):
    """Fit constant log-odds lift c: p_dep = sigmoid(logit(p_ind)+c)."""
    x = logit(p_ind)
    y = np.asarray(y, float)
    c = 0.0
    for _ in range(80):
        pr = sigmoid(x + c)
        g = np.sum(y - pr)
        h = np.sum(pr * (1 - pr))
        if h <= 1e-9:
            break
        step = g / h
        c += step
        if abs(step) < 1e-8:
            break
    return float(c)


def cluster_delta_brier_boot(df, y, p_ind, p_dep, cluster_col, seed, B=B):
    codes, uniq = pd.factorize(df[cluster_col].astype(str), sort=True)
    K = len(uniq)
    if K < 2:
        return None
    diff = (np.asarray(y, float) - np.asarray(p_ind, float)) ** 2 - \
           (np.asarray(y, float) - np.asarray(p_dep, float)) ** 2
    ones = np.ones(len(y))
    sums = np.column_stack([
        np.bincount(codes, weights=diff, minlength=K),
        np.bincount(codes, weights=ones, minlength=K),
    ])
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    agg = counts @ sums
    n_b = agg[:, 1]
    ok = n_b > 0
    d_b = np.full(B, np.nan)
    d_b[ok] = agg[ok, 0] / n_b[ok]
    return d_b


def calibration_model_stats(df, y, q1, q2, train_mask, test_mask, side, fold, seed):
    """Calibration of independence vs train-fitted constant-dependence model."""
    y = np.asarray(y, float)
    p_ind = np.clip(np.asarray(q1, float) * np.asarray(q2, float), 1e-5, 1 - 1e-5)
    c = fit_log_lift(p_ind[train_mask], y[train_mask])
    p_dep = np.clip(sigmoid(logit(p_ind) + c), 1e-5, 1 - 1e-5)
    yy = y[test_mask]
    pi = p_ind[test_mask]
    pd_ = p_dep[test_mask]
    te = df[test_mask].copy()
    b_ind, b_dep = brier(yy, pi), brier(yy, pd_)
    ll_ind, ll_dep = logloss(yy, pi), logloss(yy, pd_)
    e_ind, e_dep = ece(yy, pi), ece(yy, pd_)
    i_ind, s_ind = calib_slope_intercept(yy, pi)
    i_dep, s_dep = calib_slope_intercept(yy, pd_)
    delta_b = b_ind - b_dep
    delta_ll = ll_ind - ll_dep
    p_date = p_gid = None
    ci_date = ci_gid = [None, None]
    for scheme in ["date", "gid"]:
        if scheme not in te.columns:
            continue
        res = cluster_delta_brier_boot(te, yy, pi, pd_, scheme, seed + (1 if scheme == "date" else 2))
        if res is None:
            continue
        arr = res[np.isfinite(res)]
        if len(arr) < 10:
            continue
        ci = [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
        p = float((1 + np.sum(arr <= 0.0)) / (len(arr) + 1))
        if scheme == "date":
            p_date, ci_date = p, ci
        else:
            p_gid, ci_gid = p, ci
    p_cons = max(p_date, p_gid) if (p_date is not None and p_gid is not None) else None
    return {
        "fold": fold,
        "side": side,
        "n_train": int(train_mask.sum()),
        "n_test": int(test_mask.sum()),
        "log_lift_c": c,
        "obs_joint": float(yy.mean()),
        "mean_p_ind": float(pi.mean()),
        "mean_p_dep": float(pd_.mean()),
        "brier_ind": b_ind,
        "brier_dep": b_dep,
        "logloss_ind": ll_ind,
        "logloss_dep": ll_dep,
        "ece_ind": e_ind,
        "ece_dep": e_dep,
        "calib_intercept_ind": i_ind,
        "calib_slope_ind": s_ind,
        "calib_intercept_dep": i_dep,
        "calib_slope_dep": s_dep,
        "delta_brier": delta_b,
        "delta_logloss": delta_ll,
        "delta_brier_ci_date": ci_date,
        "delta_brier_ci_gid": ci_gid,
        "p_dir_date": p_date,
        "p_dir_gid": p_gid,
        "p_dir": p_cons,
        "direction": "positive",
    }


def add_side_columns(df, side):
    """Add joint/marginal indicator and market probability columns for a joint cell."""
    d = df.copy()
    if side == "OO":
        a = d["y_pts"].to_numpy(float)
        b = d["y_tpm"].to_numpy(float)
        q1 = d["p_pts"].to_numpy(float)
        q2 = d["p_tpm"].to_numpy(float)
    elif side == "UU":
        a = 1.0 - d["y_pts"].to_numpy(float)
        b = 1.0 - d["y_tpm"].to_numpy(float)
        q1 = 1.0 - d["p_pts"].to_numpy(float)
        q2 = 1.0 - d["p_tpm"].to_numpy(float)
    elif side == "OU":
        a = d["y_pts"].to_numpy(float)
        b = 1.0 - d["y_tpm"].to_numpy(float)
        q1 = d["p_pts"].to_numpy(float)
        q2 = 1.0 - d["p_tpm"].to_numpy(float)
    elif side == "UO":
        a = 1.0 - d["y_pts"].to_numpy(float)
        b = d["y_tpm"].to_numpy(float)
        q1 = 1.0 - d["p_pts"].to_numpy(float)
        q2 = d["p_tpm"].to_numpy(float)
    else:
        raise ValueError(side)
    d["_a"] = a
    d["_b"] = b
    d["_y"] = a * b
    d["_q1"] = q1
    d["_q2"] = q2
    return d


def build_hist():
    log("loading historical scored props")
    pts = pd.read_pickle(HIST_PTS)
    tpm = pd.read_pickle(HIST_TPM)
    pts["date"] = pts["date"].astype(str)
    tpm["date"] = tpm["date"].astype(str)
    pts = pts[pts["date"] <= MAX_DATE].copy()
    tpm = tpm[tpm["date"] <= MAX_DATE].copy()
    keep_p = ["gid", "pid", "player", "date", "line", "actual", "y", "market_p",
              "over_decimal", "under_decimal", "modal", "books"]
    keep_t = keep_p
    pts = pts[keep_p].copy()
    tpm = tpm[keep_t].copy()
    pts["p_over"] = devig_p(pts["over_decimal"], pts["under_decimal"])
    tpm["p_over"] = devig_p(tpm["over_decimal"], tpm["under_decimal"])
    for x in (pts, tpm):
        x.dropna(subset=["line", "actual", "p_over"], inplace=True)
        x["y"] = (x["actual"] > x["line"]).astype(int)
    log(f"historic rows pts={len(pts):,} tpm={len(tpm):,}; modal pts={int(pts.modal.sum()):,} tpm={int(tpm.modal.sum()):,}")

    # Main lines: modal per gid,pid (official main line)
    pm = pts[pts["modal"]].drop_duplicates(["gid", "pid"]).copy()
    tm = tpm[tpm["modal"]].drop_duplicates(["gid", "pid"]).copy()
    pm = pm.rename(columns={"line": "line_pts", "actual": "actual_pts", "y": "y_pts",
                            "p_over": "p_pts", "market_p": "market_p_pts",
                            "over_decimal": "over_dec_pts", "under_decimal": "under_dec_pts",
                            "books": "books_pts"}).drop(columns=["modal"])
    tm = tm.rename(columns={"line": "line_tpm", "actual": "actual_tpm", "y": "y_tpm",
                            "p_over": "p_tpm", "market_p": "market_p_tpm",
                            "over_decimal": "over_dec_tpm", "under_decimal": "under_dec_tpm",
                            "books": "books_tpm"}).drop(columns=["modal"])
    pair_cols = ["gid", "pid", "player", "date"]
    main = pm.merge(tm.drop(columns=["player", "date"]), on=["gid", "pid"], how="inner")
    main = main[main["player"].notna()].copy()
    main["date"] = main["date"].astype(str)
    main = main[main["date"].str.slice(5, 10).isin(BAD_MMDD) == False].copy()
    main["season"] = main["date"].map(season_of)
    main["gid"] = main["gid"].astype(str)
    main["pid"] = main["pid"].astype(str)

    # Adjacent rungs for each player-game and stat (all alternate rows in scored cache)
    def adj_fields(all_df, tag):
        z = all_df.sort_values(["gid", "pid", "line"]).drop_duplicates(["gid", "pid", "line"]).copy()
        z["gid"] = z["gid"].astype(str)
        z["pid"] = z["pid"].astype(str)
        g = z.groupby(["gid", "pid"], sort=False)
        z[f"prev_line_{tag}"] = g["line"].shift(1)
        z[f"prev_p_over_{tag}"] = g["p_over"].shift(1)
        z[f"next_line_{tag}"] = g["line"].shift(-1)
        z[f"next_p_over_{tag}"] = g["p_over"].shift(-1)
        return z[["gid", "pid", "line", f"prev_line_{tag}", f"prev_p_over_{tag}",
                  f"next_line_{tag}", f"next_p_over_{tag}"]]

    pa = adj_fields(pts, "pts").rename(columns={"line": "line_pts"})
    ta = adj_fields(tpm, "tpm").rename(columns={"line": "line_tpm"})
    main = main.merge(pa, on=["gid", "pid", "line_pts"], how="left")
    main = main.merge(ta, on=["gid", "pid", "line_tpm"], how="left")
    main["has_adj_lower_both"] = main["prev_line_pts"].notna() & main["prev_line_tpm"].notna()
    main["has_adj_upper_both"] = main["next_line_pts"].notna() & main["next_line_tpm"].notna()
    main["near_miss_any"] = (
        (np.abs(main["actual_pts"] - main["line_pts"]) == 0.5) |
        (np.abs(main["actual_tpm"] - main["line_tpm"]) == 0.5)
    )
    main["near_miss_missed_over"] = (
        ((main["line_pts"] - main["actual_pts"]) == 0.5) |
        ((main["line_tpm"] - main["actual_tpm"]) == 0.5)
    )
    log(f"historic main pairs={len(main):,}, adj lower both={int(main.has_adj_lower_both.sum()):,}, "
        f"adj upper both={int(main.has_adj_upper_both.sum()):,}, near-miss any={int(main.near_miss_any.sum()):,}")
    return main, pts, tpm


def make_adj_frame(df, mode):
    """Create a frame using adjacent-rung lines for both stats or main lines."""
    if mode == "main":
        return df.copy()
    d = df.copy()
    if mode == "adj_lower":
        d = d[d["has_adj_lower_both"]].copy()
        d["line_pts"] = d["prev_line_pts"]
        d["line_tpm"] = d["prev_line_tpm"]
        d["p_pts"] = d["prev_p_over_pts"]
        d["p_tpm"] = d["prev_p_over_tpm"]
    elif mode == "adj_upper":
        d = d[d["has_adj_upper_both"]].copy()
        d["line_pts"] = d["next_line_pts"]
        d["line_tpm"] = d["next_line_tpm"]
        d["p_pts"] = d["next_p_over_pts"]
        d["p_tpm"] = d["next_p_over_tpm"]
    else:
        raise ValueError(mode)
    d["y_pts"] = (d["actual_pts"] > d["line_pts"]).astype(int)
    d["y_tpm"] = (d["actual_tpm"] > d["line_tpm"]).astype(int)
    return d


def build_f3():
    log("loading Dec-2026 Kalshi panel and box scores")
    q = pd.read_parquet(F3_QUOTES)
    b = pd.read_parquet(BOX)
    q["game_id"] = q["game_id"].astype(str)
    b["game_id"] = b["game_id"].astype(str)
    q = q[q["date_et"].astype(str) <= MAX_DATE].copy()
    q["date_et"] = q["date_et"].astype(str)
    q["player"] = q["player"].astype(str).str.strip()
    b["player"] = b["player"].astype(str).str.strip()
    q = q[["ticker", "series", "market", "player", "team", "game_id", "line",
           "date_et", "yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes", "mid_no",
           "spr_yes", "spr_no", "result_yes", "minutes_to_tip", "snapshot_ts_utc"]].copy()
    # Real Kalshi quote validity filters
    q = q[
        q["minutes_to_tip"].astype(float) > 0
    ].copy()
    q = q[
        q["spr_yes"].between(-1e-9, 0.05 + 1e-9) &
        q["spr_no"].between(-1e-9, 0.05 + 1e-9) &
        q["yes_ask"].between(0.05, 0.95) &
        q["no_ask"].between(0.05, 0.95) &
        q["mid_yes"].between(0.0, 1.0)
    ].copy()
    bx = b[["game_id", "player", "date", "team", "dnp", "minutes", "pts", "tpm"]].copy()
    bx = bx.rename(columns={"date": "box_date", "team": "box_team", "pts": "actual_pts",
                            "tpm": "actual_tpm"})
    q = q.merge(bx, on=["game_id", "player"], how="left")
    matched = q["minutes"].notna()
    q = q[matched & (q["dnp"] != True) & (pd.to_numeric(q["minutes"], errors="coerce") > 0)].copy()
    q["p_over"] = q["mid_yes"].astype(float)
    q["p_over_ask"] = q["yes_ask"].astype(float)
    q["actual_pts"] = q["actual_pts"].astype(float)
    q["actual_tpm"] = q["actual_tpm"].astype(float)
    q["line"] = q["line"].astype(float)
    # Verify Kalshi settlement equals box outcome
    q["y_box"] = (np.where(q["series"] == "KXNBAPTS", q["actual_pts"], q["actual_tpm"]) > q["line"]).astype(int)
    match_rate = float((q["y_box"].astype(int) == q["result_yes"].astype(int)).mean())
    log(f"F3 valid non-DNP quotes={len(q):,}, tickers={q.ticker.nunique():,}, dates={q.date_et.nunique()}, "
        f"box-settlement match={match_rate:.6f}")

    # Adjacent rungs per series/game/player
    q = q.sort_values(["series", "game_id", "player", "line"])
    g = q.groupby(["series", "game_id", "player"], sort=False)
    q["prev_line"] = g["line"].shift(1)
    q["prev_p_over"] = g["p_over"].shift(1)
    q["next_line"] = g["line"].shift(-1)
    q["next_p_over"] = g["p_over"].shift(-1)
    q["dist"] = (q["mid_yes"] - 0.5).abs()
    adj_cols = ["series", "game_id", "player", "line", "prev_line", "prev_p_over", "next_line", "next_p_over"]
    qa = q[adj_cols].copy()
    # Main line = pregame rung closest to 0.5 mid; drop shifted fields before merging back
    q_base = q.drop(columns=["prev_line", "prev_p_over", "next_line", "next_p_over"], errors="ignore")
    main_all = q_base.sort_values(["series", "game_id", "player", "dist", "line"]).groupby(
        ["series", "game_id", "player"], as_index=False).first()
    main_all = main_all.merge(qa, on=["series", "game_id", "player", "line"], how="left")
    pts = main_all[main_all["series"] == "KXNBAPTS"].copy()
    tpm = main_all[main_all["series"] == "KXNBA3PT"].copy()
    pcols = ["game_id", "player", "date_et", "line", "p_over", "p_over_ask", "yes_ask", "no_ask",
             "mid_yes", "actual_pts", "result_yes", "minutes", "prev_line", "prev_p_over",
             "next_line", "next_p_over", "ticker"]
    tcols = pcols + ["actual_tpm"]
    pts = pts[[c for c in pcols if c in pts.columns]].copy()
    tpm = tpm[[c for c in tcols if c in tpm.columns]].copy()
    # actual_pts also needed from tpm merge? Box table has both columns on both series rows; keep both
    pts = pts.rename(columns={
        "line": "line_pts", "p_over": "p_pts", "p_over_ask": "ask_pts", "yes_ask": "yes_ask_pts",
        "no_ask": "no_ask_pts", "mid_yes": "mid_pts", "actual_pts": "actual_pts",
        "result_yes": "res_pts", "minutes": "minutes_pts", "prev_line": "prev_line_pts",
        "prev_p_over": "prev_p_pts", "next_line": "next_line_pts", "next_p_over": "next_p_pts",
        "ticker": "ticker_pts",
    })
    tpm = tpm.rename(columns={
        "line": "line_tpm", "p_over": "p_tpm", "p_over_ask": "ask_tpm", "yes_ask": "yes_ask_tpm",
        "no_ask": "no_ask_tpm", "mid_yes": "mid_tpm", "actual_tpm": "actual_tpm",
        "result_yes": "res_tpm", "minutes": "minutes_tpm", "prev_line": "prev_line_tpm",
        "prev_p_over": "prev_p_tpm", "next_line": "next_line_tpm", "next_p_over": "next_p_tpm",
        "ticker": "ticker_tpm",
    })
    # Both series rows carry actual_pts and actual_tpm from box; drop duplicates safely
    if "actual_pts" in tpm.columns:
        tpm = tpm.drop(columns=["actual_pts"])
    if "actual_tpm" in pts.columns:
        pts = pts.drop(columns=["actual_tpm"])
    main = pts.merge(tpm.drop(columns=["date_et"]), on=["game_id", "player"], how="inner")
    # Merge on game_id + player so only same-player pairs enter.
    main["date"] = main["date_et"].astype(str)
    main["season"] = main["date"].map(season_of)
    main["gid"] = main["game_id"].astype(str)
    main["pid"] = main["player"].astype(str)
    main["y_pts"] = (main["actual_pts"] > main["line_pts"]).astype(int)
    main["y_tpm"] = (main["actual_tpm"] > main["line_tpm"]).astype(int)
    # Verify paired row outcomes against Kalshi settlement
    ok_pts = float((main["y_pts"] == main["res_pts"].astype(int)).mean())
    ok_tpm = float((main["y_tpm"] == main["res_tpm"].astype(int)).mean())
    main["has_adj_lower_both"] = main["prev_line_pts"].notna() & main["prev_line_tpm"].notna()
    main["has_adj_upper_both"] = main["next_line_pts"].notna() & main["next_line_tpm"].notna()
    main["near_miss_any"] = (
        (np.abs(main["actual_pts"] - main["line_pts"]) == 0.5) |
        (np.abs(main["actual_tpm"] - main["line_tpm"]) == 0.5)
    )
    main["near_miss_missed_over"] = (
        ((main["line_pts"] - main["actual_pts"]) == 0.5) |
        ((main["line_tpm"] - main["actual_tpm"]) == 0.5)
    )
    log(f"F3 main pairs={len(main):,}, dates={main.date.nunique()}, gids={main.gid.nunique()}, "
        f"outcome match pts/tpm={ok_pts:.6f}/{ok_tpm:.6f}, adj lower both={int(main.has_adj_lower_both.sum()):,}, "
        f"adj upper both={int(main.has_adj_upper_both.sum()):,}, near-miss any={int(main.near_miss_any.sum()):,}")
    return main


def make_f3_adj_frame(df, mode):
    d = df.copy()
    if mode == "adj_lower":
        d = d[d["has_adj_lower_both"]].copy()
        d["line_pts"] = d["prev_line_pts"]
        d["line_tpm"] = d["prev_line_tpm"]
        d["p_pts"] = d["prev_p_pts"]
        d["p_tpm"] = d["prev_p_tpm"]
    elif mode == "adj_upper":
        d = d[d["has_adj_upper_both"]].copy()
        d["line_pts"] = d["next_line_pts"]
        d["line_tpm"] = d["next_line_tpm"]
        d["p_pts"] = d["next_p_pts"]
        d["p_tpm"] = d["next_p_tpm"]
    else:
        raise ValueError(mode)
    d["y_pts"] = (d["actual_pts"] > d["line_pts"]).astype(int)
    d["y_tpm"] = (d["actual_tpm"] > d["line_tpm"]).astype(int)
    return d


def f3_coverage_audit():
    """Lightweight global F3 quote/results coverage audit (read-only)."""
    import duckdb
    fs = sorted(glob.glob(QUOTE_GLOB))
    if not fs:
        return {"available": False}
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in fs) + "]"
    con = duckdb.connect(config={"memory_limit": "300MB", "threads": 2})
    q = f"""SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
      COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
      MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
      MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
      FROM read_parquet({farr}, union_by_name=true) WHERE pregame"""
    qcov = con.execute(q).df().iloc[0].to_dict()
    con.close()
    n = dec = 0
    dts = set()
    tickers = set()
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            n += 1
            if d.get("status") == "finalized" and d.get("result") in ("yes", "no"):
                s = str(d.get("settled", ""))
                if s.startswith("2026-12"):
                    dec += 1
                    dts.add(s[:10])
                    tickers.add(str(d.get("ticker", "")))
    return {
        "available": True,
        "quote_files": len(fs),
        "pregame_rows": int(qcov["rows"]),
        "unique_legs": int(qcov["legs"]),
        "et_dates": int(qcov["et_dates"]),
        "et_min": str(qcov["d0"])[:10],
        "et_max": str(qcov["d1"])[:10],
        "results_rows": n,
        "dec2026_finalized": dec,
        "dec2026_settled_dates": len(dts),
        "dec2026_unique_tickers": len(tickers),
        "multi_date_gate_15plus": bool(int(qcov["et_dates"]) >= 15 and int(qcov["legs"]) >= 23000 and dec >= 23000),
        "date_definition": "game_start_utc converted to America/New_York before ET date grouping",
    }


def main():
    rng_seed = SEED
    f3cov = f3_coverage_audit()
    log(f"F3 global coverage audit: {f3cov.get('et_dates')} ET dates, {f3cov.get('unique_legs'):,} legs, "
        f"results Dec={f3cov.get('dec2026_finalized'):,}, gate={f3cov.get('multi_date_gate_15plus')}")

    hist, pts_all, tpm_all = build_hist()
    f3 = build_f3()

    # Fold definitions for historical main-line calibration/tests
    season = hist["season"].astype(str)
    def fold_masks(fold):
        if fold == "F1":
            tr = season == "2023-24"
            te = season == "2024-25"
        elif fold == "F2":
            tr = season.isin(["2023-24", "2024-25"])
            te = season == "2025-26"
        else:
            raise ValueError(fold)
        return tr.to_numpy(), te.to_numpy()

    # Build test variants
    # Each variant: (fold, line_mode, subset, side, frame)
    variants = []
    for fold in ["F1", "F2"]:
        tr, te = fold_masks(fold)
        base = hist[te].copy()
        for lm, frame_fn in [("main", lambda d: d.copy()),
                             ("adj_lower", lambda d: make_adj_frame(d, "adj_lower")),
                             ("adj_upper", lambda d: make_adj_frame(d, "adj_upper"))]:
            sub = frame_fn(base)
            for side in ["OO", "UU", "OU", "UO"]:
                variants.append((fold, lm, "all", side, sub.copy()))
        # Near-miss subsets on main lines only
        nm_any = base[base["near_miss_any"]].copy()
        nm_miss = base[base["near_miss_missed_over"]].copy()
        for side in ["OO", "UU", "OU", "UO"]:
            variants.append((fold, "near_miss_any", "near_miss_any", side, nm_any.copy()))
        # If at least one leg missed over by 0.5, joint OO is identically zero; test only the inverse side.
        variants.append((fold, "near_miss_missed_over", "near_miss_missed_over", "UU", nm_miss.copy()))

    # F3 variants (test only)
    for lm, frame_fn in [("main", lambda d: d.copy()),
                         ("adj_lower", lambda d: make_f3_adj_frame(d, "adj_lower")),
                         ("adj_upper", lambda d: make_f3_adj_frame(d, "adj_upper"))]:
        sub = frame_fn(f3)
        for side in ["OO", "UU", "OU", "UO"]:
            variants.append(("F3", lm, "all", side, sub.copy()))
    nm_any = f3[f3["near_miss_any"]].copy()
    nm_miss = f3[f3["near_miss_missed_over"]].copy()
    for side in ["OO", "UU", "OU", "UO"]:
        variants.append(("F3", "near_miss_any", "near_miss_any", side, nm_any.copy()))
    variants.append(("F3", "near_miss_missed_over", "near_miss_missed_over", "UU", nm_miss.copy()))

    log(f"running {len(variants)} formal lift variants")
    ledger = []
    for idx, (fold, lm, subset, side, sub) in enumerate(variants):
        if len(sub) == 0:
            ledger.append({
                "test_id": f"LIFT_{fold}_{lm}_{subset}_{side}",
                "test_type": "lift", "fold": fold, "line_mode": lm, "subset": subset, "side": side,
                "direction": "positive" if side in ("OO", "UU") else "negative",
                "n": 0, "insufficient_n_lt30": True,
            })
            continue
        d = add_side_columns(sub, side)
        # unique row key for bootstrap clustering; historical frame has gid/date
        st = lift_stats(d, d["_y"], d["_a"], d["_b"], d["_q1"], d["_q2"],
                        "positive" if side in ("OO", "UU") else "negative",
                        f"LIFT_{fold}_{lm}_{side}", rng_seed + idx * 10)
        row = {
            "test_id": f"LIFT_{fold}_{lm}_{subset}_{side}",
            "test_type": "lift",
            "fold": fold,
            "line_mode": lm,
            "subset": subset,
            "side": side,
            "direction": "positive" if side in ("OO", "UU") else "negative",
        }
        row.update(st)
        ledger.append(row)

    # Calibration / dependence model tests (main lines only, OO and UU)
    cal_rows = []
    # Build train/test frames for historical folds and F3
    all_hist = hist.copy()
    for fold in ["F1", "F2"]:
        tr, te = fold_masks(fold)
    # We need a combined frame with all hist + F3, but calibration model training for F3 uses all hist.
    for fold in ["F1", "F2", "F3"]:
        if fold == "F3":
            train_frame = hist.copy()
            test_frame = f3.copy()
        else:
            tr, te = fold_masks(fold)
            train_frame = hist[tr].copy()
            test_frame = hist[te].copy()
        if len(test_frame) == 0:
            continue
        for side in ["OO", "UU"]:
            # market marginals
            if side == "OO":
                q1_tr = train_frame["p_pts"].to_numpy(float)
                q2_tr = train_frame["p_tpm"].to_numpy(float)
                y_tr = (train_frame["y_pts"].to_numpy(float) * train_frame["y_tpm"].to_numpy(float))
                q1_te = test_frame["p_pts"].to_numpy(float)
                q2_te = test_frame["p_tpm"].to_numpy(float)
                y_te = (test_frame["y_pts"].to_numpy(float) * test_frame["y_tpm"].to_numpy(float))
            else:
                q1_tr = 1.0 - train_frame["p_pts"].to_numpy(float)
                q2_tr = 1.0 - train_frame["p_tpm"].to_numpy(float)
                y_tr = ((1.0 - train_frame["y_pts"].to_numpy(float)) *
                        (1.0 - train_frame["y_tpm"].to_numpy(float)))
                q1_te = 1.0 - test_frame["p_pts"].to_numpy(float)
                q2_te = 1.0 - test_frame["p_tpm"].to_numpy(float)
                y_te = ((1.0 - test_frame["y_pts"].to_numpy(float)) *
                        (1.0 - test_frame["y_tpm"].to_numpy(float)))
            # Combine train + test temporarily for fit/predict helper
            comb = pd.concat([train_frame.assign(_split="train"),
                              test_frame.assign(_split="test")], ignore_index=True)
            y_all = np.concatenate([y_tr, y_te])
            q1_all = np.concatenate([q1_tr, q1_te])
            q2_all = np.concatenate([q2_tr, q2_te])
            tr_mask = np.concatenate([np.ones(len(train_frame), dtype=bool), np.zeros(len(test_frame), dtype=bool)])
            te_mask = ~tr_mask
            st = calibration_model_stats(comb, y_all, q1_all, q2_all, tr_mask, te_mask, side, fold,
                                         rng_seed + 9000 + len(cal_rows) * 10)
            cal_rows.append(st)
            ledger.append({
                "test_id": f"CAL_{fold}_main_{side}",
                "test_type": "calibration_dep_vs_ind",
                "fold": fold,
                "line_mode": "main",
                "subset": "all",
                "side": side,
                "direction": "positive",
                "n": st["n_test"],
                "n_train": st["n_train"],
                "n_dates": int(test_frame["date"].astype(str).nunique()),
                "n_gids": int(test_frame["gid"].astype(str).nunique()),
                "statistic": "delta_brier_ind_minus_dep",
                "estimate": st["delta_brier"],
                "ci_low_date": st["delta_brier_ci_date"][0],
                "ci_high_date": st["delta_brier_ci_date"][1],
                "ci_low_gid": st["delta_brier_ci_gid"][0],
                "ci_high_gid": st["delta_brier_ci_gid"][1],
                "p_dir_date": st["p_dir_date"],
                "p_dir_gid": st["p_dir_gid"],
                "p_dir": st["p_dir"],
                "log_lift_c": st["log_lift_c"],
                "brier_ind": st["brier_ind"],
                "brier_dep": st["brier_dep"],
                "logloss_ind": st["logloss_ind"],
                "logloss_dep": st["logloss_dep"],
                "ece_ind": st["ece_ind"],
                "ece_dep": st["ece_dep"],
                "calib_slope_ind": st["calib_slope_ind"],
                "calib_intercept_ind": st["calib_intercept_ind"],
                "calib_slope_dep": st["calib_slope_dep"],
                "calib_intercept_dep": st["calib_intercept_dep"],
                "mean_p_ind": st["mean_p_ind"],
                "mean_p_dep": st["mean_p_dep"],
                "obs_joint": st["obs_joint"],
            })

    # Flat ledger DataFrame, harmonize columns
    led = pd.DataFrame(ledger)
    # Ensure columns exist
    for c in ["p_dir", "p_two", "p_dir_date", "p_dir_gid", "p_two_date", "p_two_gid",
              "lift_obs", "lift_vs_market", "joint_rate", "marg_a_rate", "marg_b_rate",
              "product_marginals", "market_product_mean", "estimate"]:
        if c not in led.columns:
            led[c] = np.nan
    # For lift rows, copy estimate from lift_obs
    is_lift = led["test_type"] == "lift"
    led.loc[is_lift, "estimate"] = led.loc[is_lift, "lift_obs"]
    led.loc[is_lift, "statistic"] = "lift_obs_joint_over_marginal_product"
    # BH and Holm across all tested variants (use p_dir)
    p = pd.to_numeric(led["p_dir"], errors="coerce").to_numpy(float)
    m = len(p)
    q_bh = np.full(m, np.nan)
    q_holm = np.full(m, np.nan)
    valid = np.isfinite(p)
    if valid.any():
        pv = p[valid]
        order = np.argsort(pv)
        ps = pv[order]
        k = len(ps)
        qs = ps * k / np.arange(1, k + 1)
        qs = np.minimum.accumulate(qs[::-1])[::-1]
        qs = np.minimum(qs, 1.0)
        adj = np.empty(k)
        adj[order] = qs
        q_bh[np.where(valid)[0]] = adj
        hold = ps * (k - np.arange(k))
        hold = np.maximum.accumulate(hold)
        hold = np.minimum(hold, 1.0)
        adjh = np.empty(k)
        adjh[order] = hold
        q_holm[np.where(valid)[0]] = adjh
    led["q_bh"] = q_bh
    led["q_holm"] = q_holm
    led["q_bh"] = led["q_bh"].clip(0, 1)
    led["q_holm"] = led["q_holm"].clip(0, 1)
    # Also compute BH/Holm on two-sided p for descriptive deviations (e.g. inverse side below product).
    p2 = pd.to_numeric(led["p_two"], errors="coerce").to_numpy(float)
    q2_bh = np.full(m, np.nan)
    q2_holm = np.full(m, np.nan)
    v2 = np.isfinite(p2)
    if v2.any():
        pv2 = p2[v2]
        o2 = np.argsort(pv2)
        ps2 = pv2[o2]
        k2 = len(ps2)
        qs2 = ps2 * k2 / np.arange(1, k2 + 1)
        qs2 = np.minimum.accumulate(qs2[::-1])[::-1]
        qs2 = np.minimum(qs2, 1.0)
        a2 = np.empty(k2)
        a2[o2] = qs2
        q2_bh[np.where(v2)[0]] = a2
        h2 = ps2 * (k2 - np.arange(k2))
        h2 = np.maximum.accumulate(h2)
        h2 = np.minimum(h2, 1.0)
        a2h = np.empty(k2)
        a2h[o2] = h2
        q2_holm[np.where(v2)[0]] = a2h
    led["q_bh_two"] = np.clip(q2_bh, 0, 1)
    led["q_holm_two"] = np.clip(q2_holm, 0, 1)
    led.to_csv(WORK / "multiple_testing_ledger.csv", index=False)
    log(f"wrote multiple_testing_ledger.csv rows={len(led)}")

    # Calibration summary rows (from ledger calibration rows plus marginals)
    cal_summary = []
    # Add marginal calibration per fold/stat using test frames
    test_frames = {}
    for fold in ["F1", "F2"]:
        tr, te = fold_masks(fold)
        test_frames[fold] = hist[te].copy()
    test_frames["F3"] = f3.copy()
    for fold, tf in test_frames.items():
        for stat in ["pts", "tpm"]:
            if stat == "pts":
                y = tf["y_pts"].to_numpy(float)
                p = tf["p_pts"].to_numpy(float)
            else:
                y = tf["y_tpm"].to_numpy(float)
                p = tf["p_tpm"].to_numpy(float)
            b_int, s_int = calib_slope_intercept(y, p)
            cal_summary.append({
                "fold": fold, "model": f"marginal_{stat}", "side": "over",
                "n": len(y), "obs_rate": float(y.mean()), "mean_pred": float(p.mean()),
                "brier": brier(y, p), "logloss": logloss(y, p), "ece": ece(y, p),
                "calib_intercept": b_int, "calib_slope": s_int,
            })
    for row in cal_rows:
        cal_summary.append({
            "fold": row["fold"], "model": f"joint_{row['side']}_independence", "side": row["side"],
            "n": row["n_test"], "obs_rate": row["obs_joint"], "mean_pred": row["mean_p_ind"],
            "brier": row["brier_ind"], "logloss": row["logloss_ind"], "ece": row["ece_ind"],
            "calib_intercept": row["calib_intercept_ind"], "calib_slope": row["calib_slope_ind"],
            "dep_log_lift_c": row["log_lift_c"],
            "dep_brier": row["brier_dep"], "dep_logloss": row["logloss_dep"], "dep_ece": row["ece_dep"],
            "dep_calib_intercept": row["calib_intercept_dep"], "dep_calib_slope": row["calib_slope_dep"],
            "delta_brier": row["delta_brier"], "delta_logloss": row["delta_logloss"],
            "p_dir": row["p_dir"],
        })
    pd.DataFrame(cal_summary).to_csv(WORK / "calibration_summary.csv", index=False)

    # Reliability bins for main-line independence joint OO (descriptive, no extra p-values)
    bins_rows = []
    for fold, tf in test_frames.items():
        y = (tf["y_pts"].to_numpy(float) * tf["y_tpm"].to_numpy(float))
        p = np.clip(tf["p_pts"].to_numpy(float) * tf["p_tpm"].to_numpy(float), 1e-5, 1 - 1e-5)
        edges = [0, 0.10, 0.20, 0.30, 0.40, 0.50, 1.0]
        for i in range(len(edges) - 1):
            m = (p >= edges[i]) & (p < edges[i + 1] if i < len(edges) - 2 else p <= edges[i + 1])
            if m.sum() == 0:
                continue
            bins_rows.append({
                "fold": fold, "bin": f"[{edges[i]:.2f},{edges[i+1]:.2f})",
                "n": int(m.sum()), "mean_pred": float(p[m].mean()),
                "observed": float(y[m].mean()), "gap": float(y[m].mean() - p[m].mean()),
            })
    pd.DataFrame(bins_rows).to_csv(WORK / "calibration_bins_oo_ind.csv", index=False)

    # Build compact results JSON
    lift_led = led[led["test_type"] == "lift"].copy()
    def led_pick(fold, lm, subset, side):
        z = lift_led[(lift_led["fold"] == fold) & (lift_led["line_mode"] == lm) &
                     (lift_led["subset"] == subset) & (lift_led["side"] == side)]
        if len(z) == 0:
            return None
        r = z.iloc[0].to_dict()
        return sanitize({k: r.get(k) for k in [
            "test_id", "n", "n_dates", "n_gids", "joint_rate", "marg_a_rate", "marg_b_rate",
            "product_marginals", "market_product_mean", "lift_obs", "lift_vs_market",
            "lift_ci_date", "lift_ci_gid", "lift_mkt_ci_date", "lift_mkt_ci_gid",
            "p_dir_date", "p_dir_gid", "p_dir", "p_two", "q_bh", "q_holm", "insufficient_n_lt30"
        ]})
    main_cells = {}
    for fold in ["F1", "F2", "F3"]:
        main_cells[fold] = {side: led_pick(fold, "main", "all", side) for side in ["OO", "UU", "OU", "UO"]}
    near_miss_cells = {}
    for fold in ["F1", "F2", "F3"]:
        near_miss_cells[fold] = {}
        for lm in ["near_miss_any", "near_miss_missed_over"]:
            for side in ["OO", "UU", "OU", "UO"]:
                r = led_pick(fold, lm, lm, side)
                if r is not None:
                    near_miss_cells[fold][f"{lm}_{side}"] = r
    adj_cells = {}
    for fold in ["F1", "F2", "F3"]:
        adj_cells[fold] = {}
        for lm in ["adj_lower", "adj_upper"]:
            for side in ["OO", "UU"]:
                adj_cells[fold][f"{lm}_{side}"] = led_pick(fold, lm, "all", side)

    # Fold audit: gid overlap
    fold_audit = {}
    for fold in ["F1", "F2"]:
        tr, te = fold_masks(fold)
        tr_g = set(hist.loc[tr, "gid"].astype(str))
        te_g = set(hist.loc[te, "gid"].astype(str))
        fold_audit[fold] = {
            "train_rows": int(tr.sum()), "test_rows": int(te.sum()),
            "train_gids": len(tr_g), "test_gids": len(te_g), "gid_overlap": len(tr_g & te_g),
            "train_dates": [hist.loc[tr, "date"].min(), hist.loc[tr, "date"].max()],
            "test_dates": [hist.loc[te, "date"].min(), hist.loc[te, "date"].max()],
            "train_seasons": sorted(hist.loc[tr, "season"].unique().tolist()),
            "test_seasons": sorted(hist.loc[te, "season"].unique().tolist()),
        }
    f3_g = set(f3["gid"].astype(str))
    hist_g = set(hist["gid"].astype(str))
    fold_audit["F3"] = {
        "train_rows": int(len(hist)), "test_rows": int(len(f3)),
        "train_gids": len(hist_g), "test_gids": len(f3_g),
        "gid_overlap": len(hist_g & f3_g),
        "test_dates": [f3["date"].min(), f3["date"].max()],
        "test_seasons": sorted(f3["season"].unique().tolist()),
    }

    # Multiple-testing summary
    valid_q = pd.to_numeric(led["q_bh"], errors="coerce")
    mt = {
        "family_size": int(len(led)),
        "lift_tests": int((led["test_type"] == "lift").sum()),
        "calibration_model_tests": int((led["test_type"] == "calibration_dep_vs_ind").sum()),
        "bh_q_le_0_05": int((valid_q <= 0.05).sum()),
        "holm_q_le_0_05": int((pd.to_numeric(led["q_holm"], errors="coerce") <= 0.05).sum()),
        "min_bh_q": float(valid_q.min()) if valid_q.notna().any() else None,
        "min_holm_q": float(pd.to_numeric(led["q_holm"], errors="coerce").min()) if pd.to_numeric(led["q_holm"], errors="coerce").notna().any() else None,
        "min_p_dir": float(pd.to_numeric(led["p_dir"], errors="coerce").min()) if pd.to_numeric(led["p_dir"], errors="coerce").notna().any() else None,
        "two_sided_family_size": int(pd.to_numeric(led["p_two"], errors="coerce").notna().sum()),
        "bh_two_q_le_0_05": int((pd.to_numeric(led["q_bh_two"], errors="coerce") <= 0.05).sum()),
        "holm_two_q_le_0_05": int((pd.to_numeric(led["q_holm_two"], errors="coerce") <= 0.05).sum()),
        "min_bh_q_two": float(pd.to_numeric(led["q_bh_two"], errors="coerce").min()) if pd.to_numeric(led["q_bh_two"], errors="coerce").notna().any() else None,
    }

    results = {
        "study": "FBQ-FS-20261228-0809-0001",
        "generated_at_utc": pd.Timestamp.utcnow().isoformat(),
        "max_date_used": MAX_DATE,
        "seed": SEED,
        "bootstrap_B": B,
        "data_provenance": {
            "historical_pts": str(HIST_PTS),
            "historical_tpm": str(HIST_TPM),
            "f3_quotes": str(F3_QUOTES),
            "f3_box": str(BOX),
            "f3_quote_time_log_glob": QUOTE_GLOB,
            "f3_results_jsonl": str(RESULTS_JSONL),
            "fs_parlay_legs_used": False,
            "translated_main_fair_rows_used": 0,
            "sqlite_opened": False,
        },
        "f3_global_coverage": f3cov,
        "fold_audit": fold_audit,
        "sample_sizes": {
            "historical_main_pairs": int(len(hist)),
            "historical_dates": int(hist["date"].nunique()),
            "historical_gids": int(hist["gid"].nunique()),
            "f3_main_pairs": int(len(f3)),
            "f3_dates": int(f3["date"].nunique()),
            "f3_gids": int(f3["gid"].nunique()),
            "f3_tickers": int(f3["ticker_pts"].nunique() + f3["ticker_tpm"].nunique()),
            "historical_near_miss_any": int(hist["near_miss_any"].sum()),
            "f3_near_miss_any": int(f3["near_miss_any"].sum()),
        },
        "main_cells": main_cells,
        "near_miss_cells": near_miss_cells,
        "adjacent_rung_cells": adj_cells,
        "calibration_summary": cal_summary,
        "multiple_testing": mt,
        "ledger_path": str(WORK / "multiple_testing_ledger.csv"),
        "calibration_summary_path": str(WORK / "calibration_summary.csv"),
    }

    def write_json(path, obj):
        with open(path, "w") as fh:
            json.dump(sanitize(obj), fh, indent=2)

    write_json(WORK / "results.json", results)

    # Print concise summary
    print("\n=== MAIN LINE LIFTS ===")
    for fold in ["F1", "F2", "F3"]:
        for side in ["OO", "UU", "OU", "UO"]:
            r = main_cells[fold].get(side)
            if r and r.get("n"):
                print(f"{fold} {side}: n={r['n']} joint={r['joint_rate']:.4f} "
                      f"prod={r['product_marginals']:.4f} lift={r['lift_obs']:.4f} "
                      f"CI_date={r['lift_ci_date']} CI_gid={r['lift_ci_gid']} "
                      f"p_dir={r['p_dir']} q_bh={r['q_bh']}")
    print("\n=== CALIBRATION MODEL ===")
    for r in cal_rows:
        tid = f"CAL_{r['fold']}_main_{r['side']}"
        qbh = led.loc[led['test_id'] == tid, 'q_bh']
        qbh_val = float(qbh.iloc[0]) if len(qbh) else None
        print(f"{r['fold']} {r['side']}: n={r['n_test']} obs={r['obs_joint']:.4f} "
              f"ind={r['mean_p_ind']:.4f} dep={r['mean_p_dep']:.4f} "
              f"dBr={r['delta_brier']:+.5f} dLL={r['delta_logloss']:+.5f} "
              f"c={r['log_lift_c']:+.3f} p_dir={r['p_dir']} q_bh={qbh_val}")
    print("\n=== MULTIPLE TESTING ===")
    print(mt)
    log("done")


if __name__ == "__main__":
    main()
