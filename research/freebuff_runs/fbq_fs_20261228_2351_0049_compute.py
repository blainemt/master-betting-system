#!/usr/bin/env python3
"""FBQ-FS-20261228-2351-0049: Same-player NBA points + threes joint overs (Agent37 compute).

Reads AGENT37_INPUT_DIR (hist_pairs.parquet, f3_pairs.parquet, meta.json) and writes
results.json, multiple_testing_ledger.csv, calibration_summary.csv, calibration_bins_oo_ind.csv
to AGENT37_OUTPUT_DIR. Lightweight (no raw dump files), deterministic seed.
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
STUDY = "FBQ-FS-20261228-2351-0049"
MAX_DATE = "2026-12-26"
B = 2000
SEED = 202612282351
T0 = time.time()
CELLS = ["OO", "UU", "OU", "UO"]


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
        except np.linalg.LinAlgError:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return float(beta[0]), float(beta[1])


def fit_log_lift(y, p_ind, max_iter=100):
    y = np.asarray(y, float)
    z = logit(p_ind)
    c = 0.0
    for _ in range(max_iter):
        pr = sigmoid(z + c)
        g = float(np.mean(pr - y))
        h = float(np.mean(np.clip(pr * (1 - pr), 1e-9, None)))
        if h <= 0:
            break
        step = g / h
        c -= step
        if abs(step) < 1e-10:
            break
    return float(c)


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q = np.empty(n, float)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        val = min(prev, ranked[i] * n / (i + 1))
        q[i] = val
        prev = val
    out = np.empty(n, float)
    out[order] = np.clip(q, 0, 1)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    adj = np.empty(n, float)
    running = 0.0
    for i in range(n):
        val = (n - i) * ranked[i]
        running = max(running, val)
        adj[i] = min(1.0, running)
    out = np.empty(n, float)
    out[order] = adj
    return out


def cell_arrays(df, cell, y_pts="y_pts", y_tpm="y_tpm"):
    a = df[y_pts].to_numpy(int)
    b = df[y_tpm].to_numpy(int)
    a_side = a if cell[0] == "O" else 1 - a
    b_side = b if cell[1] == "O" else 1 - b
    joint = (a_side & b_side).astype(float)
    return a_side.astype(float), b_side.astype(float), joint, a, b


def make_boot_weights(cluster_values, B, rng):
    """Dense multinomial count matrix (B x K) for cluster bootstrap."""
    codes, uniques = pd.factorize(pd.Series(cluster_values).astype(str))
    K = len(uniques)
    pvals = np.full(K, 1.0 / K)
    W = rng.multinomial(K, pvals, size=B).astype(float)
    return codes, K, W


def boot_lift(a_side, b_side, joint, codes, K, W):
    n_c = np.bincount(codes, minlength=K).astype(float)
    a_c = np.bincount(codes, weights=a_side, minlength=K)
    b_c = np.bincount(codes, weights=b_side, minlength=K)
    j_c = np.bincount(codes, weights=joint, minlength=K)
    n_b = W @ n_c
    a_b = W @ a_c
    b_b = W @ b_c
    j_b = W @ j_c
    denom = a_b * b_b
    with np.errstate(divide="ignore", invalid="ignore"):
        lift_b = np.where((denom > 0) & (n_b > 0), j_b * n_b / denom, np.nan)
    return lift_b[np.isfinite(lift_b)]


def lift_stats(df, cell, date_col, gid_col, rng, B, y_pts="y_pts", y_tpm="y_tpm"):
    a_side, b_side, joint, a_raw, b_raw = cell_arrays(df, cell, y_pts, y_tpm)
    n = len(df)
    p_a = float(a_side.mean())
    p_b = float(b_side.mean())
    prod = p_a * p_b
    obs = float(joint.mean())
    lift = float(obs / prod) if prod > 0 else np.nan
    rd = float(obs - prod)
    # phi correlation of the two over indicators
    sa = a_raw.std(ddof=0)
    sb = b_raw.std(ddof=0)
    if sa > 0 and sb > 0:
        phi = float(np.corrcoef(a_raw, b_raw)[0, 1])
    else:
        phi = np.nan

    codes_d, K_d, Wd = make_boot_weights(df[date_col], B, rng)
    codes_g, K_g, Wg = make_boot_weights(df[gid_col], B, rng)
    lbd = boot_lift(a_side, b_side, joint, codes_d, K_d, Wd)
    lbg = boot_lift(a_side, b_side, joint, codes_g, K_g, Wg)

    positive_dir = cell in ("OO", "UU")
    def pvals(lb):
        if len(lb) == 0:
            return np.nan, np.nan, [np.nan, np.nan]
        p_left = (1.0 + np.sum(lb <= 1.0)) / (len(lb) + 1.0)
        p_right = (1.0 + np.sum(lb >= 1.0)) / (len(lb) + 1.0)
        p_dir = p_left if positive_dir else p_right
        p_two = min(1.0, 2.0 * min(p_left, p_right))
        ci = [float(np.quantile(lb, 0.025)), float(np.quantile(lb, 0.975))]
        return float(p_dir), float(p_two), ci

    p_dir_d, p_two_d, ci_d = pvals(lbd)
    p_dir_g, p_two_g, ci_g = pvals(lbg)
    p_dir = float(max(p_dir_d, p_dir_g)) if np.isfinite(p_dir_d) and np.isfinite(p_dir_g) else np.nan
    p_two = float(min(1.0, max(p_two_d, p_two_g))) if np.isfinite(p_two_d) and np.isfinite(p_two_g) else np.nan
    return {
        "n": int(n),
        "n_dates": int(df[date_col].nunique()),
        "n_gids": int(df[gid_col].nunique()),
        "joint_hit": obs,
        "p_pts_side": p_a,
        "p_tpm_side": p_b,
        "marginal_product": prod,
        "lift": lift,
        "risk_diff": rd,
        "phi": phi,
        "lift_ci_date_low": ci_d[0], "lift_ci_date_high": ci_d[1],
        "lift_ci_gid_low": ci_g[0], "lift_ci_gid_high": ci_g[1],
        "p_dir_date": p_dir_d, "p_dir_gid": p_dir_g,
        "p_dir": p_dir, "p_two": p_two,
        "direction_expected": "lift>1" if positive_dir else "lift<1",
    }


def calib_model_eval(train_df, test_df, cell, date_col, gid_col, rng, B):
    # Market-implied product p_ind per row, using pregame market marginals.
    def p_ind_rows(df):
        p1 = np.clip(df["p_pts"].to_numpy(float), 1e-6, 1 - 1e-6)
        p2 = np.clip(df["p_tpm"].to_numpy(float), 1e-6, 1 - 1e-6)
        if cell[0] == "O":
            a = p1
        else:
            a = 1.0 - p1
        if cell[1] == "O":
            b = p2
        else:
            b = 1.0 - p2
        return a * b

    tr_a, tr_b, tr_joint, _, _ = cell_arrays(train_df, cell)
    tr_p_ind = p_ind_rows(train_df)
    c = fit_log_lift(tr_joint, tr_p_ind)

    te_a, te_b, te_joint, _, _ = cell_arrays(test_df, cell)
    te_p_ind = p_ind_rows(test_df)
    te_p_ind = np.clip(te_p_ind, 1e-6, 1 - 1e-6)
    te_p_dep = sigmoid(logit(te_p_ind) + c)

    res = {
        "fold": None,
        "side": cell,
        "n_train": int(len(train_df)),
        "n_test": int(len(test_df)),
        "log_lift_c": c,
        "obs_joint": float(te_joint.mean()),
        "mean_p_ind": float(te_p_ind.mean()),
        "mean_p_dep": float(te_p_dep.mean()),
        "brier_ind": brier(te_joint, te_p_ind),
        "brier_dep": brier(te_joint, te_p_dep),
        "logloss_ind": logloss(te_joint, te_p_ind),
        "logloss_dep": logloss(te_joint, te_p_dep),
        "ece_ind": ece(te_joint, te_p_ind),
        "ece_dep": ece(te_joint, te_p_dep),
    }
    ci0, cs0 = calib_slope_intercept(te_joint, te_p_ind)
    ci1, cs1 = calib_slope_intercept(te_joint, te_p_dep)
    res.update({
        "calib_intercept_ind": ci0, "calib_slope_ind": cs0,
        "calib_intercept_dep": ci1, "calib_slope_dep": cs1,
        "delta_brier": res["brier_ind"] - res["brier_dep"],
        "delta_logloss": res["logloss_ind"] - res["logloss_dep"],
    })

    d_i = (te_joint - te_p_ind) ** 2 - (te_joint - te_p_dep) ** 2
    def boot_delta(codes, K, W):
        n_c = np.bincount(codes, minlength=K).astype(float)
        d_c = np.bincount(codes, weights=d_i, minlength=K)
        n_b = W @ n_c
        d_b = W @ d_c
        with np.errstate(divide="ignore", invalid="ignore"):
            out = np.where(n_b > 0, d_b / n_b, np.nan)
        return out[np.isfinite(out)]

    codes_d, K_d, Wd = make_boot_weights(test_df[date_col], B, rng)
    codes_g, K_g, Wg = make_boot_weights(test_df[gid_col], B, rng)
    dbd = boot_delta(codes_d, K_d, Wd)
    dbg = boot_delta(codes_g, K_g, Wg)
    def pv(v):
        if len(v) == 0:
            return np.nan, np.nan, [np.nan, np.nan]
        p_left = (1.0 + np.sum(v <= 0.0)) / (len(v) + 1.0)
        p_right = (1.0 + np.sum(v >= 0.0)) / (len(v) + 1.0)
        return float(p_left), float(min(1.0, 2.0 * min(p_left, p_right))), [
            float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))
        ]
    p_d, p2_d, ci_d = pv(dbd)
    p_g, p2_g, ci_g = pv(dbg)
    res.update({
        "delta_brier_ci_date": ci_d, "delta_brier_ci_gid": ci_g,
        "p_dir_date": p_d, "p_dir_gid": p_g,
        "p_dir": float(max(p_d, p_g)) if np.isfinite(p_d) and np.isfinite(p_g) else np.nan,
        "p_two": float(min(1.0, max(p2_d, p2_g))) if np.isfinite(p2_d) and np.isfinite(p2_g) else np.nan,
        "direction": "dep_better",
    })
    return res


def single_leg_calib(df, pred_col, y_col):
    y = df[y_col].to_numpy(float)
    p = np.clip(df[pred_col].to_numpy(float), 1e-6, 1 - 1e-6)
    ci, cs = calib_slope_intercept(y, p)
    return {
        "n": int(len(df)),
        "obs_rate": float(y.mean()),
        "mean_pred": float(p.mean()),
        "brier": brier(y, p),
        "logloss": logloss(y, p),
        "ece": ece(y, p),
        "calib_intercept": ci,
        "calib_slope": cs,
    }


def main():
    rng = np.random.default_rng(SEED)
    log("loading compact inputs")
    hist = pd.read_parquet(IN_DIR / "hist_pairs.parquet")
    f3 = pd.read_parquet(IN_DIR / "f3_pairs.parquet")
    meta = json.loads((IN_DIR / "meta.json").read_text())

    for d in (hist, f3):
        d["date"] = d["date"].astype(str)
        d["gid"] = d["gid"].astype(str)
        d["pid"] = d["pid"].astype(str)
    hist = hist[hist["date"] <= MAX_DATE].copy()
    f3 = f3[f3["date"] <= MAX_DATE].copy()

    folds = {
        "F1": (hist[hist["season"] == "2023-24"].copy(), hist[hist["season"] == "2024-25"].copy()),
        "F2": (hist[hist["season"].isin(["2023-24", "2024-25"])].copy(), hist[hist["season"] == "2025-26"].copy()),
        "F3": (hist.copy(), f3.copy()),
    }

    fold_audit = {}
    for fname, (tr, te) in folds.items():
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        fold_audit[fname] = {
            "n_train": int(len(tr)),
            "n_test": int(len(te)),
            "train_date_min": str(tr["date"].min()),
            "train_date_max": str(tr["date"].max()),
            "test_date_min": str(te["date"].min()),
            "test_date_max": str(te["date"].max()),
            "train_dates": int(tr["date"].nunique()),
            "test_dates": int(te["date"].nunique()),
            "train_gids": int(tr["gid"].nunique()),
            "test_gids": int(te["gid"].nunique()),
            "game_id_overlap": int(overlap),
            "leakage_game_overlap_zero": bool(overlap == 0),
            "test_gid_in_train_check": bool(len(set(te["gid"]) - set(tr["gid"])) == len(set(te["gid"]))),
        }
    log(f"fold audit: {fold_audit}")

    ledger = []
    main_cells = {}
    near_miss_cells = {}
    adjacent_rung_cells = {}

    # ---- Lift tests: main cells ----
    for fname, (tr, te) in folds.items():
        main_cells[fname] = []
        for cell in CELLS:
            st = lift_stats(te, cell, "date", "gid", rng, B)
            row = {"fold": fname, "cell": cell, **st}
            main_cells[fname].append(row)
            ledger.append({
                "type": "lift", "family": "main", "fold": fname, "subset": "main",
                "direction": "main", "cell": cell, "direction_expected": st["direction_expected"],
                "n": st["n"], "n_dates": st["n_dates"], "n_gids": st["n_gids"],
                "joint_hit": st["joint_hit"], "p_pts_side": st["p_pts_side"],
                "p_tpm_side": st["p_tpm_side"], "marginal_product": st["marginal_product"],
                "lift": st["lift"], "risk_diff": st["risk_diff"], "phi": st["phi"],
                "lift_ci_date_low": st["lift_ci_date_low"], "lift_ci_date_high": st["lift_ci_date_high"],
                "lift_ci_gid_low": st["lift_ci_gid_low"], "lift_ci_gid_high": st["lift_ci_gid_high"],
                "p_dir": st["p_dir"], "p_two": st["p_two"],
                "p_dir_date": st["p_dir_date"], "p_dir_gid": st["p_dir_gid"],
            })

    # ---- Near-miss subsets ----
    for fname, (tr, te) in folds.items():
        near_miss_cells[fname] = {"near_miss_any": [], "near_miss_missed_over": [], "near_miss_missed_under": []}
        sub = te[te["near_miss_any"]].copy()
        for cell in CELLS:
            st = lift_stats(sub, cell, "date", "gid", rng, B)
            row = {"fold": fname, "subset": "near_miss_any", "cell": cell, **st}
            near_miss_cells[fname]["near_miss_any"].append(row)
            ledger.append({
                "type": "lift", "family": "near_miss", "fold": fname, "subset": "near_miss_any",
                "direction": "none", "cell": cell, "direction_expected": st["direction_expected"],
                "n": st["n"], "n_dates": st["n_dates"], "n_gids": st["n_gids"],
                "joint_hit": st["joint_hit"], "p_pts_side": st["p_pts_side"],
                "p_tpm_side": st["p_tpm_side"], "marginal_product": st["marginal_product"],
                "lift": st["lift"], "risk_diff": st["risk_diff"], "phi": st["phi"],
                "lift_ci_date_low": st["lift_ci_date_low"], "lift_ci_date_high": st["lift_ci_date_high"],
                "lift_ci_gid_low": st["lift_ci_gid_low"], "lift_ci_gid_high": st["lift_ci_gid_high"],
                "p_dir": st["p_dir"], "p_two": st["p_two"],
                "p_dir_date": st["p_dir_date"], "p_dir_gid": st["p_dir_gid"],
            })
        # inverse side: at least one leg missed over by 0.5 -> test UU
        sub_mo = te[te["near_miss_missed_over"]].copy()
        st = lift_stats(sub_mo, "UU", "date", "gid", rng, B)
        row = {"fold": fname, "subset": "near_miss_missed_over", "cell": "UU", **st}
        near_miss_cells[fname]["near_miss_missed_over"].append(row)
        ledger.append({
            "type": "lift", "family": "near_miss_inverse", "fold": fname,
            "subset": "near_miss_missed_over", "direction": "inverse", "cell": "UU",
            "direction_expected": "lift>1",
            "n": st["n"], "n_dates": st["n_dates"], "n_gids": st["n_gids"],
            "joint_hit": st["joint_hit"], "p_pts_side": st["p_pts_side"],
            "p_tpm_side": st["p_tpm_side"], "marginal_product": st["marginal_product"],
            "lift": st["lift"], "risk_diff": st["risk_diff"], "phi": st["phi"],
            "lift_ci_date_low": st["lift_ci_date_low"], "lift_ci_date_high": st["lift_ci_date_high"],
            "lift_ci_gid_low": st["lift_ci_gid_low"], "lift_ci_gid_high": st["lift_ci_gid_high"],
            "p_dir": st["p_dir"], "p_two": st["p_two"],
            "p_dir_date": st["p_dir_date"], "p_dir_gid": st["p_dir_gid"],
        })
        # inverse side of missed under: at least one leg missed under by 0.5 -> test OO
        sub_mu = te[te["near_miss_missed_under"]].copy()
        st = lift_stats(sub_mu, "OO", "date", "gid", rng, B)
        row = {"fold": fname, "subset": "near_miss_missed_under", "cell": "OO", **st}
        near_miss_cells[fname]["near_miss_missed_under"].append(row)
        ledger.append({
            "type": "lift", "family": "near_miss_inverse", "fold": fname,
            "subset": "near_miss_missed_under", "direction": "inverse", "cell": "OO",
            "direction_expected": "lift>1",
            "n": st["n"], "n_dates": st["n_dates"], "n_gids": st["n_gids"],
            "joint_hit": st["joint_hit"], "p_pts_side": st["p_pts_side"],
            "p_tpm_side": st["p_tpm_side"], "marginal_product": st["marginal_product"],
            "lift": st["lift"], "risk_diff": st["risk_diff"], "phi": st["phi"],
            "lift_ci_date_low": st["lift_ci_date_low"], "lift_ci_date_high": st["lift_ci_date_high"],
            "lift_ci_gid_low": st["lift_ci_gid_low"], "lift_ci_gid_high": st["lift_ci_gid_high"],
            "p_dir": st["p_dir"], "p_two": st["p_two"],
            "p_dir_date": st["p_dir_date"], "p_dir_gid": st["p_dir_gid"],
        })
        log(f"{fname} near-miss done: any={len(sub):,}, missed_over={len(sub_mo):,}, missed_under={len(sub_mu):,}")

    # ---- Adjacent rungs ----
    for fname, (tr, te) in folds.items():
        adjacent_rung_cells[fname] = {"lower": [], "upper": []}
        for direction, line_cols, flag in [
            ("lower", ("prev_line_pts", "prev_line_tpm"), "has_adj_lower_both"),
            ("upper", ("next_line_pts", "next_line_tpm"), "has_adj_upper_both"),
        ]:
            sub = te[te[flag]].copy()
            lp, lt = line_cols
            sub["y_pts_adj"] = (sub["actual_pts"] > sub[lp]).astype(int)
            sub["y_tpm_adj"] = (sub["actual_tpm"] > sub[lt]).astype(int)
            for cell in CELLS:
                st = lift_stats(sub, cell, "date", "gid", rng, B, y_pts="y_pts_adj", y_tpm="y_tpm_adj")
                row = {"fold": fname, "direction": direction, "cell": cell, **st}
                adjacent_rung_cells[fname][direction].append(row)
                ledger.append({
                    "type": "lift", "family": "adjacent_rung", "fold": fname,
                    "subset": f"adjacent_{direction}", "direction": direction, "cell": cell,
                    "direction_expected": st["direction_expected"],
                    "n": st["n"], "n_dates": st["n_dates"], "n_gids": st["n_gids"],
                    "joint_hit": st["joint_hit"], "p_pts_side": st["p_pts_side"],
                    "p_tpm_side": st["p_tpm_side"], "marginal_product": st["marginal_product"],
                    "lift": st["lift"], "risk_diff": st["risk_diff"], "phi": st["phi"],
                    "lift_ci_date_low": st["lift_ci_date_low"], "lift_ci_date_high": st["lift_ci_date_high"],
                    "lift_ci_gid_low": st["lift_ci_gid_low"], "lift_ci_gid_high": st["lift_ci_gid_high"],
                    "p_dir": st["p_dir"], "p_two": st["p_two"],
                    "p_dir_date": st["p_dir_date"], "p_dir_gid": st["p_dir_gid"],
                })
        log(f"{fname} adjacent done: lower={int(te.has_adj_lower_both.sum()):,}, upper={int(te.has_adj_upper_both.sum()):,}")

    # ---- Calibration models ----
    calibration_summary = []
    calibration_model_cells = []
    calibration_bins = []
    for fname, (tr, te) in folds.items():
        for side, ycol, pcol in [("pts", "y_pts", "p_pts"), ("tpm", "y_tpm", "p_tpm")]:
            row = {"fold": fname, "model": f"marginal_{side}", "side": "over", **single_leg_calib(te, pcol, ycol)}
            calibration_summary.append(row)
        for cell in CELLS:
            cm = calib_model_eval(tr, te, cell, "date", "gid", rng, B)
            cm["fold"] = fname
            calibration_model_cells.append(cm)
            # joint calibration summary rows
            te_a, te_b, te_joint, _, _ = cell_arrays(te, cell)
            p_ind = np.clip(
                np.where(cell[0] == "O", te["p_pts"], 1 - te["p_pts"]) *
                np.where(cell[1] == "O", te["p_tpm"], 1 - te["p_tpm"]), 1e-6, 1 - 1e-6
            )
            p_dep = sigmoid(logit(p_ind) + cm["log_lift_c"])
            for model_name, pvec in [("joint_ind_mkt", p_ind), ("joint_dep_loglift", p_dep)]:
                ci, cs = calib_slope_intercept(te_joint, pvec)
                calibration_summary.append({
                    "fold": fname, "model": model_name, "side": cell, "n": int(len(te)),
                    "obs_rate": float(te_joint.mean()), "mean_pred": float(pvec.mean()),
                    "brier": brier(te_joint, pvec), "logloss": logloss(te_joint, pvec),
                    "ece": ece(te_joint, pvec), "calib_intercept": ci, "calib_slope": cs,
                })
            if cell == "OO":
                # reliability bins under market-implied independence
                bins = np.linspace(0, 1, 11)
                idx = np.clip(np.digitize(p_ind, bins[1:-1], right=False), 0, 9)
                for k in range(10):
                    m = idx == k
                    if not np.any(m):
                        continue
                    calibration_bins.append({
                        "fold": fname, "bin": f"[{bins[k]:.2f},{bins[k+1]:.2f})",
                        "n": int(m.sum()), "mean_pred": float(p_ind[m].mean()),
                        "observed": float(te_joint[m].mean()),
                        "gap": float(te_joint[m].mean() - p_ind[m].mean()),
                    })
            ledger.append({
                "type": "calibration", "family": "calibration_model", "fold": fname,
                "subset": "main", "direction": "model", "cell": cell,
                "direction_expected": "delta_brier>0",
                "n": cm["n_test"], "n_dates": int(te["date"].nunique()), "n_gids": int(te["gid"].nunique()),
                "joint_hit": cm["obs_joint"], "p_pts_side": np.nan, "p_tpm_side": np.nan,
                "marginal_product": cm["mean_p_ind"], "lift": np.nan, "risk_diff": np.nan, "phi": np.nan,
                "lift_ci_date_low": np.nan, "lift_ci_date_high": np.nan,
                "lift_ci_gid_low": np.nan, "lift_ci_gid_high": np.nan,
                "p_dir": cm["p_dir"], "p_two": cm["p_two"],
                "p_dir_date": cm["p_dir_date"], "p_dir_gid": cm["p_dir_gid"],
                "n_train": cm["n_train"], "log_lift_c": cm["log_lift_c"],
                "mean_p_ind": cm["mean_p_ind"], "mean_p_dep": cm["mean_p_dep"],
                "brier_ind": cm["brier_ind"], "brier_dep": cm["brier_dep"],
                "delta_brier": cm["delta_brier"], "delta_brier_ci_date_low": cm["delta_brier_ci_date"][0],
                "delta_brier_ci_date_high": cm["delta_brier_ci_date"][1],
                "delta_brier_ci_gid_low": cm["delta_brier_ci_gid"][0],
                "delta_brier_ci_gid_high": cm["delta_brier_ci_gid"][1],
                "delta_logloss": cm["delta_logloss"],
                "ece_ind": cm["ece_ind"], "ece_dep": cm["ece_dep"],
                "calib_intercept_ind": cm["calib_intercept_ind"], "calib_slope_ind": cm["calib_slope_ind"],
                "calib_intercept_dep": cm["calib_intercept_dep"], "calib_slope_dep": cm["calib_slope_dep"],
            })
    log(f"ledger rows before adjustment: {len(ledger)}")

    # ---- Multiple testing adjustment ----
    led = pd.DataFrame(ledger)
    led["q_bh_dir"] = bh_adjust(led["p_dir"].to_numpy(float))
    led["q_holm_dir"] = holm_adjust(led["p_dir"].to_numpy(float))
    lift_mask = led["type"] == "lift"
    led["q_bh_two"] = np.nan
    led["q_holm_two"] = np.nan
    led.loc[lift_mask, "q_bh_two"] = bh_adjust(led.loc[lift_mask, "p_two"].to_numpy(float))
    led.loc[lift_mask, "q_holm_two"] = holm_adjust(led.loc[lift_mask, "p_two"].to_numpy(float))
    led.insert(0, "variant_id", [f"V{i+1:03d}" for i in range(len(led))])

    n_lift = int((led["type"] == "lift").sum())
    n_cal = int((led["type"] == "calibration").sum())
    mt = {
        "family_size": int(len(led)),
        "lift_tests": n_lift,
        "calibration_model_tests": n_cal,
        "bh_q_le_0_05": int((led["q_bh_dir"] <= 0.05).sum()),
        "holm_q_le_0_05": int((led["q_holm_dir"] <= 0.05).sum()),
        "min_bh_q": float(led["q_bh_dir"].min()),
        "min_holm_q": float(led["q_holm_dir"].min()),
        "min_p_dir": float(led["p_dir"].min()),
        "two_sided_family_size": n_lift,
        "bh_two_q_le_0_05": int((led.loc[lift_mask, "q_bh_two"] <= 0.05).sum()),
        "holm_two_q_le_0_05": int((led.loc[lift_mask, "q_holm_two"] <= 0.05).sum()),
        "min_bh_q_two": float(led.loc[lift_mask, "q_bh_two"].min()),
        "min_holm_q_two": float(led.loc[lift_mask, "q_holm_two"].min()),
    }

    # ---- sample sizes / provenance ----
    f3_stats = meta.get("f3_build_stats", {})
    cov = meta.get("f3_coverage", {})
    sample_sizes = {
        "historical_main_pairs": int(len(hist)),
        "historical_dates": int(hist["date"].nunique()),
        "historical_gids": int(hist["gid"].nunique()),
        "historical_near_miss_any": int(hist["near_miss_any"].sum()),
        "historical_near_miss_missed_over": int(hist["near_miss_missed_over"].sum()),
        "historical_near_miss_missed_under": int(hist["near_miss_missed_under"].sum()),
        "f3_main_pairs": int(len(f3)),
        "f3_dates": int(f3["date"].nunique()),
        "f3_gids": int(f3["gid"].nunique()),
        "f3_tickers": int(meta.get("f3_tickers", 0)),
        "f3_near_miss_any": int(f3["near_miss_any"].sum()),
        "f3_near_miss_missed_over": int(f3["near_miss_missed_over"].sum()),
        "f3_near_miss_missed_under": int(f3["near_miss_missed_under"].sum()),
    }
    data_provenance = {
        "historical_pts": "data/projection_cache/nba_points_scored.pkl",
        "historical_tpm": "data/projection_cache/nba_threes_scored.pkl",
        "f3_quote_time_log_glob": "research/model_continuous/quote_time_log/log/*.parquet",
        "f3_results_jsonl": "research/forward_tracker/results.jsonl",
        "f3_box": "research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet",
        "fs_parlay_legs_used": False,
        "translated_main_fair_rows_used": 0,
        "sqlite_opened": False,
        "et_slate_date_conversion": "game_start_utc -> America/New_York date in DuckDB before grouping; box_date checked against ET slate_date",
        "f3_box_date_match_pts": f3_stats.get("f3_box_date_match_pts"),
        "f3_box_date_match_tpm": f3_stats.get("f3_box_date_match_tpm"),
        "f3_outcome_match_pts": f3_stats.get("f3_outcome_match_pts"),
        "f3_outcome_match_tpm": f3_stats.get("f3_outcome_match_tpm"),
        "f3_box_settlement_match": f3_stats.get("f3_box_settlement_match"),
        "reproduction_check_vs_old_panel": meta.get("reproduction_check_vs_old_panel"),
        "historical_market_marginal": "real-vig devig from over_decimal/under_decimal: (1/over)/(1/over+1/under)",
        "f3_market_marginal": "real Kalshi pregame mid_yes (spread<=0.05, asks in [0.05,0.95]); no synthetic ask",
    }
    verdict = {
        "positive_dependence_confirmed": bool(
            all(row["lift"] > 1.0 for f in ("F1", "F2", "F3") for row in main_cells[f] if row["cell"] == "OO")
        ),
        "tradeable_edge_claim": False,
        "reason_no_edge": "Dependence test only; no real same-player combo/RFQ quote panel used, so no ROI or EDGE claim.",
    }
    results = {
        "study": STUDY,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "max_date_used": MAX_DATE,
        "seed": SEED,
        "bootstrap_B": B,
        "data_provenance": data_provenance,
        "f3_global_coverage": cov,
        "fold_audit": fold_audit,
        "sample_sizes": sample_sizes,
        "main_cells": main_cells,
        "near_miss_cells": near_miss_cells,
        "adjacent_rung_cells": adjacent_rung_cells,
        "calibration_summary": calibration_summary,
        "calibration_model_cells": calibration_model_cells,
        "calibration_bins_oo_ind": calibration_bins,
        "multiple_testing": mt,
        "verdict": verdict,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "results.json").write_text(json.dumps(sanitize(results), indent=2))
    led.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
    pd.DataFrame(calibration_summary).to_csv(OUT_DIR / "calibration_summary.csv", index=False)
    pd.DataFrame(calibration_bins).to_csv(OUT_DIR / "calibration_bins_oo_ind.csv", index=False)
    log(f"wrote outputs to {OUT_DIR}")
    log(f"main OO lifts: " + ", ".join(
        f"{f}={next(r['lift'] for r in main_cells[f] if r['cell']=='OO'):.3f}" for f in ("F1", "F2", "F3")
    ))
    log(f"multiple testing summary: {mt}")


if __name__ == "__main__":
    main()
