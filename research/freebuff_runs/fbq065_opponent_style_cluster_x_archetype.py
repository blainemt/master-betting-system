#!/usr/bin/env python3
"""FBQ-065: Opponent defensive-style clusters x player archetype (NBA, NHL).

Research only. Read-only on all inputs. Writes only under research/freebuff_runs/.
Walk-forward by season:
  NBA: train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26.
  NHL: same plus train 2023-24..2025-26 -> test 2026-27 (contract panel to 2026-10-20).
Opponent-style clusters and player archetypes are fit on train seasons only and
mapped to test rows by train-fit centroids. Residual = over - nv_over (NBA) or
y - market_p (NHL). Tau estimated by REML per stat; EB-shrunk cell residual is
tested in a market-offset logistic vs DvP-only and a placebo.
"""
import datetime as dt
import json
import math
import os
import re
import subprocess
import sys
import time
import zlib

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar, brentq
from scipy.stats import norm, chi2
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402

STUDY = "FBQ-065"
PREFIX = "fbq065_opponent_style_cluster_x_archetype"
WORK = os.path.join(HERE, "fbq065_work")
VAR_DIR = os.path.join(WORK, "variants")
os.makedirs(VAR_DIR, exist_ok=True)

SEED = 20261217
B_BOOT = 1000
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
NHL_DS = os.path.join(HERE, "fs_nhl_dataset.parquet")
NHL_CONTRACTS = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
OUT_JSON = os.path.join(HERE, PREFIX + ".json")
OUT_MD = os.path.join(HERE, PREFIX + ".md")
OUT_PREDS = os.path.join(HERE, PREFIX + "_preds.csv")
CLAIMS_JSON = os.path.join(HERE, PREFIX + "_headline_claims.json")

NBA_FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
NHL_FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"fold": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27"},
]
NBA_STATS = ["pts", "reb", "ast", "tpm"]
NHL_STATS = ["points", "sog"]
VARIANTS = ["dvp_only", "cluster_arch_shrunk", "cluster_arch_raw", "cluster_arch_placebo"]
EPS = 1e-4


def log(msg):
    print("[FBQ-065 %s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)


def sigmoid(z):
    z = np.asarray(z, dtype=float)
    z = np.clip(z, -60, 60)
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def r6(x):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return round(v, 6) if math.isfinite(v) else None


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return r6(o)
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    qv = ranked * m / np.arange(1, m + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(qv, 0, 1)
    q[ok] = out
    return q


def holm_q(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    adj = np.clip(ranked * (m - np.arange(m)), 0, 1)
    adj = np.maximum.accumulate(adj)
    out = np.empty(m)
    out[order] = adj
    q[ok] = out
    return q


def _codes(clusters):
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str), sort=False)
    return np.asarray(codes, dtype=int), len(uniq)


def boot_mean(vals, clusters, label, B=B_BOOT):
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    if len(vals) == 0:
        return {"lo": None, "hi": None, "p": None, "se": None, "n": 0}
    codes, C = _codes(np.asarray(clusters)[ok])
    counts = np.bincount(codes, minlength=C).astype(float)
    sums = np.bincount(codes, weights=vals, minlength=C)
    rng = np.random.default_rng(SEED + zlib.crc32(str(label).encode()) % 1000000)
    idx = rng.integers(0, C, size=(B, C))
    draws = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    point = float(vals.mean())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    se = float(np.std(draws, ddof=1))
    p = float(2.0 * (1.0 - norm.cdf(abs(point) / se))) if se > 1e-12 else (0.0 if abs(point) > 0 else 1.0)
    return {"lo": float(lo), "hi": float(hi), "p": float(np.clip(p, 0, 1)), "se": se, "n": int(len(vals))}


def boot_ratio(num, den, clusters, label, B=B_BOOT):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    ok = np.isfinite(num) & np.isfinite(den)
    num, den = num[ok], den[ok]
    if len(num) == 0 or den.sum() <= 0:
        return {"lo": None, "hi": None, "p": None, "se": None, "n": int(len(num))}
    codes, C = _codes(np.asarray(clusters)[ok])
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(SEED + zlib.crc32(str(label).encode()) % 1000000)
    idx = rng.integers(0, C, size=(B, C))
    nb = sn[idx].sum(axis=1)
    db = sd[idx].sum(axis=1)
    draws = np.divide(nb, db, out=np.full(B, np.nan), where=np.abs(db) > 1e-12)
    draws = draws[np.isfinite(draws)]
    point = float(num.sum() / den.sum())
    lo, hi = np.percentile(draws, [2.5, 97.5])
    se = float(np.std(draws, ddof=1))
    p = float(2.0 * (1.0 - norm.cdf(abs(point) / se))) if se > 1e-12 else (0.0 if abs(point) > 0 else 1.0)
    return {"lo": float(lo), "hi": float(hi), "p": float(np.clip(p, 0, 1)), "se": se, "n": int(len(num))}


def fee_per_contract(a):
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a)) / 100.0


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def row_logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


class TestSink:
    def __init__(self):
        self.tests = []

    def add(self, t):
        t = dict(t)
        t["test_id"] = len(self.tests)
        self.tests.append(t)
        return t["test_id"]


# ----------------------------------------------------------------------------------------------
# REML tau (same estimator as FBQ-052)
# ----------------------------------------------------------------------------------------------
def tau_reml_profile(m, n, sigma2):
    m = np.asarray(m, float)
    n = np.asarray(n, float)
    ok = np.isfinite(m) & (n > 0)
    m, n = m[ok], n[ok]
    K = len(m)
    if K < 3:
        return {"tau_reml": 0.0, "tau2_reml": 0.0, "ci95": [0.0, 0.0], "p_lrt": 1.0,
                "n_cells": int(K)}
    s2 = sigma2 / n

    def neg2ll(tau2):
        v = s2 + tau2
        w = 1.0 / v
        sw = w.sum()
        mu = float((w * m).sum() / sw)
        return float(np.sum(np.log(v)) + np.log(sw) + np.sum(w * (m - mu) ** 2))

    scale = float(np.var(m)) if K > 1 else 0.05
    hi = max(0.25, 2.0 * scale + 0.05)
    res = minimize_scalar(neg2ll, bounds=(0.0, hi), method="bounded",
                          options={"xatol": 1e-10, "maxiter": 500})
    tau2 = max(0.0, float(res.x))
    fmin = neg2ll(tau2)
    f0 = neg2ll(0.0)
    target = fmin + 3.841458820694124
    if f0 <= target:
        lo2 = 0.0
    else:
        try:
            lo2 = brentq(lambda t: neg2ll(t) - target, 0.0, tau2, xtol=1e-10)
        except Exception:
            lo2 = 0.0
    upper_hi = max(hi, tau2 * 2.0 + 0.05)
    for _ in range(20):
        if neg2ll(upper_hi) >= target or upper_hi > 10.0:
            break
        upper_hi *= 2.0
    if neg2ll(upper_hi) >= target:
        try:
            hi2 = brentq(lambda t: neg2ll(t) - target, tau2, upper_hi, xtol=1e-10)
        except Exception:
            hi2 = upper_hi
    else:
        hi2 = upper_hi
    lr = max(0.0, f0 - fmin)
    p_lrt = 0.5 * float(chi2.sf(lr, 1)) if lr > 0 else 1.0
    return {"tau_reml": math.sqrt(tau2), "tau2_reml": tau2,
            "ci95": [math.sqrt(max(0.0, lo2)), math.sqrt(max(0.0, hi2))],
            "p_lrt": p_lrt, "n_cells": int(K)}


# ----------------------------------------------------------------------------------------------
# EB cell features (train OOF and test full-train)
# ----------------------------------------------------------------------------------------------
def build_cell_features(tr, te, resid_col, tau2, sigma2, cell_cols, permute=False, seed=SEED):
    rng = np.random.default_rng(seed)
    tr = tr.copy()
    te = te.copy()
    r = tr[resid_col].to_numpy(float)
    if permute:
        r = rng.permutation(r)
    tr["_r"] = r
    keys = list(cell_cols)
    tot = tr.groupby(keys, sort=False)["_r"].agg(["sum", "size"]).reset_index()
    tot.columns = keys + ["tot_sum", "tot_n"]
    day = tr.groupby(keys + ["date"], sort=False)["_r"].agg(["sum", "size"]).reset_index()
    day.columns = keys + ["date", "day_sum", "day_n"]
    tr_m = tr.merge(tot, on=keys, how="left").merge(day, on=keys + ["date"], how="left")
    oof_n = (tr_m["tot_n"] - tr_m["day_n"]).to_numpy(float)
    oof_sum = (tr_m["tot_sum"] - tr_m["day_sum"]).to_numpy(float)
    oof_mean = np.where(oof_n > 0, oof_sum / np.maximum(oof_n, 1.0), 0.0)
    fac_tr = np.where(oof_n > 0, tau2 / (tau2 + sigma2 / np.maximum(oof_n, 1.0)), 0.0)
    tr_eb = oof_mean * fac_tr
    tr_raw = oof_mean

    te_m = te.merge(tot, on=keys, how="left")
    te_n = te_m["tot_n"].fillna(0.0).to_numpy(float)
    te_sum = te_m["tot_sum"].fillna(0.0).to_numpy(float)
    te_mean = np.where(te_n > 0, te_sum / np.maximum(te_n, 1.0), 0.0)
    fac_te = np.where(te_n > 0, tau2 / (tau2 + sigma2 / np.maximum(te_n, 1.0)), 0.0)
    te_eb = te_mean * fac_te
    te_raw = te_mean
    return tr_eb, tr_raw, te_eb, te_raw


# ----------------------------------------------------------------------------------------------
# Models
# ----------------------------------------------------------------------------------------------
def fit_logistic_offset(X, y, offset, lam=1.0):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    p = X.shape[1]
    pen = np.ones(p)
    pen[0] = 0.0

    def obj(theta):
        eta = offset + X @ theta
        pr = sigmoid(eta)
        nll = np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * lam * np.sum(pen * theta ** 2)
        g = X.T @ (pr - y) + lam * pen * theta
        return nll, g

    res = minimize(obj, np.zeros(p), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-9})
    return res.x


def predict_logistic_offset(theta, X, offset):
    X = np.asarray(X, dtype=float)
    return sigmoid(np.asarray(offset, dtype=float) + X @ theta)


# ----------------------------------------------------------------------------------------------
# Data preparation
# ----------------------------------------------------------------------------------------------
NBA_STYLE = ["ot_pace", "ot_net_rtg", "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm"]


def prepare_nba():
    cols = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
            "nv_over", "best_po", "best_pu", "over", "mean_stat", "sd_stat", "min_mean",
            "pct_min24", "p_pf36", "starter_pf", "posg_pf", "arch_pf", "dvp_stat",
            "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg",
            "dvp_posg_pts", "dvp_posg_reb", "dvp_posg_ast", "dvp_posg_tpm", "rest_days", "b2b", "home"]
    d = pd.read_parquet(NBA_BASE, columns=cols)
    audit = {"rows_loaded": int(len(d)),
             "season_counts": {str(k): int(v) for k, v in d["season"].value_counts().sort_index().items()},
             "date_min": str(d["date_et"].min()), "date_max": str(d["date_et"].max())}
    d["date"] = pd.to_datetime(d["date_et"], errors="coerce").dt.strftime("%Y-%m-%d")
    n_ex = int(d["date"].isin(EXCLUDE_DATES).sum())
    audit["excluded_2026_11_28_29_rows"] = n_ex
    d = d[~d["date"].isin(EXCLUDE_DATES)].copy()
    d["market_p"] = pd.to_numeric(d["nv_over"], errors="coerce")
    d["y"] = pd.to_numeric(d["over"], errors="coerce")
    d["best_over"] = pd.to_numeric(d["best_po"], errors="coerce")
    d["best_under"] = pd.to_numeric(d["best_pu"], errors="coerce")
    for c in NBA_STYLE + ["line", "mean_stat", "sd_stat", "min_mean", "pct_min24", "p_pf36",
                          "starter_pf", "dvp_stat"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    valid = (d["y"].isin([0, 1]) & np.isfinite(d["market_p"]) & d["market_p"].gt(0) & d["market_p"].lt(1))
    audit["dropped_invalid"] = int((~valid).sum())
    d = d[valid].copy()
    d["y"] = d["y"].astype(int)
    d["player_l"] = d["player"].astype(str).str.lower().str.strip()
    d["ratio"] = (d["mean_stat"] / d["line"].replace(0, np.nan)).clip(-1, 3)
    d["cv"] = pd.to_numeric(d["sd_stat"], errors="coerce") / d["mean_stat"].replace(0, np.nan)
    d["cv"] = d["cv"].replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(0, 3)
    d["posG"] = d["posg_pf"].eq("G").astype(float)
    d["posF"] = d["posg_pf"].eq("F").astype(float)
    d["posC"] = d["posg_pf"].eq("C").astype(float)
    # design covariates: impute with train medians inside each fold
    d["ratio"] = d["ratio"].fillna(0.5)
    audit["rows_used"] = int(len(d))
    audit["stat_counts"] = {str(k): int(v) for k, v in d["stat"].value_counts().items()}
    return d, audit


def prepare_nhl():
    c = pd.read_parquet(NHL_CONTRACTS)
    audit = {"rows_loaded": int(len(c)),
             "season_counts": {str(k): int(v) for k, v in c["season"].value_counts().sort_index().items()}}
    c["date"] = c["date"].astype(str).str[:10]
    n_ex = int(c["date"].isin(EXCLUDE_DATES).sum())
    audit["excluded_2026_11_28_29_rows"] = n_ex
    c = c[~c["date"].isin(EXCLUDE_DATES)].copy()
    c["stat"] = c["stat"].astype(str)
    c = c[c["stat"].isin(NHL_STATS)].copy()
    c["market_p"] = pd.to_numeric(c["market_p"], errors="coerce")
    c["y"] = pd.to_numeric(c["y"], errors="coerce")
    for col in ["opp_team_ga10", "opp_team_sog_a10", "close_tot", "pos_D", "toi_prior",
                "pp_toi_prior", "pp_share_prior", "point_rate60_prior", "sog_rate60_prior",
                "over_decimal", "under_decimal", "team_ga10", "team_sog_a10"]:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    valid = (c["y"].isin([0, 1]) & np.isfinite(c["market_p"]) & c["market_p"].gt(0) & c["market_p"].lt(1))
    audit["dropped_invalid"] = int((~valid).sum())
    c = c[valid].copy()
    c["y"] = c["y"].astype(int)
    c["best_over"] = 1.0 / c["over_decimal"].replace(0, np.nan)
    c["best_under"] = 1.0 / c["under_decimal"].replace(0, np.nan)
    # team/opp names via dataset merge (for train-only team-profile clustering)
    ds = pd.read_parquet(NHL_DS, columns=["gid", "pid", "team", "opp", "name"])
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    key = ds.drop_duplicates(["gid", "pid"])
    c = c.merge(key, on=["gid", "pid"], how="left", validate="m:1")
    audit["team_opp_merge_coverage"] = float(c["opp"].notna().mean())
    c = c[c["opp"].notna()].copy()
    for col in ["pos_D", "toi_prior", "pp_toi_prior", "pp_share_prior",
                "point_rate60_prior", "sog_rate60_prior"]:
        c[col] = c[col].fillna(c[col].median())
    audit["rows_used"] = int(len(c))
    audit["date_min"] = str(c["date"].min())
    audit["date_max"] = str(c["date"].max())
    audit["stat_counts"] = {str(k): int(v) for k, v in c["stat"].value_counts().items()}
    return c, audit


# ----------------------------------------------------------------------------------------------
# Cluster and archetype fitters (train only)
# ----------------------------------------------------------------------------------------------
def fit_style_clusters(tr, all_df, style_cols, key_col, k, out_col):
    prof = tr.groupby(key_col, sort=False)[style_cols].mean().reset_index()
    sc = StandardScaler().fit(prof[style_cols].to_numpy(float))
    km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(sc.transform(prof[style_cols].to_numpy(float)))
    # map each row by its own opponent-style vector to the train-fit centroids
    Xall = all_df[style_cols].to_numpy(float)
    Xall = np.where(np.isfinite(Xall), Xall, np.nanmedian(Xall, axis=0))
    all_df[out_col] = km.predict(sc.transform(Xall)).astype(int)
    return {"k": int(k), "profiles": int(len(prof)), "centroids_scaled": km.cluster_centers_.tolist(),
            "scaler": sc, "kmeans": km}


def fit_archetypes(tr, all_df, arch_cols, k, out_col):
    Xtr_raw = tr[arch_cols].to_numpy(float)
    med = np.nanmedian(Xtr_raw, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr_raw), Xtr_raw, med)
    sc = StandardScaler().fit(Xtr)
    km = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(sc.transform(Xtr))
    Xall = all_df[arch_cols].to_numpy(float)
    Xall = np.where(np.isfinite(Xall), Xall, med)
    all_df[out_col] = km.predict(sc.transform(Xall)).astype(int)
    return {"k": int(k), "medians": med.tolist(), "scaler": sc, "kmeans": km}


NBA_ARCH = ["ratio", "min_mean", "cv", "p_pf36", "starter_pf", "posG", "posF", "posC"]
NHL_ARCH = ["pos_D", "toi_prior", "pp_toi_prior", "pp_share_prior", "point_rate60_prior", "sog_rate60_prior"]
NHL_STYLE = ["opp_team_ga10", "opp_team_sog_a10", "close_tot"]
NHL_DVP = ["opp_team_ga10", "opp_team_sog_a10"]
NBA_DVP = ["dvp_stat"]

K_NBA_STYLE = 4
K_NBA_ARCH = 4
K_NHL_STYLE = 3
K_NHL_ARCH = 3


# ----------------------------------------------------------------------------------------------
# Fold runner (shared by NBA and NHL)
# ----------------------------------------------------------------------------------------------
def run_sport(df, sport, folds, style_cols, arch_cols, dvp_cols, key_col, k_style, k_arch, stats, sink):
    results = {"folds": [], "tau": {}, "oos_parts": [], "final_model": None}
    df = df.copy()
    cell_cols = ["cluster", "arch"]
    for fd in folds:
        fold = fd["fold"]
        tr = df[df["season"].isin(fd["train"])].reset_index(drop=True)
        te = df[df["season"].eq(fd["test"])].reset_index(drop=True)
        if len(tr) < 100 or len(te) < 30:
            log("%s %s skipped: train=%d test=%d" % (sport, fold, len(tr), len(te)))
            continue
        chk = fe.assert_chronological(fe.parse_times(tr["date"]), fe.parse_times(te["date"]),
                                      tr["gid"], te["gid"])
        overlap = int(len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str))))
        if overlap != 0:
            raise RuntimeError("%s %s gid overlap=%d" % (sport, fold, overlap))
        # Fit clusters/archetypes on train rows only; assign all rows (incl test) by train centroids.
        work_df = df.reset_index(drop=True).copy()
        # initial train assignment needed; fit on tr only then assign to full frame
        tr_tmp = work_df[work_df["season"].isin(fd["train"])].reset_index(drop=True)
        style_info = fit_style_clusters(tr_tmp, work_df, style_cols, key_col, k_style, "cluster")
        arch_info = fit_archetypes(tr_tmp, work_df, arch_cols, k_arch, "arch")
        work_df["cell"] = work_df["cluster"].astype(str) + "_" + work_df["arch"].astype(str)
        df = work_df.copy()
        tr = df[df["season"].isin(fd["train"])].reset_index(drop=True)
        te = df[df["season"].eq(fd["test"])].reset_index(drop=True)
        tr["resid"] = tr["y"].astype(float) - tr["market_p"].astype(float)
        te["resid"] = te["y"].astype(float) - te["market_p"].astype(float)
        te_frames = []
        tau_fold = {}
        for stat in stats:
            tr_s = tr[tr["stat"].eq(stat)].reset_index(drop=True)
            te_s = te[te["stat"].eq(stat)].reset_index(drop=True)
            if len(tr_s) < 50 or len(te_s) < 10:
                continue
            sigma2 = float(np.var(tr_s["resid"].to_numpy(float), ddof=1))
            sigma2 = max(sigma2, 1e-4)
            g = tr_s.groupby("cell", sort=False)["resid"].agg(["mean", "size"])
            tau_info = tau_reml_profile(g["mean"].to_numpy(float), g["size"].to_numpy(float), sigma2)
            tau2 = float(tau_info["tau2_reml"])
            tau_fold[stat] = {"tau_reml": tau_info["tau_reml"], "ci95": tau_info["ci95"],
                              "p_lrt": tau_info["p_lrt"], "n_cells": tau_info["n_cells"],
                              "sigma2_train": sigma2, "n_train": int(len(tr_s)),
                              "n_test": int(len(te_s))}
            sink.add({"family": "tau", "test": "%s_%s_%s_tau" % (sport, fold, stat),
                      "variant": "tau_reml", "window": fold, "n": int(len(tr_s)),
                      "effect": tau_info["tau_reml"], "p_value": tau_info["p_lrt"],
                      "p_value_date": tau_info["p_lrt"],
                      "ci_game": tau_info["ci95"], "ci_date": tau_info["ci95"]})
            tr_eb, tr_raw, te_eb, te_raw = build_cell_features(
                tr_s, te_s, "resid", tau2, sigma2, cell_cols, permute=False)
            tr_pl, tr_pl_raw, te_pl, te_pl_raw = build_cell_features(
                tr_s, te_s, "resid", tau2, sigma2, cell_cols, permute=True,
                seed=SEED + 1000 + len(sink.tests) + stats.index(stat) * 17)
            ytr = tr_s["y"].to_numpy(float)
            yte = te_s["y"].to_numpy(float)
            off_tr = logit(tr_s["market_p"].to_numpy(float))
            off_te = logit(te_s["market_p"].to_numpy(float))
            Dtr = tr_s[dvp_cols].to_numpy(float)
            Dte = te_s[dvp_cols].to_numpy(float)
            Xd_tr = np.column_stack([np.ones(len(tr_s)), Dtr])
            Xd_te = np.column_stack([np.ones(len(te_s)), Dte])
            theta_dvp = fit_logistic_offset(Xd_tr, ytr, off_tr, lam=1.0)
            p_dvp_te = predict_logistic_offset(theta_dvp, Xd_te, off_te)
            Xs_tr = np.column_stack([np.ones(len(tr_s)), Dtr, tr_eb])
            Xs_te = np.column_stack([np.ones(len(te_s)), Dte, te_eb])
            theta_s = fit_logistic_offset(Xs_tr, ytr, off_tr, lam=1.0)
            p_s_te = predict_logistic_offset(theta_s, Xs_te, off_te)
            Xr_tr = np.column_stack([np.ones(len(tr_s)), Dtr, tr_raw])
            Xr_te = np.column_stack([np.ones(len(te_s)), Dte, te_raw])
            theta_r = fit_logistic_offset(Xr_tr, ytr, off_tr, lam=1.0)
            p_r_te = predict_logistic_offset(theta_r, Xr_te, off_te)
            Xp_tr = np.column_stack([np.ones(len(tr_s)), Dtr, tr_pl])
            Xp_te = np.column_stack([np.ones(len(te_s)), Dte, te_pl])
            theta_p = fit_logistic_offset(Xp_tr, ytr, off_tr, lam=1.0)
            p_p_te = predict_logistic_offset(theta_p, Xp_te, off_te)
            out = te_s.copy()
            out["fold"] = fold
            out["p_market"] = out["market_p"].astype(float)
            out["p_model_dvp_only"] = p_dvp_te
            out["p_model_cluster_arch_shrunk"] = p_s_te
            out["p_model_cluster_arch_raw"] = p_r_te
            out["p_model_cluster_arch_placebo"] = p_p_te
            out["tau_reml"] = tau_info["tau_reml"]
            out["eb_feature"] = te_eb
            te_frames.append(out)
            tau_fold[stat]["theta_shrunk"] = [float(v) for v in theta_s]
            tau_fold[stat]["theta_dvp"] = [float(v) for v in theta_dvp]
            tau_fold[stat]["eb_feature_sd"] = float(np.std(te_eb))
        if te_frames:
            fold_oos = pd.concat(te_frames, ignore_index=True)
            results["oos_parts"].append(fold_oos)
        results["tau"][fold] = tau_fold
        results["folds"].append({
            "fold": fold, "train_seasons": fd["train"], "test_season": fd["test"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "train_min_date": str(tr["date"].min()), "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()), "test_max_date": str(te["date"].max()),
            "gid_overlap": overlap, "split_status": "CLEAN",
            "style_clusters_k": int(k_style), "archetype_clusters_k": int(k_arch),
            "cluster_counts_test": {str(k): int(v) for k, v in te["cluster"].value_counts().sort_index().items()},
            "arch_counts_test": {str(k): int(v) for k, v in te["arch"].value_counts().sort_index().items()},
        })
        log("%s %s train=%d test=%d overlap=0 tau=%s" %
            (sport, fold, len(tr), len(te),
             {k: round(v["tau_reml"], 4) for k, v in tau_fold.items()}))
    results["oos"] = pd.concat(results["oos_parts"], ignore_index=True) if results["oos_parts"] else pd.DataFrame()
    # final full-history model for forward zero-refit check
    full_df = df.copy()
    tr_full = full_df.reset_index(drop=True)
    style_info = fit_style_clusters(tr_full, full_df, style_cols, key_col, k_style, "cluster")
    arch_info = fit_archetypes(tr_full, full_df, arch_cols, k_arch, "arch")
    full_df["cell"] = full_df["cluster"].astype(str) + "_" + full_df["arch"].astype(str)
    full_df["resid"] = full_df["y"].astype(float) - full_df["market_p"].astype(float)
    final = {"style": style_info, "arch": arch_info, "stats": {}, "style_cols": style_cols,
             "arch_cols": arch_cols, "dvp_cols": dvp_cols, "key_col": key_col,
             "cell_cols": cell_cols}
    for stat in stats:
        tr_s = full_df[full_df["stat"].eq(stat)].reset_index(drop=True)
        if len(tr_s) < 50:
            continue
        sigma2 = max(float(np.var(tr_s["resid"].to_numpy(float), ddof=1)), 1e-4)
        g = tr_s.groupby("cell", sort=False)["resid"].agg(["mean", "size"])
        tau_info = tau_reml_profile(g["mean"].to_numpy(float), g["size"].to_numpy(float), sigma2)
        tau2 = float(tau_info["tau2_reml"])
        cell_stats = g.reset_index()
        cell_stats.columns = ["cell", "mean", "size"]
        cell_stats["n"] = cell_stats["size"]
        cell_stats["eb"] = cell_stats["mean"] * tau2 / np.maximum(tau2 + sigma2 / cell_stats["n"], 1e-12)
        # OOF train feature for fitting theta
        tr_eb, tr_raw, _, _ = build_cell_features(tr_s, tr_s.iloc[:0].copy(), "resid", tau2, sigma2, cell_cols)
        off_tr = logit(tr_s["market_p"].to_numpy(float))
        ytr = tr_s["y"].to_numpy(float)
        Dtr = tr_s[dvp_cols].to_numpy(float)
        Xd_tr = np.column_stack([np.ones(len(tr_s)), Dtr])
        theta_dvp = fit_logistic_offset(Xd_tr, ytr, off_tr, lam=1.0)
        Xs_tr = np.column_stack([np.ones(len(tr_s)), Dtr, tr_eb])
        theta_s = fit_logistic_offset(Xs_tr, ytr, off_tr, lam=1.0)
        final["stats"][stat] = {
            "tau_reml": tau_info["tau_reml"], "tau2": tau2, "sigma2": sigma2,
            "theta_dvp": theta_dvp.tolist(), "theta_shrunk": theta_s.tolist(),
            "cell_eb": cell_stats.set_index("cell")["eb"].to_dict(),
            "cell_lookup": cell_stats[["cell", "eb", "n", "mean"]].to_dict("records"),
        }
    results["final_model"] = final
    return results


# ----------------------------------------------------------------------------------------------
# Evaluation blocks
# ----------------------------------------------------------------------------------------------
def calibration_block(oos, sport, windows, sink, baseline_col="p_model_dvp_only"):
    rows = []
    for win_name, mask in windows:
        sub = oos[mask]
        if len(sub) == 0:
            continue
        y = sub["y"].to_numpy(float)
        pm = sub["p_market"].to_numpy(float)
        g = sub["gid"].astype(str).to_numpy()
        d = sub["date"].astype(str).to_numpy()
        for variant in ["market_only"] + VARIANTS:
            if variant == "market_only":
                po = pm
            else:
                po = sub["p_model_" + variant].to_numpy(float)
            bm, bk = brier(po, y), brier(pm, y)
            llm, llk = logloss(po, y), logloss(pm, y)
            bd = (po - y) ** 2 - (pm - y) ** 2
            ld = row_logloss(po, y) - row_logloss(pm, y)
            rec = {"sport": sport, "variant": variant, "window": win_name, "n": int(len(sub)),
                   "brier_model": bm, "brier_market": bk, "brier_delta_vs_market": bm - bk,
                   "logloss_model": llm, "logloss_market": llk, "logloss_delta_vs_market": llm - llk,
                   "ece_model": float(fe.ece(po, y, 10)[0]), "ece_market": float(fe.ece(pm, y, 10)[0])}
            bg = boot_mean(bd, g, "%s_%s_%s_brier_mkt_g" % (sport, variant, win_name))
            bdd = boot_mean(bd, d, "%s_%s_%s_brier_mkt_d" % (sport, variant, win_name))
            rec["brier_delta_ci95_game"] = [bg["lo"], bg["hi"]]
            rec["brier_delta_ci95_date"] = [bdd["lo"], bdd["hi"]]
            rec["brier_delta_p_game"] = bg["p"]
            rec["brier_delta_p_date"] = bdd["p"]
            lg = boot_mean(ld, g, "%s_%s_%s_ll_mkt_g" % (sport, variant, win_name))
            ldd = boot_mean(ld, d, "%s_%s_%s_ll_mkt_d" % (sport, variant, win_name))
            rec["logloss_delta_ci95_game"] = [lg["lo"], lg["hi"]]
            rec["logloss_delta_ci95_date"] = [ldd["lo"], ldd["hi"]]
            if variant != "market_only":
                base = sub[baseline_col].to_numpy(float)
                bdd2 = (po - y) ** 2 - (base - y) ** 2
                ldd2 = row_logloss(po, y) - row_logloss(base, y)
                rec["brier_delta_vs_dvp"] = bm - brier(base, y)
                rec["logloss_delta_vs_dvp"] = llm - logloss(base, y)
                b2g = boot_mean(bdd2, g, "%s_%s_%s_brier_dvp_g" % (sport, variant, win_name))
                b2d = boot_mean(bdd2, d, "%s_%s_%s_brier_dvp_d" % (sport, variant, win_name))
                l2g = boot_mean(ldd2, g, "%s_%s_%s_ll_dvp_g" % (sport, variant, win_name))
                l2d = boot_mean(ldd2, d, "%s_%s_%s_ll_dvp_d" % (sport, variant, win_name))
                rec["brier_delta_vs_dvp_ci95_game"] = [b2g["lo"], b2g["hi"]]
                rec["brier_delta_vs_dvp_ci95_date"] = [b2d["lo"], b2d["hi"]]
                rec["logloss_delta_vs_dvp_ci95_game"] = [l2g["lo"], l2g["hi"]]
                rec["logloss_delta_vs_dvp_ci95_date"] = [l2d["lo"], l2d["hi"]]
                rec["brier_delta_vs_dvp_p_game"] = b2g["p"]
                rec["brier_delta_vs_dvp_p_date"] = b2d["p"]
                rec["test_ids"] = []
                for metric_name, p_use, cg, cd in [
                    ("brier_delta_vs_market", max(bg["p"], bdd["p"]), [bg["lo"], bg["hi"]], [bdd["lo"], bdd["hi"]]),
                    ("logloss_delta_vs_market", max(lg["p"], ldd["p"]), [lg["lo"], lg["hi"]], [ldd["lo"], ldd["hi"]]),
                    ("brier_delta_vs_dvp", max(b2g["p"], b2d["p"]), [b2g["lo"], b2g["hi"]], [b2d["lo"], b2d["hi"]]),
                    ("logloss_delta_vs_dvp", max(l2g["p"], l2d["p"]), [l2g["lo"], l2g["hi"]], [l2d["lo"], l2d["hi"]]),
                ]:
                    tid = sink.add({"family": "calibration", "test": "%s_%s_%s_%s" % (sport, variant, win_name, metric_name),
                                    "variant": variant, "window": win_name, "n": int(len(sub)),
                                    "effect": float(np.mean({"brier_delta_vs_market": bd, "logloss_delta_vs_market": ld,
                                                             "brier_delta_vs_dvp": bdd2, "logloss_delta_vs_dvp": ldd2}[metric_name])),
                                    "p_value": p_use, "p_value_date": p_use, "ci_game": cg, "ci_date": cd})
                    rec["test_ids"].append(tid)
            rows.append(rec)
    return rows


def proxy_roi_block(oos, sport, windows, sink, p_model_col, label, price_kind="proxy"):
    out = []
    for win_name, mask in windows:
        sub = oos[mask].copy()
        if len(sub) == 0:
            out.append({"sport": sport, "variant": label, "window": win_name, "n": 0})
            continue
        pm = sub["p_market"].to_numpy(float)
        po = sub[p_model_col].to_numpy(float)
        y = sub["y"].to_numpy(float)
        bo = sub["best_over"].to_numpy(float)
        bu = sub["best_under"].to_numpy(float)
        valid = (np.isfinite(po) & np.isfinite(pm) & (pm > 0) & (pm < 1) & (po > 0) & (po < 1) &
                 np.isfinite(bo) & np.isfinite(bu) & (bo > 0) & (bo < 1) & (bu > 0) & (bu < 1))
        over = po > pm
        diff = np.abs(po - pm)
        ask = np.where(over, bo, bu)
        y_side = np.where(over, y, 1.0 - y)
        fee = fee_per_contract(ask)
        net = y_side - ask - fee
        cap = ask + fee
        m = valid & (diff > 0)
        n = int(m.sum())
        if n == 0:
            out.append({"sport": sport, "variant": label, "window": win_name, "n": 0})
            continue
        roi = float(net[m].sum() / cap[m].sum())
        rg = boot_ratio(net[m], cap[m], sub["gid"].astype(str).to_numpy()[m],
                        "%s_%s_%s_roi_g" % (sport, label, win_name))
        rd = boot_ratio(net[m], cap[m], sub["date"].astype(str).to_numpy()[m],
                        "%s_%s_%s_roi_d" % (sport, label, win_name))
        tid = sink.add({"family": "proxy_roi", "test": "%s_%s_%s_roi" % (sport, label, win_name),
                        "variant": label, "window": win_name, "n": n,
                        "effect": roi, "p_value": rg["p"], "p_value_date": rd["p"],
                        "ci_game": [rg["lo"], rg["hi"]], "ci_date": [rd["lo"], rd["hi"]]})
        out.append({"sport": sport, "variant": label, "window": win_name, "n": n,
                    "price_kind": price_kind, "hit_rate": float(y_side[m].mean()),
                    "mean_ask": float(ask[m].mean()), "roi_post_fee": roi,
                    "roi_pre_fee": float((y_side[m] - ask[m]).sum() / ask[m].sum()),
                    "roi_ci95_game": [rg["lo"], rg["hi"]], "roi_ci95_date": [rd["lo"], rd["hi"]],
                    "p_roi_game": rg["p"], "p_roi_date": rd["p"], "test_ids": [tid]})
    return out


# ----------------------------------------------------------------------------------------------
# Forward real-ask check (zero refit)
# ----------------------------------------------------------------------------------------------
def parse_nba_gid(gid, abbrev_set):
    s = str(gid)
    rest = s[7:]
    for la, lb in [(3, 3), (2, 3), (3, 2), (2, 2), (4, 3), (3, 4)]:
        if len(rest) == la + lb and rest[:la] in abbrev_set and rest[la:] in abbrev_set:
            return rest[:la], rest[la:]
    return None, None


def forward_nba(nba_all, nba_oos_final, final_model, sink):
    fwd = pd.read_parquet(FWD)
    fw = fwd[fwd["sport"].astype(str).str.upper() == "NBA"].copy()
    audit = {"rows_loaded": int(len(fw)), "date_min": str(fw["date"].min()), "date_max": str(fw["date"].max())}
    market_map = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
    fw["stat"] = fw["market"].astype(str).map(market_map)
    fw = fw[fw["stat"].notna()].copy()
    for c in ["line", "ask", "fair", "hit"]:
        fw[c] = pd.to_numeric(fw[c], errors="coerce")
    fw["side"] = fw["side"].astype(str).str.upper()
    fw = fw[fw["side"].isin(["YES", "NO"]) & fw["hit"].isin([0, 1]) &
            np.isfinite(fw["ask"]) & fw["ask"].gt(0) & fw["ask"].lt(1) &
            np.isfinite(fw["fair"]) & fw["fair"].gt(0) & fw["fair"].lt(1)].copy()
    # historical team aliases
    base_abbrev = set(nba_all["team"].astype(str).unique()) | set(nba_all["opp"].astype(str).unique())
    alias = {"UTAH": "UTA", "WSH": "WAS", "SA": "SAS", "NO": "NOP", "NY": "NYK", "GS": "GSW"}
    fwd_set = set(alias.get(t, t) for t in base_abbrev) | set(base_abbrev)
    # latest history row per player/stat for archetype features and team
    hist = nba_all.sort_values("date")
    latest_player = hist.groupby("player_l", sort=False).tail(1).set_index("player_l")
    latest_ps = hist.groupby(["player_l", "stat"], sort=False).tail(1).set_index(["player_l", "stat"])
    # latest team style profile (most recent season available, 2025-26) for opponent cluster mapping
    last_season = hist["season"].max()
    ls = hist[hist["season"].eq(last_season)]
    team_style = ls.groupby("opp", sort=False)[final_model["style_cols"]].mean()
    style_cols = final_model["style_cols"]
    sc_s = final_model["style"]["scaler"]
    km_s = final_model["style"]["kmeans"]
    ar_cols = final_model["arch_cols"]
    med_a = np.array(final_model["arch"]["medians"])
    sc_a = final_model["arch"]["scaler"]
    km_a = final_model["arch"]["kmeans"]
    dvp_cols = final_model["dvp_cols"]
    rows = []
    for i, r in fw.iterrows():
        pl = str(r["entity"]).lower().strip()
        if pl not in latest_player.index:
            continue
        hp = latest_player.loc[pl]
        if isinstance(hp, pd.DataFrame):
            hp = hp.iloc[-1]
        team_hist = str(hp["team"])
        a, b = parse_nba_gid(r["gid"], fwd_set)
        if a is None:
            continue
        team_alias = alias.get(team_hist, team_hist)
        if team_alias == a:
            opp_team = b
        elif team_alias == b:
            opp_team = a
        else:
            # traded/renamed: try matching historical opp or skip
            continue
        opp_base = None
        for tb in base_abbrev:
            if alias.get(tb, tb) == opp_team:
                opp_base = tb
                break
        if opp_base is None or opp_base not in team_style.index:
            continue
        sv = team_style.loc[opp_base, style_cols].to_numpy(float)[None, :]
        cluster = int(km_s.predict(sc_s.transform(sv))[0])
        stat = r["stat"]
        key = (pl, stat)
        hps = latest_ps.loc[key] if key in latest_ps.index else hp
        if isinstance(hps, pd.DataFrame):
            hps = hps.iloc[-1]
        av = np.array([[float(hps[c]) if pd.notna(hps[c]) else med_a[j]
                        for j, c in enumerate(ar_cols)]])
        arch = int(km_a.predict(sc_a.transform(av))[0])
        cell = "%d_%d" % (cluster, arch)
        fm = final_model["stats"].get(stat)
        if fm is None:
            continue
        cell_eb = float(fm["cell_eb"].get(cell, 0.0))
        side_yes = r["side"] == "YES"
        p_mkt_side = float(r["fair"])
        p_mkt_over = p_mkt_side if side_yes else 1.0 - p_mkt_side
        # forward rows lack opponent DvP stat; neutral 1.0 (documented limitation)
        D = np.array([[1.0 for _ in dvp_cols]])
        theta = np.array(fm["theta_shrunk"])
        X = np.column_stack([np.ones(1), D, np.array([cell_eb])])
        p_over = float(predict_logistic_offset(theta, X, np.array([logit(p_mkt_over)]))[0])
        p_side = p_over if side_yes else 1.0 - p_over
        rows.append({"sport": "NBA", "date": str(r["date"]), "gid": str(r["gid"]),
                     "season": "2026-27", "stat": stat, "market": str(r["market"]),
                     "player": str(r["entity"]), "line": float(r["line"]), "side": r["side"],
                     "outcome": int(r["hit"]), "ask": float(r["ask"]), "fair_side": p_mkt_side,
                     "p_market_side": p_mkt_side, "p_model_side": float(p_side),
                     "p_market_over": p_mkt_over, "p_model_over": p_over,
                     "y_over": int(r["hit"]) if side_yes else 1 - int(r["hit"]),
                     "p_market": p_mkt_over, "p_model": p_over,
                     "cluster": cluster, "arch": arch, "cell_eb": cell_eb})
    out = pd.DataFrame(rows)
    audit["rows_mapped"] = int(len(out))
    audit["coverage"] = float(len(out) / max(len(fw), 1))
    audit["fwd_rows_with_prop_markets"] = int(len(fw))
    log("NBA forward mapped=%d / %d (cov=%.3f)" % (len(out), len(fw), audit["coverage"]))
    return out, audit


def parse_gid_date(gid):
    s = str(gid)
    try:
        return dt.datetime.strptime(s[:7], "%y%b%d").strftime("%Y-%m-%d")
    except Exception:
        return None


def forward_nhl(final_model, sink):
    fwd = pd.read_parquet(FWD)
    fw = fwd[(fwd["sport"].astype(str).str.upper() == "NHL") & (fwd["market"].astype(str) == "points")].copy()
    audit = {"rows_loaded": int(len(fw)), "date_min": str(fw["date"].min()), "date_max": str(fw["date"].max())}
    for c in ["line", "ask", "fair", "hit"]:
        fw[c] = pd.to_numeric(fw[c], errors="coerce")
    fw["side"] = fw["side"].astype(str).str.upper()
    fw = fw[fw["side"].isin(["YES", "NO"]) & fw["hit"].isin([0, 1]) &
            np.isfinite(fw["ask"]) & fw["ask"].gt(0) & fw["ask"].lt(1) &
            np.isfinite(fw["fair"]) & fw["fair"].gt(0) & fw["fair"].lt(1)].copy()
    ds = pd.read_parquet(NHL_DS)
    ds["date"] = ds["date"].astype(str).str[:10]
    ds = ds[ds["season"].eq("2026-27")].copy()
    for col in ["toi_prior", "pp_toi_prior", "pp_share_prior", "point_rate60_prior",
                "sog_rate60_prior", "opp_team_ga10", "opp_team_sog_a10", "close_tot", "pos_D"]:
        ds[col] = pd.to_numeric(ds[col], errors="coerce")
    ds["last"] = ds["name"].astype(str).str.lower().str.split().str[-1]
    ds["first_init"] = ds["name"].astype(str).str.lower().str[0]
    ds["date"] = ds["date"].astype(str)
    ds_by_date = {d: g for d, g in ds.groupby("date", sort=False)}
    style_cols = final_model["style_cols"]
    sc_s = final_model["style"]["scaler"]
    km_s = final_model["style"]["kmeans"]
    ar_cols = final_model["arch_cols"]
    med_a = np.array(final_model["arch"]["medians"])
    sc_a = final_model["arch"]["scaler"]
    km_a = final_model["arch"]["kmeans"]
    dvp_cols = final_model["dvp_cols"]
    fm = final_model["stats"].get("points")
    rows = []
    for i, r in fw.iterrows():
        pk = re.sub(r"[^a-z]", "", str(r["player_key"]).lower())
        date = parse_gid_date(r["gid"]) or str(r["date"])
        cand = ds_by_date.get(date)
        if cand is None or len(cand) == 0:
            continue
        # match player by date + name: pk endswith initial+lastname
        m = None
        for j, dr in cand.iterrows():
            tail = dr["first_init"] + dr["last"]
            if pk.endswith(tail):
                m = dr
                break
        if m is None:
            continue
        sv = np.array([[float(m[c]) if pd.notna(m[c]) else 0.0 for c in style_cols]])
        cluster = int(km_s.predict(sc_s.transform(sv))[0])
        av = np.array([[float(m[c]) if pd.notna(m[c]) else med_a[k] for k, c in enumerate(ar_cols)]])
        arch = int(km_a.predict(sc_a.transform(av))[0])
        cell = "%d_%d" % (cluster, arch)
        cell_eb = float(fm["cell_eb"].get(cell, 0.0))
        side_yes = r["side"] == "YES"
        p_mkt_side = float(r["fair"])
        p_mkt_over = p_mkt_side if side_yes else 1.0 - p_mkt_side
        D = np.array([[float(m[c]) if pd.notna(m[c]) else 0.0 for c in dvp_cols]])
        theta = np.array(fm["theta_shrunk"])
        X = np.column_stack([np.ones(1), D, np.array([cell_eb])])
        p_over = float(predict_logistic_offset(theta, X, np.array([logit(p_mkt_over)]))[0])
        p_side = p_over if side_yes else 1.0 - p_over
        rows.append({"sport": "NHL", "date": str(r["date"]), "gid": str(r["gid"]),
                     "season": "2026-27", "stat": "points", "market": "points",
                     "player": str(r["entity"]), "line": float(r["line"]), "side": r["side"],
                     "outcome": int(r["hit"]), "ask": float(r["ask"]), "fair_side": p_mkt_side,
                     "p_market_side": p_mkt_side, "p_model_side": float(p_side),
                     "p_market_over": p_mkt_over, "p_model_over": p_over,
                     "y_over": int(r["hit"]) if side_yes else 1 - int(r["hit"]),
                     "p_market": p_mkt_over, "p_model": p_over,
                     "cluster": cluster, "arch": arch, "cell_eb": cell_eb})
    out = pd.DataFrame(rows)
    audit["rows_mapped"] = int(len(out))
    audit["coverage"] = float(len(out) / max(len(fw), 1))
    log("NHL forward mapped=%d / %d (cov=%.3f)" % (len(out), len(fw), audit["coverage"]))
    return out, audit


def forward_eval(fwd_df, sport, sink):
    if len(fwd_df) == 0:
        return {"n": 0, "coverage": 0.0}
    y_over = fwd_df["y_over"].to_numpy(float)
    pm_over = fwd_df["p_market_over"].to_numpy(float)
    po_over = fwd_df["p_model_over"].to_numpy(float)
    bm = brier(po_over, y_over)
    bk = brier(pm_over, y_over)
    bd = (po_over - y_over) ** 2 - (pm_over - y_over) ** 2
    g = fwd_df["gid"].astype(str).to_numpy()
    d = fwd_df["date"].astype(str).to_numpy()
    bg = boot_mean(bd, g, "%s_fwd_brier_g" % sport)
    bdd = boot_mean(bd, d, "%s_fwd_brier_d" % sport)
    tid_b = sink.add({"family": "forward", "test": "%s_fwd_brier_delta" % sport,
                      "variant": "cluster_arch_shrunk", "window": "Dec2026_fwd",
                      "n": int(len(fwd_df)), "effect": float(bd.mean()),
                      "p_value": max(bg["p"], bdd["p"]), "p_value_date": bdd["p"],
                      "ci_game": [bg["lo"], bg["hi"]], "ci_date": [bdd["lo"], bdd["hi"]]})
    # real-ask ROI: bet model side when p_model_side > p_market_side
    pdiff = fwd_df["p_model_side"].to_numpy(float) - fwd_df["p_market_side"].to_numpy(float)
    m = pdiff > 0
    ask = fwd_df["ask"].to_numpy(float)[m]
    hit = fwd_df["outcome"].to_numpy(float)[m]
    fee = fee_per_contract(ask)
    net = hit - ask - fee
    cap = ask + fee
    n = int(m.sum())
    if n > 0:
        roi = float(net.sum() / cap.sum())
        rg = boot_ratio(net, cap, fwd_df["gid"].astype(str).to_numpy()[m], "%s_fwd_roi_g" % sport)
        rd = boot_ratio(net, cap, fwd_df["date"].astype(str).to_numpy()[m], "%s_fwd_roi_d" % sport)
        tid_r = sink.add({"family": "forward", "test": "%s_fwd_realask_roi" % sport,
                          "variant": "cluster_arch_shrunk", "window": "Dec2026_fwd", "n": n,
                          "effect": roi, "p_value": max(rg["p"], rd["p"]), "p_value_date": rd["p"],
                          "ci_game": [rg["lo"], rg["hi"]], "ci_date": [rd["lo"], rd["hi"]]})
        roi_rec = {"n_bets": n, "hit_rate": float(hit.mean()), "mean_ask": float(ask.mean()),
                   "roi_post_fee": roi, "roi_pre_fee": float((hit - ask).sum() / ask.sum()),
                   "roi_ci95_game": [rg["lo"], rg["hi"]], "roi_ci95_date": [rd["lo"], rd["hi"]],
                   "p_roi_game": rg["p"], "p_roi_date": rd["p"], "test_ids": [tid_r]}
    else:
        roi_rec = {"n_bets": 0}
    return {"n": int(len(fwd_df)), "date_min": str(fwd_df["date"].min()),
            "date_max": str(fwd_df["date"].max()), "price_kind": "kalshi_ask_real",
            "brier_model": bm, "brier_market": bk, "brier_delta": bm - bk,
            "brier_delta_ci95_game": [bg["lo"], bg["hi"]],
            "brier_delta_ci95_date": [bdd["lo"], bdd["hi"]],
            "brier_delta_p_game": bg["p"], "brier_delta_p_date": bdd["p"],
            "brier_test_ids": [tid_b], "roi": roi_rec}


# ----------------------------------------------------------------------------------------------
# Frozen evaluator and blind recompute
# ----------------------------------------------------------------------------------------------
def write_preds_csv(df, path):
    out = pd.DataFrame({
        "outcome": pd.to_numeric(df["y"], errors="coerce").astype(int),
        "date": df["date"].astype(str).to_numpy(),
        "gid": df["gid"].astype(str).to_numpy(),
        "p_market": pd.to_numeric(df["p_market"], errors="coerce").astype(float).to_numpy(),
        "p_model": pd.to_numeric(df["p_model"], errors="coerce").astype(float).to_numpy(),
        "season": df["season"].astype(str).to_numpy(),
        "stat": df["stat"].astype(str).to_numpy(),
        "fold": df["fold"].astype(str).to_numpy(),
    })
    ok = (out["outcome"].isin([0, 1]) & np.isfinite(out["p_market"]) &
          out["p_market"].gt(0) & out["p_market"].lt(1) &
          np.isfinite(out["p_model"]) & out["p_model"].gt(0) & out["p_model"].lt(1))
    out = out[ok].copy()
    out.to_csv(path, index=False)
    return len(out)


def run_frozen_eval(preds_df, variant_id, status="discard"):
    if len(preds_df) == 0:
        return {"variant_id": variant_id, "status": "skipped_empty", "n": 0}
    p = os.path.join(VAR_DIR, variant_id + ".csv")
    n = write_preds_csv(preds_df, p)
    if n == 0:
        return {"variant_id": variant_id, "status": "skipped_empty", "n": 0}
    out_json = os.path.join(VAR_DIR, variant_id + "_eval.json")
    cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
           "--preds", p, "--study-id", STUDY, "--variant-id", variant_id,
           "--status", status, "--liquidity", "taker", "--stake", "contract",
           "--out", out_json, "--bootstrap", "1000"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return {"variant_id": variant_id, "status": "error", "returncode": r.returncode,
                "stderr": r.stderr[-500:], "stdout": r.stdout[-500:]}
    with open(out_json) as f:
        res = json.load(f)
    met = res["metrics"]
    rec = {"variant_id": variant_id, "status": "logged", "n": met.get("n"),
           "brier": met.get("brier"), "brier_market": met.get("brier_market"),
           "brier_skill_vs_market": met.get("brier_skill_vs_market"),
           "log_loss": met.get("log_loss"), "log_loss_market": met.get("log_loss_market"),
           "roi_post_fee": met.get("roi_post_fee"), "roi_pre_fee": met.get("roi_pre_fee"),
           "hit_rate": met.get("hit_rate"),
           "roi_post_fee_boot95_cluster": met.get("roi_post_fee_boot95_cluster"),
           "p_value_roi_post_fee_le0": met.get("p_value_roi_post_fee_le0"),
           "eval_json": os.path.relpath(out_json, HERE)}
    if os.path.exists(p):
        os.remove(p)
    return rec


# ----------------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------------
def main():
    t0 = time.time()
    sink = TestSink()
    nba, nba_audit = prepare_nba()
    nhl, nhl_audit = prepare_nhl()
    log("data: NBA rows=%d, NHL rows=%d" % (len(nba), len(nhl)))

    nba_res = run_sport(nba, "NBA", NBA_FOLDS, NBA_STYLE, NBA_ARCH, NBA_DVP, "opp",
                        K_NBA_STYLE, K_NBA_ARCH, NBA_STATS, sink)
    log("NBA folds done: %d oos rows, tests=%d" % (len(nba_res["oos"]), len(sink.tests)))
    nhl_res = run_sport(nhl, "NHL", NHL_FOLDS, NHL_STYLE, NHL_ARCH, NHL_DVP, "opp",
                        K_NHL_STYLE, K_NHL_ARCH, NHL_STATS, sink)
    log("NHL folds done: %d oos rows, tests=%d" % (len(nhl_res["oos"]), len(sink.tests)))

    # ---------------- evaluation: calibration + proxy ROI ----------------
    all_calib = {}
    all_roi = {}
    for sport, res, folds in [("NBA", nba_res, NBA_FOLDS), ("NHL", nhl_res, NHL_FOLDS)]:
        oos = res["oos"]
        wins = []
        for fd in folds:
            wins.append((fd["fold"], oos["fold"].eq(fd["fold"]).to_numpy()))
        wins.append(("pooled_OOS", np.ones(len(oos), dtype=bool)))
        calib = calibration_block(oos, sport, wins, sink)
        roi = []
        for variant in VARIANTS:
            roi += proxy_roi_block(oos, sport, wins, sink, "p_model_" + variant, variant, "proxy")
        all_calib[sport] = calib
        all_roi[sport] = roi
        res["oos_eval"] = {"windows": [w[0] for w in wins], "calibration": calib, "proxy_roi": roi}
        log("%s eval done: calib rows=%d, tests=%d" % (sport, len(calib), len(sink.tests)))

    # ---------------- forward real-ask sanity check (zero refit) ----------------
    fwd_nba_df, fwd_nba_audit = forward_nba(nba, None, nba_res["final_model"], sink)
    fwd_nhl_df, fwd_nhl_audit = forward_nhl(nhl_res["final_model"], sink)
    fwd_nba_eval = forward_eval(fwd_nba_df, "NBA", sink)
    fwd_nhl_eval = forward_eval(fwd_nhl_df, "NHL", sink)
    fwd_nba_eval["audit"] = fwd_nba_audit
    fwd_nhl_eval["audit"] = fwd_nhl_audit
    log("forward done: tests=%d" % len(sink.tests))

    # ---------------- frozen evaluator for every variant ----------------
    frozen = []
    # NBA/NHL per fold and pooled, each variant
    for sport, res, folds in [("NBA", nba_res, NBA_FOLDS), ("NHL", nhl_res, NHL_FOLDS)]:
        oos = res["oos"]
        slices = [(fd["fold"], oos["fold"].eq(fd["fold"]).to_numpy()) for fd in folds]
        slices.append(("pooled", np.ones(len(oos), dtype=bool)))
        for wname, mask in slices:
            sub = oos[mask].reset_index(drop=True)
            for variant in VARIANTS:
                if len(sub) == 0:
                    continue
                dfp = sub.copy()
                dfp["p_model"] = sub["p_model_" + variant].to_numpy(float)
                vid = "%s_%s_%s" % (sport.lower(), wname.lower(), variant)
                frozen.append(run_frozen_eval(dfp, vid, "keep" if (wname == "pooled" and variant == "cluster_arch_shrunk") else "discard"))
    # forward headline variants
    if len(fwd_nba_df):
        dfp = fwd_nba_df.copy()
        dfp["y"] = dfp["y_over"]
        dfp["fold"] = "fwd"
        frozen.append(run_frozen_eval(dfp, "nba_fwd_cluster_arch_shrunk", "keep"))
    if len(fwd_nhl_df):
        dfp = fwd_nhl_df.copy()
        dfp["y"] = dfp["y_over"]
        dfp["fold"] = "fwd"
        frozen.append(run_frozen_eval(dfp, "nhl_fwd_cluster_arch_shrunk", "keep"))
    log("frozen evaluator done: %d variants" % len(frozen))

    # ---------------- headline preds CSV + blind recompute ----------------
    headline_pool = nba_res["oos"].copy()
    headline_pool["p_model"] = headline_pool["p_model_cluster_arch_shrunk"].to_numpy(float)
    n_saved = write_preds_csv(headline_pool, OUT_PREDS)
    # frozen eval headline numbers from the pooled shrunk variant log
    headline_eval = next((r for r in frozen if r["variant_id"] == "nba_pooled_cluster_arch_shrunk"), {})
    claims = {k: headline_eval.get(k) for k in ["n", "hit_rate", "brier", "brier_market",
                                                "brier_skill_vs_market", "roi_post_fee"]}
    with open(CLAIMS_JSON, "w") as f:
        json.dump(claims, f, indent=2)
    blind = {"headline_slice": "NBA pooled OOS cluster_arch_shrunk", "claims": claims}
    r = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"),
                        "--preds", OUT_PREDS, "--claimed", CLAIMS_JSON], capture_output=True, text=True)
    blind["returncode"] = r.returncode
    blind["status"] = "PROMOTE_OK" if r.returncode == 0 else "PROMOTE_BLOCKED"
    blind["stdout_tail"] = r.stdout[-800:]
    blind["stderr_tail"] = r.stderr[-400:]
    # NHL pooled headline blind check on a temp file (removed after)
    nhl_headline = nhl_res["oos"].copy()
    nhl_headline["p_model"] = nhl_headline["p_model_cluster_arch_shrunk"].to_numpy(float)
    tmp_preds = os.path.join(WORK, "_tmp_nhl_headline.csv")
    tmp_claims = os.path.join(WORK, "_tmp_nhl_headline_claims.json")
    write_preds_csv(nhl_headline, tmp_preds)
    nh_eval = next((r for r in frozen if r["variant_id"] == "nhl_pooled_cluster_arch_shrunk"), {})
    nh_claims = {k: nh_eval.get(k) for k in ["n", "hit_rate", "brier", "brier_market",
                                             "brier_skill_vs_market", "roi_post_fee"]}
    with open(tmp_claims, "w") as f:
        json.dump(nh_claims, f, indent=2)
    r2 = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"),
                         "--preds", tmp_preds, "--claimed", tmp_claims], capture_output=True, text=True)
    blind["nhl_returncode"] = r2.returncode
    blind["nhl_status"] = "PROMOTE_OK" if r2.returncode == 0 else "PROMOTE_BLOCKED"
    for p in (tmp_preds, tmp_claims):
        if os.path.exists(p):
            os.remove(p)
    log("blind recompute: NBA=%s, NHL=%s" % (blind["status"], blind["nhl_status"]))

    # ---------------- multiplicity ----------------
    pvals = [t["p_value"] for t in sink.tests]
    q_bh = bh_q(pvals)
    q_holm = holm_q(pvals)
    for t, qb, qh in zip(sink.tests, q_bh, q_holm):
        t["q_bh"] = float(qb) if np.isfinite(qb) else None
        t["q_holm"] = float(qh) if np.isfinite(qh) else None
    n_bh = int(np.sum(np.isfinite(q_bh) & (q_bh <= 0.05)))
    n_holm = int(np.sum(np.isfinite(q_holm) & (q_holm <= 0.05)))
    log("multiplicity: tests=%d BH_sig=%d Holm_sig=%d" % (len(sink.tests), n_bh, n_holm))

    # ---------------- verdict ----------------
    forward_pos_edge = False
    for fe_res in (fwd_nba_eval, fwd_nhl_eval):
        roi = fe_res.get("roi", {})
        if (roi.get("n_bets", 0) >= 50 and roi.get("roi_post_fee") is not None and
                roi["roi_post_fee"] > 0 and roi["roi_ci95_game"][0] > 0 and roi["roi_ci95_date"][0] > 0):
            forward_pos_edge = True
    # calibration improvement gate (headline shrunk vs dvp_only, pooled, both CIs < 0)
    deployable = False
    for sport in ("NBA", "NHL"):
        for rec in all_calib[sport]:
            if (rec["sport"] == sport and rec["variant"] == "cluster_arch_shrunk" and
                    rec["window"] == "pooled_OOS" and
                    rec.get("brier_delta_vs_dvp") is not None and
                    rec["brier_delta_vs_dvp"] < 0 and
                    rec["brier_delta_vs_dvp_ci95_game"][1] < 0 and
                    rec["brier_delta_vs_dvp_ci95_date"][1] < 0):
                deployable = True
    if forward_pos_edge and blind["status"] == "PROMOTE_OK" and n_bh > 0:
        verdict = "EDGE"
    elif deployable and blind["status"] == "PROMOTE_OK":
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # ---------------- assemble output ----------------
    out = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "runtime_seconds": round(time.time() - t0, 1),
        "hypothesis": "EB-shrunk opponent-style-cluster x player-archetype residuals have tau > 0 and next-season persistence beyond position-level DvP.",
        "data": {"nba": nba_audit, "nhl": nhl_audit},
        "folds": {"NBA": nba_res["folds"], "NHL": nhl_res["folds"]},
        "tau": {"NBA": nba_res["tau"], "NHL": nhl_res["tau"]},
        "results": {"NBA": nba_res["oos_eval"], "NHL": nhl_res["oos_eval"]},
        "forward_dec2026": {"NBA": fwd_nba_eval, "NHL": fwd_nhl_eval},
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "multiplicity": {"n_tests": len(sink.tests), "bh_significant": n_bh, "holm_significant": n_holm,
                         "frozen_variants_tried": len(frozen),
                         "note": "BH and Holm computed over every test in tests list, including baselines, discarded variants and forward checks."},
        "tests": sink.tests,
        "verdict": verdict,
        "headline_preds_csv": os.path.basename(OUT_PREDS),
        "headline_preds_rows": int(n_saved),
        "why_it_missed": "See report verdict section.",
        "next_hypothesis": "See report verdict section.",
    }
    with open(OUT_JSON, "w") as f:
        json.dump(sanitize(out), f, indent=2)
    log("wrote JSON %s; verdict=%s runtime=%.1fs" % (OUT_JSON, verdict, time.time() - t0))

    # store compact summary for report writer
    summary = {
        "verdict": verdict, "n_tests": len(sink.tests), "bh": n_bh, "holm": n_holm,
        "runtime": round(time.time() - t0, 1), "n_saved": n_saved,
        "nba": nba_audit, "nhl": nhl_audit,
        "nba_tau": nba_res["tau"], "nhl_tau": nhl_res["tau"],
        "nba_folds": nba_res["folds"], "nhl_folds": nhl_res["folds"],
        "nba_calib": all_calib["NBA"], "nhl_calib": all_calib["NHL"],
        "nba_roi": all_roi["NBA"], "nhl_roi": all_roi["NHL"],
        "fwd_nba": fwd_nba_eval, "fwd_nhl": fwd_nhl_eval,
        "blind": blind, "frozen_count": len(frozen),
        "headline_eval": headline_eval, "nh_eval": nh_eval,
    }
    with open(os.path.join(WORK, "summary.json"), "w") as f:
        json.dump(sanitize(summary), f, indent=2)


if __name__ == "__main__":
    main()
