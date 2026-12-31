#!/usr/bin/env python3
"""
GB200-008 REFILL PASS 3 — NBA calibration upgrades (H_calibration).
Research only. Reads derived extract real_distinct_legs.parquet (read-only).

NEW variant families (not tested in pass 1 [GB200-008] or pass 2 [GB200-008_R2]):
  - regularized Platt toward identity (L2 prior slope->1, intercept->0)
  - intercept-only logit shift (slope fixed at 1), global and high-band-only
  - band-restricted recalibration (fit one map only on price in [0.80,0.95))
  - contextual recalibration: ridge logistic on model_p + pregame features,
    model_p + price + features, and shallow regularized gradient boosting
  - price recalibration on the primary NBA ticket universe (Platt/isotonic/shift)
  - hybrid: recalibrated model blended with price (fixed weights)
  - hierarchical empirical-Bayes grouped calibration (per-mtype2 / per-live
    group map shrunk toward global map)
  - red-team of pass-1 candidate shrink_price: new weight 0.75, band-fitted
    optimal weight, and high-band-only shrink.
Discovery = is_holdout==0, expanding walk-forward OOS on folds F2-F4.
Holdout = is_holdout==1, scored once with maps fitted on all discovery rows.
"""
import json
import math
import pickle
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
INPUT = Path("/workspace/master-betting/research/gb200_zero_miss/inputs")
HOLDOUT_START = "2026-12-28"
FOLD_MIN_N = 30
PRIMARY_MIN_N = 100


# ---------------------------------------------------------------- helpers
def clip_p(p, eps=1e-4):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))


def logloss(y, p):
    p = np.clip(np.asarray(p, dtype=float), 0.001, 0.999)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def bh_qvalues(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    q = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    idx = np.where(ok)[0]
    ps = p[idx]
    order = np.argsort(ps)
    m = len(ps)
    ranked = ps[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(ranked, 0.0, 1.0)
    q[idx] = out
    return q


def cluster_p(delta, clusters):
    """One-sided cluster-robust z p-value for mean(delta) > 0."""
    delta = np.asarray(delta, dtype=float)
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    if len(delta) == 0 or len(np.unique(cl)) < 2:
        return float("nan")
    df = pd.DataFrame({"d": delta, "c": cl})
    g = df.groupby("c")["d"].agg(["sum", "size"])
    m = len(g)
    n = int(g["size"].sum())
    if n == 0:
        return float("nan")
    mean = float(delta.mean())
    var = (m / (m - 1.0)) * float(((g["sum"] - g["size"] * mean) ** 2).sum()) / (n * n)
    if var <= 0:
        return 0.0 if mean > 0 else 1.0
    z = mean / math.sqrt(var)
    return float(1.0 - norm.cdf(z))


# ---------------------------------------------------------------- base maps
def fit_map(method, p, y, sw=None):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    if method == "isotonic":
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999)
        iso.fit(p, y, sample_weight=sw)
        return {"method": "isotonic", "x": [float(v) for v in iso.X_thresholds_],
                "yvals": [float(v) for v in iso.y_thresholds_]}
    if method == "platt":
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        lr.fit(logit(p).reshape(-1, 1), y, sample_weight=sw)
        return {"method": "platt", "coef": [float(lr.coef_[0][0])], "intercept": float(lr.intercept_[0])}
    if method == "beta":
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        lr.fit(X, y, sample_weight=sw)
        return {"method": "beta", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method == "shift_only":
        z = logit(p)

        def obj(b):
            return logloss(y, sigmoid(z + b))

        res = minimize_scalar(obj, bounds=(-3.0, 3.0), method="bounded")
        return {"method": "shift_only", "shift": float(res.x)}
    if method.startswith("platt_ridge_"):
        lam = float(method.split("platt_ridge_")[1])
        z = logit(p)
        n = len(z)

        def fg(theta):
            a, b = theta
            eta = a * z + b
            pr = sigmoid(eta)
            ll = -np.mean(y * np.log(np.clip(pr, 1e-9, 1)) + (1.0 - y) * np.log(np.clip(1.0 - pr, 1e-9, 1)))
            loss = ll + lam * ((a - 1.0) ** 2 + b * b)
            ga = float(np.mean((pr - y) * z)) + 2.0 * lam * (a - 1.0)
            gb = float(np.mean(pr - y)) + 2.0 * lam * b
            return loss, np.array([ga, gb])

        res = minimize(fg, x0=np.array([1.0, 0.0]), jac=True, method="L-BFGS-B",
                       bounds=[(0.05, 5.0), (-4.0, 4.0)])
        a, b = res.x
        return {"method": "platt_ridge", "lam": lam, "coef": [float(a)], "intercept": float(b)}
    raise ValueError(method)


def apply_map(mp, p, price=None):
    p = np.asarray(p, dtype=float)
    pc = clip_p(p)
    m = mp["method"]
    if m == "isotonic":
        x = np.asarray(mp["x"], dtype=float)
        yv = np.asarray(mp["yvals"], dtype=float)
        return np.clip(np.interp(pc, x, yv), 0.001, 0.999)
    if m == "platt" or m == "platt_ridge":
        return np.clip(sigmoid(mp["coef"][0] * logit(pc) + mp["intercept"]), 0.001, 0.999)
    if m == "beta":
        z = mp["coef"][0] * np.log(pc) + mp["coef"][1] * (-np.log(1.0 - pc)) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "shift_only":
        return np.clip(sigmoid(logit(pc) + mp["shift"]), 0.001, 0.999)
    raise ValueError(m)


def price_band_of(price):
    pr = np.asarray(price, dtype=float)
    b = np.full(len(pr), "lt080", dtype=object)
    b[(pr >= 0.80) & (pr < 0.85)] = "080_085"
    b[(pr >= 0.85) & (pr < 0.90)] = "085_090"
    b[(pr >= 0.90) & (pr < 0.95)] = "090_095"
    b[pr >= 0.95] = "ge095"
    return b


# ---------------------------------------------------------------- features (contextual)
BASE_FEATS = ["live", "prot", "lead_h", "rest_days", "b2b_num", "abs_spread",
              "base_l5_min", "base_l10_min", "base_season_min", "base_n",
              "base_start_rate_l10", "base_dnp_l5", "home_num", "side_no"]


def add_feature_cols(df):
    df = df.copy()
    df["live"] = df["live"].astype(str).str.lower().map({"true": 1.0, "false": 0.0})
    df["prot"] = df["prot"].astype(str).str.lower().map({"true": 1.0, "false": 0.0})

    def tf(v):
        s = str(v).lower()
        if s == "true":
            return 1.0
        if s == "false":
            return 0.0
        return np.nan

    df["b2b_num"] = df["b2b"].map(tf) if "b2b" in df else np.nan
    df["home_num"] = df["home_away"].astype(str).str.lower().map({"home": 1.0, "away": 0.0})
    df["side_no"] = (df["side"].astype(str).str.lower() == "no").astype(float)
    return df


def mtype_dummies(series, cats):
    s = series.fillna("unknown").astype(str).values
    return np.column_stack([(s == c).astype(float) for c in cats])


def build_ctx_matrix(df, spec):
    """spec holds medians/means/stds/cats/cols from the training fold."""
    cols = spec["cols"]
    X = np.array(df[cols].apply(pd.to_numeric, errors="coerce")
                 .to_numpy(dtype=float), dtype=float, copy=True)
    for j, c in enumerate(cols):
        col = X[:, j].copy()
        med = spec["medians"][c]
        col = np.where(np.isnan(col), med, col)
        X[:, j] = col
    X = (X - np.asarray(spec["means"])) / np.asarray(spec["stds"])
    dummies = mtype_dummies(df["mtype2"], spec["cats"])
    return np.column_stack([X, dummies]) if dummies.size else X


def prep_ctx_spec(tr, cols, cats):
    medians, means, stds = {}, [], []
    for c in cols:
        v = pd.to_numeric(tr[c], errors="coerce").astype(float)
        med = float(v.median()) if v.notna().any() else 0.0
        vv = v.fillna(med).to_numpy()
        medians[c] = med
        means.append(float(vv.mean()))
        stds.append(float(vv.std()) if float(vv.std()) > 0 else 1.0)
    return {"cols": cols, "cats": cats, "medians": medians, "means": means, "stds": stds}


# ---------------------------------------------------------------- variant fit/apply
def fit_variant(spec, tr):
    kind = spec["kind"]
    p = tr["p"].values
    y = tr["y"].values
    if kind == "global":
        return {"kind": "global", "mp": fit_map(spec["method"], p, y), "n_fit": int(len(tr))}
    if kind == "fitband":
        lo, hi = spec["band_lo"], spec["band_hi"]
        m = ((tr["price"].values >= lo) & (tr["price"].values < hi))
        if m.sum() < 50:
            m = np.ones(len(tr), dtype=bool)
        return {"kind": "global", "mp": fit_map(spec["method"], p[m], y[m]), "n_fit": int(m.sum())}
    if kind == "hier":
        gcol = spec["group_col"]
        k = float(spec["k"])
        groups = tr[gcol].astype(str).values
        obj = {"kind": "hier", "method": spec["method"], "group_col": gcol,
               "global": fit_map(spec["method"], p, y), "groups": {}, "n_fit": int(len(tr))}
        for g in np.unique(groups):
            gm = (groups == g)
            ng = int(gm.sum())
            if ng >= 40:
                obj["groups"][g] = {"mp": fit_map(spec["method"], p[gm], y[gm]),
                                    "w": float(ng / (ng + k))}
        return obj
    if kind == "stack_price":
        # shrink raw model toward price with fixed weight w: pred=(1-w)*p + w*price
        return {"kind": "shrink_price", "w": float(spec["w"]), "n_fit": int(len(tr))}
    if kind == "shrink_price_bandfit":
        # fit optimal LS blend weight w on training band rows only
        m = ((tr["price"].values >= 0.80) & (tr["price"].values < 0.95))
        if m.sum() < 50:
            m = np.ones(len(tr), dtype=bool)
        pm = np.asarray(p[m], dtype=float)
        pp = np.clip(tr["price"].values[m], 0.001, 0.999)
        yy = np.asarray(y[m], dtype=float)
        diff = pm - pp
        denom = float(np.sum(diff * diff))
        w = float(np.clip(np.sum(diff * (yy - pp)) / denom, 0.0, 1.0)) if denom > 0 else 0.0
        return {"kind": "shrink_price", "w": w, "n_fit": int(m.sum())}
    if kind == "shrink_price_highonly":
        return {"kind": "shrink_price_highonly", "w": float(spec["w"]),
                "threshold": float(spec["threshold"]), "n_fit": int(len(tr))}
    if kind == "price_recal":
        mp = fit_map(spec["method"], tr["price"].values, y)
        return {"kind": "price_recal", "mp": mp, "n_fit": int(len(tr))}
    if kind == "hybrid":
        mp = fit_map(spec["method"], p, y)
        return {"kind": "hybrid", "mp": mp, "w": float(spec["w"]), "n_fit": int(len(tr))}
    if kind in ("ctx_lr", "ctx_hgb"):
        cols = list(BASE_FEATS)
        if spec.get("use_price", False):
            cols = ["logit_p", "logit_price"] + cols
        else:
            cols = ["logit_p"] + cols
        cats = sorted(tr["mtype2"].fillna("unknown").astype(str).unique().tolist())
        t2 = tr.copy()
        t2["logit_p"] = logit(t2["p"].values)
        t2["logit_price"] = logit(t2["price"].values)
        spec_ctx = prep_ctx_spec(t2, cols, cats)
        X = build_ctx_matrix(t2, spec_ctx)
        if kind == "ctx_lr":
            lr = LogisticRegression(C=float(spec.get("C", 0.1)), solver="lbfgs", max_iter=4000)
            lr.fit(X, y)
            return {"kind": "ctx_lr", "ctx": spec_ctx, "coef": [float(c) for c in lr.coef_[0]],
                    "intercept": float(lr.intercept_[0]), "n_fit": int(len(tr))}
        hgb = HistGradientBoostingClassifier(
            loss="log_loss", max_depth=2, max_iter=80, learning_rate=0.05,
            min_samples_leaf=40, l2_regularization=2.0, early_stopping=False,
            random_state=0)
        hgb.fit(X, y)
        return {"kind": "ctx_hgb", "ctx": spec_ctx, "model": hgb, "n_fit": int(len(tr))}
    raise ValueError(kind)


def apply_variant(obj, df):
    p = np.asarray(df["p"].values, dtype=float)
    price = np.asarray(df["price"].values, dtype=float)
    kind = obj["kind"]
    if kind == "global":
        return apply_map(obj["mp"], p, price)
    if kind == "hier":
        pred = apply_map(obj["global"], p, price)
        groups = df[obj["group_col"]].astype(str).values
        for g, rec in obj["groups"].items():
            m = (groups == g)
            if m.any():
                gp = apply_map(rec["mp"], p[m], price[m])
                pred[m] = rec["w"] * gp + (1.0 - rec["w"]) * pred[m]
        return np.clip(pred, 0.001, 0.999)
    if kind == "shrink_price":
        w = obj["w"]
        return np.clip((1.0 - w) * p + w * np.clip(price, 0.001, 0.999), 0.001, 0.999)
    if kind == "shrink_price_highonly":
        w = obj["w"]
        pred = p.copy()
        m = (price >= obj["threshold"])
        pred[m] = (1.0 - w) * p[m] + w * np.clip(price[m], 0.001, 0.999)
        return np.clip(pred, 0.001, 0.999)
    if kind == "price_recal":
        return apply_map(obj["mp"], price)
    if kind == "hybrid":
        w = obj["w"]
        rp = apply_map(obj["mp"], p)
        return np.clip(w * rp + (1.0 - w) * np.clip(price, 0.001, 0.999), 0.001, 0.999)
    if kind in ("ctx_lr", "ctx_hgb"):
        t = df.copy()
        t["logit_p"] = logit(t["p"].values)
        t["logit_price"] = logit(t["price"].values)
        X = build_ctx_matrix(t, obj["ctx"])
        if kind == "ctx_lr":
            pred = sigmoid(X @ np.asarray(obj["coef"]) + obj["intercept"])
        else:
            pred = obj["model"].predict_proba(X)[:, 1]
        return np.clip(pred, 0.001, 0.999)
    raise ValueError(kind)


def variant_specs():
    vs = []
    # --- A. regularized Platt + intercept-only shifts
    vs.append({"id": "all|shift_only", "kind": "global", "method": "shift_only",
               "grouping": "all", "group_col": ""})
    for lam in [0.1, 1.0, 10.0]:
        vs.append({"id": f"all|platt_ridge_lam{lam}", "kind": "global",
                   "method": f"platt_ridge_{lam}", "grouping": "all", "group_col": ""})
    vs.append({"id": "highband85|shift_only", "kind": "fitband", "method": "shift_only",
               "band_lo": 0.85, "band_hi": 1.01, "grouping": "fitband>=0.85", "group_col": ""})
    vs.append({"id": "highband90|shift_only", "kind": "fitband", "method": "shift_only",
               "band_lo": 0.90, "band_hi": 1.01, "grouping": "fitband>=0.90", "group_col": ""})
    # --- B. band-restricted recalibration (fit only on price in [0.80,0.95))
    for m in ["platt", "isotonic", "beta", "shift_only"]:
        vs.append({"id": f"fitband80_95|{m}", "kind": "fitband", "method": m,
                   "band_lo": 0.80, "band_hi": 0.95, "grouping": "fitband80_95", "group_col": ""})
    # --- C. contextual recalibration
    vs.append({"id": "ctx|ridge_model_feats", "kind": "ctx_lr", "method": "ridge_logit",
               "C": 0.1, "use_price": False, "grouping": "ctx", "group_col": ""})
    vs.append({"id": "ctx|ridge_stack_feats", "kind": "ctx_lr", "method": "ridge_logit",
               "C": 0.1, "use_price": True, "grouping": "ctx", "group_col": ""})
    vs.append({"id": "ctx|hgb", "kind": "ctx_hgb", "method": "hgb",
               "use_price": True, "grouping": "ctx", "group_col": ""})
    # --- D. price recalibration on primary universe
    for m in ["platt", "isotonic", "shift_only"]:
        vs.append({"id": f"price|{m}", "kind": "price_recal", "method": m,
                   "grouping": "price_recal", "group_col": ""})
    # --- E. hybrid recalibrated model + price
    vs.append({"id": "hybrid|platt_price_0.50", "kind": "hybrid", "method": "platt", "w": 0.50,
               "grouping": "hybrid", "group_col": ""})
    vs.append({"id": "hybrid|platt_price_0.25", "kind": "hybrid", "method": "platt", "w": 0.25,
               "grouping": "hybrid", "group_col": ""})
    # --- F. hierarchical empirical-Bayes grouped calibration
    vs.append({"id": "mtype2_hier|platt_k100", "kind": "hier", "method": "platt",
               "group_col": "mtype2", "k": 100, "grouping": "hier_mtype2", "group_col_grp": "mtype2"})
    vs.append({"id": "mtype2_hier|shift_only_k100", "kind": "hier", "method": "shift_only",
               "group_col": "mtype2", "k": 100, "grouping": "hier_mtype2", "group_col_grp": "mtype2"})
    vs.append({"id": "live_hier|shift_only_k100", "kind": "hier", "method": "shift_only",
               "group_col": "live_key", "k": 100, "grouping": "hier_live", "group_col_grp": "live_key"})
    # --- G. red-team of pass-1 candidate shrink_price
    vs.append({"id": "all|shrink_price_0.75", "kind": "stack_price", "w": 0.75,
               "grouping": "all", "group_col": ""})
    vs.append({"id": "all|shrink_price_ls_bandfit", "kind": "shrink_price_bandfit",
               "grouping": "bandfit", "group_col": ""})
    vs.append({"id": "all|shrprice_0.50_highonly85", "kind": "shrink_price_highonly",
               "w": 0.50, "threshold": 0.85, "grouping": "highonly85", "group_col": ""})
    return vs


# ---------------------------------------------------------------- data prep
def prep_real_legs():
    d = pd.read_parquet(INPUT / "real_distinct_legs.parquet")
    nba = d[d["sport"].astype(str).str.lower() == "nba"].copy()
    nba["hit"] = pd.to_numeric(nba["hit"], errors="coerce")
    nba = nba[nba["hit"].isin([0, 1]) & nba["price"].notna() & nba["model_p"].notna()].copy()
    nba["y"] = nba["hit"].astype(float)
    nba["p"] = nba["model_p"].astype(float)
    nba["price"] = nba["price"].astype(float)
    nba["placed_date"] = nba["placed_date"].astype(str)
    nba["game"] = nba["game_key"].astype(str)
    nba["date"] = nba["placed_date"]
    nba["mtype2"] = nba["mtype2"].fillna("unknown").astype(str)
    nba["live_key"] = nba["live"].astype(str).str.lower().map({"true": "live", "false": "pregame"}).fillna("pregame")
    nba = add_feature_cols(nba)
    return nba


def assign_primary_fold(dates):
    f = np.full(len(dates), 4, dtype=int)
    f[dates <= "2026-11-15"] = 1
    f[(dates > "2026-11-15") & (dates <= "2026-11-30")] = 2
    f[(dates > "2026-11-30") & (dates <= "2026-12-15")] = 3
    return f


def evaluate_preds(df, pred, prefix=""):
    y = df["y"].values.astype(float)
    pv = np.clip(pred, 0.001, 0.999)
    pr = np.clip(df["p"].values, 0.001, 0.999)
    pp = np.clip(df["price"].values, 0.001, 0.999)
    out = {
        prefix + "n_eval": int(len(df)),
        prefix + "games": int(df["game"].nunique()),
        prefix + "dates": int(df["date"].nunique()),
        prefix + "hit": float(y.mean()),
        prefix + "price_mean": float(df["price"].mean()),
        prefix + "pred_mean": float(pv.mean()),
        prefix + "brier_var": float(np.mean((pv - y) ** 2)),
        prefix + "brier_raw": float(np.mean((pr - y) ** 2)),
        prefix + "brier_price": float(np.mean((pp - y) ** 2)),
        prefix + "ll_var": logloss(y, pv),
        prefix + "ll_raw": logloss(y, pr),
        prefix + "ll_price": logloss(y, pp),
    }
    d_raw = (pr - y) ** 2 - (pv - y) ** 2
    d_price = (pp - y) ** 2 - (pv - y) ** 2
    out[prefix + "d_brier_vs_raw"] = float(d_raw.mean())
    out[prefix + "d_brier_vs_price"] = float(d_price.mean())
    out[prefix + "d_ll_vs_raw"] = float(out[prefix + "ll_raw"] - out[prefix + "ll_var"])
    out[prefix + "d_ll_vs_price"] = float(out[prefix + "ll_price"] - out[prefix + "ll_var"])
    pg_r = cluster_p(d_raw, df["game"].values)
    pd_r = cluster_p(d_raw, df["date"].values)
    out[prefix + "p_cons_raw"] = np.nanmax([pg_r, pd_r]) if (np.isfinite(pg_r) or np.isfinite(pd_r)) else float("nan")
    pg_p = cluster_p(d_price, df["game"].values)
    pd_p = cluster_p(d_price, df["date"].values)
    out[prefix + "p_cons_price"] = np.nanmax([pg_p, pd_p]) if (np.isfinite(pg_p) or np.isfinite(pd_p)) else float("nan")
    if "fold_i" in df.columns:
        fdr, fdp, fns = [], [], []
        for k in sorted(df["fold_i"].dropna().unique()):
            m = (df["fold_i"].values == k)
            if m.sum() == 0:
                continue
            fdr.append(round(float(d_raw[m].mean()), 6))
            fdp.append(round(float(d_price[m].mean()), 6))
            fns.append(int(m.sum()))
        out[prefix + "fold_d_raw"] = ";".join(f"{v:+.6f}" for v in fdr)
        out[prefix + "fold_d_price"] = ";".join(f"{v:+.6f}" for v in fdp)
        out[prefix + "fold_ns"] = ";".join(str(v) for v in fns)
        valid_r = [v for v, n in zip(fdr, fns) if n >= FOLD_MIN_N]
        valid_p = [v for v, n in zip(fdp, fns) if n >= FOLD_MIN_N]
        out[prefix + "folds_pos_raw"] = int(sum(1 for v in valid_r if v > 0))
        out[prefix + "folds_valid_raw"] = int(len(valid_r))
        out[prefix + "folds_pos_price"] = int(sum(1 for v in valid_p if v > 0))
        out[prefix + "folds_valid_price"] = int(len(valid_p))
        out[prefix + "fold_stable_raw"] = bool(len(valid_r) >= 2 and all(v > 0 for v in valid_r) and d_raw.mean() > 0)
        out[prefix + "fold_stable_price"] = bool(len(valid_p) >= 2 and all(v > 0 for v in valid_p) and d_price.mean() > 0)
    return out


# ---------------------------------------------------------------- discovery
def run_discovery():
    nba = prep_real_legs()
    disc = nba[nba["is_holdout"] == 0].copy()
    disc = disc.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    disc["fold_i"] = assign_primary_fold(disc["placed_date"].values)
    variants = variant_specs()

    oos = disc[disc["fold_i"].isin([2, 3, 4])].copy().reset_index(drop=True)
    for v in variants:
        preds = np.full(len(disc), np.nan)
        for k in [2, 3, 4]:
            tr = disc[disc["fold_i"] < k]
            ev_idx = disc.index[disc["fold_i"] == k].to_numpy()
            obj = fit_variant(v, tr)
            preds[ev_idx] = apply_variant(obj, disc.loc[ev_idx])
        oos[v["id"]] = preds[disc["fold_i"].isin([2, 3, 4]).to_numpy()]

    band_mask = (oos["price"].values >= 0.80) & (oos["price"].values < 0.95)
    slices = [("all", np.ones(len(oos), dtype=bool)), ("band80_95", band_mask)]
    rows = []
    for v in variants:
        for sname, mask in slices:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values)
            row = {"family": "refill3_new_calibration", "sport": "NBA", "slice": sname,
                   "variant_id": v["id"], "method": v.get("method", ""),
                   "grouping": v["grouping"], "group_col": v.get("group_col", "")}
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["disc_candidate"] = (
        (led["bh_q_price"] <= 0.10) & (led["bh_q_raw"] <= 0.10)
        & (led["d_brier_vs_price"] > 0) & (led["d_brier_vs_raw"] > 0)
        & led["fold_stable_price"] & led["fold_stable_raw"]
    )
    led.to_csv(HERE / "r3_discovery_ledger.csv", index=False)

    # reference rows
    ref_rows = []
    for sname, mask in slices:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pr = np.clip(sub["p"].values, 0.001, 0.999)
        pp = np.clip(sub["price"].values, 0.001, 0.999)
        d = (pp - y) ** 2 - (pr - y) ** 2
        ref_rows.append({
            "reference": "raw_model_vs_price", "slice": sname, "n": int(len(sub)),
            "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
            "model_mean": float(sub["p"].mean()),
            "brier_model": float(np.mean((pr - y) ** 2)),
            "brier_price": float(np.mean((pp - y) ** 2)),
            "ll_model": logloss(y, pr), "ll_price": logloss(y, pp),
            "d_brier_model_vs_price": float(d.mean()),
            "p_game": cluster_p(d, sub["game"].values),
            "p_date": cluster_p(d, sub["date"].values),
        })
    pd.DataFrame(ref_rows).to_csv(HERE / "r3_discovery_references.csv", index=False)

    # freeze maps fitted on ALL discovery rows
    frozen = {"variants": []}
    for v in variants:
        obj = fit_variant(v, disc)
        frozen["variants"].append({"id": v["id"], "method": v.get("method", ""),
                                   "grouping": v["grouping"], "group_col": v.get("group_col", ""),
                                   "kind": v["kind"], "obj": obj})
    (HERE / "r3_frozen_models.pkl").write_bytes(pickle.dumps(frozen))
    (HERE / "r3_frozen_maps.json").write_text(json.dumps(frozen, indent=1, default=str))

    # fitted parameters diagnostic
    coef_diag = {}
    for v in variants:
        obj = fit_variant(v, disc)
        if v["kind"] in ("ctx_lr",):
            coef_diag[v["id"]] = {"kind": obj["kind"], "intercept": obj["intercept"],
                                  "n_coef": len(obj["coef"]),
                                  "coef_logit_p": obj["coef"][0] if obj["coef"] else None,
                                  "n_fit": obj["n_fit"]}
        elif v["kind"] in ("global", "fitband", "price_recal"):
            mp = obj.get("mp")
            coef_diag[v["id"]] = {"kind": obj["kind"], "mp": mp, "n_fit": obj["n_fit"]}
        elif v["kind"] in ("stack_price", "shrink_price_bandfit", "shrink_price_highonly"):
            coef_diag[v["id"]] = obj
        elif v["kind"] == "hybrid":
            coef_diag[v["id"]] = {"kind": obj["kind"], "w": obj["w"], "mp": obj["mp"]}
    (HERE / "r3_fitted_params_diagnostic.json").write_text(json.dumps(coef_diag, indent=1, default=str))

    summary = {
        "study": "GB200-008-R3", "theme": "H_calibration", "sport": "NBA",
        "refill_pass": 3,
        "discovery_rows": int(len(disc)),
        "discovery_folds": {int(k): int((disc["fold_i"] == k).sum()) for k in [1, 2, 3, 4]},
        "oos_rows": int(len(oos)), "band_oos_rows": int(band_mask.sum()),
        "n_variants": len(variants), "n_tests": int(len(led)),
        "bh_pass_raw": int((led["bh_q_raw"] <= 0.10).sum()),
        "bh_pass_price": int((led["bh_q_price"] <= 0.10).sum()),
        "bonf05_raw": int(led["bonf05_raw"].sum()),
        "bonf05_price": int(led["bonf05_price"].sum()),
        "discovery_candidates": led[led["disc_candidate"]][["variant_id", "slice"]].to_dict("records"),
        "top_by_d_brier_vs_price_all": led[led["slice"] == "all"].sort_values(
            "d_brier_vs_price", ascending=False).head(8)[
            ["variant_id", "n_eval", "d_brier_vs_raw", "d_brier_vs_price", "p_cons_price",
             "bh_q_price", "folds_pos_price", "folds_valid_price"]].round(6).to_dict("records"),
        "top_by_d_brier_vs_price_band": led[led["slice"] == "band80_95"].sort_values(
            "d_brier_vs_price", ascending=False).head(8)[
            ["variant_id", "n_eval", "d_brier_vs_raw", "d_brier_vs_price", "p_cons_price",
             "bh_q_price", "folds_pos_price", "folds_valid_price"]].round(6).to_dict("records"),
        "top_by_d_brier_vs_raw_all": led[led["slice"] == "all"].sort_values(
            "d_brier_vs_raw", ascending=False).head(8)[
            ["variant_id", "n_eval", "d_brier_vs_raw", "d_brier_vs_price", "p_cons_raw",
             "bh_q_raw", "folds_pos_raw", "folds_valid_raw"]].round(6).to_dict("records"),
        "references": ref_rows,
    }
    (HERE / "r3_discovery_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({"ok": True, "phase": "discovery", "n_variants": len(variants),
                      "n_tests": int(len(led)), "bh_pass_price": summary["bh_pass_price"],
                      "bh_pass_raw": summary["bh_pass_raw"],
                      "discovery_candidates": len(summary["discovery_candidates"])}, default=str))


# ---------------------------------------------------------------- holdout (frozen once)
def run_holdout():
    nba = prep_real_legs()
    hold = nba[nba["is_holdout"] == 1].copy()
    assert (hold["placed_date"] >= HOLDOUT_START).all(), "holdout contains pre-holdout dates"
    hold = hold.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    frozen = pickle.loads((HERE / "r3_frozen_models.pkl").read_bytes())
    disc_led = pd.read_csv(HERE / "r3_discovery_ledger.csv")

    band_mask = (hold["price"].values >= 0.80) & (hold["price"].values < 0.95)
    slices = [("all", np.ones(len(hold), dtype=bool)), ("band80_95", band_mask)]
    rows = []
    for v in frozen["variants"]:
        pred = apply_variant(v["obj"], hold)
        for sname, mask in slices:
            sub = hold.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, pred[mask])
            row = {"family": "refill3_new_calibration", "sport": "NBA", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v.get("group_col", "")}
            row.update(m)
            rows.append(row)
    hled = pd.DataFrame(rows)
    hcols = {"n_eval": "holdout_n", "games": "holdout_games", "dates": "holdout_dates",
             "hit": "holdout_hit", "price_mean": "holdout_price_mean", "pred_mean": "holdout_pred_mean",
             "brier_var": "holdout_brier_var", "brier_raw": "holdout_brier_raw", "brier_price": "holdout_brier_price",
             "ll_var": "holdout_ll_var", "ll_raw": "holdout_ll_raw", "ll_price": "holdout_ll_price",
             "d_brier_vs_raw": "holdout_d_brier_vs_raw", "d_brier_vs_price": "holdout_d_brier_vs_price",
             "d_ll_vs_raw": "holdout_d_ll_vs_raw", "d_ll_vs_price": "holdout_d_ll_vs_price",
             "p_cons_raw": "holdout_p_cons_raw", "p_cons_price": "holdout_p_cons_price"}
    hled = hled.rename(columns=hcols)
    keep = ["variant_id", "slice"] + list(hcols.values())
    hled = hled[keep]

    dcols = disc_led.copy()
    dcols = dcols.add_prefix("disc_")
    dcols = dcols.rename(columns={"disc_variant_id": "variant_id", "disc_slice": "slice"})
    merged = dcols.merge(hled, on=["variant_id", "slice"], how="left")

    def verdict(r):
        if not np.isfinite(r.get("disc_n_eval", np.nan)) or r["disc_n_eval"] < 50:
            return "INCONCLUSIVE"
        if not bool(r.get("disc_disc_candidate", False)):
            return "NOT CONFIRMED"
        if not np.isfinite(r.get("holdout_n", np.nan)) or r["holdout_n"] < 20:
            return "INCONCLUSIVE"
        if (r["holdout_d_brier_vs_raw"] > 0) and (r["holdout_d_brier_vs_price"] > 0):
            return "CONFIRMED"
        return "NOT CONFIRMED"
    merged["verdict"] = merged.apply(verdict, axis=1)
    merged.to_csv(HERE / "r3_final_ledger.csv", index=False)

    # holdout references
    ref_rows = []
    for sname, mask in slices:
        sub = hold.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pr = np.clip(sub["p"].values, 0.001, 0.999)
        pp = np.clip(sub["price"].values, 0.001, 0.999)
        d = (pp - y) ** 2 - (pr - y) ** 2
        ref_rows.append({
            "reference": "raw_model_vs_price_holdout", "slice": sname, "n": int(len(sub)),
            "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "date_min": str(sub["placed_date"].min()), "date_max": str(sub["placed_date"].max()),
            "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
            "model_mean": float(sub["p"].mean()),
            "brier_model": float(np.mean((pr - y) ** 2)),
            "brier_price": float(np.mean((pp - y) ** 2)),
            "ll_model": logloss(y, pr), "ll_price": logloss(y, pp),
            "d_brier_model_vs_price": float(d.mean()),
            "p_game": cluster_p(d, sub["game"].values),
            "p_date": cluster_p(d, sub["date"].values),
        })
    pd.DataFrame(ref_rows).to_csv(HERE / "r3_holdout_references.csv", index=False)

    summary = {
        "study": "GB200-008-R3", "theme": "H_calibration", "sport": "NBA",
        "holdout_scored_once": True,
        "holdout_rows": int(len(hold)),
        "holdout_dates": sorted(hold["placed_date"].unique().tolist()),
        "holdout_games": int(hold["game"].nunique()),
        "holdout_band_rows": int(band_mask.sum()),
        "verdict_counts_all": merged[merged["slice"] == "all"]["verdict"].value_counts().to_dict(),
        "verdict_counts_band": merged[merged["slice"] == "band80_95"]["verdict"].value_counts().to_dict(),
        "confirmed": merged[merged["verdict"] == "CONFIRMED"][["variant_id", "slice"]].to_dict("records"),
        "holdout_references": ref_rows,
    }
    (HERE / "r3_holdout_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({"ok": True, "phase": "holdout",
                      "verdicts_all": summary["verdict_counts_all"],
                      "verdicts_band": summary["verdict_counts_band"]}, default=str))


if __name__ == "__main__":
    phase = sys.argv[1] if len(sys.argv) > 1 else "discovery"
    if phase == "discovery":
        run_discovery()
    elif phase == "holdout":
        run_holdout()
    else:
        raise SystemExit("phase must be discovery or holdout")
