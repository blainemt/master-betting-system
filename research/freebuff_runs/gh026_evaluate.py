#!/usr/bin/env python3
"""GH-026 evaluation: copula baselines, chronological season walk-forward, B=5000
game/date-clustered bootstrap, joint calibration, exact ceil fees + empirical RFQ
fill/fair haircut distribution, ROI/survival, BH/Holm multiplicity.

Inputs (AGENT37_INPUT_DIR or --in-dir):
  - gh026_preds_combined.parquet   (candidate-level shard output)
  - fbq005_fills.csv               (empirical RFQ fill/fair audit fills)
Outputs (AGENT37_OUTPUT_DIR or --out-dir):
  - gh026_eval_metrics.json
  - gh026_oos_preds.csv            (compact OOS table for frozen_evaluator/blind_recompute)
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, t as tdist, chi2

HERE = Path(__file__).resolve().parent
B_BOOT = 5000
SEED = 20261227
GH_N = 24
GH_X, GH_W = np.polynomial.hermite.hermgauss(GH_N)
GH_X = GH_X * np.sqrt(2.0)
GH_W = GH_W / np.sqrt(np.pi)
T_GH_N = 12
T_V_N = 10
TX, TW = np.polynomial.hermite.hermgauss(T_GH_N)
TX = TX * np.sqrt(2.0)
TW = TW / np.sqrt(np.pi)
V_PROBS = (np.arange(T_V_N) + 0.5) / T_V_N
V_NODES = chi2.ppf(V_PROBS, df=5.0)
V_W = np.full(T_V_N, 1.0 / T_V_N)
RHO_GRID = np.round(np.arange(0.0, 0.71, 0.05), 3)
MODELS = ["PBP_MC", "INDEP", "GAUSS", "T", "ASK_MKT"]
PRIMARY_BASELINES = ["INDEP", "GAUSS", "T", "ASK_MKT"]
SCENARIOS = ["flat_fee_only", "rfq_emp_prefee_fee", "rfq_emp_allin",
             "rfq_064_allin", "rfq_live_stress", "rfq_small_ticket"]
TOL = 1e-12


def log(msg):
    print(f"[GH026 eval] {msg}", flush=True)


def ceil_fee(p, rate=0.07):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def joint_gauss(p_mat, rho, chunk=8000):
    p = np.clip(np.asarray(p_mat, float), 1e-8, 1 - 1e-8)
    n, k = p.shape
    if abs(rho) < 1e-12:
        return np.prod(p, axis=1)
    q = norm.ppf(p)
    a = math.sqrt(max(rho, 0.0))
    b = math.sqrt(max(1.0 - rho, 1e-12))
    out = np.empty(n, dtype=float)
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        z = (q[s:e, None, :] - a * GH_X[None, :, None]) / b
        vals = norm.cdf(z).prod(axis=2)
        out[s:e] = vals @ GH_W
    return np.clip(out, 0.0, 1.0)


def joint_t(p_mat, rho, nu=5.0, chunk=3000):
    p = np.clip(np.asarray(p_mat, float), 1e-8, 1 - 1e-8)
    n, k = p.shape
    if abs(rho) < 1e-12:
        return np.prod(p, axis=1)
    tq = tdist.ppf(p, df=nu)
    a = math.sqrt(max(rho, 0.0))
    b = math.sqrt(max(1.0 - rho, 1e-12))
    out = np.zeros(n, dtype=float)
    for vq, vw in zip(V_NODES, V_W):
        scale = math.sqrt(float(vq) / nu)
        jv = np.empty(n, dtype=float)
        for s in range(0, n, chunk):
            e = min(n, s + chunk)
            z = (tq[s:e, None, :] * scale - a * TX[None, :, None]) / b
            jv[s:e] = norm.cdf(z).prod(axis=2) @ TW
        out += vw * jv
    return np.clip(out, 0.0, 1.0)


def row_p_matrix(df):
    p = np.full((len(df), 4), np.nan, dtype=float)
    for j in range(4):
        c = f"fair_{j}"
        if c in df:
            p[:, j] = df[c].to_numpy(float)
    return p


def fit_rho_cells(train_df):
    """Fit nonnegative equicorrelated Gaussian copula rho by training NLL.

    Hierarchical: cell (k, same_team) if n>=300, else k if n>=500, else global.
    """
    train_df = train_df.reset_index(drop=True)
    y_all = train_df["y"].to_numpy(float)
    k_all = train_df["k"].to_numpy(int)
    st_all = train_df["same_team"].to_numpy(int)
    p_all = row_p_matrix(train_df)
    def jg_k(pm, kk, rho):
        out = np.empty(len(pm), dtype=float)
        for k in (2, 3, 4):
            m = kk == k
            if m.any():
                out[m] = joint_gauss(pm[m, :k], rho)
        return out
    # global
    global_grid = []
    for rho in RHO_GRID:
        j = jg_k(p_all, k_all, rho)
        jc = np.clip(j, 1e-6, 1 - 1e-6)
        nll = -np.mean(y_all * np.log(jc) + (1 - y_all) * np.log(1 - jc))
        global_grid.append(float(nll))
    global_rho = float(RHO_GRID[int(np.argmin(global_grid))])
    res = {"global": global_rho, "by_k": {}, "by_cell": {}, "nll_global": global_grid}
    k_rho = {}
    for k in (2, 3, 4):
        m = (k_all == k)
        if m.sum() < 100:
            k_rho[k] = global_rho
            continue
        grid = []
        p = p_all[m, :k]
        y = y_all[m]
        for rho in RHO_GRID:
            j = joint_gauss(p, rho)
            jc = np.clip(j, 1e-6, 1 - 1e-6)
            grid.append(float(-np.mean(y * np.log(jc) + (1 - y) * np.log(1 - jc))))
        if float(m.sum()) >= 500:
            k_rho[k] = float(RHO_GRID[int(np.argmin(grid))])
        else:
            k_rho[k] = global_rho
        res["by_k"][str(k)] = {"n": int(m.sum()), "rho": k_rho[k], "nll": grid}
    cell_rho = {}
    for k in (2, 3, 4):
        for st in (0, 1):
            m = (k_all == k) & (st_all == st)
            n = int(m.sum())
            if n >= 300:
                p = p_all[m, :k]
                y = y_all[m]
                grid = []
                for rho in RHO_GRID:
                    j = joint_gauss(p, rho)
                    jc = np.clip(j, 1e-6, 1 - 1e-6)
                    grid.append(float(-np.mean(y * np.log(jc) + (1 - y) * np.log(1 - jc))))
                r = float(RHO_GRID[int(np.argmin(grid))])
                cell_rho[(k, st)] = r
                res["by_cell"][f"k{k}_st{st}"] = {"n": n, "rho": r, "nll": grid}
            else:
                cell_rho[(k, st)] = k_rho[k]
                res["by_cell"][f"k{k}_st{st}"] = {"n": n, "rho": k_rho[k], "fallback": "by_k"}
    res["_cell_map"] = cell_rho
    return res


def predict_copula(df, cell_rho):
    out = np.empty(len(df), dtype=float)
    gout = np.empty(len(df), dtype=float)
    k_all = df["k"].to_numpy(int)
    st_all = df["same_team"].to_numpy(int)
    p_all = row_p_matrix(df)
    for k in (2, 3, 4):
        for st in (0, 1):
            m = (k_all == k) & (st_all == st)
            if not m.any():
                continue
            rho = cell_rho.get((k, st), 0.0)
            p = p_all[m, :k]
            gout[m] = joint_gauss(p, rho)
            out[m] = joint_t(p, rho)
    return gout, out


def model_columns(df):
    out = {
        "PBP_MC": np.clip(df["J_mc"].to_numpy(float), 1e-6, 1 - 1e-6),
        "INDEP": np.clip(df["fair_prod"].to_numpy(float), 1e-6, 1 - 1e-6),
        "GAUSS": np.clip(df["J_gauss"].to_numpy(float), 1e-6, 1 - 1e-6),
        "T": np.clip(df["J_t"].to_numpy(float), 1e-6, 1 - 1e-6),
        "ASK_MKT": np.clip(df["ask_prod"].to_numpy(float), 1e-6, 1 - 1e-6),
    }
    return out


def metric_arrays(y, p):
    pc = np.clip(p, 1e-6, 1 - 1e-6)
    brier = (pc - y) ** 2
    ll = -(y * np.log(pc) + (1 - y) * np.log(1 - pc))
    calib = pc - y
    return brier, ll, calib


def cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def boot_mean_matrix(values, clusters, B=B_BOOT, seed=0):
    """values: (n, M); cluster bootstrap mean CIs and draws."""
    values = np.asarray(values, float)
    n, M = values.shape
    codes, C = cluster_codes(clusters)
    if C < 2:
        point = values.mean(axis=0)
        nan = np.full(M, np.nan)
        return point, np.stack([nan, nan], axis=1), None
    S = np.empty((C, M), dtype=float)
    for j in range(M):
        S[:, j] = np.bincount(codes, weights=values[:, j], minlength=C)
    n_c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)
    denom = np.maximum(counts @ n_c, 1e-12)
    draws = (counts @ S) / denom[:, None]
    point = values.mean(axis=0)
    lo = np.percentile(draws, 2.5, axis=0)
    hi = np.percentile(draws, 97.5, axis=0)
    return point, np.stack([lo, hi], axis=1), draws


def boot_ratio_matrix(profits, costs, clusters, B=B_BOOT, seed=0):
    profits = np.asarray(profits, float)
    costs = np.asarray(costs, float)
    n, R = profits.shape
    codes, C = cluster_codes(clusters)
    if C < 2:
        p_sum = profits.sum(axis=0)
        c_sum = costs.sum(axis=0)
        roi = np.where(c_sum > 0, p_sum / np.maximum(c_sum, 1e-12), np.nan)
        nan = np.full(R, np.nan)
        return roi, np.stack([nan, nan], axis=1), None
    Sp = np.empty((C, R), dtype=float)
    Sc = np.empty((C, R), dtype=float)
    for j in range(R):
        Sp[:, j] = np.bincount(codes, weights=profits[:, j], minlength=C)
        Sc[:, j] = np.bincount(codes, weights=costs[:, j], minlength=C)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)
    bp = counts @ Sp
    bc = counts @ Sc
    draws = np.where(bc > 0, bp / np.maximum(bc, 1e-12), np.nan)
    p_sum = profits.sum(axis=0)
    c_sum = costs.sum(axis=0)
    point = np.where(c_sum > 0, p_sum / np.maximum(c_sum, 1e-12), np.nan)
    lo = np.nanpercentile(draws, 2.5, axis=0)
    hi = np.nanpercentile(draws, 97.5, axis=0)
    return point, np.stack([lo, hi], axis=1), draws


def diff_test(diff, fold, model, baseline, metric, gid, date, seed=0):
    diff = np.asarray(diff, float)
    point = float(np.mean(diff))
    out = {"fold": fold, "model": model, "baseline": baseline, "metric": metric,
           "n": int(len(diff)), "point_diff": point}
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 23)]:
        rng = np.random.default_rng(sd)
        codes, C = cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        S = np.bincount(codes, weights=diff, minlength=C)
        n_c = np.bincount(codes, minlength=C).astype(float)
        counts = rng.multinomial(C, np.full(C, 1.0 / C), size=B_BOOT).astype(np.float64)
        denom = np.maximum(counts @ n_c, 1e-12)
        draws = (counts @ S) / denom
        out[f"ci_{tag}"] = [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]
        out[f"p_{tag}"] = float((np.sum(draws >= 0.0) + 1.0) / (B_BOOT + 1.0))
    ps = [out.get("p_gid"), out.get("p_date")]
    ps = [p for p in ps if p is not None]
    out["p_composite"] = float(max(ps)) if ps else None
    return out


def bh_holm(tests, pkey="p_composite"):
    m = len(tests)
    if m == 0:
        return
    pv = np.array([t.get(pkey) if t.get(pkey) is not None else 1.0 for t in tests], float)
    order = np.argsort(pv)
    q_bh = np.empty(m)
    run = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = pv[i] * m / (rank + 1)
        run = min(run, val)
        q_bh[i] = min(1.0, run)
    q_holm = np.empty(m)
    run = 0.0
    for rank in range(m):
        i = order[rank]
        val = pv[i] * (m - rank)
        run = max(run, val)
        q_holm[i] = min(1.0, run)
    for i, t in enumerate(tests):
        t["bh_q"] = float(q_bh[i])
        t["holm_q"] = float(q_holm[i])


def ece_and_calib_table(y, p, model, n_bins=10):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    # quantile bins
    edges = np.quantile(p, np.linspace(0, 1, n_bins + 1))
    edges = np.unique(edges)
    if len(edges) < 3:
        edges = np.linspace(0, 1, n_bins + 1)
    bin_idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(edges) - 2)
    rows = []
    ece = 0.0
    for b in range(len(edges) - 1):
        m = bin_idx == b
        if not m.any():
            continue
        mp = float(p[m].mean())
        hr = float(y[m].mean())
        gap = mp - hr
        ece += (m.sum() / len(p)) * abs(gap)
        rows.append({"bin": b, "n": int(m.sum()), "mean_pred": mp, "hit_rate": hr,
                     "gap": gap, "p_lo": float(edges[b]), "p_hi": float(edges[b + 1])})
    return {"model": model, "n_bins_nonempty": len(rows), "ece": float(ece), "bins": rows}


def roi_costs(ask_prod, fills):
    """Return scenario cost matrix (n, n_h) and summary metadata.

    Scenarios:
      flat_fee_only: posted product ask + exact ceil fee
      rfq_emp_prefee_fee: empirical prefee fill/fair quantile grid + exact fee
      rfq_emp_allin: empirical all-in fill/fair quantile grid (already includes fee)
      rfq_064_allin: deterministic all-in H=0.64 (headline RFQ haircut)
      rfq_live_stress: severe live-game stress H_pre=q10 empirical + exact fee
      rfq_small_ticket: 4-10 leg empirical prefee median + exact fee
    """
    ask = np.clip(np.asarray(ask_prod, float), 1e-6, 0.999)
    h_pre = np.clip(fills["fill_fair_prefee"].astype(float).to_numpy(), 0.01, 2.0)
    h_all = np.clip(fills["fill_fair"].astype(float).to_numpy(), 0.01, 2.0)
    q_probs = (np.arange(25) + 0.5) / 25.0
    h_pre_q = np.quantile(h_pre, q_probs)
    h_all_q = np.quantile(h_all, q_probs)
    h_pre_med = float(np.median(h_pre))
    h_all_med = float(np.median(h_all))
    h_pre_q10 = float(np.quantile(h_pre, 0.10))
    # 4-10 leg empirical prefee median from fbq005 fills
    small = fills[(fills["n_legs"] > 2) & (fills["n_legs"] <= 10)]["fill_fair_prefee"]
    h_small = float(small.median()) if len(small) else float(np.quantile(h_pre, 0.75))
    meta = {
        "n_fills": int(len(fills)),
        "prefee_quantiles": {str(k): float(np.quantile(h_pre, k)) for k in
                             [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95]},
        "allin_quantiles": {str(k): float(np.quantile(h_all, k)) for k in
                            [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95]},
        "headline_064": 0.64,
        "emp_prefee_median": h_pre_med,
        "emp_allin_median": h_all_med,
        "live_stress_h_pre_q10": h_pre_q10,
        "small_ticket_h_pre_median_n4_10": h_small,
        "n_small_ticket_fills": int(len(small)),
        "fee_formula": "ceil(0.07*p*(1-p)*100)/100 per 1-contract ticket",
    }
    out = {}
    def add(name, hvec, prefee=True, h_single=None):
        if h_single is not None:
            price = ask / h_single
            cost = price + ceil_fee(price) if prefee else ask / h_single
            out[name] = cost[:, None]
            out[name + "__meta"] = {"h_single": float(h_single), "prefee_fee": bool(prefee),
                                    "median_cost": float(np.median(cost))}
            return
        price = ask[:, None] / hvec[None, :]
        cost = price + ceil_fee(price) if prefee else price
        out[name] = cost
        out[name + "__meta"] = {"h_median": float(np.median(hvec)),
                                "h_p10": float(np.quantile(hvec, 0.10)),
                                "prefee_fee": bool(prefee),
                                "median_cost_mean": float(np.median(cost.mean(axis=1)))}
    add("flat_fee_only", None, prefee=True, h_single=1.0)
    add("rfq_emp_prefee_fee", h_pre_q, prefee=True, h_single=None)
    add("rfq_emp_allin", h_all_q, prefee=False, h_single=None)
    add("rfq_064_allin", None, prefee=False, h_single=0.64)
    add("rfq_live_stress", None, prefee=True, h_single=h_pre_q10)
    add("rfq_small_ticket", None, prefee=True, h_single=h_small)
    return out, meta


def fold_evaluation(df, fold_name, gid_col="gid", date_col="date", seed_base=1000, fills=None):
    y = df["y"].to_numpy(float)
    gid = df[gid_col].astype(str).to_numpy()
    date = df[date_col].astype(str).to_numpy()
    preds = model_columns(df)
    n = len(df)
    out = {"fold": fold_name, "n": int(n), "games": int(pd.Series(gid).nunique()),
           "dates": int(pd.Series(date).nunique()), "hit_rate": float(y.mean()),
           "models": {}, "tests": {}, "calibration": {}, "roi": {}, "survival": {}}
    # model metric arrays
    metrics_mat = []
    metric_names = []
    for m in MODELS:
        brier, ll, calib = metric_arrays(y, preds[m])
        metrics_mat.extend([brier, ll, preds[m], calib])
        metric_names.extend([f"{m}|brier", f"{m}|ll", f"{m}|pred", f"{m}|calib"])
    metrics_mat.append(y)
    metric_names.append("hit")
    V = np.column_stack(metrics_mat)
    point, ci_g, draws_g = boot_mean_matrix(V, gid, B_BOOT, seed_base + 1)
    _, ci_d, draws_d = boot_mean_matrix(V, date, B_BOOT, seed_base + 2)
    idx = {name: i for i, name in enumerate(metric_names)}
    for m in MODELS:
        out["models"][m] = {
            "brier": {"point": float(point[idx[f"{m}|brier"]]),
                      "ci_gid": [float(ci_g[idx[f"{m}|brier"], 0]), float(ci_g[idx[f"{m}|brier"], 1])],
                      "ci_date": [float(ci_d[idx[f"{m}|brier"], 0]), float(ci_d[idx[f"{m}|brier"], 1])]},
            "logloss": {"point": float(point[idx[f"{m}|ll"]]),
                        "ci_gid": [float(ci_g[idx[f"{m}|ll"], 0]), float(ci_g[idx[f"{m}|ll"], 1])],
                        "ci_date": [float(ci_d[idx[f"{m}|ll"], 0]), float(ci_d[idx[f"{m}|ll"], 1])]},
            "mean_pred": float(point[idx[f"{m}|pred"]]),
            "calib_gap": {"point": float(point[idx[f"{m}|calib"]]),
                          "ci_gid": [float(ci_g[idx[f"{m}|calib"], 0]), float(ci_g[idx[f"{m}|calib"], 1])],
                          "ci_date": [float(ci_d[idx[f"{m}|calib"], 0]), float(ci_d[idx[f"{m}|calib"], 1])]},
        }
    out["hit_rate_ci"] = {
        "ci_gid": [float(ci_g[idx["hit"], 0]), float(ci_g[idx["hit"], 1])],
        "ci_date": [float(ci_d[idx["hit"], 0]), float(ci_d[idx["hit"], 1])],
    }
    # calibration / ECE
    for m in MODELS:
        out["calibration"][m] = ece_and_calib_table(y, preds[m], m)
    out["calibration"]["INDEP_table"] = out["calibration"]["INDEP"].pop("bins")
    out["calibration"]["PBP_MC_table"] = out["calibration"]["PBP_MC"].pop("bins")
    # pairwise tests
    tests = []
    def add_tests(model_name, baseline_name, subset_mask=None, tag=""):
        if subset_mask is None:
            ym = y
            gm = gid
            dm = date
        else:
            ym = y[subset_mask]
            gm = gid[subset_mask]
            dm = date[subset_mask]
        if len(ym) < 20:
            return
        b_m, l_m, _ = metric_arrays(ym, preds[model_name][subset_mask] if subset_mask is not None else preds[model_name])
        b_b, l_b, _ = metric_arrays(ym, preds[baseline_name][subset_mask] if subset_mask is not None else preds[baseline_name])
        for metric_name, d_m, d_b in [("brier", b_m, b_b), ("logloss", l_m, l_b)]:
            t = diff_test(d_m - d_b, fold_name + (f"|{tag}" if tag else ""), model_name,
                          baseline_name, metric_name, gm, dm, seed=seed_base + 7)
            tests.append(t)
    for bname in PRIMARY_BASELINES:
        add_tests("PBP_MC", bname)
    out["tests"]["primary"] = tests
    # copula vs indep
    ctests = []
    for m in ["GAUSS", "T"]:
        if len(y) < 20:
            continue
        b_m, l_m, _ = metric_arrays(y, preds[m])
        b_b, l_b, _ = metric_arrays(y, preds["INDEP"])
        for metric_name, d_m, d_b in [("brier", b_m, b_b), ("logloss", l_m, l_b)]:
            ctests.append(diff_test(d_m - d_b, fold_name, m, "INDEP", metric_name, gid, date,
                                    seed=seed_base + 9))
    out["tests"]["copula_vs_indep"] = ctests
    # ROI + survival per scenario
    costs, cmeta = roi_costs(df["ask_prod"].to_numpy(float), fills)
    out["roi"]["cost_meta"] = cmeta
    roi_profit_cols, roi_cost_cols, roi_names = [], [], []
    surv_cols, surv_names = [], []
    sel_profit_cols, sel_cost_cols, sel_names = [], [], []
    # unconditional ROI arrays
    for sc in SCENARIOS:
        C = costs[sc]
        C_mean = C.mean(axis=1)
        P_mean = y - C_mean
        roi_profit_cols.append(P_mean)
        roi_cost_cols.append(C_mean)
        roi_names.append((sc, "unconditional"))
        out["roi"].setdefault(sc, {})
        # survival per model under scenario
        for m in MODELS:
            p = preds[m]
            p_clip = np.clip(p, 1e-6, 1 - 1e-6)
            if C.shape[1] == 1:
                surv = (p_clip[:, None] > C).mean(axis=1)
            else:
                surv = (p_clip[:, None] > C).mean(axis=1)
            surv_cols.append(surv)
            surv_names.append((sc, m))
            # edge-selected arm
            mask = p_clip > C_mean
            nsel = int(mask.sum())
            if nsel > 0:
                sel_profit_cols.append(P_mean * mask)
                sel_cost_cols.append(C_mean * mask)
                sel_names.append((sc, m))
                out["roi"][sc].setdefault("selected", {})[m] = {
                    "n_selected": nsel,
                    "mean_cost_selected": float(C_mean[mask].mean()),
                }
            else:
                out["roi"][sc].setdefault("selected", {})[m] = {"n_selected": 0}
    # bootstrap unconditional ROI
    R = len(roi_names)
    Pm = np.column_stack(roi_profit_cols) if R else np.zeros((n, 0))
    Cm = np.column_stack(roi_cost_cols) if R else np.zeros((n, 0))
    r_point, r_cig, r_drawg = boot_ratio_matrix(Pm, Cm, gid, B_BOOT, seed_base + 31)
    _, r_cid, r_drawd = boot_ratio_matrix(Pm, Cm, date, B_BOOT, seed_base + 32)
    roi_tests = []
    for j, (sc, arm) in enumerate(roi_names):
        pg = float((np.sum(r_drawg[:, j] <= 0.0) + 1.0) / (B_BOOT + 1.0)) if r_drawg is not None else None
        pd_ = float((np.sum(r_drawd[:, j] <= 0.0) + 1.0) / (B_BOOT + 1.0)) if r_drawd is not None else None
        rec = {"scenario": sc, "arm": arm, "n": int(n),
               "roi": float(r_point[j]),
               "ci_gid": [float(r_cig[j, 0]), float(r_cig[j, 1])],
               "ci_date": [float(r_cid[j, 0]), float(r_cid[j, 1])],
               "p_gid": pg, "p_date": pd_,
               "p_composite": float(max([p for p in [pg, pd_] if p is not None])) if (pg is not None or pd_ is not None) else None}
        out["roi"][sc]["unconditional"] = rec
        roi_tests.append(rec)
    out["tests"]["roi_unconditional"] = roi_tests
    # selected arms ROI (only if any selected)
    sel_dict = {}
    if sel_profit_cols:
        SP = np.column_stack(sel_profit_cols)
        SC = np.column_stack(sel_cost_cols)
        sp, scig, sdrawg = boot_ratio_matrix(SP, SC, gid, B_BOOT, seed_base + 41)
        _, scid, sdrawd = boot_ratio_matrix(SP, SC, date, B_BOOT, seed_base + 42)
        for j, (sc, m) in enumerate(sel_names):
            nsel = out["roi"][sc]["selected"][m]["n_selected"]
            pg = float((np.sum(sdrawg[:, j] <= 0.0) + 1.0) / (B_BOOT + 1.0)) if sdrawg is not None else None
            pd_ = float((np.sum(sdrawd[:, j] <= 0.0) + 1.0) / (B_BOOT + 1.0)) if sdrawd is not None else None
            rec = {"scenario": sc, "model": m, "n_selected": int(nsel),
                   "roi": float(sp[j]),
                   "ci_gid": [float(scig[j, 0]), float(scig[j, 1])],
                   "ci_date": [float(scid[j, 0]), float(scid[j, 1])],
                   "p_gid": pg, "p_date": pd_,
                   "p_composite": float(max([p for p in [pg, pd_] if p is not None])) if (pg is not None or pd_ is not None) else None}
            out["roi"][sc]["selected"][m].update(rec)
            sel_dict[f"{sc}|{m}"] = rec
    out["tests"]["roi_selected"] = list(sel_dict.values())
    # survival means + CIs
    if surv_cols:
        SV = np.column_stack(surv_cols)
        s_point, s_cig, _ = boot_mean_matrix(SV, gid, B_BOOT, seed_base + 51)
        _, s_cid, _ = boot_mean_matrix(SV, date, B_BOOT, seed_base + 52)
        for j, (sc, m) in enumerate(surv_names):
            out["survival"].setdefault(sc, {})[m] = {
                "mean_survival": float(s_point[j]),
                "ci_gid": [float(s_cig[j, 0]), float(s_cig[j, 1])],
                "ci_date": [float(s_cid[j, 0]), float(s_cid[j, 1])],
            }
    out["_preds"] = preds
    return out


def subgroup_eval(df, fold_name, group_col, groups, seed_base):
    out = {}
    y_all = df["y"].to_numpy(float)
    preds = model_columns(df)
    for gval in groups:
        m = df[group_col].to_numpy() == gval
        if m.sum() < 20:
            continue
        y = y_all[m]
        gid = df.loc[m, "gid"].astype(str).to_numpy()
        date = df.loc[m, "date"].astype(str).to_numpy()
        rec = {"n": int(m.sum()), "hit_rate": float(y.mean()),
               "games": int(pd.Series(gid).nunique()), "models": {}, "tests": []}
        for mod in MODELS:
            b, l, c = metric_arrays(y, preds[mod][m])
            rec["models"][mod] = {"brier": float(b.mean()), "logloss": float(l.mean()),
                                  "mean_pred": float(preds[mod][m].mean()),
                                  "calib_gap": float(c.mean())}
        for bname in PRIMARY_BASELINES:
            b_m, l_m, _ = metric_arrays(y, preds["PBP_MC"][m])
            b_b, l_b, _ = metric_arrays(y, preds[bname][m])
            for metric_name, d_m, d_b in [("brier", b_m, b_b), ("logloss", l_m, l_b)]:
                t = diff_test(d_m - d_b, fold_name, "PBP_MC", bname, metric_name,
                              gid, date, seed=seed_base + 7)
                t["group"] = str(gval)
                rec["tests"].append(t)
        out[str(gval)] = rec
    return out


def main():
    global B_BOOT
    ap = argparse.ArgumentParser()
    ap.add_argument("--in-dir", default=os.environ.get("AGENT37_INPUT_DIR", str(HERE / "gh026_work" / "reduce_inputs")))
    ap.add_argument("--out-dir", default=os.environ.get("AGENT37_OUTPUT_DIR", str(HERE / "gh026_work" / "reduce_output")))
    ap.add_argument("--B", type=int, default=B_BOOT)
    args = ap.parse_args()
    B_BOOT = int(args.B)
    T0 = time.time()
    in_dir = Path(args.in_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    def find_input(name):
        p = in_dir / name
        if p.exists():
            return p
        hits = sorted(in_dir.rglob(name))
        if not hits:
            raise FileNotFoundError(f"{name} not found under {in_dir}")
        return hits[0]
    df = pd.read_parquet(find_input("gh026_preds_combined.parquet"))
    fills = pd.read_csv(find_input("fbq005_fills.csv"))
    df["gid"] = df["gid"].astype(str)
    df["date"] = df["date"].astype(str)
    df["year"] = df["season_num"].astype(int)
    log(f"loaded preds {df.shape} from {in_dir}; fills {fills.shape}")
    # fit copula rho per fold, predict test rows
    folds = {
        "F1": {"train_years": [2023], "test_years": [2024]},
        "F2": {"train_years": [2023, 2024], "test_years": [2025]},
    }
    df["J_gauss"] = np.nan
    df["J_t"] = np.nan
    copula_meta = {}
    for fname, fdef in folds.items():
        tr = df[df["year"].isin(fdef["train_years"])].reset_index(drop=True)
        te_mask = df["year"].isin(fdef["test_years"])
        fit = fit_rho_cells(tr)
        cell_map = fit.pop("_cell_map")
        te = df.loc[te_mask]
        g, t = predict_copula(te, cell_map)
        df.loc[te_mask, "J_gauss"] = g
        df.loc[te_mask, "J_t"] = t
        fit["train_n"] = int(len(tr))
        fit["test_n"] = int(te_mask.sum())
        copula_meta[fname] = fit
        log(f"{fname}: train={len(tr)} test={int(te_mask.sum())} global_rho={fit['global']} by_k={fit['by_k']}")
    # fold subsets
    f_frames = {
        "F1": df[(df["year"] == 2024) & df["J_mc"].notna() & df["J_gauss"].notna()].copy(),
        "F2": df[(df["year"] == 2025) & df["J_mc"].notna() & df["J_gauss"].notna()].copy(),
    }
    pooled = pd.concat([f_frames["F1"], f_frames["F2"]], ignore_index=True)
    # run folded evaluations
    evals = {}
    for i, (fname, fdf) in enumerate([("F1", f_frames["F1"]), ("F2", f_frames["F2"]), ("POOLED", pooled)]):
        fdf = fdf.copy()
        ev = fold_evaluation(fdf, fname, seed_base=2000 + i * 100, fills=fills)
        pop = ev.pop("_preds")
        evals[fname] = ev
        log(f"{fname} evaluated n={ev['n']} Brier PBP={ev['models']['PBP_MC']['brier']['point']:.5f} "
            f"INDEP={ev['models']['INDEP']['brier']['point']:.5f} "
            f"GAUSS={ev['models']['GAUSS']['brier']['point']:.5f} "
            f"ROI_prefee_fee={ev['roi']['rfq_emp_prefee_fee']['unconditional']['roi']:.4f}")
    # descriptive 2023 (not OOS)
    desc = df[(df["year"] == 2023) & df["J_mc"].notna()].copy()
    desc_stats = None
    if len(desc) > 50:
        desc_stats = {
            "n": int(len(desc)), "games": int(desc["gid"].nunique()),
            "hit_rate": float(desc["y"].mean()),
            "mean_fair_prod": float(desc["fair_prod"].mean()),
            "mean_J_mc": float(desc["J_mc"].mean()),
            "note": "2023-24 initial season used for F1 copula fitting; not counted as OOS.",
        }
    # subgroup evaluations on pooled OOS
    by_k = subgroup_eval(pooled, "POOLED", "k", [2, 3, 4], seed_base=5000)
    by_structure = subgroup_eval(pooled, "POOLED", "same_team", [0, 1], seed_base=5100)
    # multiplicity across families
    primary_tests = []
    for fname in ["F1", "F2", "POOLED"]:
        primary_tests.extend(evals[fname]["tests"]["primary"])
    bh_holm(primary_tests, "p_composite")
    copula_tests = []
    for fname in ["F1", "F2", "POOLED"]:
        copula_tests.extend(evals[fname]["tests"]["copula_vs_indep"])
    bh_holm(copula_tests, "p_composite")
    by_k_tests = []
    for gval, rec in by_k.items():
        by_k_tests.extend(rec["tests"])
    bh_holm(by_k_tests, "p_composite")
    by_st_tests = []
    for gval, rec in by_structure.items():
        by_st_tests.extend(rec["tests"])
    bh_holm(by_st_tests, "p_composite")
    roi_tests = []
    for fname in ["F1", "F2", "POOLED"]:
        roi_tests.extend(evals[fname]["tests"]["roi_unconditional"])
    bh_holm(roi_tests, "p_composite")
    roi_sel_tests = []
    for fname in ["F1", "F2", "POOLED"]:
        roi_sel_tests.extend(evals[fname]["tests"]["roi_selected"])
    if roi_sel_tests:
        bh_holm(roi_sel_tests, "p_composite")
    # attach adjusted q back to eval records
    for t in primary_tests:
        # already same dict references
        pass
    # primary success flags
    def sig_improve(t):
        return (t.get("point_diff") is not None and t["point_diff"] < 0 and
                t.get("ci_gid", [None, None])[1] is not None and t["ci_gid"][1] < 0 and
                t.get("ci_date", [None, None])[1] is not None and t["ci_date"][1] < 0)
    PROPER_BASELINES = {"INDEP", "GAUSS", "T"}
    pbp_sig_proper = sum(1 for t in primary_tests if t["baseline"] in PROPER_BASELINES and sig_improve(t) and t.get("bh_q", 1) <= 0.05 and t.get("holm_q", 1) <= 0.05)
    pbp_sig_ask = sum(1 for t in primary_tests if t["baseline"] == "ASK_MKT" and sig_improve(t) and t.get("bh_q", 1) <= 0.05 and t.get("holm_q", 1) <= 0.05)
    pbp_brier_indep = [t for t in primary_tests if t["model"] == "PBP_MC" and t["baseline"] == "INDEP" and t["metric"] == "brier" and t["fold"] == "POOLED"]
    pbp_brier_gauss = [t for t in primary_tests if t["model"] == "PBP_MC" and t["baseline"] == "GAUSS" and t["metric"] == "brier" and t["fold"] == "POOLED"]
    pbp_ll_indep = [t for t in primary_tests if t["model"] == "PBP_MC" and t["baseline"] == "INDEP" and t["metric"] == "logloss" and t["fold"] == "POOLED"]
    roi_pos_sig = sum(1 for t in roi_tests if t.get("roi") is not None and t["roi"] > 0 and
                      t.get("ci_gid", [None, None])[0] is not None and t["ci_gid"][0] > 0 and
                      t.get("ci_date", [None, None])[0] is not None and t["ci_date"][0] > 0 and
                      t.get("bh_q", 1) <= 0.05 and t.get("holm_q", 1) <= 0.05)
    flags = {
        "primary_tests_n": len(primary_tests),
        "proper_baseline_sig_improve_count": int(pbp_sig_proper),
        "ask_only_sig_improve_count": int(pbp_sig_ask),
        "roi_unconditional_positive_sig_count": int(roi_pos_sig),
        "pbp_beats_indep_brier_pooled": pbp_brier_indep[0] if pbp_brier_indep else None,
        "pbp_beats_gauss_brier_pooled": pbp_brier_gauss[0] if pbp_brier_gauss else None,
        "pbp_beats_indep_ll_pooled": pbp_ll_indep[0] if pbp_ll_indep else None,
        "F3_real_ask_NFL_prop_coverage": False,
    }
    # verdict: calibration improvement must beat a fair/copula proper baseline, not only the overpriced ask product
    if pbp_sig_proper > 0 and roi_pos_sig > 0 and flags["F3_real_ask_NFL_prop_coverage"]:
        verdict = "EDGE"
    elif pbp_sig_proper > 0:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    result = {
        "study": "GH-026",
        "title": "PBP-conditioned drive/play Monte Carlo vs copula for same-game NFL parlay joint probabilities",
        "generated_at": pd.Timestamp.utcnow().isoformat(),
        "config": {
            "bootstrap_B": B_BOOT, "seed": SEED, "models": MODELS, "scenarios": SCENARIOS,
            "primary_baselines": PRIMARY_BASELINES, "rho_grid": RHO_GRID.tolist(),
            "student_t_nu": 5.0, "gauss_hermite_nodes": GH_N, "t_nodes": T_GH_N * T_V_N,
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100",
            "ci": "95% percentile bootstrap clustered separately by game (gid) and ET date; B=5000",
            "p_value_convention": "loss diff model-baseline: one-sided H0 diff>=0, p=P_boot(diff>=0); ROI: one-sided H0 ROI<=0, p=P_boot(ROI<=0); p_composite=max(p_gid,p_date); BH/Holm across stated family",
        },
        "data": {
            "preds_rows": int(len(df)), "preds_games": int(df["gid"].nunique()),
            "seasons": {str(k): int(v) for k, v in df["season"].value_counts().sort_index().items()},
            "oos_folds": {k: {"train_years": v["train_years"], "test_years": v["test_years"]} for k, v in folds.items()},
            "descriptive_initial_2023": desc_stats,
            "legs_source": "fs_parlay_scored_nfl.parquet book_contract real-vig rows (ask>fair 100%; translated_main_fair rows=0)",
        },
        "copula_fit": copula_meta,
        "evaluations": evals,
        "subgroups": {"by_k": by_k, "by_structure": by_structure},
        "multiplicity": {
            "primary_tests": primary_tests,
            "copula_vs_indep_tests": copula_tests,
            "by_k_tests": by_k_tests,
            "by_structure_tests": by_st_tests,
            "roi_unconditional_tests": roi_tests,
            "roi_selected_tests": roi_sel_tests,
        },
        "flags": flags,
        "verdict": verdict,
        "verdict_criteria": {
            "EDGE": "PBP_MC beats INDEP/GAUSS/T baselines on joint Brier/log-loss OOS with both cluster CIs excluding 0 and BH/Holm q<=0.05, AND positive net ROI after fees/RFQ haircut with both CIs>0 and q<=0.05, AND full Dec-2026 F3 real-ask NFL prop coverage gate.",
            "DEPLOYABLE_FIX": "PBP_MC improves joint calibration OOS versus INDEP/GAUSS/T with both cluster CIs and BH/Holm q<=0.05, but no tradeable net ROI after fees/RFQ haircut or no F3 real-ask validation.",
            "NO EDGE": "No significant joint calibration improvement over INDEP/GAUSS/T baselines and/or no positive net ROI after fees/RFQ haircut.",
        },
    }
    with open(out_dir / "gh026_eval_metrics.json", "w") as f:
        json.dump(result, f, indent=1, default=str)
    # compact OOS prediction table for frozen_evaluator / blind_recompute
    oos = pooled.copy()
    oos["split"] = np.where(oos["year"] == 2024, "F1_test", "F2_test")
    oos["p_model"] = oos["J_mc"].astype(float)
    oos["p_market"] = oos["ask_prod"].astype(float)
    oos["p_fair"] = oos["fair_prod"].astype(float)
    oos["p_ask"] = oos["ask_prod"].astype(float)
    oos["hit"] = oos["y"].astype(int)
    oos_cols = ["cand_id", "gid", "date", "season", "season_num", "week", "split", "k",
                "same_team", "market_mix", "n_yes", "y", "hit", "p_model", "p_market", "p_fair", "p_ask",
                "J_mc", "J_gauss", "J_t", "fair_prod", "ask_prod",
                "fair_0", "fair_1", "fair_2", "fair_3", "ask_0", "ask_1", "ask_2", "ask_3"]
    oos[oos_cols].to_csv(out_dir / "gh026_oos_preds.csv", index=False)
    log(f"done in {time.time()-T0:.1f}s; verdict={verdict}; out={out_dir}")


if __name__ == "__main__":
    main()
