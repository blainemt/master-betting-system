#!/usr/bin/env python3
"""GH-037 conformal lower-bound abstention study (research-only).

Runs on Agent37 or locally. Reads reduced inputs from $AGENT37_INPUT_DIR/inputs
(or ./inputs next to this script) and writes gh037_results.json plus small CSV
summaries to $AGENT37_OUTPUT_DIR (or ./out).

Guardrails: read-only inputs, no SQLite, no live APIs/secrets, ET slate dates,
Nov 28-29 excluded everywhere, translated_main_fair excluded (not present in
the reduced historical inputs), exact cent-rounded Kalshi taker fee.
"""
from __future__ import annotations

import json
import math
import os
import time
import traceback
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")
os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

SEED = 20261237
B = 1000
FEE_RATE = 0.07
ALPHA = 0.10
TAU_DAYS = 30.0

HERE = Path(__file__).resolve().parent
IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE)))
if (IN_DIR / "inputs").is_dir():
    IN_DIR = IN_DIR / "inputs"
if not (IN_DIR / "kalshi_85_95.parquet").exists():
    IN_DIR = HERE / "inputs"
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE / "out")))
OUT_DIR.mkdir(parents=True, exist_ok=True)


# ----------------------------------------------------------------------------- helpers
def fee_arr(p):
    p = np.asarray(p, float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def clip01(x, eps=1e-6):
    return np.clip(np.asarray(x, float), eps, 1.0 - eps)


def logit(p):
    p = clip01(p)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def drop_nov28_29(dates):
    s = pd.to_datetime(pd.Series(dates).astype(str), errors="coerce")
    return ~s.dt.strftime("%m-%d").isin(["11-28", "11-29"])


def cp_lower(k, n, alpha):
    """Exact one-sided Clopper-Pearson lower confidence bound."""
    if n is None or n <= 0 or k <= 0:
        return 0.0
    if k >= n:
        return float(alpha ** (1.0 / n))
    return float(beta_dist.ppf(alpha, k, n - k + 1.0))


def cp_upper(k, n, alpha):
    if n is None or n <= 0 or k >= n:
        return 1.0
    if k <= 0:
        return float(1.0 - alpha ** (1.0 / n))
    return float(beta_dist.ppf(1.0 - alpha, k + 1.0, n - k))


def finite_quantile(sorted_vals, level):
    n = len(sorted_vals)
    if n == 0:
        return math.inf
    k = int(math.ceil(level * n))
    k = min(max(k, 1), n)
    return float(sorted_vals[k - 1])


def split_conformal_signed(p_cal, y_cal, p_test, alpha=ALPHA):
    """One-sided split conformal lower/upper bounds on P(Y=1) using s = p - y."""
    p_cal = np.asarray(p_cal, float)
    y_cal = np.asarray(y_cal, float)
    p_test = np.asarray(p_test, float)
    n = len(p_cal)
    if n < 5:
        return np.zeros_like(p_test), np.ones_like(p_test)
    level = min(1.0, math.ceil((n + 1) * (1.0 - alpha)) / n)
    s = np.sort(p_cal - y_cal)
    q_lo = finite_quantile(s, level)
    s_hi = np.sort(y_cal - p_cal)
    q_hi = finite_quantile(s_hi, level)
    L = np.clip(p_test - q_lo, 0.0, 1.0)
    U = np.clip(p_test + q_hi, 0.0, 1.0)
    return L, U


def _wq(scores_sorted, cumw, W, target_frac):
    if target_frac >= 1.0 or W <= 0:
        return math.inf
    idx = int(np.searchsorted(cumw, target_frac * W, side="left"))
    idx = min(max(idx, 0), len(scores_sorted) - 1)
    return float(scores_sorted[idx])


def weighted_conformal_signed(p_cal, y_cal, dates_cal, p_test, dates_test,
                              alpha=ALPHA, tau_days=TAU_DAYS):
    """Weighted split conformal (recency weights by slate date); test weight 1."""
    p_cal = np.asarray(p_cal, float)
    y_cal = np.asarray(y_cal, float)
    p_test = np.asarray(p_test, float)
    dc = pd.to_datetime(pd.Series(dates_cal)).to_numpy().astype("datetime64[D]").astype(int)
    dt = pd.to_datetime(pd.Series(dates_test)).to_numpy().astype("datetime64[D]").astype(int)
    s = p_cal - y_cal
    s_hi = y_cal - p_cal
    L = np.zeros(len(p_test))
    U = np.ones(len(p_test))
    if len(p_cal) < 5:
        return L, U
    for day in np.unique(dt):
        mask = dt == day
        delta = np.maximum(0.0, day - dc)
        w = np.exp(-delta / max(tau_days, 1e-6))
        W = float(w.sum())
        if W <= 0:
            continue
        # weighted conformal target includes test weight 1
        target_signed = (1.0 - alpha) * (W + 1.0) / W
        order = np.argsort(s, kind="mergesort")
        cumw = np.cumsum(w[order])
        q_lo = _wq(s[order], cumw, W, target_signed)
        if not np.isfinite(q_lo):
            L[mask] = 0.0
        else:
            L[mask] = np.clip(p_test[mask] - q_lo, 0.0, 1.0)
        order2 = np.argsort(s_hi, kind="mergesort")
        cumw2 = np.cumsum(w[order2])
        q_hi = _wq(s_hi[order2], cumw2, W, target_signed)
        if not np.isfinite(q_hi):
            U[mask] = 1.0
        else:
            U[mask] = np.clip(p_test[mask] + q_hi, 0.0, 1.0)
    return L, U


def isotonic_point(score_fit, y_fit, score_eval, out_clip=True):
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip")
    iso.fit(np.asarray(score_fit, float), np.asarray(y_fit, float))
    return np.clip(iso.predict(np.asarray(score_eval, float)), 0.0, 1.0)


def signflip_p(cluster_vals, B=B, seed=SEED):
    v = np.asarray([x for x in cluster_vals if np.isfinite(x)], float)
    if len(v) < 3:
        return float("nan")
    rng = np.random.default_rng(seed)
    obs = float(np.mean(v))
    flips = rng.choice([-1.0, 1.0], size=(B, len(v)))
    null = (flips * v).mean(axis=1)
    return float((null >= obs).mean())


def boot_cluster_metrics(df, cluster_col, B=B, seed=SEED):
    """Cluster bootstrap for mean edge and ROI (net / stake)."""
    if df is None or len(df) == 0:
        return {}
    g = df.groupby(cluster_col, sort=False).agg(net=("net", "sum"), stake=("stake", "sum"), n=("net", "size"))
    net = g["net"].to_numpy(float)
    stake = g["stake"].to_numpy(float)
    cnt = g["n"].to_numpy(float)
    G = len(net)
    out = {
        "n_clusters": int(G),
        "edge": float(df["net"].mean()),
        "roi": float(df["net"].sum() / df["stake"].sum()) if df["stake"].sum() > 0 else float("nan"),
    }
    if G >= 2:
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, G, size=(B, G))
        bnet = net[idx].sum(axis=1)
        bstake = stake[idx].sum(axis=1)
        bcnt = cnt[idx].sum(axis=1)
        bedge = bnet / bcnt
        broi = bnet / bstake
        out["edge_ci"] = [float(np.quantile(bedge, 0.025)), float(np.quantile(bedge, 0.975))]
        out["roi_ci"] = [float(np.quantile(broi, 0.025)), float(np.quantile(broi, 0.975))]
        out["p_edge"] = float((bedge <= 0).mean())
        out["p_roi"] = float((broi <= 0).mean())
    else:
        out["edge_ci"] = [float("nan"), float("nan")]
        out["roi_ci"] = [float("nan"), float("nan")]
        out["p_edge"] = float("nan")
        out["p_roi"] = float("nan")
    # sign-flip cluster p (cluster-mean edge)
    cm = (g["net"] / g["n"]).to_numpy(float)
    out["p_edge_signflip"] = signflip_p(cm, B=B, seed=seed)
    cr = (g["net"] / g["stake"]).to_numpy(float)
    out["p_roi_signflip"] = signflip_p(cr, B=B, seed=seed)
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if len(idx) == 0:
        return out.tolist()
    order = idx[np.argsort(p[idx])]
    m = len(order)
    prev = 1.0
    for rank in range(m, 0, -1):
        k = order[rank - 1]
        val = min(prev, p[k] * m / rank)
        out[k] = min(1.0, val)
        prev = val
    return out.tolist()


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.flatnonzero(np.isfinite(p))
    if len(ok) == 0:
        return out.tolist()
    order = ok[np.argsort(p[ok])]
    prev = 0.0
    for rank, k in enumerate(order, 1):
        val = max(prev, min(1.0, p[k] * (len(ok) - rank + 1)))
        out[k] = val
        prev = val
    return out.tolist()


def eval_selection(df, mask, cluster_col="date", game_col=None):
    d = df.loc[mask].copy() if mask is not None else df.copy()
    if len(d) == 0:
        return {"n": int(len(df)), "n_selected": 0, "abstention": 1.0 if mask is not None else 0.0}
    res = {
        "n": int(len(df)),
        "n_selected": int(len(d)),
        "abstention": float(1.0 - len(d) / len(df)) if len(df) else 1.0,
        "sel_hit": float(d["hit"].mean()),
        "sel_ask": float(d["ask"].mean()),
        "sel_fee": float(d["fee"].mean()),
        "edge": float(d["net"].mean()),
        "roi": float(d["net"].sum() / d["stake"].sum()),
    }
    res.update(boot_cluster_metrics(d, cluster_col))
    if game_col and game_col in d.columns:
        gm = boot_cluster_metrics(d, game_col)
        res["game_edge_ci"] = gm.get("edge_ci")
        res["game_roi_ci"] = gm.get("roi_ci")
        res["p_edge_game"] = gm.get("p_edge")
        res["p_roi_game"] = gm.get("p_roi")
    return res


def coverage_stats(df, L, U=None):
    y = df["hit"].to_numpy(float)
    L = np.asarray(L, float)
    cov_low = float(np.mean((L <= 0.0) | (y >= 1.0 - 1e-12)))
    out = {"lower_coverage": cov_low}
    if U is not None:
        U = np.asarray(U, float)
        out["interval_coverage"] = float(np.mean((L <= y + 1e-12) & (y <= U + 1e-12)))
    return out


def lgb_offset_fit_predict(fit_df, cal_df, test_df, num_feats, cat_feats,
                           market_col="ask", n_estimators=150, seed=SEED):
    import lightgbm as lgb
    Xs = []
    for d in (fit_df, cal_df, test_df):
        X = pd.DataFrame(index=d.index)
        for c in num_feats:
            if c in d.columns:
                X[c] = pd.to_numeric(d[c], errors="coerce")
            else:
                X[c] = np.nan
        for c in cat_feats:
            if c in d.columns:
                X[c] = d[c].astype(str).fillna("NA")
            else:
                X[c] = "NA"
        Xs.append(X)
    Xfit, Xcal, Xtest = Xs
    for c in cat_feats:
        cats = pd.Index(sorted(set(Xfit[c].unique()) | set(Xcal[c].unique()) | set(Xtest[c].unique())))
        for X in (Xfit, Xcal, Xtest):
            X[c] = pd.Categorical(X[c], categories=cats).codes.astype(int)
    init_fit = logit(fit_df[market_col].to_numpy(float))
    init_cal = logit(cal_df[market_col].to_numpy(float))
    init_test = logit(test_df[market_col].to_numpy(float))
    params = dict(
        objective="binary", learning_rate=0.05, num_leaves=31,
        min_child_samples=100, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.8, reg_lambda=1.0, n_jobs=2, verbose=-1,
        seed=seed, deterministic=True, force_row_wise=True,
    )
    ds = lgb.Dataset(Xfit, label=fit_df["hit"].to_numpy(float), init_score=init_fit,
                     categorical_feature=cat_feats, free_raw_data=False)
    model = lgb.train(params, ds, num_boost_round=n_estimators)
    p_cal = sigmoid(model.predict(Xcal, raw_score=True) + init_cal)
    p_test = sigmoid(model.predict(Xtest, raw_score=True) + init_test)
    return p_cal, p_test


def lgb_quantile_fit_predict(fit_df, cal_df, test_df, feats, cat_feats, target, tau,
                             n_estimators=150, seed=SEED):
    import lightgbm as lgb
    Xs = []
    for d in (fit_df, cal_df, test_df):
        X = pd.DataFrame(index=d.index)
        for c in feats:
            if c in d.columns:
                X[c] = pd.to_numeric(d[c], errors="coerce")
            else:
                X[c] = np.nan
        for c in cat_feats:
            X[c] = d[c].astype(str).fillna("NA") if c in d.columns else "NA"
        Xs.append(X)
    Xfit, Xcal, Xtest = Xs
    for c in cat_feats:
        cats = pd.Index(sorted(set(Xfit[c].unique()) | set(Xcal[c].unique()) | set(Xtest[c].unique())))
        for X in (Xfit, Xcal, Xtest):
            X[c] = pd.Categorical(X[c], categories=cats).codes.astype(int)
    params = dict(
        objective="quantile", alpha=float(tau), learning_rate=0.05, num_leaves=31,
        min_child_samples=100, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.8, reg_lambda=1.0, n_jobs=2, verbose=-1,
        seed=seed, deterministic=True, force_row_wise=True,
    )
    ds = lgb.Dataset(Xfit, label=fit_df[target].to_numpy(float),
                     categorical_feature=cat_feats, free_raw_data=False)
    model = lgb.train(params, ds, num_boost_round=n_estimators)
    return model.predict(Xcal), model.predict(Xtest)


def cqr_bounds(q_cal, y_cal, q_test, alpha=ALPHA):
    """One-sided CQR lower (Q_tau - q) and upper (Q_{1-tau} + q)."""
    n = len(q_cal)
    level = min(1.0, math.ceil((n + 1) * (1.0 - alpha)) / n)
    s_low = np.sort(q_cal - y_cal)
    q_low = finite_quantile(s_low, level)
    L = q_test - q_low
    return L, q_low


def cqr_upper(qhi_cal, y_cal, qhi_test, alpha=ALPHA):
    n = len(qhi_cal)
    level = min(1.0, math.ceil((n + 1) * (1.0 - alpha)) / n)
    s_hi = np.sort(y_cal - qhi_cal)
    q_hi = finite_quantile(s_hi, level)
    U = qhi_test + q_hi
    return U, q_hi


# ----------------------------------------------------------------------------- ARM 1: real Kalshi 85-95 extract
def run_kalshi_extract():
    df = pd.read_parquet(IN_DIR / "kalshi_85_95.parquet")
    df = df.drop(columns=[c for c in ["fee", "net", "stake"] if c in df.columns])
    df = df[drop_nov28_29(df["date"]).to_numpy()].copy()
    df["date"] = df["date"].astype(str)
    df["hit"] = pd.to_numeric(df["outcome_hit"], errors="coerce").astype(float)
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce").astype(float)
    df["bid"] = pd.to_numeric(df["bid"], errors="coerce").astype(float)
    df = df.dropna(subset=["date", "sport", "ask", "hit"]).reset_index(drop=True)
    df["fee"] = fee_arr(df["ask"].to_numpy())
    df["net"] = df["hit"] - df["ask"] - df["fee"]
    df["stake"] = df["ask"] + df["fee"]
    df["band"] = pd.cut(df["ask"], [0.849, 0.90, 0.93, 0.95], labels=["85-90", "90-93", "93-95"])
    df["band"] = df["band"].astype(str)
    blocks = [
        ("B0", "2025-01-01", "2026-09-30"),
        ("B1", "2026-10-01", "2026-10-20"),
        ("B2", "2026-10-21", "2026-10-31"),
        ("B3", "2026-11-01", "2026-11-15"),
        ("B4", "2026-11-16", "2026-11-30"),
        ("B5", "2026-12-01", "2026-12-31"),
    ]
    df["block"] = "NA"
    for name, lo, hi in blocks:
        df.loc[(df["date"] >= lo) & (df["date"] <= hi), "block"] = name
    test_blocks = [b[0] for b in blocks[1:]]
    df_test = df[df["block"].isin(test_blocks)].copy()
    summary = {
        "data": {
            "n_rows": int(len(df)),
            "n_dates": int(df["date"].nunique()),
            "date_min": str(df["date"].min()),
            "date_max": str(df["date"].max()),
            "n_test_rows": int(len(df_test)),
            "n_test_dates": int(df_test["date"].nunique()),
            "nov28_29_excluded": True,
            "fee_rule": "ceil(0.07*p*(1-p)*100)/100",
            "price_source": "real Kalshi ask/bid (kalshi_legs_85_95 extract)",
        },
        "block_counts": {b[0]: int((df["block"] == b[0]).sum()) for b in blocks},
        "methods": {},
    }
    # collect pooled OOS predictions per method
    methods = ["raw", "point_iso", "split_ask_0.05", "split_ask_0.10", "split_ask_0.20",
               "split_iso_0.10", "weighted_ask_0.10", "weighted_iso_0.10",
               "mondrian_sport_band_nb_0.10", "mondrian_sport_leg_nb_0.10",
               "lgbm_point", "lgbm_split_0.10", "lgbm_weighted_0.10"]
    pooled = {m: [] for m in methods}
    fold_diag = []
    for tb in test_blocks:
        test = df[df["block"] == tb].reset_index(drop=True).copy()
        earlier = df[df["block"] != "NA"].copy()
        earlier = earlier[earlier["block"] < tb]
        if len(test) == 0 or len(earlier) < 30:
            continue
        edates = sorted(earlier["date"].unique())
        cut_idx = max(1, int(len(edates) * 0.70))
        fit_dates = set(edates[:cut_idx])
        cal_dates = set(edates[cut_idx:]) or set(edates[-1:])
        fit = earlier[earlier["date"].isin(fit_dates)].copy()
        cal = earlier[earlier["date"].isin(cal_dates)].copy()
        if len(cal) < 20:
            # fallback: last 30% of rows by date
            cal = earlier[earlier["date"] >= edates[min(cut_idx, len(edates) - 1)]].copy()
            fit = earlier[earlier["date"] < edates[min(cut_idx, len(edates) - 1)]].copy()
        y_cal = cal["hit"].to_numpy(float)
        # point isotonic on ask
        p_cal_iso = isotonic_point(fit["ask"], fit["hit"], cal["ask"])
        p_test_iso = isotonic_point(fit["ask"], fit["hit"], test["ask"])
        # direct split / weighted conformal on ask (no iso)
        Ls = {}
        Us = {}
        Ls["raw"] = np.zeros(len(test))
        Us["raw"] = np.ones(len(test))
        sel = {}
        sel["raw"] = np.ones(len(test), dtype=bool)
        for a in (0.05, 0.10, 0.20):
            L, U = split_conformal_signed(cal["ask"].to_numpy(float), y_cal,
                                          test["ask"].to_numpy(float), alpha=a)
            Ls[f"split_ask_{a:.2f}"] = L
            Us[f"split_ask_{a:.2f}"] = U
        L, U = split_conformal_signed(p_cal_iso, y_cal, p_test_iso, alpha=0.10)
        Ls["split_iso_0.10"] = L
        Us["split_iso_0.10"] = U
        L, U = weighted_conformal_signed(cal["ask"].to_numpy(float), y_cal, cal["date"],
                                         test["ask"].to_numpy(float), test["date"],
                                         alpha=0.10, tau_days=TAU_DAYS)
        Ls["weighted_ask_0.10"] = L
        Us["weighted_ask_0.10"] = U
        L, U = weighted_conformal_signed(p_cal_iso, y_cal, cal["date"], p_test_iso,
                                         test["date"], alpha=0.10, tau_days=TAU_DAYS)
        Ls["weighted_iso_0.10"] = L
        Us["weighted_iso_0.10"] = U
        Ls["point_iso"] = np.clip(p_test_iso, 0.0, 1.0)
        Us["point_iso"] = np.ones(len(test))
        sel["point_iso"] = p_test_iso > (test["ask"].to_numpy() + test["fee"].to_numpy())
        for k in Ls:
            if k == "raw":
                continue
            sel[k] = Ls[k] > (test["ask"].to_numpy() + test["fee"].to_numpy())
        # Mondrian binomial NB lower bounds
        for cell_name, cols in [("mondrian_sport_band_nb_0.10", ["sport", "band"]),
                                ("mondrian_sport_leg_nb_0.10", ["sport", "leg_type"])]:
            L_m = np.zeros(len(test))
            for key, g in test.groupby(cols, dropna=False):
                if not isinstance(key, tuple):
                    key = (key,)
                mcal = cal
                for c, v in zip(cols, key):
                    mcal = mcal[mcal[c] == v]
                if len(mcal) < 10:
                    mcal = cal
                k_ = float(np.sum(mcal["hit"].to_numpy(float)))
                n_ = float(len(mcal))
                L_m[g.index.to_numpy()] = cp_lower(k_, n_, 0.10)
            Ls[cell_name] = L_m
            sel[cell_name] = L_m > (test["ask"].to_numpy() + test["fee"].to_numpy())
        # LightGBM offset model on extract features
        num_feats = ["bid", "spread", "quote_minutes_before_start", "log_minutes"]
        test["spread"] = test["ask"] - test["bid"]
        cal["spread"] = cal["ask"] - cal["bid"]
        fit["spread"] = fit["ask"] - fit["bid"]
        for d in (fit, cal, test):
            d["log_minutes"] = np.log1p(pd.to_numeric(d["quote_minutes_before_start"], errors="coerce").fillna(30.0))
        cat_feats = ["sport", "stat_family", "leg_type", "side"]
        try:
            p_cal_lgb, p_test_lgb = lgb_offset_fit_predict(fit, cal, test, num_feats, cat_feats,
                                                           market_col="ask", n_estimators=150)
        except Exception as e:
            p_cal_lgb = p_cal_iso
            p_test_lgb = p_test_iso
            fold_diag.append({"fold": tb, "lgbm_error": str(e)})
        Ls["lgbm_point"] = p_test_lgb
        sel["lgbm_point"] = p_test_lgb > (test["ask"].to_numpy() + test["fee"].to_numpy())
        L, U = split_conformal_signed(p_cal_lgb, y_cal, p_test_lgb, alpha=0.10)
        Ls["lgbm_split_0.10"] = L
        sel["lgbm_split_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        L, U = weighted_conformal_signed(p_cal_lgb, y_cal, cal["date"], p_test_lgb,
                                         test["date"], alpha=0.10, tau_days=TAU_DAYS)
        Ls["lgbm_weighted_0.10"] = L
        sel["lgbm_weighted_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        # record fold diagnostics
        fold_diag.append({
            "fold": tb, "n_fit": int(len(fit)), "n_cal": int(len(cal)), "n_test": int(len(test)),
            "fit_dates": int(fit["date"].nunique()), "cal_dates": int(cal["date"].nunique()),
            "test_dates": int(test["date"].nunique()),
            "cal_hit": float(cal["hit"].mean()), "cal_ask": float(cal["ask"].mean()),
        })
        for m in methods:
            d = test.copy()
            d["L"] = np.asarray(Ls[m], float)
            d["U"] = np.asarray(Us.get(m, np.ones(len(test))), float)
            d["selected"] = sel[m]
            d["method"] = m
            d["fold"] = tb
            pooled[m].append(d)

    pooled_df = {m: pd.concat(v, ignore_index=True) for m, v in pooled.items() if v}
    # overall + per-sport + per-band metrics
    method_summary = {}
    primary_rows = []
    for m, d in pooled_df.items():
        ov = eval_selection(d, d["selected"], cluster_col="date", game_col="game")
        ov.update(coverage_stats(d, d["L"], d["U"]))
        ov["brier"] = float(np.mean((d["L"] * 0 + np.where(d["selected"], d["L"], 0) - d["hit"]) ** 2)) if False else None
        # store selected mask for per-sport
        by_sport = {}
        for s, g in d.groupby("sport"):
            by_sport[s] = eval_selection(g, g["selected"], cluster_col="date", game_col="game")
            by_sport[s]["n_sport"] = int(len(g))
        by_band = {}
        for b, g in d.groupby("band"):
            by_band[b] = eval_selection(g, g["selected"], cluster_col="date", game_col="game")
            by_band[b]["n_band"] = int(len(g))
        method_summary[m] = {"overall": ov, "by_sport": by_sport, "by_band": by_band}
        # BH family row (overall)
        primary_rows.append({"arm": "kalshi_85_95", "method": m, "scope": "ALL",
                             "n": ov.get("n", 0), "n_sel": ov.get("n_selected", 0),
                             "edge": ov.get("edge"), "p_edge": ov.get("p_edge_signflip", ov.get("p_edge"))})
        for s, sm in by_sport.items():
            primary_rows.append({"arm": "kalshi_85_95", "method": m, "scope": s,
                                 "n": sm.get("n_sport", sm.get("n", 0)), "n_sel": sm.get("n_selected", 0),
                                 "edge": sm.get("edge"), "p_edge": sm.get("p_edge_signflip", sm.get("p_edge"))})
    # BH over primary tests
    pvals = [r["p_edge"] for r in primary_rows]
    qs = bh_adjust(pvals)
    hs = holm_adjust(pvals)
    for r, q, h in zip(primary_rows, qs, hs):
        r["q_bh"] = q
        r["q_holm"] = h
    # overconfidence diagnostics raw by sport x 90+ band
    overconf = {}
    for s, g in df_test.groupby("sport"):
        g90 = g[g["ask"] >= 0.90]
        overconf[s] = {
            "all_n": int(len(g)), "all_hit": float(g["hit"].mean()), "all_ask": float(g["ask"].mean()),
            "all_edge": float(g["net"].mean()),
            "ge90_n": int(len(g90)), "ge90_hit": float(g90["hit"].mean()) if len(g90) else None,
            "ge90_ask": float(g90["ask"].mean()) if len(g90) else None,
            "ge90_edge": float(g90["net"].mean()) if len(g90) else None,
        }
    # gate abstention on NCAAB/NBA 90+ for primary methods
    gate_overconf = {}
    for m in ["point_iso", "split_ask_0.10", "weighted_ask_0.10", "mondrian_sport_band_nb_0.10",
              "lgbm_split_0.10", "lgbm_weighted_0.10"]:
        d = pooled_df.get(m)
        if d is None:
            continue
        gate_overconf[m] = {}
        for s in ("NCAAB", "NBA"):
            g = d[(d["sport"] == s) & (d["ask"] >= 0.90)]
            if len(g) == 0:
                continue
            gate_overconf[m][s] = {
                "n": int(len(g)), "selected": int(g["selected"].sum()),
                "abstention": float(1.0 - g["selected"].mean()),
                "raw_edge": float(g["net"].mean()),
                "sel_edge": float(g[g["selected"]]["net"].mean()) if g["selected"].any() else None,
            }
    summary.update({
        "folds": fold_diag,
        "methods": method_summary,
        "primary_tests": primary_rows,
        "overconfidence_raw_90plus": overconf,
        "gate_overconfidence_90plus": gate_overconf,
    })
    return summary, pooled_df


# ----------------------------------------------------------------------------- ARM 2: Dec-2026 F3 panel_entries
def run_panel_entries():
    pe = pd.read_parquet(IN_DIR / "panel_entries.parquet")
    pe = pe[drop_nov28_29(pe["slate_et"]).to_numpy()].copy()
    pe["date"] = pe["slate_et"].astype(str).str[:10]
    pe = pe[pe["horizon_min"] == 60].copy()
    pe = pe.dropna(subset=["ask", "hit", "sport"]).copy()
    pe["hit"] = pd.to_numeric(pe["hit"], errors="coerce").astype(float)
    pe["ask"] = pd.to_numeric(pe["ask"], errors="coerce").astype(float)
    pe["bid"] = pd.to_numeric(pe["bid"], errors="coerce").astype(float)
    pe["model_p"] = pd.to_numeric(pe["model_p"], errors="coerce")
    pe["model_p"] = pe["model_p"].fillna(pe["ask"]).clip(0.01, 0.99)
    pe["fee"] = fee_arr(pe["ask"].to_numpy())
    pe["net"] = pe["hit"] - pe["ask"] - pe["fee"]
    pe["stake"] = pe["ask"] + pe["fee"]
    pe["band"] = pd.cut(pe["ask"], [0.0, 0.5, 0.8, 0.9, 0.95, 1.0],
                        labels=["<50", "50-80", "80-90", "90-95", ">95"]).astype(str)
    total_legs = int(pe[["ticker", "side", "date"]].drop_duplicates().shape[0])
    dates = sorted(pe["date"].unique())
    # chronological blocks over 18 dates
    blocks = [
        ("B0", "2026-12-01", "2026-12-08"),
        ("B1", "2026-12-09", "2026-12-12"),
        ("B2", "2026-12-13", "2026-12-18"),
        ("B3", "2026-12-19", "2026-12-31"),
    ]
    pe["block"] = "NA"
    for name, lo, hi in blocks:
        pe.loc[(pe["date"] >= lo) & (pe["date"] <= hi), "block"] = name
    test_blocks = ["B1", "B2", "B3"]
    # primary evaluation in 80-95 band
    banddf = pe[(pe["ask"] >= 0.80) & (pe["ask"] <= 0.95)].copy()
    summary = {
        "data": {
            "n_entries_h60": int(len(pe)), "n_legs_h60": total_legs,
            "n_dates": int(pe["date"].nunique()), "date_min": str(pe["date"].min()),
            "date_max": str(pe["date"].max()),
            "n_band_80_95": int(len(banddf)), "band_dates": int(banddf["date"].nunique()),
            "f3_coverage_gate": bool(pe["date"].nunique() >= 15 and total_legs >= 23000),
            "source": "quote_time_log + forward_tracker/results.jsonl (via gh036 panel_entries)",
            "et_slate_dates": True,
        },
        "block_counts": {b[0]: int((pe["block"] == b[0]).sum()) for b in blocks},
        "methods": {},
    }
    methods = ["raw", "point_iso", "split_ask_0.10", "weighted_ask_0.10",
               "split_modelp_0.10", "weighted_modelp_0.10",
               "mondrian_sport_band_nb_0.10", "lgbm_point", "lgbm_split_0.10", "lgbm_weighted_0.10"]
    pooled = {m: [] for m in methods}
    fold_diag = []
    for tb in test_blocks:
        test = banddf[banddf["block"] == tb].reset_index(drop=True).copy()
        earlier = banddf[banddf["block"] != "NA"].copy()
        earlier = earlier[earlier["block"] < tb]
        if len(test) == 0 or len(earlier) < 30:
            continue
        edates = sorted(earlier["date"].unique())
        cut_idx = max(1, int(len(edates) * 0.70))
        fit_dates = set(edates[:cut_idx])
        cal_dates = set(edates[cut_idx:]) or set(edates[-1:])
        fit = earlier[earlier["date"].isin(fit_dates)].copy()
        cal = earlier[earlier["date"].isin(cal_dates)].copy()
        y_cal = cal["hit"].to_numpy(float)
        Ls, Us, sel = {}, {}, {}
        Ls["raw"] = np.zeros(len(test))
        Us["raw"] = np.ones(len(test))
        sel["raw"] = np.ones(len(test), dtype=bool)
        p_cal_iso = isotonic_point(fit["ask"], fit["hit"], cal["ask"])
        p_test_iso = isotonic_point(fit["ask"], fit["hit"], test["ask"])
        Ls["point_iso"] = np.clip(p_test_iso, 0.0, 1.0)
        Us["point_iso"] = np.ones(len(test))
        sel["point_iso"] = p_test_iso > (test["ask"].to_numpy() + test["fee"].to_numpy())
        for nm, pcal_, ptest_, cal_dates_, test_dates_, tau in [
            ("split_ask_0.10", cal["ask"].to_numpy(float), test["ask"].to_numpy(float), None, None, None),
            ("weighted_ask_0.10", cal["ask"].to_numpy(float), test["ask"].to_numpy(float), cal["date"], test["date"], 7.0),
            ("split_modelp_0.10", cal["model_p"].to_numpy(float), test["model_p"].to_numpy(float), None, None, None),
            ("weighted_modelp_0.10", cal["model_p"].to_numpy(float), test["model_p"].to_numpy(float), cal["date"], test["date"], 7.0),
        ]:
            if nm.startswith("weighted"):
                L, U = weighted_conformal_signed(pcal_, y_cal, cal_dates_, ptest_, test_dates_, alpha=0.10, tau_days=tau)
            else:
                L, U = split_conformal_signed(pcal_, y_cal, ptest_, alpha=0.10)
            Ls[nm] = L
            Us[nm] = U
            sel[nm] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        # model_p point admission
        # (add as separate method? keep point_modelp as point on model_p)
        # Mondrian sport x band
        cols = ["sport", "band"]
        L_m = np.zeros(len(test))
        for key, g in test.groupby(cols, dropna=False):
            if not isinstance(key, tuple):
                key = (key,)
            mcal = cal
            for c, v in zip(cols, key):
                mcal = mcal[mcal[c] == v]
            if len(mcal) < 10:
                mcal = cal
            L_m[g.index.to_numpy()] = cp_lower(float(mcal["hit"].sum()), float(len(mcal)), 0.10)
        Ls["mondrian_sport_band_nb_0.10"] = L_m
        Us["mondrian_sport_band_nb_0.10"] = np.ones(len(test))
        sel["mondrian_sport_band_nb_0.10"] = L_m > (test["ask"].to_numpy() + test["fee"].to_numpy())
        # LGBM offset model (ask offset)
        for d in (fit, cal, test):
            d["spread"] = d["ask"] - d["bid"]
            d["log_min"] = np.log1p(pd.to_numeric(d["minutes_to_tip"], errors="coerce").fillna(60.0))
        num_feats = ["bid", "spread", "minutes_to_tip", "log_min", "model_p", "line"]
        cat_feats = ["sport", "market_type", "side"]
        try:
            p_cal_lgb, p_test_lgb = lgb_offset_fit_predict(fit, cal, test, num_feats, cat_feats,
                                                           market_col="ask", n_estimators=150)
        except Exception as e:
            p_cal_lgb = p_cal_iso
            p_test_lgb = p_test_iso
            fold_diag.append({"fold": tb, "lgbm_error": str(e)})
        Ls["lgbm_point"] = p_test_lgb
        sel["lgbm_point"] = p_test_lgb > (test["ask"].to_numpy() + test["fee"].to_numpy())
        L, U = split_conformal_signed(p_cal_lgb, y_cal, p_test_lgb, alpha=0.10)
        Ls["lgbm_split_0.10"] = L
        sel["lgbm_split_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        L, U = weighted_conformal_signed(p_cal_lgb, y_cal, cal["date"], p_test_lgb,
                                         test["date"], alpha=0.10, tau_days=7.0)
        Ls["lgbm_weighted_0.10"] = L
        sel["lgbm_weighted_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        fold_diag.append({"fold": tb, "n_fit": int(len(fit)), "n_cal": int(len(cal)),
                          "n_test": int(len(test)), "fit_dates": int(fit["date"].nunique()),
                          "cal_dates": int(cal["date"].nunique()),
                          "test_dates": int(test["date"].nunique())})
        for m in methods:
            d = test.copy()
            d["L"] = np.asarray(Ls[m], float)
            d["U"] = np.asarray(Us.get(m, np.ones(len(test))), float)
            d["selected"] = sel[m]
            d["method"] = m
            d["fold"] = tb
            pooled[m].append(d)
    pooled_df = {m: pd.concat(v, ignore_index=True) for m, v in pooled.items() if v}
    method_summary = {}
    primary_rows = []
    for m, d in pooled_df.items():
        ov = eval_selection(d, d["selected"], cluster_col="date", game_col="gid")
        ov.update(coverage_stats(d, d["L"], d["U"]))
        by_sport = {s: eval_selection(g, g["selected"], cluster_col="date", game_col="gid")
                    for s, g in d.groupby("sport")}
        method_summary[m] = {"overall": ov, "by_sport": by_sport}
        primary_rows.append({"arm": "f3_panel_entries", "method": m, "scope": "ALL",
                             "n": ov.get("n", 0), "n_sel": ov.get("n_selected", 0),
                             "edge": ov.get("edge"), "p_edge": ov.get("p_edge_signflip", ov.get("p_edge"))})
        for s, sm in by_sport.items():
            primary_rows.append({"arm": "f3_panel_entries", "method": m, "scope": s,
                                 "n": sm.get("n", 0), "n_sel": sm.get("n_selected", 0),
                                 "edge": sm.get("edge"), "p_edge": sm.get("p_edge_signflip", sm.get("p_edge"))})
    pvals = [r["p_edge"] for r in primary_rows]
    qs = bh_adjust(pvals)
    hs = holm_adjust(pvals)
    for r, q, h in zip(primary_rows, qs, hs):
        r["q_bh"] = q
        r["q_holm"] = h
    overconf = {}
    for s, g in banddf.groupby("sport"):
        g90 = g[g["ask"] >= 0.90]
        overconf[s] = {
            "all_n": int(len(g)), "all_hit": float(g["hit"].mean()), "all_ask": float(g["ask"].mean()),
            "all_edge": float(g["net"].mean()),
            "ge90_n": int(len(g90)), "ge90_hit": float(g90["hit"].mean()) if len(g90) else None,
            "ge90_ask": float(g90["ask"].mean()) if len(g90) else None,
            "ge90_edge": float(g90["net"].mean()) if len(g90) else None,
        }
    summary.update({"folds": fold_diag, "methods": method_summary,
                    "primary_tests": primary_rows, "overconfidence_raw": overconf})
    return summary, pooled_df


# ----------------------------------------------------------------------------- ARM 3: real_distinct_legs
def run_real_distinct():
    r = pd.read_parquet(IN_DIR / "real_distinct_legs.parquet")
    # ET slate date from UTC game start (never slice raw UTC)
    st = pd.to_datetime(r["start"], utc=True, errors="coerce")
    slate = st.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    if "placed_date" in r.columns:
        pd_date = pd.to_datetime(r["placed_date"], errors="coerce").dt.strftime("%Y-%m-%d")
        slate = slate.where(st.notna(), pd_date)
    r["slate_et"] = slate
    r["date_from_placed_fallback"] = (st.isna() & slate.notna()).astype(int)
    r = r[drop_nov28_29(r["slate_et"]).to_numpy()].copy()
    r["date"] = r["slate_et"]
    r = r.dropna(subset=["price", "hit", "date"]).copy()
    r["ask"] = pd.to_numeric(r["price"], errors="coerce")
    r["hit"] = pd.to_numeric(r["hit"], errors="coerce").astype(float)
    r = r[(r["ask"] >= 0.80) & (r["ask"] <= 0.95)].reset_index(drop=True)
    r["fee"] = fee_arr(r["ask"].to_numpy())
    r["net"] = r["hit"] - r["ask"] - r["fee"]
    r["stake"] = r["ask"] + r["fee"]
    r["band"] = pd.cut(r["ask"], [0.799, 0.85, 0.90, 0.95], labels=["80-85", "85-90", "90-95"]).astype(str)
    r["is_holdout"] = r["is_holdout"].fillna(0).astype(int)
    blocks = [
        ("B0", "2026-01-01", "2026-11-30"),
        ("B1", "2026-12-01", "2026-12-15"),
        ("B2", "2026-12-16", "2026-12-26"),
        ("B3", "2026-12-27", "2026-12-31"),
    ]
    r["block"] = "NA"
    for name, lo, hi in blocks:
        r.loc[(r["date"] >= lo) & (r["date"] <= hi), "block"] = name
    summary = {
        "data": {"n": int(len(r)), "n_dates": int(r["date"].nunique()),
                 "date_min": str(r["date"].min()), "date_max": str(r["date"].max()),
                 "n_date_from_placed_fallback": int(r["date_from_placed_fallback"].sum()),
                 "holdout_n": int(r["is_holdout"].sum()),
                 "price_source": "real ticket legs extract (price, 80-95 band)",
                 "et_slate_dates": True},
        "block_counts": {b[0]: int((r["block"] == b[0]).sum()) for b in blocks},
        "methods": {},
    }
    methods = ["raw", "point_iso", "split_0.10", "weighted_0.10", "lgbm_point",
               "lgbm_split_0.10", "lgbm_weighted_0.10"]
    pooled = {m: [] for m in methods}
    fold_diag = []
    for tb in ["B1", "B2", "B3"]:
        test = r[r["block"] == tb].reset_index(drop=True).copy()
        earlier = r[r["block"] != "NA"].copy()
        earlier = earlier[earlier["block"] < tb]
        if len(test) == 0 or len(earlier) < 30:
            continue
        edates = sorted(earlier["date"].unique())
        cut_idx = max(1, int(len(edates) * 0.70))
        fit = earlier[earlier["date"].isin(set(edates[:cut_idx]))].copy()
        cal = earlier[earlier["date"].isin(set(edates[cut_idx:]))].copy()
        if len(cal) < 20:
            cal = earlier.tail(max(20, int(len(earlier) * 0.3))).copy()
            fit = earlier.iloc[: len(earlier) - len(cal)].copy()
        y_cal = cal["hit"].to_numpy(float)
        Ls, Us, sel = {}, {}, {}
        Ls["raw"] = np.zeros(len(test)); Us["raw"] = np.ones(len(test))
        sel["raw"] = np.ones(len(test), dtype=bool)
        p_cal_iso = isotonic_point(fit["ask"], fit["hit"], cal["ask"])
        p_test_iso = isotonic_point(fit["ask"], fit["hit"], test["ask"])
        Ls["point_iso"] = np.clip(p_test_iso, 0.0, 1.0)
        Us["point_iso"] = np.ones(len(test))
        sel["point_iso"] = p_test_iso > (test["ask"].to_numpy() + test["fee"].to_numpy())
        L, U = split_conformal_signed(cal["ask"], y_cal, test["ask"], alpha=0.10)
        Ls["split_0.10"] = L; Us["split_0.10"] = U
        sel["split_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        L, U = weighted_conformal_signed(cal["ask"], y_cal, cal["date"], test["ask"], test["date"],
                                         alpha=0.10, tau_days=14.0)
        Ls["weighted_0.10"] = L; Us["weighted_0.10"] = U
        sel["weighted_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        for d in (fit, cal, test):
            for c in ["lead_h", "rest_days", "b2b", "opp_b2b", "abs_spread", "base_l5_min",
                      "base_l10_min", "base_season_min", "base_n", "base_start_rate_l10",
                      "base_dnp_l5", "model_p", "cal_p"]:
                d[c] = pd.to_numeric(d[c], errors="coerce") if c in d.columns else np.nan
        num_feats = ["lead_h", "rest_days", "b2b", "opp_b2b", "abs_spread", "base_l5_min",
                     "base_l10_min", "base_season_min", "base_n", "base_start_rate_l10",
                     "base_dnp_l5", "model_p", "cal_p"]
        cat_feats = ["sport", "mtype", "side", "home_away"]
        try:
            p_cal_lgb, p_test_lgb = lgb_offset_fit_predict(fit, cal, test, num_feats, cat_feats,
                                                           market_col="ask", n_estimators=120)
        except Exception as e:
            p_cal_lgb = p_cal_iso; p_test_lgb = p_test_iso
            fold_diag.append({"fold": tb, "lgbm_error": str(e)})
        Ls["lgbm_point"] = p_test_lgb
        sel["lgbm_point"] = p_test_lgb > (test["ask"].to_numpy() + test["fee"].to_numpy())
        L, U = split_conformal_signed(p_cal_lgb, y_cal, p_test_lgb, alpha=0.10)
        Ls["lgbm_split_0.10"] = L
        sel["lgbm_split_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        L, U = weighted_conformal_signed(p_cal_lgb, y_cal, cal["date"], p_test_lgb, test["date"],
                                         alpha=0.10, tau_days=14.0)
        Ls["lgbm_weighted_0.10"] = L
        sel["lgbm_weighted_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
        fold_diag.append({"fold": tb, "n_fit": int(len(fit)), "n_cal": int(len(cal)),
                          "n_test": int(len(test)), "test_dates": int(test["date"].nunique())})
        for m in methods:
            d = test.copy()
            d["L"] = np.asarray(Ls[m], float)
            d["U"] = np.asarray(Us.get(m, np.ones(len(test))), float)
            d["selected"] = sel[m]
            d["method"] = m
            d["fold"] = tb
            pooled[m].append(d)
    pooled_df = {m: pd.concat(v, ignore_index=True) for m, v in pooled.items() if v}
    for m, d in pooled_df.items():
        ov = eval_selection(d, d["selected"], cluster_col="date", game_col="game_key")
        ov.update(coverage_stats(d, d["L"], d["U"]))
        by_sport = {s: eval_selection(g, g["selected"], cluster_col="date", game_col="game_key")
                    for s, g in d.groupby("sport")}
        summary["methods"][m] = {"overall": ov, "by_sport": by_sport}
    summary["folds"] = fold_diag
    return summary, pooled_df


# ----------------------------------------------------------------------------- ARM 4: historical multi-season walk-forward
HIST_FEATS = {
    "NBA": ["line", "alt_dist", "f_mean", "f_sd", "f_z", "f_min_mean", "f_min_sd",
            "f_pct_min24", "f_prior_over", "f_rest_days", "f_b2b", "f_three_in_four",
            "f_pace", "f_blowout", "f_blowout_rate", "f_alt_line", "f_prior_miss",
            "f_line_vs_modal", "f_n_prior"],
    "NCAAB": ["line", "alt_dist", "f_p_model", "f_p_market", "f_early", "f_min_games",
              "f_is_conf", "f_alt_line"],
    "NFL": ["line", "alt_dist", "f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
            "f_spread", "f_total", "f_implied", "f_abs_spread", "f_alt_line", "f_line_vs_modal"],
    "NHL": ["line", "alt_dist", "f_b2b", "f_toi", "f_pp_toi", "f_backup", "f_close_tot",
            "f_alt_line", "f_n_prior"],
}
HIST_FOLDS = {
    "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
    "NCAAB": [("F2", ["2024-25"], "2025-26")],
    "NFL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
    "NHL": [("F1", ["2023-24"], "2024-25")],
}


def run_historical():
    h = pd.read_parquet(IN_DIR / "hist_legs.parquet")
    h = h[h["price_source"].isin(["consensus_main", "book_contract", "book_game_contract"])].copy()
    h = h[drop_nov28_29(h["date"]).to_numpy()].copy()
    h["date"] = h["date"].astype(str)
    h["hit"] = pd.to_numeric(h["hit"], errors="coerce").astype(float)
    h["ask"] = pd.to_numeric(h["ask"], errors="coerce").astype(float)
    h["fair"] = pd.to_numeric(h["fair"], errors="coerce").astype(float)
    h = h.dropna(subset=["ask", "fair", "hit", "date", "season"]).reset_index(drop=True)
    h["fee"] = fee_arr(h["ask"].to_numpy())
    h["net"] = h["hit"] - h["ask"] - h["fee"]
    h["stake"] = h["ask"] + h["fee"]
    h["band"] = pd.cut(h["ask"], [0.0, 0.5, 0.8, 0.9, 0.95, 1.0],
                       labels=["<50", "50-80", "80-90", "90-95", ">95"]).astype(str)
    summary = {
        "data": {
            "n_rows": int(len(h)), "n_dates": int(h["date"].nunique()),
            "sports": {s: int(g["date"].nunique()) for s, g in h.groupby("sport")},
            "sport_rows": {s: int(len(g)) for s, g in h.groupby("sport")},
            "price_sources": {str(k): int(v) for k, v in h["price_source"].value_counts().items()},
            "translated_main_fair_rows": 0,
            "et_slate_dates": True,
            "note": "real-vig consensus_main + book prices (non-executable); reported separately from real Kalshi asks",
        },
        "folds": [],
        "methods": {},
        "cqr": {},
        "hist_band_counts": {},
    }
    for s, g in h.groupby("sport"):
        summary["hist_band_counts"][str(s)] = {str(k): int(v) for k, v in g["band"].value_counts().items()}
    pooled = []
    for sport, folds in HIST_FOLDS.items():
        sp = h[h["sport"] == sport].copy()
        feats = [c for c in HIST_FEATS[sport] if c in sp.columns]
        cat_feats = ["market", "side"]
        for fname, train_seasons, test_season in folds:
            train = sp[sp["season"].isin(train_seasons)].copy()
            test = sp[sp["season"] == test_season].reset_index(drop=True).copy()
            if len(test) == 0 or len(train) < 100:
                continue
            tdates = sorted(train["date"].unique())
            cut_idx = max(1, int(len(tdates) * 0.70))
            fit = train[train["date"].isin(set(tdates[:cut_idx]))].copy()
            cal = train[train["date"].isin(set(tdates[cut_idx:]))].copy()
            if len(cal) < 30:
                cal = train.tail(max(30, int(len(train) * 0.3))).copy()
                fit = train.iloc[: len(train) - len(cal)].copy()
            y_cal = cal["hit"].to_numpy(float)
            for d in (fit, cal, test):
                for c in feats:
                    d[c] = pd.to_numeric(d[c], errors="coerce")
                for c in ["line", "ask", "fair"]:
                    d[c] = pd.to_numeric(d[c], errors="coerce")
            Ls, Us, sel = {}, {}, {}
            Ls["raw"] = np.zeros(len(test)); Us["raw"] = np.ones(len(test))
            sel["raw"] = np.ones(len(test), dtype=bool)
            p_cal_iso = isotonic_point(fit["fair"], fit["hit"], cal["fair"])
            p_test_iso = isotonic_point(fit["fair"], fit["hit"], test["fair"])
            Ls["point_iso"] = np.clip(p_test_iso, 0.0, 1.0)
            Us["point_iso"] = np.ones(len(test))
            sel["point_iso"] = p_test_iso > (test["ask"].to_numpy() + test["fee"].to_numpy())
            L, U = split_conformal_signed(cal["fair"], y_cal, test["fair"], alpha=0.10)
            Ls["split_0.10"] = L; Us["split_0.10"] = U
            sel["split_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
            L, U = weighted_conformal_signed(cal["fair"], y_cal, cal["date"], test["fair"],
                                             test["date"], alpha=0.10, tau_days=30.0)
            Ls["weighted_0.10"] = L; Us["weighted_0.10"] = U
            sel["weighted_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
            # offset-over-market-logit LightGBM using fair as market offset
            lgb_ok = True
            try:
                p_cal_lgb, p_test_lgb = lgb_offset_fit_predict(
                    fit, cal, test, feats, cat_feats, market_col="fair", n_estimators=120)
            except Exception as e:
                p_cal_lgb = p_cal_iso; p_test_lgb = p_test_iso
                lgb_ok = False
                summary["folds"].append({"sport": sport, "fold": fname, "lgbm_error": str(e)})
            Ls["lgbm_point"] = p_test_lgb
            sel["lgbm_point"] = p_test_lgb > (test["ask"].to_numpy() + test["fee"].to_numpy())
            L, U = split_conformal_signed(p_cal_lgb, y_cal, p_test_lgb, alpha=0.10)
            Ls["lgbm_split_0.10"] = L
            sel["lgbm_split_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
            L, U = weighted_conformal_signed(p_cal_lgb, y_cal, cal["date"], p_test_lgb,
                                             test["date"], alpha=0.10, tau_days=30.0)
            Ls["lgbm_weighted_0.10"] = L
            sel["lgbm_weighted_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
            # Mondrian NB sport-market x band
            cells = ["market", "band"]
            L_m = np.zeros(len(test))
            for key, grp in test.groupby(cells, dropna=False):
                if not isinstance(key, tuple):
                    key = (key,)
                mcal = cal
                for c, v in zip(cells, key):
                    mcal = mcal[mcal[c] == v]
                if len(mcal) < 20:
                    mcal = cal
                L_m[grp.index.to_numpy()] = cp_lower(float(mcal["hit"].sum()), float(len(mcal)), 0.10)
            Ls["mondrian_nb_0.10"] = L_m
            Us["mondrian_nb_0.10"] = np.ones(len(test))
            sel["mondrian_nb_0.10"] = L_m > (test["ask"].to_numpy() + test["fee"].to_numpy())
            # Simple per-stat Normal distribution model (NBA f_mean/f_sd)
            if sport == "NBA":
                mu = pd.to_numeric(test["f_mean"], errors="coerce").to_numpy(float)
                sd = pd.to_numeric(test["f_sd"], errors="coerce").to_numpy(float)
                sd = np.where((~np.isfinite(sd)) | (sd <= 0), np.nan, sd)
                line = test["line"].to_numpy(float)
                from scipy.stats import norm
                p_over = np.where(np.isfinite(mu) & np.isfinite(sd),
                                  1.0 - norm.cdf((line - mu) / sd), np.nan)
                p_norm = np.where(test["side"].astype(str).str.lower().to_numpy() == "yes",
                                  p_over, 1.0 - p_over)
                p_norm = pd.Series(p_norm).fillna(cal["hit"].mean()).to_numpy()
                Ls["normal_dist_point"] = p_norm
                sel["normal_dist_point"] = p_norm > (test["ask"].to_numpy() + test["fee"].to_numpy())
                # split-conformal on normal p: calibrate via same distribution on cal
                mu_c = pd.to_numeric(cal["f_mean"], errors="coerce").to_numpy(float)
                sd_c = pd.to_numeric(cal["f_sd"], errors="coerce").to_numpy(float)
                sd_c = np.where((~np.isfinite(sd_c)) | (sd_c <= 0), np.nan, sd_c)
                line_c = cal["line"].to_numpy(float)
                p_over_c = np.where(np.isfinite(mu_c) & np.isfinite(sd_c),
                                    1.0 - norm.cdf((line_c - mu_c) / sd_c), np.nan)
                p_norm_c = np.where(cal["side"].astype(str).str.lower().to_numpy() == "yes",
                                    p_over_c, 1.0 - p_over_c)
                p_norm_c = pd.Series(p_norm_c).fillna(cal["hit"].mean()).to_numpy()
                L, U = split_conformal_signed(p_norm_c, y_cal, p_norm, alpha=0.10)
                Ls["normal_dist_split_0.10"] = L
                sel["normal_dist_split_0.10"] = L > (test["ask"].to_numpy() + test["fee"].to_numpy())
            for m, Larr in Ls.items():
                d = test.copy()
                d["L"] = np.asarray(Larr, float)
                d["U"] = np.asarray(Us.get(m, np.ones(len(test))), float)
                d["selected"] = sel[m]
                d["method"] = m
                d["fold"] = fname
                d["sport_fold"] = f"{sport}_{fname}"
                pooled.append(d)
            summary["folds"].append({
                "sport": sport, "fold": fname, "train_seasons": train_seasons,
                "test_season": test_season, "n_fit": int(len(fit)), "n_cal": int(len(cal)),
                "n_test": int(len(test)), "n_test_high": int((test["ask"] >= 0.80).sum()),
                "lgbm_ok": lgb_ok,
                "test_hit": float(test["hit"].mean()), "test_ask": float(test["ask"].mean()),
                "test_edge": float(test["net"].mean()),
                "test_high_edge": float(test[test["ask"] >= 0.80]["net"].mean())
                if (test["ask"] >= 0.80).any() else None,
            })
    if pooled:
        pdf = pd.concat(pooled, ignore_index=True)
        for m, d in pdf.groupby("method"):
            ov = eval_selection(d, d["selected"], cluster_col="date", game_col="gid")
            ov.update(coverage_stats(d, d["L"], d["U"]))
            hi = d[d["ask"] >= 0.80]
            hi_res = eval_selection(hi, hi["selected"], cluster_col="date", game_col="gid") if len(hi) else {}
            if len(hi):
                hi_res.update(coverage_stats(hi, hi["L"], hi["U"]))
            by_sport = {s: eval_selection(g, g["selected"], cluster_col="date", game_col="gid")
                        for s, g in d.groupby("sport")}
            hi_by_sport = {}
            for s, g in hi.groupby("sport"):
                hi_by_sport[s] = eval_selection(g, g["selected"], cluster_col="date", game_col="gid")
            summary["methods"][m] = {"overall": ov, "high_band_80_95": hi_res,
                                     "by_sport": by_sport, "high_by_sport": hi_by_sport}
        summary["hist_pooled_rows"] = int(len(pdf))
    return summary, (pd.concat(pooled, ignore_index=True) if pooled else None)


# ----------------------------------------------------------------------------- ARM 5: CQR count models (NBA/NFL/NHL hist + fs_nhl)
def run_cqr():
    out = {"hist_cqr": {}, "nhl_dataset_cqr": {}}
    h = pd.read_parquet(IN_DIR / "hist_legs.parquet")
    h = h[h["price_source"].isin(["consensus_main", "book_contract", "book_game_contract"])].copy()
    h = h[drop_nov28_29(h["date"]).to_numpy()].copy()
    h["date"] = h["date"].astype(str)
    h["hit"] = pd.to_numeric(h["hit"], errors="coerce").astype(float)
    h["ask"] = pd.to_numeric(h["ask"], errors="coerce").astype(float)
    h = h.dropna(subset=["actual", "line", "ask", "hit", "date", "season"]).reset_index(drop=True)
    h["fee"] = fee_arr(h["ask"].to_numpy())
    h["net"] = h["hit"] - h["ask"] - h["fee"]
    h["stake"] = h["ask"] + h["fee"]
    for sport, folds in [("NBA", [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]),
                         ("NFL", [("F1", ["2023-24"], "2024-25")]),
                         ("NHL", [("F1", ["2023-24"], "2024-25")])]:
        sp = h[h["sport"] == sport].copy()
        feats = [c for c in HIST_FEATS[sport] if c in sp.columns]
        cat_feats = ["market", "side"]
        for fname, tr, te in folds:
            train = sp[sp["season"].isin(tr)].copy()
            test = sp[sp["season"] == te].reset_index(drop=True).copy()
            if len(test) < 50 or len(train) < 100:
                continue
            tdates = sorted(train["date"].unique())
            cut_idx = max(1, int(len(tdates) * 0.70))
            fit = train[train["date"].isin(set(tdates[:cut_idx]))].copy()
            cal = train[train["date"].isin(set(tdates[cut_idx:]))].copy()
            if len(cal) < 30:
                cal = train.tail(max(30, int(len(train) * 0.3))).copy()
                fit = train.iloc[: len(train) - len(cal)].copy()
            for d in (fit, cal, test):
                for c in feats:
                    d[c] = pd.to_numeric(d[c], errors="coerce")
            y_cal = pd.to_numeric(cal["actual"], errors="coerce").to_numpy(float)
            y_test = pd.to_numeric(test["actual"], errors="coerce").to_numpy(float)
            line_test = pd.to_numeric(test["line"], errors="coerce").to_numpy(float)
            # lower quantile tau=0.10 -> 90% lower count bound
            try:
                q_cal_lo, q_test_lo = lgb_quantile_fit_predict(
                    fit, cal, test, feats, cat_feats, "actual", 0.10, n_estimators=120)
                q_cal_hi, q_test_hi = lgb_quantile_fit_predict(
                    fit, cal, test, feats, cat_feats, "actual", 0.90, n_estimators=120)
                Lc, qlo = cqr_bounds(q_cal_lo, y_cal, q_test_lo, alpha=0.10)
                Uc, qhi = cqr_upper(q_cal_hi, y_cal, q_test_hi, alpha=0.10)
                cov_lower = float(np.mean(y_test >= Lc - 1e-12))
                cov_upper = float(np.mean(y_test <= Uc + 1e-12))
                cov_int = float(np.mean((y_test >= Lc - 1e-12) & (y_test <= Uc + 1e-12)))
                side = test["side"].astype(str).str.lower().to_numpy()
                # implied probability lower bound: 0.90 if lower bound clears line for OVER,
                # or upper bound below line for UNDER
                Lprob = np.where(
                    ((side == "yes") & (Lc > line_test)) | ((side == "no") & (Uc < line_test)),
                    0.90, 0.0)
                sel = Lprob > (test["ask"].to_numpy() + test["fee"].to_numpy())
                d = test.copy()
                d["L"] = Lprob
                d["selected"] = sel
                res = eval_selection(d, d["selected"], cluster_col="date", game_col="gid")
                res.update({"count_lower_coverage": cov_lower, "count_upper_coverage": cov_upper,
                            "count_interval_coverage": cov_int, "q_lower": qlo, "q_upper": qhi,
                            "n_lower_clears_line": int(np.sum(Lprob > 0))})
                # high band subset
                hi = d[d["ask"] >= 0.80]
                if len(hi):
                    res["high_band"] = eval_selection(hi, hi["selected"], cluster_col="date", game_col="gid")
                out["hist_cqr"][f"{sport}_{fname}"] = res
            except Exception as e:
                out["hist_cqr"][f"{sport}_{fname}"] = {"error": str(e)}
    # fs_nhl_dataset CQR coverage
    n = pd.read_parquet(IN_DIR / "nhl_dataset.parquet")
    st = pd.to_datetime(n["start"], utc=True, errors="coerce")
    n["slate_et"] = st.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    n = n[drop_nov28_29(n["slate_et"]).to_numpy()].copy()
    n["date"] = n["slate_et"]
    nfeats = ["pos_D", "cur_toi", "cur_pp_toi", "pp_share", "cur_shifts", "toi_prior",
              "pp_toi_prior", "toi_prior3", "pp_toi_prior3", "n_prior", "rest", "b2b",
              "three_in_four", "home", "close_tot", "close_p_ml", "goal_rate60_prior",
              "assist_rate60_prior", "point_rate60_prior", "sog_rate60_prior",
              "goal_rate60_prior3", "point_rate60_prior3", "sog_rate60_prior3",
              "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10"]
    nfeats = [c for c in nfeats if c in n.columns]
    ncat = ["pos"]
    for target in ["y_points", "y_sog"]:
        for fname, tr, te in [("F1", ["2023-24"], "2024-25"),
                              ("F2", ["2023-24", "2024-25"], "2025-26")]:
            train = n[n["season"].isin(tr)].copy()
            test = n[n["season"] == te].reset_index(drop=True).copy()
            train = train.dropna(subset=[target] + nfeats)
            test = test.dropna(subset=[target] + nfeats)
            if len(test) < 50 or len(train) < 100:
                continue
            tdates = sorted(train["date"].unique())
            cut_idx = max(1, int(len(tdates) * 0.70))
            fit = train[train["date"].isin(set(tdates[:cut_idx]))].copy()
            cal = train[train["date"].isin(set(tdates[cut_idx:]))].copy()
            if len(cal) < 30:
                cal = train.tail(max(30, int(len(train) * 0.3))).copy()
                fit = train.iloc[: len(train) - len(cal)].copy()
            try:
                q_cal_lo, q_test_lo = lgb_quantile_fit_predict(
                    fit, cal, test, nfeats, ncat, target, 0.10, n_estimators=100)
                q_cal_hi, q_test_hi = lgb_quantile_fit_predict(
                    fit, cal, test, nfeats, ncat, target, 0.90, n_estimators=100)
                y_cal = cal[target].to_numpy(float)
                y_test = test[target].to_numpy(float)
                Lc, qlo = cqr_bounds(q_cal_lo, y_cal, q_test_lo, alpha=0.10)
                Uc, qhi = cqr_upper(q_cal_hi, y_cal, q_test_hi, alpha=0.10)
                out["nhl_dataset_cqr"][f"{target}_{fname}"] = {
                    "n_test": int(len(test)),
                    "lower_coverage": float(np.mean(y_test >= Lc - 1e-12)),
                    "upper_coverage": float(np.mean(y_test <= Uc + 1e-12)),
                    "interval_coverage": float(np.mean((y_test >= Lc - 1e-12) & (y_test <= Uc + 1e-12))),
                    "mean_width": float(np.mean(Uc - Lc)),
                    "q_lower": qlo, "q_upper": qhi,
                    "line_clears_frac_points_ge_1": float(np.mean(Lc > 0.5)),
                    "line_clears_frac_sog_ge_3": float(np.mean(Lc > 2.5)),
                }
            except Exception as e:
                out["nhl_dataset_cqr"][f"{target}_{fname}"] = {"error": str(e)}
    return out


# ----------------------------------------------------------------------------- main
def main():
    t0 = time.time()
    results = {
        "study": "GH-037",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_used": 0,
            "nov28_29_excluded": True,
            "et_slate_dates_for_utc_timestamps": True,
            "fee": "ceil(0.07*p*(1-p)*100)/100",
            "bootstrap_B": B,
        },
    }
    for name, fn in [("kalshi_85_95", run_kalshi_extract),
                     ("panel_entries_f3", run_panel_entries),
                     ("real_distinct", run_real_distinct),
                     ("historical", run_historical),
                     ("cqr", run_cqr)]:
        try:
            res = fn()
            if isinstance(res, tuple):
                results[name] = res[0]
            else:
                results[name] = res
            print(f"[ok] {name} elapsed={time.time()-t0:.1f}s", flush=True)
        except Exception as e:
            results[name] = {"error": str(e), "traceback": traceback.format_exc()[-2000:]}
            print(f"[err] {name}: {e}", flush=True)
    results["elapsed_s"] = round(time.time() - t0, 1)
    with open(OUT_DIR / "gh037_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    print("wrote", OUT_DIR / "gh037_results.json", flush=True)


if __name__ == "__main__":
    main()
