#!/usr/bin/env python3
"""FBQ-FS-20261229-1353-0073: Same-player NBA points + threes joint overs.

Agent37 compute. Reads AGENT37_INPUT_DIR (hist_pairs.parquet, f3_pairs.parquet,
meta.json) and writes compact results.json, multiple_testing_ledger.csv,
calibration_summary.csv and calibration_bins_oo.csv to AGENT37_OUTPUT_DIR.
No raw prediction dumps are written.

Tests:
 1) Core lift: observed joint hit vs product of observed marginals across
    main lines, adjacent-lower/upper rungs, near-miss subsets, and all four
    side cells (OO, UU, OU, UO) with ET-date and game clustered bootstrap CIs.
 2) Calibration: train-fitted constant log-lift dependence model vs independence.
 3) NEW pregame-conditional dependence: OOS logistic recalibration with each
    pregame-observable feature (market-only on all folds; prior-box context on
    F1/F2) and combined models vs the constant-lift baseline.
 4) NEW stratified descriptive lift by pregame line level and p_tpm side.
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
STUDY = "FBQ-FS-20261229-1353-0073"
MAX_DATE = "2026-12-26"
B = 2000
SEED = 202612291353
T0 = time.time()

MARKET_FEATURES = {
    "mkt_line_tpm": "threes line level (pregame)",
    "mkt_line_pts": "points line level (pregame)",
    "mkt_logit_gap": "abs(logit p_pts - logit p_tpm) (pregame marginal balance)",
    "mkt_min_marg": "min(p_pts, p_tpm) (pregame weaker-leg probability)",
    "mkt_prod_level": "p_pts * p_tpm (pregame marginal product level)",
}
CONTEXT_FEATURES = {
    "ctx_prior_m10_pts": "player prior-10-game mean points (strictly prior box)",
    "ctx_prior_m10_tpm": "player prior-10-game mean threes made (strictly prior box)",
    "ctx_prior_m10_min": "player prior-10-game mean minutes (strictly prior box)",
    "ctx_rest_days": "days since player's previous played game (strictly prior box)",
    "ctx_prior_starter_rate10": "player prior-10-game starter fraction (strictly prior box)",
    "ctx_books_min": "minimum book count across the two prop lines (pregame)",
}


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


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


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, float), -40, 40)
    return 1.0 / (1.0 + np.exp(-z))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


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
        pr = sigmoid(X @ beta)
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


def lift_stats(df, y, a, b, q1, q2, direction, seed):
    y = np.asarray(y, float)
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    q1 = np.asarray(q1, float)
    q2 = np.asarray(q2, float)
    qprod = q1 * q2
    n = len(y)
    out = {"n": int(n)}
    if "date" in df.columns:
        out["n_dates"] = int(df["date"].astype(str).nunique())
    if "gid" in df.columns:
        out["n_gids"] = int(df["gid"].astype(str).nunique())
    if n == 0:
        out.update({"insufficient_n_lt30": True})
        return out
    ma, mb = float(a.mean()), float(b.mean())
    mj = float(y.mean())
    mq = float(qprod.mean())
    prod_marg = ma * mb
    out.update({
        "joint_rate": mj,
        "marg_a_rate": ma,
        "marg_b_rate": mb,
        "product_marginals": prod_marg,
        "market_product_mean": mq,
        "lift_obs": float(mj / prod_marg) if prod_marg > 0 else None,
        "lift_vs_market": float(mj / mq) if mq > 0 else None,
    })
    if n < 30:
        out.update({
            "insufficient_n_lt30": True, "p_dir": None, "p_two": None,
            "p_dir_date": None, "p_dir_gid": None, "p_two_date": None, "p_two_gid": None,
        })
        return out

    p_date = p_gid = p_two_date = p_two_gid = None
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
        "lift_ci_low_date": ci_obs["date"][0], "lift_ci_high_date": ci_obs["date"][1],
        "lift_ci_low_gid": ci_obs["gid"][0], "lift_ci_high_gid": ci_obs["gid"][1],
        "lift_mkt_ci_low_date": ci_mkt["date"][0], "lift_mkt_ci_high_date": ci_mkt["date"][1],
        "lift_mkt_ci_low_gid": ci_mkt["gid"][0], "lift_mkt_ci_high_gid": ci_mkt["gid"][1],
        "p_dir_date": p_date, "p_dir_gid": p_gid,
        "p_dir": max(p_date, p_gid) if (p_date is not None and p_gid is not None) else None,
        "p_two_date": p_two_date, "p_two_gid": p_two_gid,
        "p_two": max(p_two_date, p_two_gid) if (p_two_date is not None and p_two_gid is not None) else None,
        "insufficient_n_lt30": False,
    })
    return out


def fit_log_lift(p_ind, y):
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


def fit_logit_model(X, y, lam=1.0):
    """Ridge-stabilized logistic regression; penalize non-intercept columns."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    w = np.zeros(k)
    pen = np.ones(k)
    pen[0] = 0.0
    for _ in range(60):
        z = np.clip(X @ w, -40, 40)
        p = sigmoid(z)
        W = np.clip(p * (1 - p), 1e-8, None)
        g = X.T @ (y - p) - (lam / n) * (pen * w)
        H = X.T @ (W[:, None] * X) + (lam / n) * np.diag(pen) + 1e-8 * np.eye(k)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        w += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return w


def cluster_delta_boot(df, diff, cluster_col, seed, B=B):
    codes, uniq = pd.factorize(df[cluster_col].astype(str), sort=True)
    K = len(uniq)
    if K < 2:
        return None
    diff = np.asarray(diff, float)
    ones = np.ones(len(diff))
    sums = np.column_stack([
        np.bincount(codes, weights=diff, minlength=K),
        np.bincount(codes, weights=ones, minlength=K),
    ])
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    agg = counts @ sums
    n_b = agg[:, 1]
    ok = n_b > 0
    out = np.full(B, np.nan)
    out[ok] = agg[ok, 0] / n_b[ok]
    return out


def delta_boot_stats(df, diff, seed):
    p_date = p_gid = p_two_date = p_two_gid = None
    ci_date = [None, None]
    ci_gid = [None, None]
    for scheme, col in [("date", "date"), ("gid", "gid")]:
        if col not in df.columns:
            continue
        arr = cluster_delta_boot(df, diff, col, seed + (1 if scheme == "date" else 2))
        if arr is None:
            continue
        arr = arr[np.isfinite(arr)]
        if len(arr) < 10:
            continue
        ci = [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
        p_pos = (1 + np.sum(arr <= 0.0)) / (len(arr) + 1)   # evidence delta > 0
        p_neg = (1 + np.sum(arr >= 0.0)) / (len(arr) + 1)   # evidence delta < 0
        p_two = min(1.0, 2.0 * min(p_pos, p_neg))
        if scheme == "date":
            p_date, p_two_date, ci_date = float(p_pos), float(p_two), ci
        else:
            p_gid, p_two_gid, ci_gid = float(p_pos), float(p_two), ci
    return {
        "p_dir_date": p_date, "p_dir_gid": p_gid,
        "p_dir": max(p_date, p_gid) if (p_date is not None and p_gid is not None) else None,
        "p_two_date": p_two_date, "p_two_gid": p_two_gid,
        "p_two": max(p_two_date, p_two_gid) if (p_two_date is not None and p_two_gid is not None) else None,
        "ci_low_date": ci_date[0], "ci_high_date": ci_date[1],
        "ci_low_gid": ci_gid[0], "ci_high_gid": ci_gid[1],
    }


def add_side_columns(df, side):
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


def make_adj_frame(df, mode):
    if mode == "main":
        return df.copy()
    d = df.copy()
    pp = "prev_p_pts" if "prev_p_pts" in d.columns else "prev_p_over_pts"
    pt = "prev_p_tpm" if "prev_p_tpm" in d.columns else "prev_p_over_tpm"
    np_ = "next_p_pts" if "next_p_pts" in d.columns else "next_p_over_pts"
    nt = "next_p_tpm" if "next_p_tpm" in d.columns else "next_p_over_tpm"
    if mode == "adj_lower":
        d = d[d["has_adj_lower_both"]].copy()
        d["line_pts"] = d["prev_line_pts"]
        d["line_tpm"] = d["prev_line_tpm"]
        d["p_pts"] = d[pp]
        d["p_tpm"] = d[pt]
    elif mode == "adj_upper":
        d = d[d["has_adj_upper_both"]].copy()
        d["line_pts"] = d["next_line_pts"]
        d["line_tpm"] = d["next_line_tpm"]
        d["p_pts"] = d[np_]
        d["p_tpm"] = d[nt]
    else:
        raise ValueError(mode)
    d["y_pts"] = (d["actual_pts"] > d["line_pts"]).astype(int)
    d["y_tpm"] = (d["actual_tpm"] > d["line_tpm"]).astype(int)
    return d


def compute_feature_columns(df):
    d = df.copy()
    p1 = np.clip(d["p_pts"].to_numpy(float), 1e-6, 1 - 1e-6)
    p2 = np.clip(d["p_tpm"].to_numpy(float), 1e-6, 1 - 1e-6)
    d["mkt_line_tpm"] = d["line_tpm"].to_numpy(float)
    d["mkt_line_pts"] = d["line_pts"].to_numpy(float)
    d["mkt_logit_gap"] = np.abs(logit(p1) - logit(p2))
    d["mkt_min_marg"] = np.minimum(p1, p2)
    d["mkt_prod_level"] = p1 * p2
    aliases = {
        "ctx_prior_m10_pts": "prior_m10_pts",
        "ctx_prior_m10_tpm": "prior_m10_tpm",
        "ctx_prior_m10_min": "prior_m10_min",
        "ctx_rest_days": "rest_days",
        "ctx_prior_starter_rate10": "prior_starter_rate10",
        "ctx_books_min": "books_min",
    }
    for c, src in aliases.items():
        if src in d.columns:
            d[c] = pd.to_numeric(d[src], errors="coerce").to_numpy(float)
        else:
            d[c] = np.nan
    return d


def bh_holm(p):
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
    return np.clip(q_bh, 0, 1), np.clip(q_holm, 0, 1)


def main():
    candidates = [IN_DIR] + [p for p in IN_DIR.iterdir() if p.is_dir()]
    base = next((p for p in candidates if (p / "meta.json").exists()), IN_DIR)
    log(f"input base: {base}")
    with open(base / "meta.json") as fh:
        meta = json.load(fh)
    hist = pd.read_parquet(base / "hist_pairs.parquet")
    f3 = pd.read_parquet(base / "f3_pairs.parquet")
    log(f"loaded inputs: hist={len(hist):,} f3={len(f3):,}")
    hist = compute_feature_columns(hist)
    f3 = compute_feature_columns(f3)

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

    def fold_frames(fold):
        if fold == "F3":
            return hist.copy(), f3.copy()
        tr, te = fold_masks(fold)
        return hist[tr].copy(), hist[te].copy()

    # ------------------------------------------------------------------
    # 1) Core lift variants
    # ------------------------------------------------------------------
    variants = []
    for fold in ["F1", "F2"]:
        tr, te = fold_masks(fold)
        base_te = hist[te].copy()
        for lm, fn in [("main", lambda d: d.copy()),
                       ("adj_lower", lambda d: make_adj_frame(d, "adj_lower")),
                       ("adj_upper", lambda d: make_adj_frame(d, "adj_upper"))]:
            sub = fn(base_te)
            for side in ["OO", "UU", "OU", "UO"]:
                variants.append((fold, lm, "all", side, sub.copy()))
        nm_any = base_te[base_te["near_miss_any"]].copy()
        nm_miss = base_te[base_te["near_miss_missed_over"]].copy()
        for side in ["OO", "UU", "OU", "UO"]:
            variants.append((fold, "near_miss_any", "near_miss_any", side, nm_any.copy()))
        variants.append((fold, "near_miss_missed_over", "near_miss_missed_over", "UU", nm_miss.copy()))

    for lm, fn in [("main", lambda d: d.copy()),
                   ("adj_lower", lambda d: make_adj_frame(d, "adj_lower")),
                   ("adj_upper", lambda d: make_adj_frame(d, "adj_upper"))]:
        sub = fn(f3)
        for side in ["OO", "UU", "OU", "UO"]:
            variants.append(("F3", lm, "all", side, sub.copy()))
    nm_any = f3[f3["near_miss_any"]].copy()
    nm_miss = f3[f3["near_miss_missed_over"]].copy()
    for side in ["OO", "UU", "OU", "UO"]:
        variants.append(("F3", "near_miss_any", "near_miss_any", side, nm_any.copy()))
    variants.append(("F3", "near_miss_missed_over", "near_miss_missed_over", "UU", nm_miss.copy()))

    log(f"running {len(variants)} core lift variants")
    ledger = []
    for idx, (fold, lm, subset, side, sub) in enumerate(variants):
        d = add_side_columns(sub, side)
        st = lift_stats(d, d["_y"], d["_a"], d["_b"], d["_q1"], d["_q2"],
                        "positive" if side in ("OO", "UU") else "negative",
                        SEED + idx * 10)
        row = {
            "test_id": f"LIFT_{fold}_{lm}_{subset}_{side}",
            "test_type": "lift", "family": "core_lift",
            "fold": fold, "line_mode": lm, "subset": subset, "side": side,
            "direction": "positive" if side in ("OO", "UU") else "negative",
            "stratum": "", "feature": "", "note": "observed joint vs product of observed marginals",
        }
        row.update(st)
        ledger.append(row)

    # ------------------------------------------------------------------
    # 2) Calibration: constant log-lift dependence vs independence
    # ------------------------------------------------------------------
    cal_rows = []
    const_model_cache = {}
    for fold in ["F1", "F2", "F3"]:
        train_frame, test_frame = fold_frames(fold)
        log(f"calibration const-lift {fold}: train={len(train_frame):,} test={len(test_frame):,}")
        for side in ["OO", "UU"]:
            tr_d = add_side_columns(train_frame, side)
            te_d = add_side_columns(test_frame, side)
            y_tr = tr_d["_y"].to_numpy(float)
            p_ind_tr = np.clip(tr_d["_q1"].to_numpy(float) * tr_d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
            c = fit_log_lift(p_ind_tr, y_tr)
            p_ind_te = np.clip(te_d["_q1"].to_numpy(float) * te_d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
            y_te = te_d["_y"].to_numpy(float)
            p_dep_te = np.clip(sigmoid(logit(p_ind_te) + c), 1e-5, 1 - 1e-5)
            diff = (y_te - p_ind_te) ** 2 - (y_te - p_dep_te) ** 2
            bs = delta_boot_stats(te_d, diff, SEED + 90000 + len(ledger) * 10)
            i_ind, s_ind = calib_slope_intercept(y_te, p_ind_te)
            i_dep, s_dep = calib_slope_intercept(y_te, p_dep_te)
            st = {
                "fold": fold, "side": side,
                "n_train": int(len(te_d)) if False else int(len(tr_d)),
                "n_test": int(len(te_d)),
                "n_dates": int(te_d["date"].astype(str).nunique()),
                "n_gids": int(te_d["gid"].astype(str).nunique()),
                "log_lift_c": c,
                "obs_joint": float(y_te.mean()),
                "mean_p_ind": float(p_ind_te.mean()),
                "mean_p_dep": float(p_dep_te.mean()),
                "brier_ind": brier(y_te, p_ind_te),
                "brier_dep": brier(y_te, p_dep_te),
                "logloss_ind": logloss(y_te, p_ind_te),
                "logloss_dep": logloss(y_te, p_dep_te),
                "ece_ind": ece(y_te, p_ind_te),
                "ece_dep": ece(y_te, p_dep_te),
                "calib_intercept_ind": i_ind, "calib_slope_ind": s_ind,
                "calib_intercept_dep": i_dep, "calib_slope_dep": s_dep,
                "delta_brier": float(brier(y_te, p_ind_te) - brier(y_te, p_dep_te)),
                "delta_logloss": float(logloss(y_te, p_ind_te) - logloss(y_te, p_dep_te)),
            }
            st.update(bs)
            cal_rows.append(st)
            const_model_cache[(fold, side)] = (c, st)
            ledger.append({
                "test_id": f"CAL_{fold}_main_{side}",
                "test_type": "calibration_const_lift", "family": "calibration_const_lift",
                "fold": fold, "line_mode": "main", "subset": "all", "side": side,
                "direction": "positive", "stratum": "", "feature": "",
                "note": "constant log-lift dependence vs independence (delta Brier > 0 = dependence better)",
                "n": st["n_test"], "n_train": st["n_train"],
                "n_dates": st["n_dates"], "n_gids": st["n_gids"],
                "statistic": "delta_brier_ind_minus_const_dep",
                "estimate": st["delta_brier"], "delta_brier": st["delta_brier"],
                "delta_logloss": st["delta_logloss"],
                "brier_ind": st["brier_ind"], "brier_base": st["brier_ind"], "brier_model": st["brier_dep"],
                "ece_base": st["ece_ind"], "ece_model": st["ece_dep"],
                "log_lift_c": c,
                "p_dir": bs["p_dir"], "p_two": bs["p_two"],
                "p_dir_date": bs["p_dir_date"], "p_dir_gid": bs["p_dir_gid"],
                "p_two_date": bs["p_two_date"], "p_two_gid": bs["p_two_gid"],
                "ci_low_date": bs["ci_low_date"], "ci_high_date": bs["ci_high_date"],
                "ci_low_gid": bs["ci_low_gid"], "ci_high_gid": bs["ci_high_gid"],
            })

    # ------------------------------------------------------------------
    # 3) NEW pregame-conditional dependence models (OOS recalibration)
    # ------------------------------------------------------------------
    recal_rows = []

    def run_recal(fold, side, feature_names, model_label, family):
        nonlocal ledger, recal_rows
        train_frame, test_frame = fold_frames(fold)
        tr_d = add_side_columns(train_frame, side)
        te_d = add_side_columns(test_frame, side)
        use_cols = [f for f in feature_names if f in tr_d.columns]
        # drop missing feature rows (train and test) using the same feature list
        tr_ok = np.ones(len(tr_d), dtype=bool)
        te_ok = np.ones(len(te_d), dtype=bool)
        for f in use_cols:
            tr_ok &= tr_d[f].notna().to_numpy()
            te_ok &= te_d[f].notna().to_numpy()
        tr_d = tr_d[tr_ok].copy()
        te_d = te_d[te_ok].copy()
        n_train, n_test = len(tr_d), len(te_d)
        if n_train < 100 or n_test < 30:
            return None
        y_tr = tr_d["_y"].to_numpy(float)
        y_te = te_d["_y"].to_numpy(float)
        p_ind_tr = np.clip(tr_d["_q1"].to_numpy(float) * tr_d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
        p_ind_te = np.clip(te_d["_q1"].to_numpy(float) * te_d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
        c = fit_log_lift(p_ind_tr, y_tr)
        p_base = np.clip(sigmoid(logit(p_ind_te) + c), 1e-5, 1 - 1e-5)
        l_tr = logit(p_ind_tr)
        l_te = logit(p_ind_te)
        # standardize features on train only
        Z_tr, Z_te = [], []
        for f in use_cols:
            mu = float(tr_d[f].mean())
            sd = float(tr_d[f].std(ddof=0))
            sd = sd if sd > 1e-9 else 1.0
            Z_tr.append((tr_d[f].to_numpy(float) - mu) / sd)
            Z_te.append((te_d[f].to_numpy(float) - mu) / sd)
        X_tr = np.column_stack([np.ones(n_train), l_tr] + Z_tr)
        X_te = np.column_stack([np.ones(n_test), l_te] + Z_te)
        w = fit_logit_model(X_tr, y_tr)
        p_model = np.clip(sigmoid(X_te @ w), 1e-5, 1 - 1e-5)
        b_base = brier(y_te, p_base)
        b_model = brier(y_te, p_model)
        ll_base = logloss(y_te, p_base)
        ll_model = logloss(y_te, p_model)
        e_base = ece(y_te, p_base)
        e_model = ece(y_te, p_model)
        diff = (y_te - p_base) ** 2 - (y_te - p_model) ** 2
        bs = delta_boot_stats(te_d, diff, SEED + 700000 + len(ledger) * 10)
        delta_b = b_base - b_model
        delta_ll = ll_base - ll_model
        row_info = {
            "fold": fold, "side": side, "model": model_label, "family": family,
            "features": "|".join(use_cols),
            "n_train": int(n_train), "n_test": int(n_test),
            "n_dates": int(te_d["date"].astype(str).nunique()),
            "n_gids": int(te_d["gid"].astype(str).nunique()),
            "log_lift_c": c,
            "coef_intercept": float(w[0]), "coef_logit_p_ind": float(w[1]),
            "coef_feature": float(w[2]) if len(w) > 2 and len(use_cols) == 1 else None,
            "coefs": {use_cols[i]: float(w[2 + i]) for i in range(len(use_cols))},
            "brier_base": b_base, "brier_model": b_model,
            "logloss_base": ll_base, "logloss_model": ll_model,
            "ece_base": e_base, "ece_model": e_model,
            "delta_brier": delta_b, "delta_logloss": delta_ll,
            "obs_joint": float(y_te.mean()),
        }
        row_info.update(bs)
        recal_rows.append(row_info)
        ledger.append({
            "test_id": f"RECAL_{fold}_{side}_{model_label}",
            "test_type": "model_recal", "family": family,
            "fold": fold, "line_mode": "main", "subset": "all", "side": side,
            "direction": "positive", "stratum": "",
            "feature": "|".join(use_cols),
            "note": "OOS logistic recalibration vs constant log-lift baseline (delta Brier > 0 = model better)",
            "n": int(n_test), "n_train": int(n_train),
            "n_dates": row_info["n_dates"], "n_gids": row_info["n_gids"],
            "statistic": "delta_brier_const_base_minus_model",
            "estimate": delta_b,
            "delta_brier": delta_b, "delta_logloss": delta_ll,
            "brier_base": b_base, "brier_model": b_model,
            "ece_base": e_base, "ece_model": e_model,
            "log_lift_c": c,
            "coef_intercept": float(w[0]), "coef_logit_p_ind": float(w[1]),
            "coef_feature": row_info["coef_feature"],
            "p_dir": bs["p_dir"], "p_two": bs["p_two"],
            "p_dir_date": bs["p_dir_date"], "p_dir_gid": bs["p_dir_gid"],
            "p_two_date": bs["p_two_date"], "p_two_gid": bs["p_two_gid"],
            "ci_low_date": bs["ci_low_date"], "ci_high_date": bs["ci_high_date"],
            "ci_low_gid": bs["ci_low_gid"], "ci_high_gid": bs["ci_high_gid"],
        })
        return row_info

    for fold in ["F1", "F2", "F3"]:
        for side in ["OO", "UU"]:
            # Platt free-slope baseline
            run_recal(fold, side, [], "free_slope", "recal_free_slope")
            # market features: available on all folds
            for feat in MARKET_FEATURES:
                run_recal(fold, side, [feat], feat, "feature_recal_market")
            # combined market features
            run_recal(fold, side, list(MARKET_FEATURES.keys()), "comb_market_all",
                      "feature_recal_combined")
            # context features: F1/F2 only (F3 lacks prior box context)
            if fold in ("F1", "F2"):
                for feat in CONTEXT_FEATURES:
                    run_recal(fold, side, [feat], feat, "feature_recal_context")
                run_recal(fold, side, list(MARKET_FEATURES.keys()) + list(CONTEXT_FEATURES.keys()),
                          "comb_all_pregame", "feature_recal_combined")

    # ------------------------------------------------------------------
    # 4) NEW stratified descriptive lift (pregame-observable strata)
    # ------------------------------------------------------------------
    def stratum_mask(df, strat, val):
        if strat == "line_tpm_bin":
            if val == "0.5":
                return df["line_tpm"].to_numpy(float) == 0.5
            if val == "1.5":
                return df["line_tpm"].to_numpy(float) == 1.5
            return df["line_tpm"].to_numpy(float) >= 2.5
        if strat == "line_pts_bin":
            x = df["line_pts"].to_numpy(float)
            if val == "<=10.5":
                return x <= 10.5
            if val == "11.5-17.5":
                return (x >= 11.5) & (x <= 17.5)
            return x >= 18.5
        if strat == "p_tpm_bin":
            x = df["p_tpm"].to_numpy(float)
            return x < 0.5 if val == "<0.50" else x >= 0.50
        raise ValueError(strat)

    strata = [
        ("line_tpm_bin", ["0.5", "1.5", ">=2.5"]),
        ("line_pts_bin", ["<=10.5", "11.5-17.5", ">=18.5"]),
        ("p_tpm_bin", ["<0.50", ">=0.50"]),
    ]
    strat_frame_map = {
        "F1": hist[fold_masks("F1")[1]].copy(),
        "F2": hist[fold_masks("F2")[1]].copy(),
        "F3": f3.copy(),
    }
    for fold in ["F1", "F2", "F3"]:
        base_df = strat_frame_map[fold]
        for side in ["OO", "UU"]:
            for strat, vals in strata:
                for val in vals:
                    m = stratum_mask(base_df, strat, val)
                    sub = base_df[m].copy()
                    d = add_side_columns(sub, side)
                    if len(d) >= 30:
                        st = lift_stats(d, d["_y"], d["_a"], d["_b"], d["_q1"], d["_q2"],
                                        "positive", SEED + 500000 + len(ledger) * 10)
                    else:
                        st = {"n": int(len(d)), "insufficient_n_lt30": True}
                    row = {
                        "test_id": f"STRAT_{fold}_{side}_{strat}_{val}",
                        "test_type": "stratified_lift", "family": "stratified_lift",
                        "fold": fold, "line_mode": "main", "subset": "all", "side": side,
                        "direction": "positive", "stratum": f"{strat}={val}",
                        "feature": "",
                        "note": "descriptive lift vs product of observed marginals within pregame stratum",
                    }
                    if "joint_rate" in st:
                        row["estimate"] = st.get("lift_obs")
                        row["statistic"] = "lift_obs_joint_over_marginal_product"
                    row.update(st)
                    ledger.append(row)

    # ------------------------------------------------------------------
    # Ledger multiplicity
    # ------------------------------------------------------------------
    led = pd.DataFrame(ledger)
    for c in ["p_dir", "p_two", "p_dir_date", "p_dir_gid", "p_two_date", "p_two_gid",
              "estimate", "lift_obs", "lift_vs_market", "joint_rate", "marg_a_rate", "marg_b_rate",
              "product_marginals", "market_product_mean"]:
        if c not in led.columns:
            led[c] = np.nan
    p = pd.to_numeric(led["p_dir"], errors="coerce").to_numpy(float)
    led["q_bh"], led["q_holm"] = bh_holm(p)
    p2 = pd.to_numeric(led["p_two"], errors="coerce").to_numpy(float)
    led["q_bh_two"], led["q_holm_two"] = bh_holm(p2)
    for fam in led["family"].dropna().unique():
        m = led["family"] == fam
        qb, qh = bh_holm(pd.to_numeric(led.loc[m, "p_dir"], errors="coerce").to_numpy(float))
        qb2, qh2 = bh_holm(pd.to_numeric(led.loc[m, "p_two"], errors="coerce").to_numpy(float))
        led.loc[m, "q_bh_family"] = qb
        led.loc[m, "q_holm_family"] = qh
        led.loc[m, "q_bh_two_family"] = qb2
        led.loc[m, "q_holm_two_family"] = qh2
    led.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
    log(f"wrote multiple_testing_ledger.csv rows={len(led)}")

    # ------------------------------------------------------------------
    # Calibration summary + reliability bins
    # ------------------------------------------------------------------
    cal_summary = []
    test_frames = {"F1": hist[fold_masks("F1")[1]].copy(),
                   "F2": hist[fold_masks("F2")[1]].copy(),
                   "F3": f3.copy()}
    for fold, tf in test_frames.items():
        for stat in ["pts", "tpm"]:
            y = tf[f"y_{stat}"].to_numpy(float)
            pp = tf[f"p_{stat}"].to_numpy(float)
            b_int, s_int = calib_slope_intercept(y, pp)
            cal_summary.append({
                "fold": fold, "model": f"marginal_{stat}", "side": "over",
                "n": int(len(y)), "obs_rate": float(y.mean()), "mean_pred": float(pp.mean()),
                "brier": brier(y, pp), "logloss": logloss(y, pp), "ece": ece(y, pp),
                "calib_intercept": b_int, "calib_slope": s_int,
            })
    for row in cal_rows:
        cal_summary.append({
            "fold": row["fold"], "model": f"joint_{row['side']}_const_dep", "side": row["side"],
            "n": row["n_test"], "obs_rate": row["obs_joint"], "mean_pred": row["mean_p_dep"],
            "brier": row["brier_dep"], "logloss": row["logloss_dep"], "ece": row["ece_dep"],
            "calib_intercept": row["calib_intercept_dep"], "calib_slope": row["calib_slope_dep"],
            "log_lift_c": row["log_lift_c"], "brier_ind": row["brier_ind"],
            "logloss_ind": row["logloss_ind"], "ece_ind": row["ece_ind"],
            "calib_intercept_ind": row["calib_intercept_ind"],
            "calib_slope_ind": row["calib_slope_ind"],
            "delta_brier": row["delta_brier"], "delta_logloss": row["delta_logloss"],
            "p_dir": row["p_dir"],
        })
    for row in recal_rows:
        cal_summary.append({
            "fold": row["fold"], "model": f"joint_{row['side']}_{row['model']}",
            "side": row["side"], "n": row["n_test"], "obs_rate": row["obs_joint"],
            "mean_pred": None, "brier": row["brier_model"], "logloss": row["logloss_model"],
            "ece": row["ece_model"], "calib_intercept": None, "calib_slope": None,
            "log_lift_c": row["log_lift_c"], "brier_ind": row["brier_base"],
            "logloss_ind": row["logloss_base"], "ece_ind": row["ece_base"],
            "delta_brier": row["delta_brier"], "delta_logloss": row["delta_logloss"],
            "p_dir": row["p_dir"], "features": row["features"],
        })
    pd.DataFrame(cal_summary).to_csv(OUT_DIR / "calibration_summary.csv", index=False)

    bins_rows = []
    for fold, tf in test_frames.items():
        for side in ["OO", "UU"]:
            d = add_side_columns(tf, side)
            y = d["_y"].to_numpy(float)
            p_ind = np.clip(d["_q1"].to_numpy(float) * d["_q2"].to_numpy(float), 1e-5, 1 - 1e-5)
            c = const_model_cache[(fold, side)][0]
            p_dep = np.clip(sigmoid(logit(p_ind) + c), 1e-5, 1 - 1e-5)
            edges = [0, 0.10, 0.20, 0.30, 0.40, 0.50, 1.0]
            for model_name, pp in [("independence", p_ind), ("const_lift", p_dep)]:
                for i in range(len(edges) - 1):
                    m = (pp >= edges[i]) & (pp < edges[i + 1] if i < len(edges) - 2 else pp <= edges[i + 1])
                    if m.sum() == 0:
                        continue
                    bins_rows.append({
                        "fold": fold, "side": side, "model": model_name,
                        "bin": f"[{edges[i]:.2f},{edges[i+1]:.2f})",
                        "n": int(m.sum()), "mean_pred": float(pp[m].mean()),
                        "observed": float(y[m].mean()),
                        "gap": float(y[m].mean() - pp[m].mean()),
                    })
    pd.DataFrame(bins_rows).to_csv(OUT_DIR / "calibration_bins_oo.csv", index=False)

    # ------------------------------------------------------------------
    # Fold audit / leakage checks / results JSON
    # ------------------------------------------------------------------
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
    fold_audit["F3"] = {
        "train_rows": int(len(hist)), "test_rows": int(len(f3)),
        "train_gids": int(hist["gid"].nunique()), "test_gids": int(f3["gid"].nunique()),
        "gid_overlap": len(set(hist["gid"].astype(str)) & f3_g),
        "train_dates": [hist["date"].min(), hist["date"].max()],
        "test_dates": [f3["date"].min(), f3["date"].max()],
        "train_seasons": sorted(hist["season"].unique().tolist()),
        "test_seasons": sorted(f3["season"].unique().tolist()),
        "note": "F3 train = all historical real-vig consensus main pairs; test = Dec-2026 real Kalshi mid",
    }

    leakage_checks = {
        "max_date_allowed": MAX_DATE,
        "hist_max_date": str(hist["date"].max()),
        "f3_max_date": str(f3["date"].max()),
        "hist_rows_after_max_date": int((hist["date"] > MAX_DATE).sum()),
        "f3_rows_after_max_date": int((f3["date"] > MAX_DATE).sum()),
        "f3_minutes_to_tip_min": float(f3["minutes_pts"].min()),
        "f3_minutes_to_tip_max": float(f3["minutes_pts"].max()),
        "f3_pregame_minutes_gt0": bool((f3["minutes_pts"] > 0).all() and (f3["minutes_tpm"] > 0).all()),
        "nov_28_29_rows_hist": int(hist["date"].str.slice(5, 10).isin(["11-28", "11-29"]).sum()),
        "nov_28_29_rows_f3": int(f3["date"].str.slice(5, 10).isin(["11-28", "11-29"]).sum()),
        "et_slate_date_definition": "F3 game_start_utc -> America/New_York before date grouping",
        "prior_features_strictly_prior": "box history shift(1) rolling prior-10 played games; rest_days = diff of prior played date",
        "f3_outcome_match_vs_kalshi_results": meta["f3_build_stats"].get("f3_box_settlement_match"),
        "f3_outcome_match_pts": meta["f3_build_stats"].get("f3_outcome_match_pts"),
        "f3_outcome_match_tpm": meta["f3_build_stats"].get("f3_outcome_match_tpm"),
        "guardrails": meta["guardrails"],
        "gid_overlap_F1_F2_F3": {k: v["gid_overlap"] for k, v in fold_audit.items()},
    }

    lift_led = led[led["test_type"] == "lift"].copy()

    def led_pick(fold, lm, subset, side):
        z = lift_led[(lift_led["fold"] == fold) & (lift_led["line_mode"] == lm) &
                     (lift_led["subset"] == subset) & (lift_led["side"] == side)]
        if len(z) == 0:
            return None
        r = z.iloc[0].to_dict()
        keys = ["test_id", "n", "n_dates", "n_gids", "joint_rate", "marg_a_rate", "marg_b_rate",
                "product_marginals", "market_product_mean", "lift_obs", "lift_vs_market",
                "lift_ci_low_date", "lift_ci_high_date", "lift_ci_low_gid", "lift_ci_high_gid",
                "p_dir", "p_dir_date", "p_dir_gid", "p_two", "q_bh", "q_holm",
                "insufficient_n_lt30"]
        return sanitize({k: r.get(k) for k in keys})

    main_cells = {fold: {side: led_pick(fold, "main", "all", side) for side in ["OO", "UU", "OU", "UO"]}
                  for fold in ["F1", "F2", "F3"]}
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
            for side in ["OO", "UU", "OU", "UO"]:
                adj_cells[fold][f"{lm}_{side}"] = led_pick(fold, lm, "all", side)

    # stratified summary
    strat_rows = led[led["family"] == "stratified_lift"].copy()
    strat_summary = {}
    for _, r in strat_rows.iterrows():
        key = f"{r['fold']}|{r['side']}|{r['stratum']}"
        strat_summary[key] = sanitize({k: r.get(k) for k in [
            "n", "n_dates", "n_gids", "joint_rate", "product_marginals", "lift_obs",
            "lift_ci_low_date", "lift_ci_high_date", "lift_ci_low_gid", "lift_ci_high_gid",
            "p_dir", "p_two", "q_bh", "q_holm", "q_bh_family", "q_holm_family",
            "insufficient_n_lt30"]})

    # per-family multiplicity counts
    families = {}
    for fam in led["family"].dropna().unique():
        z = led[led["family"] == fam]
        families[fam] = {
            "n_tests": int(len(z)),
            "n_p_dir_finite": int(pd.to_numeric(z["p_dir"], errors="coerce").notna().sum()),
            "bh_sig_dir": int((pd.to_numeric(z["q_bh"], errors="coerce") <= 0.05).sum()),
            "holm_sig_dir": int((pd.to_numeric(z["q_holm"], errors="coerce") <= 0.05).sum()),
            "bh_sig_two": int((pd.to_numeric(z["q_bh_two"], errors="coerce") <= 0.05).sum()),
            "holm_sig_two": int((pd.to_numeric(z["q_holm_two"], errors="coerce") <= 0.05).sum()),
            "bh_sig_dir_family": int((pd.to_numeric(z["q_bh_family"], errors="coerce") <= 0.05).sum()),
            "holm_sig_dir_family": int((pd.to_numeric(z["q_holm_family"], errors="coerce") <= 0.05).sum()),
        }
    mt = {
        "n_tests": int(len(led)),
        "n_bh_sig_dir": int((pd.to_numeric(led["q_bh"], errors="coerce") <= 0.05).sum()),
        "n_holm_sig_dir": int((pd.to_numeric(led["q_holm"], errors="coerce") <= 0.05).sum()),
        "n_bh_sig_two": int((pd.to_numeric(led["q_bh_two"], errors="coerce") <= 0.05).sum()),
        "n_holm_sig_two": int((pd.to_numeric(led["q_holm_two"], errors="coerce") <= 0.05).sum()),
        "families": families,
        "method": "BH and Holm across all ledger rows on one-sided p_dir and two-sided p_two; family-wise BH/Holm also reported",
    }

    # compact recal summary
    recal_led = led[led["test_type"] == "model_recal"].copy()
    recal_summary = []
    for _, r in recal_led.iterrows():
        recal_summary.append(sanitize({k: r.get(k) for k in [
            "test_id", "family", "fold", "side", "feature", "n", "n_train",
            "delta_brier", "delta_logloss", "brier_base", "brier_model",
            "ece_base", "ece_model", "log_lift_c", "coef_intercept",
            "coef_logit_p_ind", "coef_feature", "p_dir", "p_two",
            "ci_low_date", "ci_high_date", "ci_low_gid", "ci_high_gid",
            "q_bh", "q_holm", "q_bh_family", "q_holm_family"]}))

    main_oo = [main_cells[f]["OO"] for f in ["F1", "F2", "F3"]]
    oo_lift_min = min([r["lift_obs"] for r in main_oo if r and r.get("lift_obs") is not None])
    results = {
        "study": STUDY,
        "title": "Same-player NBA points + threes joint overs: replication + pregame-conditional dependence and stratified diagnostics",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "max_date_used": MAX_DATE,
        "runtime_sec": time.time() - T0,
        "data_coverage": {
            "hist_rows": int(len(hist)), "hist_dates": int(hist["date"].nunique()),
            "hist_gids": int(hist["gid"].nunique()),
            "hist_seasons": {k: int(v) for k, v in hist.groupby("season").size().items()},
            "f3_rows": int(len(f3)), "f3_dates": int(f3["date"].nunique()),
            "f3_gids": int(f3["gid"].nunique()),
            "f3_tickers": int(meta["f3_tickers"]),
            "f3_global_coverage": meta["f3_coverage"],
            "reproduction_check_vs_old_panel": meta["reproduction_check_vs_old_panel"],
            "hist_prior_feature_coverage": meta["hist_prior_feature_coverage"],
            "source_paths": meta["source_paths"],
        },
        "fold_audit": fold_audit,
        "leakage_checks": leakage_checks,
        "main_cells": main_cells,
        "near_miss_cells": near_miss_cells,
        "adjacent_rung_cells": adj_cells,
        "stratified_lift_summary": strat_summary,
        "calibration_const_lift": sanitize(cal_rows),
        "feature_recal_summary": recal_summary,
        "calibration_summary_csv": "calibration_summary.csv",
        "calibration_bins_csv": "calibration_bins_oo.csv",
        "multiple_testing_ledger_csv": "multiple_testing_ledger.csv",
        "multiple_testing": mt,
        "feature_definitions": {"market": MARKET_FEATURES, "context": CONTEXT_FEATURES},
        "grading": {
            "core_positive_dependence": bool(oo_lift_min > 1.0),
            "min_main_oo_lift": oo_lift_min,
            "const_lift_beats_independence_brier_all_folds": bool(
                all(r["delta_brier"] > 0 for r in cal_rows if r["side"] == "OO")),
            "feature_models_that_beat_const_lift_ci_date_gt0": int(sum(
                1 for r in recal_rows
                if r.get("delta_brier", 0) > 0 and r.get("ci_low_date") is not None
                and r["ci_low_date"] > 0)),
            "feature_tests_holm_sig": int(sum(
                1 for _, r in recal_led.iterrows()
                if pd.notna(r.get("q_holm_family")) and r["q_holm_family"] <= 0.05)),
            "feature_tests_bh_family_sig": int(sum(
                1 for _, r in recal_led.iterrows()
                if pd.notna(r.get("q_bh_family")) and r["q_bh_family"] <= 0.05)),
            "tradeable_edge_claim": False,
            "reason_no_edge": "No real same-player 2-leg combo quotes on disk; product of single-leg prices is not a valid combo price; ROI/EDGE not claimed.",
        },
    }

    with open(OUT_DIR / "results.json", "w") as fh:
        json.dump(sanitize(results), fh, indent=2)

    print("\n=== MAIN LINE LIFTS ===")
    for fold in ["F1", "F2", "F3"]:
        for side in ["OO", "UU", "OU", "UO"]:
            r = main_cells[fold].get(side)
            if r and r.get("n"):
                print(f"{fold} {side}: n={r['n']} joint={r['joint_rate']:.4f} "
                      f"prod={r['product_marginals']:.4f} lift={r['lift_obs']:.4f} "
                      f"CI_date=[{r['lift_ci_low_date']:.3f},{r['lift_ci_high_date']:.3f}] "
                      f"CI_gid=[{r['lift_ci_low_gid']:.3f},{r['lift_ci_high_gid']:.3f}] "
                      f"p_dir={r['p_dir']} q_bh={r['q_bh']}")
    print("\n=== CALIBRATION CONST LIFT ===")
    for r in cal_rows:
        print(f"{r['fold']} {r['side']}: n={r['n_test']} obs={r['obs_joint']:.4f} "
              f"ind={r['mean_p_ind']:.4f} dep={r['mean_p_dep']:.4f} "
              f"dBr={r['delta_brier']:+.5f} dLL={r['delta_logloss']:+.5f} "
              f"c={r['log_lift_c']:+.3f} p_dir={r['p_dir']}")
    print("\n=== FEATURE RECAL (top by delta_brier) ===")
    rs = sorted(recal_rows, key=lambda x: -x["delta_brier"])
    for r in rs[:15]:
        print(f"{r['fold']} {r['side']} {r['model']}: n={r['n_test']} "
              f"dBr={r['delta_brier']:+.5f} dLL={r['delta_logloss']:+.5f} "
              f"p_dir={r['p_dir']} p_two={r['p_two']} coef={r['coef_feature']}")
    print("\n=== MULTIPLE TESTING ===")
    print(json.dumps(mt, indent=2))
    log("done")


if __name__ == "__main__":
    main()
