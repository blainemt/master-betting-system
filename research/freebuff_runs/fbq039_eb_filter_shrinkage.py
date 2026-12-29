#!/usr/bin/env python3
"""FBQ-039: Empirical-Bayes / random-effects shrinkage of filter-cell edges.

Hierarchical model  hit ~ Bernoulli(sigmoid(logit(fair) + beta_cell + u_date + v_game))
with partial pooling of beta_cell, compared against raw cell means on strict
season-by-season walk-forward folds.

Grid (FROZEN before looking at any test season):
    sport x market x side x alt_dist bucket x price band (on fair) x prior-miss bucket

Methods
    A  raw cell edge mean (fallback: global training edge)
    B  normal-normal EB shrinkage, DerSimonian-Laird MoM tau^2, cluster-robust SEs
    C  penalised logistic with date + game random intercepts (Laplace / backfitting IRLS,
       variance components by EM), cell effects with N(mu, tau^2) prior

Writes (all under research/freebuff_runs/):
    fbq039_eb_filter_shrinkage.json
    fbq039_eb_filter_shrinkage_preds.csv        (headline slice, canonical columns)
    fbq039_eb_filter_shrinkage_preds_<variant>.parquet   (per-variant OOS rows)
    fbq039_eb_filter_shrinkage_eval_<variant>.json       (frozen_evaluator output)
    fbq039_eb_filter_shrinkage.md               (report)

Read-only on shared data; never touches a database or live process.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import datetime as dt

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import spearmanr

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402  (frozen harness module, imported read-only)

EPS = 1e-4
SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [("F1", ["2023-24"], "2024-25"),
         ("F2", ["2023-24", "2024-25"], "2025-26")]
KS = (5, 10, 20)
K_TEST = 10
MIN_CELL_TEST = 10
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
NBOOT = 1000
SEED = 20261217
STUDY = "FBQ-039"

LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
FWD_LEGS = os.path.join(HERE, "fs_parlay_forward_legs.parquet")


# ------------------------------------------------------------------------------------------------
# Frozen filter grid
# ------------------------------------------------------------------------------------------------
def alt_bucket_arr(x):
    x = np.asarray(x, dtype=float)
    return np.select([x <= 0, x <= 1, x <= 2, x <= 4], ["0", "1", "2", "3-4"], default="5+")


def price_bucket_arr(p):
    p = np.asarray(p, dtype=float)
    return np.select([p < 0.40, p < 0.55, p < 0.70, p < 0.85],
                     ["p<40", "40-55", "55-70", "70-85"], default="85+")


def pm_bucket_arr(x):
    x = np.asarray(x, dtype=float)
    out = np.full(len(x), "nan", dtype=object)
    m = np.isfinite(x)
    out[m] = np.select([x[m] < 0.10, x[m] < 0.20, x[m] < 0.30], ["<10", "10-20", "20-30"], default="30+")
    return out


MARKET_MAP = {("NBA", "points"): "pts", ("NBA", "rebounds"): "reb",
              ("NBA", "assists"): "ast", ("NBA", "threes"): "tpm",
              ("NCAAB", "game"): "moneyline", ("NCAAB", "moneyline"): "moneyline"}
GRID_COLS = ["sport", "market", "side", "ab", "pb", "pmb"]


def prepare(df):
    df = df.copy()
    df["sport"] = df["sport"].astype(str)
    df["market"] = [MARKET_MAP.get((s, m), m) for s, m in zip(df["sport"], df["market"].astype(str))]
    df["side"] = df["side"].astype(str)
    df["ab"] = alt_bucket_arr(df["alt_dist"])
    df["pb"] = price_bucket_arr(df["fair"])
    df["pmb"] = pm_bucket_arr(df["f_prior_miss"]) if "f_prior_miss" in df.columns else "nan"
    df["base5"] = df["sport"] + "|" + df["market"] + "|" + df["side"] + "|" + df["ab"] + "|" + df["pb"]
    df["cell"] = df["base5"] + "|" + df["pmb"]
    df["x"] = df["hit"].astype(float) - df["fair"].astype(float)
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df = df[~df["date"].isin(EXCLUDE_DATES)].copy()
    ok = np.isfinite(df["fair"]) & (df["fair"] > 0) & (df["fair"] < 1) & df["hit"].notna() & df["x"].notna()
    return df[ok].copy()


def load_legs():
    df = pd.read_parquet(LEGS, columns=["sport", "season", "date", "gid", "market", "side", "alt_dist",
                                       "ask", "fair", "hit", "price_source", "f_prior_miss"])
    return prepare(df)


def load_forward():
    df = pd.read_parquet(FWD_LEGS, columns=["sport", "season", "date", "gid", "market", "side", "alt_dist",
                                           "ask", "fair", "hit", "price_source", "f_p_model"])
    df["f_prior_miss"] = np.nan
    df = prepare(df)
    return df[(df["date"] >= "2026-12-01") & (df["date"] <= "2026-12-16")].copy()


# ------------------------------------------------------------------------------------------------
# Cell statistics
# ------------------------------------------------------------------------------------------------
def cell_stats(sub):
    """Per-cell n, mean edge, iid / game-clustered / date-clustered variances of the mean."""
    g = sub.groupby("cell", sort=False)
    n = g["x"].size()
    sx = g["x"].sum()
    sx2 = g["x"].apply(lambda s: float(np.sum(s.values ** 2)))
    e = sx / n
    var_x = (sx2 - n * e ** 2) / np.maximum(n - 1, 1)
    glob_var = float(np.var(sub["x"].values))
    var_x = np.where(n > 1, np.maximum(var_x, 0.0), glob_var)
    s2_iid = np.maximum(var_x / n, 1e-6)

    def cr(cluster_col):
        gg = sub.groupby(["cell", cluster_col], sort=False)["x"].agg(["size", "sum"])
        gg["dev"] = gg["sum"] - gg["size"] * e.reindex(gg.index.get_level_values(0)).values
        d2 = (gg["dev"] ** 2).groupby(level=0).sum()
        d2 = d2.reindex(n.index).fillna(0.0)
        return np.maximum((d2 / (n.values ** 2)).values, 1e-8)

    s2_game = cr("gid")
    s2_date = cr("date")
    s2_use = np.maximum(s2_game, s2_iid)
    out = pd.DataFrame({"n": n.values, "e": e.values, "var_x": var_x, "s2_iid": s2_iid,
                        "s2_game": s2_game, "s2_date": s2_date, "s2_use": s2_use}, index=n.index)
    return out


def eb_shrink(cs, mu_n):
    """Normal-normal EB with DerSimonian-Laird tau^2 (game-clustered SEs)."""
    e = cs["e"].values
    s2 = cs["s2_use"].values
    n = cs["n"].values
    w = 1.0 / s2
    tau2 = 0.0
    for _ in range(5):
        mu_w = float(np.sum(w * e) / np.sum(w))
        Q = float(np.sum(w * (e - mu_w) ** 2))
        denom = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
        tau2 = max(0.0, (Q - (len(e) - 1)) / denom) if denom > 0 else 0.0
        w = 1.0 / (s2 + tau2)
    shrink = tau2 / (tau2 + s2)
    est = mu_n + shrink * (e - mu_n)
    post_sd = np.sqrt(tau2 * s2 / (tau2 + s2))
    return est, shrink, post_sd, tau2


# ------------------------------------------------------------------------------------------------
# Random-effects logistic (date + game intercepts), Laplace / backfitting IRLS
# ------------------------------------------------------------------------------------------------
def _block_update(codes, w, resid, n_lev, prec):
    A = np.bincount(codes, weights=w, minlength=n_lev)
    S = np.bincount(codes, weights=w * resid, minlength=n_lev)
    return S / (A + prec), A


def fit_re(o, y, cell, date, game, n_outer=5, n_sweeps=15, tol=1e-7, init=None, verbose=False):
    nc, nd, ng = int(cell.max()) + 1, int(date.max()) + 1, int(game.max()) + 1
    if init is None:
        tau2, sd2, sg2, mu, b, u, v = 0.25, 0.10, 0.10, 0.0, np.zeros(nc), np.zeros(nd), np.zeros(ng)
    else:
        tau2, sd2, sg2, mu, b, u, v = init
    prev_pll = -np.inf
    for outer in range(n_outer):
        for _ in range(n_sweeps):
            eta = o + mu + b[cell] + u[date] + v[game]
            p = expit(eta)
            w = np.maximum(p * (1 - p), 1e-8)
            z = eta + (y - p) / w
            # cell block (prior N(0, tau2))
            r = z - o - mu - u[date] - v[game]
            b, A_c = _block_update(cell, w, r, nc, 1.0 / tau2)
            # global intercept (fixed effect)
            eta = o + mu + b[cell] + u[date] + v[game]
            p = expit(eta)
            w = np.maximum(p * (1 - p), 1e-8)
            z = eta + (y - p) / w
            mu += float(np.sum(w * (z - eta)) / max(np.sum(w), 1e-8))
            # date block
            eta = o + mu + b[cell] + u[date] + v[game]
            p = expit(eta)
            w = np.maximum(p * (1 - p), 1e-8)
            z = eta + (y - p) / w
            r = z - o - mu - b[cell] - v[game]
            u, A_d = _block_update(date, w, r, nd, 1.0 / sd2)
            # game block
            eta = o + mu + b[cell] + u[date] + v[game]
            p = expit(eta)
            w = np.maximum(p * (1 - p), 1e-8)
            z = eta + (y - p) / w
            r = z - o - mu - b[cell] - u[date]
            v, A_g = _block_update(game, w, r, ng, 1.0 / sg2)
        # EM variance components (Laplace posterior 2nd moment)
        p = expit(o + mu + b[cell] + u[date] + v[game])
        w = np.maximum(p * (1 - p), 1e-8)
        A_d = np.bincount(date, weights=w, minlength=nd)
        A_g = np.bincount(game, weights=w, minlength=ng)
        A_c = np.bincount(cell, weights=w, minlength=nc)
        sd2 = float(np.mean(u ** 2 + 1.0 / (A_d + 1.0 / sd2)))
        sg2 = float(np.mean(v ** 2 + 1.0 / (A_g + 1.0 / sg2)))
        mc = A_c > 0
        tau2 = float(np.mean(b[mc] ** 2 + 1.0 / (A_c[mc] + 1.0 / tau2)))
        pll = float(np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
                    - 0.5 * (np.sum(b ** 2) / tau2 + np.sum(u ** 2) / sd2 + np.sum(v ** 2) / sg2)
                    - 0.5 * (np.log(tau2) * mc.sum() + np.log(sd2) * nd + np.log(sg2) * ng))
        if verbose:
            print("  outer %d pll %.3f tau2 %.4f sd2 %.4f sg2 %.4f" % (outer, pll, tau2, sd2, sg2))
        if abs(pll - prev_pll) < tol * (1 + abs(pll)):
            prev_pll = pll
            break
        prev_pll = pll
    return {"tau2": tau2, "sd2": sd2, "sg2": sg2, "mu": mu, "b": b, "u": u, "v": v,
            "btotal": mu + b, "pll": prev_pll}


# ------------------------------------------------------------------------------------------------
# Prediction helpers
# ------------------------------------------------------------------------------------------------
def predict_edges(test, cell_map, fallbacks):
    """Per test cell: predicted edge for each method. cell_map: cell -> effects; fallbacks: scalars."""
    g = test.groupby("cell", sort=False)
    n = g.size()
    mean_fair = g["fair"].mean()
    o = logit(np.clip(test["fair"].values, EPS, 1 - EPS))
    out = pd.DataFrame({"n": n.values, "mean_fair": mean_fair.reindex(n.index).values}, index=n.index)
    ef = pd.DataFrame(cell_map)
    out["A"] = ef["A"].reindex(out.index).fillna(fallbacks["A"]).values
    out["B"] = ef["B"].reindex(out.index).fillna(fallbacks["B"]).values
    bt = ef["C"].reindex(out.index).fillna(fallbacks["C"]).values
    o_cell = pd.Series(o, index=test.index).groupby(test["cell"]).mean().reindex(out.index).values
    out["C"] = expit(o_cell + bt) - out["mean_fair"].values
    return out


def p_model_rows(df, method, cell_eff, btotal):
    fair = df["fair"].values
    if method == "C":
        o = logit(np.clip(fair, EPS, 1 - EPS))
        bt = btotal.reindex(df["cell"]).fillna(float(np.mean(btotal))).values
        return expit(o + bt)
    eff = cell_eff.reindex(df["cell"]).fillna(0.0).values
    return np.clip(fair + eff, EPS, 1 - EPS)


def topk_mask(cell_pred, k, min_n=MIN_CELL_TEST):
    c = cell_pred[cell_pred["n"] >= min_n].sort_values("pred", ascending=False)
    return list(c.index[:k])


def roi_fee(y, a):
    y = np.asarray(y, float)
    a = np.asarray(a, float)
    fees = np.asarray(fe.kalshi_fee(np.ones_like(a), a), dtype=float)
    return y - a - fees, a + fees


# ------------------------------------------------------------------------------------------------
# Cluster bootstrap
# ------------------------------------------------------------------------------------------------
def _draw_weights(n_clusters, B, rng):
    """Bayesian/multiplier bootstrap weights, mean 1, keeping every cluster present."""
    return rng.exponential(1.0, size=(n_clusters, B)).astype(np.float32)  # (G, B)


def _cluster_mats(cell_codes, cluster_codes, x):
    C = int(cell_codes.max()) + 1
    G = int(cluster_codes.max()) + 1
    idx = cell_codes.astype(np.int64) * G + cluster_codes.astype(np.int64)
    N = np.bincount(idx, minlength=C * G).reshape(C, G).astype(np.float32)
    S = np.bincount(idx, weights=x, minlength=C * G).reshape(C, G).astype(np.float32)
    return N, S


def boot_cell_metrics(preds, cell_codes, cluster_codes, x, cells_test, B=NBOOT, seed=SEED):
    """Multiplier cluster bootstrap for weighted cell-edge MSE, paired MSE diff vs A, and Spearman."""
    rng = np.random.default_rng(seed)
    N, S = _cluster_mats(cell_codes, cluster_codes, x)
    N, S = N[cells_test], S[cells_test]
    G = N.shape[1]
    W = _draw_weights(G, B, rng)
    NB = N @ W
    SB = S @ W
    out = {"mse": {}, "mse_diff": {}, "rho": {}}
    with np.errstate(invalid="ignore", divide="ignore"):
        real = SB / np.maximum(NB, 1e-12)
        den = NB.sum(axis=0)
        for name, pr in preds.items():
            pr = pr[cells_test]
            out["mse"][name] = np.nansum(NB * (pr[:, None] - real) ** 2, axis=0) / np.maximum(den, 1e-9)
        for name in preds:
            if name != "A":
                out["mse_diff"][name] = out["mse"][name] - out["mse"]["A"]
        for name, pr in preds.items():
            pr = pr[cells_test]
            rhos = np.empty(B)
            for b in range(B):
                ok = NB[:, b] > 0
                if ok.sum() < 3:
                    rhos[b] = np.nan
                    continue
                rr = np.argsort(np.argsort(real[ok, b])).astype(float)
                pp = np.argsort(np.argsort(pr[ok])).astype(float)
                rr -= rr.mean(); pp -= pp.mean()
                sds = math.sqrt(float(np.dot(rr, rr)) * float(np.dot(pp, pp)))
                rhos[b] = float(np.dot(rr, pp) / sds) if sds > 0 else np.nan
            out["rho"][name] = rhos
    return out


def boot_roi(profit, capital, cluster_codes, B=NBOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    G = int(cluster_codes.max()) + 1
    P = np.bincount(cluster_codes, weights=profit, minlength=G)
    C = np.bincount(cluster_codes, weights=capital, minlength=G)
    W = _draw_weights(G, B, rng)  # (G, B)
    num = P @ W
    den = C @ W
    return np.where(den > 0, num / np.maximum(den, 1e-12), np.nan)


def one_sided_p(draws, worse_if, B=NBOOT):
    d = draws[np.isfinite(draws)]
    if len(d) == 0:
        return None
    return float((np.sum(worse_if(d)) + 1) / (len(d) + 1))


def ci95(draws):
    d = draws[np.isfinite(draws)]
    if len(d) == 0:
        return [None, None]
    lo, hi = np.percentile(d, [2.5, 97.5])
    return [float(lo), float(hi)]


def ci95_bc(draws, point):
    """Bias-corrected percentile CI for plug-in statistics (cell-edge MSE / rho): the
    bootstrap replicates re-estimate the realized cell edge, which inflates the plug-in
    criterion; subtract the bootstrap bias so the interval is centred on the estimate."""
    d = draws[np.isfinite(draws)]
    if len(d) == 0 or point is None:
        return [None, None]
    lo, hi = np.percentile(d, [2.5, 97.5])
    bias = float(np.mean(d)) - point
    return [float(lo - bias), float(hi - bias)]


# ------------------------------------------------------------------------------------------------
# Multiplicity
# ------------------------------------------------------------------------------------------------
def bh(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = min(1.0, prev)
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        prev = max(prev, min(1.0, (m - rank + 1) * p[i]))
        adj[i] = prev
    return adj


# ------------------------------------------------------------------------------------------------
# One fold
# ------------------------------------------------------------------------------------------------
def run_fold(legs, fold, train_seasons, test_season):
    tr = legs[legs["season"].isin(train_seasons)].reset_index(drop=True)
    te = legs[legs["season"] == test_season].reset_index(drop=True)
    # zero gid overlap check
    assert len(set(tr["gid"]) & set(te["gid"])) == 0, "gid overlap between train and test"
    assert tr["date"].max() < te["date"].min(), "train not strictly before test"

    cs = cell_stats(tr)
    mu_n = float(tr["x"].mean())
    eb_est, shrink, post_sd, tau2 = eb_shrink(cs, mu_n)

    # C: random-effects logistic with date + game intercepts
    cell_codes, cell_uniq = pd.factorize(tr["cell"])
    date_codes, _ = pd.factorize(tr["date"])
    game_codes, _ = pd.factorize(tr["gid"])
    o = logit(np.clip(tr["fair"].values, EPS, 1 - EPS))
    y = tr["hit"].astype(float).values
    re_fit = fit_re(o, y, cell_codes, date_codes, game_codes)
    btotal = pd.Series(re_fit["btotal"], index=cell_uniq)

    cell_map = {
        "A": pd.Series(cs["e"].values, index=cs.index),
        "B": pd.Series(eb_est, index=cs.index),
        "C": btotal,
    }
    edges = predict_edges(te, cell_map, {"A": mu_n, "B": mu_n, "C": float(re_fit["mu"])})

    # realized test cell edges
    tg = te.groupby("cell", sort=False)
    realized = (tg["x"].sum() / tg["x"].size())
    edges["real"] = realized.reindex(edges.index).values
    edges["n"] = tg.size().reindex(edges.index).values

    res = {"fold": fold, "train_seasons": train_seasons, "test_season": test_season,
           "n_train": int(len(tr)), "n_test": int(len(te)), "n_cells_train": int(len(cs)),
           "n_cells_test": int(len(edges)), "eb_tau2": float(tau2),
           "eb_shrink_mean": float(np.mean(shrink)),
           "re_tau2": float(re_fit["tau2"]), "re_sd2_date": float(re_fit["sd2"]),
           "re_sg2_game": float(re_fit["sg2"]), "re_mu": float(re_fit["mu"]),
           "methods": {}}

    keep = edges[edges["n"] >= MIN_CELL_TEST]
    cells_test_idx = np.where(edges["n"].values >= MIN_CELL_TEST)[0]
    cell_codes_te, cell_uniq_te = pd.factorize(te["cell"])
    # restrict cluster matrices to the kept cells
    kept_cells = edges.index.values[cells_test_idx]
    cell_pos = {c: i for i, c in enumerate(kept_cells)}
    row_pos = np.array([cell_pos.get(c, -1) for c in te["cell"].values])
    m = row_pos >= 0
    sub = te[m].reset_index(drop=True)
    c_codes = row_pos[m].astype(np.int64)
    g_codes, g_uniq = pd.factorize(sub["gid"])
    d_codes, d_uniq = pd.factorize(sub["date"])
    x = sub["x"].values

    preds = {mm: keep[mm].values for mm in ["A", "B", "C"]}
    mses = {mm: float(np.sum(keep["n"].values * (preds[mm] - keep["real"].values) ** 2) / keep["n"].sum())
            for mm in preds}
    for meth in ["A", "B", "C"]:
        rho = spearmanr(preds[meth], keep["real"].values).statistic
        res["methods"][meth] = {"mse": mses[meth], "spearman": float(rho) if np.isfinite(rho) else None,
                                "topk": {}}
    for cl_name, cl_codes, cseed in (("game", g_codes, 101), ("date", d_codes, 202)):
        draws = boot_cell_metrics(preds, c_codes, cl_codes, x, np.arange(len(kept_cells)),
                                  seed=SEED + cseed)
        for meth in ["A", "B", "C"]:
            entry = res["methods"][meth]
            entry["mse_ci95_" + cl_name] = ci95_bc(draws["mse"][meth], mses[meth])
            entry["spearman_ci95_" + cl_name] = ci95_bc(draws["rho"][meth], entry["spearman"])
            if meth != "A":
                dd = draws["mse_diff"][meth]
                entry.setdefault("mse_diff_vs_A", {})[cl_name] = {
                    "diff": mses[meth] - mses["A"], "ci95": ci95(dd),
                    "p_one_sided": one_sided_p(dd, lambda d: d >= 0)}
    for j, meth in enumerate(["A", "B", "C"]):
        entry = res["methods"][meth]
        # top-k ROI (fee-adjusted, ask as executable proxy)
        for k in KS:
            sel = topk_mask(keep.rename(columns={meth: "pred"}), k)
            if not sel:
                continue
            mask = sub["cell"].isin(sel).values
            ys, asks = sub["hit"].values[mask], sub["ask"].values[mask]
            profit, cap = roi_fee(ys, asks)
            roi = float(profit.sum() / cap.sum())
            gsel = pd.factorize(sub["gid"].values[mask])[0]
            dsel = pd.factorize(sub["date"].values[mask])[0]
            rg = boot_roi(profit, cap, gsel, seed=SEED + 300 + k + j)
            rd = boot_roi(profit, cap, dsel, seed=SEED + 400 + k + j)
            entry["topk"][str(k)] = {
                "roi_post_fee": roi, "n": int(mask.sum()),
                "n_cells": len(sel), "cells": list(map(str, sel)),
                "roi_ci95_game": ci95(rg), "roi_ci95_date": ci95(rd),
                "p_one_sided_game": one_sided_p(rg, lambda d: d <= 0),
                "hit_rate": float(ys.mean()), "mean_ask": float(asks.mean()),
            }
    # store test-cell table for pooled metrics
    res["_cells"] = keep.reset_index()
    res["_rows"] = te[["cell", "hit", "ask", "fair", "gid", "date"]].copy()
    res["_edges"] = edges
    return res


# ------------------------------------------------------------------------------------------------
# Forward sanity check (zero refit, Dec 1-16 2026 real asks)
# ------------------------------------------------------------------------------------------------
def run_forward(legs, fwd):
    # fit on all seasons
    cs = cell_stats(legs)
    mu_n = float(legs["x"].mean())
    eb_est, shrink, post_sd, tau2 = eb_shrink(cs, mu_n)
    cell_codes, cell_uniq = pd.factorize(legs["cell"])
    date_codes, _ = pd.factorize(legs["date"])
    game_codes, _ = pd.factorize(legs["gid"])
    o = logit(np.clip(legs["fair"].values, EPS, 1 - EPS))
    y = legs["hit"].astype(float).values
    re_fit = fit_re(o, y, cell_codes, date_codes, game_codes)
    btotal = pd.Series(re_fit["btotal"], index=cell_uniq)

    # marginalise over the prior-miss dimension (missing in the forward panel):
    # effect(sport,market,side,ab,pb) = sum_pmb n_train * effect / sum n_train
    tr_n = legs.groupby(["cell", "base5"], sort=False).size().rename("w").reset_index()
    eff = pd.DataFrame({"cell": cs.index.values, "A": cs["e"].values,
                        "B": eb_est, "C": btotal.reindex(cs.index).values}).merge(tr_n, on="cell", how="inner")
    marg = {}
    for meth in ["A", "B", "C"]:
        num = (eff[meth] * eff["w"]).groupby(eff["base5"]).sum()
        den = eff["w"].groupby(eff["base5"]).sum()
        marg[meth] = num / den
    fwd = fwd.copy()
    fwd["base"] = fwd["base5"]
    o_f = logit(np.clip(fwd["fair"].values, EPS, 1 - EPS))
    preds = {}
    for meth in ["A", "B", "C"]:
        mp = fwd["base"].map(marg[meth])
        if meth == "C":
            p = expit(o_f + mp.fillna(float(re_fit["mu"])).values)
        else:
            p = np.clip(fwd["fair"].values + mp.fillna(mu_n).values, EPS, 1 - EPS)
        preds[meth] = p
    fwd["cell_base"] = fwd["base"]
    out = {"n_rows": int(len(fwd)), "date_min": fwd["date"].min(), "date_max": fwd["date"].max(),
           "n_games": int(fwd["gid"].nunique()), "n_cells": int(fwd["cell_base"].nunique()),
           "methods": {}}
    for meth in ["A", "B", "C"]:
        fwd["p_" + meth] = preds[meth]
    g = fwd.groupby("cell_base", sort=False)
    cell = pd.DataFrame({"n": g.size(), "real": g["x"].mean(),
                         "mean_fair": g["fair"].mean()})
    for meth in ["A", "B", "C"]:
        cell["pred_" + meth] = fwd.groupby("cell_base", sort=False)["p_" + meth].mean()
        # edge prediction = mean predicted hit - mean fair
        cell["edge_" + meth] = cell["pred_" + meth] - cell["mean_fair"]
    keep = cell[cell["n"] >= MIN_CELL_TEST]
    c_codes, c_uniq = pd.factorize(fwd["cell_base"])
    kept = list(keep.index)
    pos = {c: i for i, c in enumerate(kept)}
    rp = np.array([pos.get(c, -1) for c in fwd["cell_base"].values])
    m = rp >= 0
    sub = fwd[m].reset_index(drop=True)
    cc = rp[m]
    gg, _ = pd.factorize(sub["gid"])
    dd, _ = pd.factorize(sub["date"])
    x = sub["x"].values
    preds = {mm: keep["edge_" + mm].values for mm in ["A", "B", "C"]}
    mses = {mm: float(np.sum(keep["n"].values * (preds[mm] - keep["real"].values) ** 2) / keep["n"].sum())
            for mm in preds}
    for meth in ["A", "B", "C"]:
        rho = spearmanr(preds[meth], keep["real"].values).statistic
        out["methods"][meth] = {"mse": mses[meth], "spearman": float(rho) if np.isfinite(rho) else None,
                                "topk": {}}
    for cl_name, cl, cl_seed in (("game", gg, 501), ("date", dd, 502)):
        draws = boot_cell_metrics(preds, cc, cl, x, np.arange(len(kept)), seed=SEED + cl_seed)
        for meth in ["A", "B", "C"]:
            entry = out["methods"][meth]
            entry["mse_ci95_" + cl_name] = ci95_bc(draws["mse"][meth], mses[meth])
            entry["spearman_ci95_" + cl_name] = ci95_bc(draws["rho"][meth], entry["spearman"])
            if meth != "A":
                dd_ = draws["mse_diff"][meth]
                entry.setdefault("mse_diff_vs_A", {})[cl_name] = {
                    "diff": mses[meth] - mses["A"], "ci95": ci95(dd_),
                    "p_one_sided": one_sided_p(dd_, lambda d: d >= 0)}
    for k in KS:
        for meth in ["A", "B", "C"]:
            pred = preds[meth]
            entry = out["methods"][meth]
            ck = keep.copy()
            ck["pred"] = pred
            sel = topk_mask(ck, k)
            if not sel:
                continue
            mask = sub["cell_base"].isin(sel).values
            ys, asks = sub["hit"].values[mask], sub["ask"].values[mask]
            profit, cap = roi_fee(ys, asks)
            rg = boot_roi(profit, cap, pd.factorize(sub["gid"].values[mask])[0], seed=SEED + 600 + k)
            rd = boot_roi(profit, cap, pd.factorize(sub["date"].values[mask])[0], seed=SEED + 700 + k)
            entry["topk"][str(k)] = {"roi_post_fee": float(profit.sum() / cap.sum()), "n": int(mask.sum()),
                                    "n_cells": len(sel), "cells": list(map(str, sel)),
                                    "roi_ci95_game": ci95(rg), "roi_ci95_date": ci95(rd),
                                    "p_one_sided_game": one_sided_p(rg, lambda d: d <= 0),
                                    "hit_rate": float(ys.mean()), "mean_ask": float(asks.mean())}
    out["_fwd"] = fwd
    out["_cell"] = cell
    return out


# ------------------------------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-eval", action="store_true", help="skip frozen_evaluator subprocess calls")
    ap.add_argument("--out-prefix", default="fbq039_eb_filter_shrinkage")
    args = ap.parse_args(argv)

    t0 = dt.datetime.now()
    print("[1] loading legs ...")
    legs = load_legs()
    print("    legs", len(legs), legs["season"].value_counts().to_dict())

    print("[2] walk-forward folds ...")
    folds = []
    for fold, trs, tes in FOLDS:
        print("    fold", fold, trs, "->", tes)
        r = run_fold(legs, fold, trs, tes)
        for meth, e in r["methods"].items():
            print("      %s %s mse %.6f spearman %s top10 roi %.4f" %
                  (fold, meth, e["mse"], e["spearman"], e["topk"]["10"]["roi_post_fee"]))
        folds.append(r)

    print("[3] forward sanity (zero refit, Dec 2026 real asks) ...")
    fwd = load_forward()
    print("    forward rows", len(fwd))
    fwd_res = run_forward(legs, fwd)
    for meth, e in fwd_res["methods"].items():
        print("      fwd %s mse %.6f spearman %s top10 roi %.4f" %
              (meth, e["mse"], e["spearman"], e["topk"]["10"]["roi_post_fee"]))

    print("[4] multiplicity ...")
    tests = []
    for r in folds:
        for meth in ["B", "C"]:
            e = r["methods"][meth]
            d = e["mse_diff_vs_A"]["game"]
            tests.append({"test": "mse_diff_%s_%s" % (r["fold"], meth), "p": d["p_one_sided"],
                          "stat": d["diff"], "ci95_game": d["ci95"],
                          "ci95_date": e["mse_diff_vs_A"]["date"]["ci95"]})
            t = e["topk"][str(K_TEST)]
            tests.append({"test": "roi%d_%s_%s" % (K_TEST, r["fold"], meth), "p": t["p_one_sided_game"],
                          "stat": t["roi_post_fee"], "ci95_game": t["roi_ci95_game"],
                          "ci95_date": t["roi_ci95_date"]})
    for meth in ["B", "C"]:
        t = fwd_res["methods"][meth]["topk"][str(K_TEST)]
        tests.append({"test": "roi%d_fwd_%s" % (K_TEST, meth), "p": t["p_one_sided_game"],
                      "stat": t["roi_post_fee"], "ci95_game": t["roi_ci95_game"],
                      "ci95_date": t["roi_ci95_date"]})
    pv = [t["p"] for t in tests]
    q_bh, q_holm = bh(pv), holm(pv)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)

    print("[5] pooled OOS ...")
    pooled = {}
    for meth in ["A", "B", "C"]:
        num = sum(np.sum(r["_cells"]["n"].values * (r["_cells"][meth].values - r["_cells"]["real"].values) ** 2)
                  for r in folds)
        den = sum(r["_cells"]["n"].sum() for r in folds)
        rho_vals = [r["methods"][meth]["spearman"] for r in folds]
        rho_arr = np.array([np.nan if v is None else v for v in rho_vals], dtype=float)
        pooled[meth] = {"mse": float(num / den), "spearman_folds": rho_vals,
                        "spearman_mean": float(np.nanmean(rho_arr)) if np.isfinite(rho_arr).any() else None}
        for k in KS:
            profits, caps, gids, dates = [], [], [], []
            for r in folds:
                sel = r["methods"][meth]["topk"][str(k)]["cells"]
                rows = r["_rows"]
                mask = rows["cell"].isin(sel).values
                pr, cp = roi_fee(rows["hit"].values[mask], rows["ask"].values[mask])
                profits.append(pr)
                caps.append(cp)
                gids.append(rows["gid"].values[mask])
                dates.append(rows["date"].values[mask])
            pr = np.concatenate(profits)
            cp = np.concatenate(caps)
            gid = np.concatenate(gids)
            date = np.concatenate(dates)
            rg = boot_roi(pr, cp, pd.factorize(gid)[0], seed=SEED + 800 + k)
            rd = boot_roi(pr, cp, pd.factorize(date)[0], seed=SEED + 900 + k)
            pooled[meth]["topk_" + str(k)] = {
                "roi_post_fee": float(pr.sum() / cp.sum()), "n": int(len(pr)),
                "roi_ci95_game": ci95(rg), "roi_ci95_date": ci95(rd),
                "p_one_sided_game": one_sided_p(rg, lambda d: d <= 0)}
    for meth in ["A", "B", "C"]:
        print("    pooled %s mse %.6f top10 roi %.4f %s" %
              (meth, pooled[meth]["mse"], pooled[meth]["topk_10"]["roi_post_fee"],
               pooled[meth]["topk_10"]["roi_ci95_game"]))

    best = min(["A", "B", "C"], key=lambda m: pooled[m]["mse"])

    print("[6] per-variant prediction files ...")
    variants = []
    for r in folds:
        te = r["_rows"]
        for meth in ["A", "B", "C"]:
            eff = r["_edges"][meth]
            if meth == "C":
                o = logit(np.clip(te["fair"].values, EPS, 1 - EPS))
                pm = expit(o + r["_edges"]["C"].reindex(te["cell"]).fillna(r["re_mu"]).values)
            else:
                pm = np.clip(te["fair"].values + eff.reindex(te["cell"]).values, EPS, 1 - EPS)
            pred = pd.DataFrame({"outcome": te["hit"].astype(int).values, "date": te["date"].values,
                                 "gid": te["gid"].values, "p_market": te["ask"].values,
                                 "p_model": np.clip(pm, EPS, 1 - EPS)})
            path = os.path.join(HERE, "%s_preds_%s_%s.parquet" % (args.out_prefix, r["fold"], meth))
            pred.to_parquet(path, index=False)
            variants.append({"variant_id": "%s_%s" % (r["fold"].lower(), meth.lower()), "path": path,
                             "method": meth, "fold": r["fold"], "n": int(len(pred))})
    fw = fwd_res["_fwd"]
    for meth in ["A", "B", "C"]:
        pred = pd.DataFrame({"outcome": fw["hit"].astype(int).values, "date": fw["date"].values,
                             "gid": fw["gid"].values, "p_market": fw["ask"].values,
                             "p_model": np.clip(fw["p_" + meth].values, EPS, 1 - EPS)})
        path = os.path.join(HERE, "%s_preds_fwd_%s.parquet" % (args.out_prefix, meth))
        pred.to_parquet(path, index=False)
        variants.append({"variant_id": "fwd_%s" % meth.lower(), "path": path, "method": meth,
                         "fold": "FWD", "n": int(len(pred))})

    print("[7] headline slice ...")
    hb_rows = []
    for r in folds:
        sel = r["methods"][best]["topk"][str(K_TEST)]["cells"]
        rows = r["_rows"]
        mask = rows["cell"].isin(sel).values
        eff = r["_edges"][best]
        if best == "C":
            bt = pd.Series(r["_edges"]["C"].values, index=r["_edges"].index)
            o = logit(np.clip(rows["fair"].values[mask], EPS, 1 - EPS))
            pm = expit(o + bt.reindex(rows["cell"].values[mask]).fillna(r["re_mu"]).values)
        else:
            pm = np.clip(rows["fair"].values[mask] + eff.reindex(rows["cell"].values[mask]).fillna(0.0).values,
                         EPS, 1 - EPS)
        hb_rows.append(pd.DataFrame({"outcome": rows["hit"].astype(int).values[mask],
                                     "date": rows["date"].values[mask], "gid": rows["gid"].values[mask],
                                     "p_market": rows["ask"].values[mask],
                                     "p_model": pm, "fold": r["fold"], "method": best}))
    hb = pd.concat(hb_rows, ignore_index=True)
    hb_path = os.path.join(HERE, "%s_preds.csv" % args.out_prefix)
    hb.to_csv(hb_path, index=False)
    print("    headline method", best, "rows", len(hb))

    print("[8] frozen evaluator variants ...")
    eval_out = []
    if not args.no_eval:
        for v in variants:
            vid = v["variant_id"]
            out_json = os.path.join(HERE, "%s_eval_%s.json" % (args.out_prefix, vid))
            cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
                   "--preds", v["path"], "--study-id", STUDY, "--variant-id", vid,
                   "--status", "keep" if v["method"] in ("B", "C") else "discard",
                   "--stake", "contract", "--out", out_json]
            p = subprocess.run(cmd, capture_output=True, text=True)
            print("    eval", vid, "rc", p.returncode, (p.stderr or "")[-200:])
            if p.returncode == 0:
                eval_out.append({"variant_id": vid, "metrics_path": out_json,
                                 "metrics": json.load(open(out_json))})
        # headline slice eval + blind recompute
        hb_eval = os.path.join(HERE, "%s_eval_headline_top10.json" % args.out_prefix)
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", hb_path, "--study-id", STUDY, "--variant-id", "headline_top10_" + best.lower(),
               "--status", "keep", "--stake", "contract", "--out", hb_eval]
        p = subprocess.run(cmd, capture_output=True, text=True)
        print("    eval headline rc", p.returncode, (p.stderr or "")[-200:])
        if p.returncode == 0:
            eval_out.append({"variant_id": "headline_top10_" + best.lower(),
                             "metrics_path": hb_eval, "metrics": json.load(open(hb_eval))})
            claims_path = os.path.join(HERE, "%s_headline_claims.json" % args.out_prefix)
            met = json.load(open(hb_eval))
            core = met.get("metrics", met)
            claims = {k: core[k] for k in ("n", "hit_rate", "brier", "roi_post_fee") if k in core}
            json.dump(claims, open(claims_path, "w"), indent=2)
            p2 = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"),
                                 "--preds", hb_path, "--claimed", claims_path,
                                 "--stake", "contract"],
                                capture_output=True, text=True)
            print("    blind_recompute rc", p2.returncode)
            print("   ", (p2.stdout or "").strip().splitlines()[-1] if p2.stdout else "", (p2.stderr or "")[-300:])
            eval_out.append({"variant_id": "blind_recompute", "returncode": p2.returncode,
                             "stdout_tail": (p2.stdout or "").strip().splitlines()[-5:]})

    mult = fe.multiplicity(study_id=STUDY) if not args.no_eval else None

    print("[9] verdict ...")
    def beats_raw(meth, fold_r):
        e = fold_r["methods"][meth]
        d = e["mse_diff_vs_A"]["game"]
        return (e["mse"] < fold_r["methods"]["A"]["mse"]) and d["ci95"][1] is not None and d["ci95"][1] < 0
    mse_better = all(beats_raw(m, r) for m in ["B", "C"] for r in folds)
    roi_better = all(folds[i]["methods"][m]["topk"][str(K_TEST)]["roi_post_fee"] >
                     folds[i]["methods"]["A"]["topk"][str(K_TEST)]["roi_post_fee"]
                     for m in ["B", "C"] for i in range(len(folds)))
    # a standalone EDGE needs positive post-fee ROI with CI lower bound > 0 on EXECUTABLE
    # (real-ask) prices; historical asks are proxies, so only the Dec 2026 forward panel counts
    fwd_edge = any(fwd_res["methods"][m]["topk"][str(K_TEST)]["roi_ci95_game"][0] is not None and
                   fwd_res["methods"][m]["topk"][str(K_TEST)]["roi_ci95_game"][0] > 0
                   for m in ["A", "B", "C"])
    if mse_better and roi_better:
        verdict = "DEPLOYABLE FIX"
    elif fwd_edge:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"
    print("    mse_better", mse_better, "roi_better", roi_better, "fwd_edge", fwd_edge, "->", verdict)

    def strip(r):
        return {k: v for k, v in r.items() if not k.startswith("_")}

    results = {
        "study": STUDY, "generated_pt": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "runtime_s": None,
        "grid": {"dims": GRID_COLS, "alt_buckets": ["0", "1", "2", "3-4", "5+"],
                 "price_bands_fair": ["<0.40", "0.40-0.55", "0.55-0.70", "0.70-0.85", ">=0.85"],
                 "prior_miss_buckets": ["nan", "<0.10", "0.10-0.20", "0.20-0.30", ">=0.30"],
                 "n_cells_union": int(legs["cell"].nunique())},
        "folds": [strip(r) for r in folds],
        "pooled": pooled,
        "forward": {k: v for k, v in fwd_res.items() if not k.startswith("_")},
        "tests": tests, "verdict": verdict, "headline_method": best,
        "gate": {"mse_better_both_folds": bool(mse_better), "topk_roi_better_both_folds": bool(roi_better),
                 "forward_realask_edge": bool(fwd_edge)},
        "multiplicity_evaluator": mult,
        "evaluator_variants": eval_out,
        "notes": ["historical asks are proxy prices (translated_main_fair/consensus_main/book_contract); "
                  "forward Dec 2026 asks are real Kalshi"],
    }
    results["runtime_s"] = (dt.datetime.now() - t0).total_seconds()
    with open(os.path.join(HERE, args.out_prefix + ".json"), "w") as f:
        json.dump(results, f, indent=2, default=str)
    print("[10] done in %.1fs" % results["runtime_s"])
    return results


if __name__ == "__main__":
    main()
