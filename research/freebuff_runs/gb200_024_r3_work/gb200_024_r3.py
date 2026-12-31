#!/usr/bin/env python3
"""GB200-024 REFILL PASS 2 (H_calibration, NCAAB only) - NEW calibration
methods / groupings and red-team of pass-1 candidates.  Research only; derived
extracts only; no DB, no bets, no orders, no git.

Two phases:
  --phase discovery : discovery rows only (< 2026-12-28); walk-forward OOS
                      sweeps for NEW methods/groupings/universes, frozen maps
                      fitted on all discovery rows, red-team checks of pass-1
                      candidates.  Holdout files are NOT read.
  --phase holdout   : reads only holdout (>= 2026-12-28) and applies previously
                      frozen maps once, without refitting.

New methods (not tested in GB200-024 pass 0 or refill pass 1):
  platt_ridge_{0.01,0.1,1,10}, recency_beta_{14,30,60}, spline_logit_5,
  cubic_spline_3, knn_calib_{100,200,300,500,1000,3000},
  ensemble_iso_platt, ensemble_platt_beta, hist_binning_ew_{10,20},
  context_platt_C{0.1,1}, hier_platt_{50,100,150,200,300,500} (partial pooling).
New groupings: ask_band / line_bucket (game-line), stat_family / side_filled
  (Kalshi85), side (hist), n_tickets_bucket / live_seg (real legs).

Inference: one-sided game- and date-cluster robust z on paired Brier
differences; p_cons = max(p_game, p_date).  Multiple testing: BH q=0.10 and
Bonferroni within each family.
"""
import argparse
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out"))
OUT.mkdir(parents=True, exist_ok=True)
ROOT = Path("/workspace/master-betting")
INP = ROOT / "research/gb200_zero_miss/inputs"
NCAAB_DIR = ROOT / "research/gb200_zero_miss/ncaab"
HOLDOUT_START = "2026-12-28"
PRIMARY_MIN_N = 50
KALSHI_MIN_N = 200
HIST_MIN_N = 500
FOLD_MIN_N = 30


# ----------------------------------------------------------------------------- helpers
def clip_p(p, eps=1e-4):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))


def bspline_basis(z, knots, cubic=False):
    cols = [z]
    for k in knots:
        if cubic:
            cols.append(np.maximum(z - k, 0.0) ** 3)
        else:
            cols.append(np.maximum(z - k, 0.0))
    return np.column_stack(cols)


def _recency_weights(dates, hl):
    dd = pd.to_datetime(pd.Series(dates), errors="coerce")
    dnum = dd.map(pd.Timestamp.toordinal).values.astype(float)
    ref = np.nanmax(dnum)
    w = 0.5 ** ((ref - dnum) / hl)
    return np.where(np.isfinite(w), w, 1.0)


# ----------------------------------------------------------------------------- calibration maps
def fit_map(method, p, y, dates=None, price=None, extra=None):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    if len(y) == 0 or np.all(y == y[0]):
        return {"method": "const", "value": float(np.clip(y.mean() if len(y) else 0.5, 0.001, 0.999))}
    if method == "isotonic":
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p, y)
        return {"method": "isotonic", "x": [float(v) for v in iso.X_thresholds_],
                "yvals": [float(v) for v in iso.y_thresholds_]}
    if method == "platt":
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(logit(p).reshape(-1, 1), y)
        return {"method": "platt", "coef": [float(lr.coef_[0][0])], "intercept": float(lr.intercept_[0])}
    if method.startswith("platt_ridge_"):
        C = float(method.split("platt_ridge_")[1])
        lr = LogisticRegression(C=C, solver="lbfgs", max_iter=2000).fit(logit(p).reshape(-1, 1), y)
        return {"method": "platt_ridge", "C": C, "coef": [float(lr.coef_[0][0])],
                "intercept": float(lr.intercept_[0])}
    if method == "beta":
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "beta", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method.startswith("recency_beta_"):
        hl = float(method.split("recency_beta_")[1])
        if dates is None:
            raise ValueError("dates required for recency_beta")
        w = _recency_weights(dates, hl)
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(X, y, sample_weight=w)
        return {"method": "recency_beta", "half_life": hl,
                "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method == "linear_ols":
        A = np.c_[np.ones(len(p)), p]
        coef = np.linalg.lstsq(A, y, rcond=None)[0]
        return {"method": "linear_ols", "a": float(coef[0]), "b": float(coef[1])}
    if method == "temp_scale":
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000, fit_intercept=False).fit(
            logit(p).reshape(-1, 1), y)
        return {"method": "temp_scale", "coef": [float(lr.coef_[0][0])]}
    if method == "beta_nointercept":
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000, fit_intercept=False).fit(X, y)
        return {"method": "beta_nointercept", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])]}
    if method == "platt_quad":
        z = logit(p)
        lr = LogisticRegression(C=1e4, solver="lbfgs", max_iter=2000).fit(np.c_[z, z * z], y)
        return {"method": "platt_quad", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method == "spline_logit_3":
        z = logit(p)
        ks = [float(v) for v in np.quantile(z, [0.25, 0.5, 0.75])]
        lr = LogisticRegression(C=1e3, solver="lbfgs", max_iter=2000).fit(bspline_basis(z, ks), y)
        return {"method": "spline_logit", "knots": ks, "coef": [float(v) for v in lr.coef_[0]],
                "intercept": float(lr.intercept_[0])}
    if method == "spline_logit_5":
        z = logit(p)
        ks = [float(v) for v in np.quantile(z, [0.1, 0.25, 0.5, 0.75, 0.9])]
        lr = LogisticRegression(C=10.0, solver="lbfgs", max_iter=2000).fit(bspline_basis(z, ks), y)
        return {"method": "spline_logit", "knots": ks, "coef": [float(v) for v in lr.coef_[0]],
                "intercept": float(lr.intercept_[0])}
    if method == "cubic_spline_3":
        z = logit(p)
        ks = [float(v) for v in np.quantile(z, [0.25, 0.5, 0.75])]
        lr = LogisticRegression(C=10.0, solver="lbfgs", max_iter=2000).fit(
            bspline_basis(z, ks, cubic=True), y)
        return {"method": "cubic_spline", "knots": ks, "coef": [float(v) for v in lr.coef_[0]],
                "intercept": float(lr.intercept_[0])}
    if method.startswith("knn_calib_"):
        k = int(method.split("knn_calib_")[1])
        z = logit(p)
        o = np.argsort(z)
        zs = z[o]
        ys = y[o]
        n = len(zs)
        kk = max(1, min(k, n))
        gmean = float(ys.mean())
        alpha = 5.0
        grid = np.unique(np.quantile(zs, np.linspace(0.0, 1.0, 201)))
        cs = np.concatenate([[0.0], np.cumsum(ys)])
        xs, yvals = [], []
        for zg in grid:
            pos = int(np.searchsorted(zs, zg))
            lo = max(0, min(n - kk, pos - kk // 2))
            hi = lo + kk
            mean_y = (cs[hi] - cs[lo] + alpha * gmean) / (kk + alpha)
            xs.append(float(zg))
            yvals.append(float(mean_y))
        return {"method": "knn_calib", "k": k, "x": xs, "yvals": yvals}
    if method == "ensemble_iso_platt":
        return {"method": "ensemble_iso_platt",
                "iso": fit_map("isotonic", p, y),
                "platt": fit_map("platt", p, y)}
    if method == "ensemble_platt_beta":
        return {"method": "ensemble_platt_beta",
                "platt": fit_map("platt", p, y),
                "beta": fit_map("beta", p, y)}
    if method.startswith("hist_binning_ew_"):
        k = int(method.split("hist_binning_ew_")[1])
        edges = np.linspace(0.0, 1.0, k + 1)
        inner = edges[1:-1]
        idx = np.searchsorted(inner, p, side="right")
        nbin = len(inner) + 1
        xs, ys = [], []
        for b in range(nbin):
            m = idx == b
            if m.sum() == 0:
                continue
            alpha = 5.0
            xs.append(float(p[m].mean()))
            ys.append(float((y[m].sum() + alpha) / (m.sum() + 2.0 * alpha)))
        order = np.argsort(xs)
        return {"method": "hist_binning_ew", "k": k,
                "x": [xs[i] for i in order], "yvals": [ys[i] for i in order]}
    if method.startswith("context_platt_"):
        C = float(method.split("context_platt_C")[1])
        if extra is None:
            raise ValueError("extra required for context_platt")
        X = np.c_[logit(p), np.asarray(extra, dtype=float)]
        lr = LogisticRegression(C=C, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "context_platt", "C": C,
                "coef": [float(v) for v in lr.coef_[0]], "intercept": float(lr.intercept_[0])}
    if method.startswith("hier_platt_"):
        return fit_map("platt", p, y)
    if method.startswith("bagged_isotonic"):
        rng = np.random.default_rng(20261230)
        models = []
        for _ in range(5):
            idx = rng.integers(0, len(p), len(p))
            iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p[idx], y[idx])
            models.append({"x": [float(v) for v in iso.X_thresholds_],
                           "yvals": [float(v) for v in iso.y_thresholds_]})
        return {"method": "bagged_isotonic", "models": models}
    if method == "hist_binning_10":
        edges = np.unique(np.quantile(p, np.linspace(0, 1, 11)))
        inner = edges[1:-1] if len(edges) > 2 else np.array([])
        idx = np.searchsorted(inner, p, side="right")
        nbin = len(inner) + 1
        xs, ys = [], []
        for b in range(nbin):
            m = idx == b
            if m.sum() == 0:
                continue
            alpha = 5.0
            xs.append(float(p[m].mean()))
            ys.append(float((y[m].sum() + alpha) / (m.sum() + 2.0 * alpha)))
        order = np.argsort(xs)
        return {"method": "hist_binning", "x": [xs[i] for i in order], "yvals": [ys[i] for i in order]}
    if method.startswith("recency_platt_"):
        hl = float(method.split("recency_platt_")[1])
        if dates is None:
            raise ValueError("dates required for recency_platt")
        w = _recency_weights(dates, hl)
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(
            logit(p).reshape(-1, 1), y, sample_weight=w)
        return {"method": "recency_platt", "half_life": hl, "coef": [float(lr.coef_[0][0])],
                "intercept": float(lr.intercept_[0])}
    if method.startswith("shrink_base_"):
        w = float(method.split("shrink_base_")[1])
        return {"method": "shrink_base", "w": w, "base": float(y.mean())}
    if method.startswith("shrink_price_"):
        w = float(method.split("shrink_price_")[1])
        return {"method": "shrink_price", "w": w}
    if method.startswith("logit_blend_model_price_"):
        w = float(method.split("logit_blend_model_price_")[1])
        return {"method": "logit_blend_model_price", "w": w}
    if method == "logit_stack":
        if price is None:
            raise ValueError("price required for logit_stack")
        X = np.c_[logit(p), logit(price)]
        lr = LogisticRegression(C=1e4, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "logit_stack", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method == "logit_stack_b1":
        if price is None:
            raise ValueError("price required for logit_stack_b1")
        z = logit(p)
        lp = logit(price)

        def nll(th):
            a, c = th
            pr = clip_p(sigmoid(a * z + lp + c), 1e-6)
            return -np.mean(y * np.log(pr) + (1.0 - y) * np.log(1.0 - pr)) + 1e-6 * (a * a + c * c)

        res = minimize(nll, [0.0, 0.0], method="Nelder-Mead",
                       options={"maxiter": 500, "xatol": 1e-4, "fatol": 1e-7})
        return {"method": "logit_stack_b1", "coef": [float(res.x[0])], "intercept": float(res.x[1])}
    # ---------------- pass-3 NEW methods
    if method == "platt_shift":
        z = logit(p)

        def fg(b):
            q = clip_p(sigmoid(z + b[0]), 1e-6)
            loss = -np.mean(y * np.log(q) + (1.0 - y) * np.log(1.0 - q))
            g = float(np.mean(q - y))
            return loss, np.array([g])
        res = minimize(fg, [0.0], jac=True, method="L-BFGS-B", options={"maxiter": 200})
        return {"method": "platt_shift", "shift": float(res.x[0])}
    if method == "brier_platt":
        z = logit(p)

        def fg(th):
            a, c = th
            q = sigmoid(a * z + c)
            r = q - y
            loss = np.mean(r * r) + 1e-8 * (a * a + c * c)
            g = 2.0 * r * q * (1.0 - q) / len(y)
            return loss, np.array([float(np.dot(g, z) + 2e-8 * a), float(g.sum() + 2e-8 * c)])
        res = minimize(fg, [1.0, 0.0], jac=True, method="L-BFGS-B", options={"maxiter": 300})
        return {"method": "platt", "coef": [float(res.x[0])], "intercept": float(res.x[1])}
    if method == "probit_platt":
        x = norm.ppf(clip_p(p))
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(x.reshape(-1, 1), y)
        return {"method": "probit_platt", "coef": [float(lr.coef_[0][0])],
                "intercept": float(lr.intercept_[0])}
    if method == "cloglog_platt":
        x = np.log(-np.log(1.0 - clip_p(p)))
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(x.reshape(-1, 1), y)
        return {"method": "cloglog_platt", "coef": [float(lr.coef_[0][0])],
                "intercept": float(lr.intercept_[0])}
    if method == "platt_plus_p":
        X = np.c_[logit(p), p]
        lr = LogisticRegression(C=1e4, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "platt_plus_p", "coef": [float(v) for v in lr.coef_[0]],
                "intercept": float(lr.intercept_[0])}
    if method.startswith("beta_ridge_"):
        C = float(method.split("beta_ridge_")[1])
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=C, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "beta_ridge", "C": C,
                "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method in ("spline_logit_2k", "spline_logit_4"):
        z = logit(p)
        qs = [1.0 / 3.0, 2.0 / 3.0] if method == "spline_logit_2k" else [0.2, 0.4, 0.6, 0.8]
        ks = [float(v) for v in np.quantile(z, qs)]
        lr = LogisticRegression(C=10.0, solver="lbfgs", max_iter=2000).fit(bspline_basis(z, ks), y)
        return {"method": "spline_logit", "knots": ks, "coef": [float(v) for v in lr.coef_[0]],
                "intercept": float(lr.intercept_[0])}
    if method.startswith("iso_blend_"):
        w = float(method.split("iso_blend_")[1])
        iso = fit_map("isotonic", p, y)
        return {"method": "iso_blend", "w": w, "iso": iso}
    if method in ("bandfit_platt", "bandfit_beta", "bandfit_iso"):
        base = {"bandfit_platt": "platt", "bandfit_beta": "beta", "bandfit_iso": "isotonic"}[method]
        msk = (p >= 0.75) & (p <= 0.975)
        if int(msk.sum()) >= 50:
            return fit_map(base, p[msk], y[msk])
        return fit_map(base, p, y)
    raise ValueError(method)


def apply_map(mp, p, price=None, extra=None):
    p = np.asarray(p, dtype=float)
    pc = clip_p(p)
    m = mp["method"]
    if m == "const":
        return np.full(len(pc), float(mp["value"]))
    if m == "isotonic":
        return np.clip(np.interp(pc, mp["x"], mp["yvals"]), 0.001, 0.999)
    if m in ("platt", "platt_ridge", "recency_platt"):
        return np.clip(sigmoid(mp["coef"][0] * logit(pc) + mp["intercept"]), 0.001, 0.999)
    if m == "beta":
        z = mp["coef"][0] * np.log(pc) + mp["coef"][1] * (-np.log(1.0 - pc)) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "recency_beta":
        z = mp["coef"][0] * np.log(pc) + mp["coef"][1] * (-np.log(1.0 - pc)) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "linear_ols":
        return np.clip(mp["a"] + mp["b"] * p, 0.001, 0.999)
    if m == "temp_scale":
        return np.clip(sigmoid(mp["coef"][0] * logit(pc)), 0.001, 0.999)
    if m == "beta_nointercept":
        z = mp["coef"][0] * np.log(pc) + mp["coef"][1] * (-np.log(1.0 - pc))
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "platt_quad":
        z = logit(pc)
        return np.clip(sigmoid(mp["coef"][0] * z + mp["coef"][1] * z * z + mp["intercept"]), 0.001, 0.999)
    if m == "spline_logit":
        z = logit(pc)
        out = sigmoid(bspline_basis(z, mp["knots"]) @ np.asarray(mp["coef"]) + mp["intercept"])
        return np.clip(out, 0.001, 0.999)
    if m == "cubic_spline":
        z = logit(pc)
        out = sigmoid(bspline_basis(z, mp["knots"], cubic=True) @ np.asarray(mp["coef"]) + mp["intercept"])
        return np.clip(out, 0.001, 0.999)
    if m == "knn_calib":
        return np.clip(np.interp(logit(pc), mp["x"], mp["yvals"]), 0.001, 0.999)
    if m == "ensemble_iso_platt":
        a = apply_map(mp["iso"], pc)
        b = apply_map(mp["platt"], pc)
        return np.clip(sigmoid(0.5 * (logit(a) + logit(b))), 0.001, 0.999)
    if m == "ensemble_platt_beta":
        a = apply_map(mp["platt"], pc)
        b = apply_map(mp["beta"], pc)
        return np.clip(sigmoid(0.5 * (logit(a) + logit(b))), 0.001, 0.999)
    if m == "hist_binning_ew":
        return np.clip(np.interp(pc, mp["x"], mp["yvals"]), 0.001, 0.999)
    if m == "context_platt":
        if extra is None:
            raise ValueError("extra required for context_platt")
        X = np.c_[logit(pc), np.asarray(extra, dtype=float)]
        z = X @ np.asarray(mp["coef"]) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "bagged_isotonic":
        acc = np.zeros(len(pc))
        for md in mp["models"]:
            acc += np.interp(pc, md["x"], md["yvals"])
        return np.clip(acc / len(mp["models"]), 0.001, 0.999)
    if m == "hist_binning":
        return np.clip(np.interp(pc, mp["x"], mp["yvals"]), 0.001, 0.999)
    if m == "platt_shift":
        return np.clip(sigmoid(logit(pc) + mp["shift"]), 0.001, 0.999)
    if m == "probit_platt":
        return np.clip(sigmoid(mp["coef"][0] * norm.ppf(pc) + mp["intercept"]), 0.001, 0.999)
    if m == "cloglog_platt":
        return np.clip(sigmoid(mp["coef"][0] * np.log(-np.log(1.0 - pc)) + mp["intercept"]), 0.001, 0.999)
    if m == "platt_plus_p":
        return np.clip(sigmoid(mp["coef"][0] * logit(pc) + mp["coef"][1] * pc + mp["intercept"]),
                       0.001, 0.999)
    if m == "beta_ridge":
        z = mp["coef"][0] * np.log(pc) + mp["coef"][1] * (-np.log(1.0 - pc)) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "iso_blend":
        a = apply_map(mp["iso"], pc)
        return np.clip((1.0 - mp["w"]) * pc + mp["w"] * a, 0.001, 0.999)
    if m == "recency_platt":
        return np.clip(sigmoid(mp["coef"][0] * logit(pc) + mp["intercept"]), 0.001, 0.999)
    if m == "shrink_base":
        return np.clip((1.0 - mp["w"]) * p + mp["w"] * mp["base"], 0.001, 0.999)
    if m == "shrink_price":
        if price is None:
            raise ValueError("price required")
        return np.clip((1.0 - mp["w"]) * p + mp["w"] * np.asarray(price, dtype=float), 0.001, 0.999)
    if m == "logit_blend_model_price":
        if price is None:
            raise ValueError("price required")
        w = mp["w"]
        return np.clip(sigmoid((1.0 - w) * logit(price) + w * logit(pc)), 0.001, 0.999)
    if m in ("logit_stack", "logit_stack_b1"):
        if price is None:
            raise ValueError("price required")
        a = mp["coef"][0]
        lp = logit(price)
        if m == "logit_stack":
            return np.clip(sigmoid(a * logit(pc) + mp["coef"][1] * lp + mp["intercept"]),
                           0.001, 0.999)
        return np.clip(sigmoid(a * logit(pc) + lp + mp["intercept"]), 0.001, 0.999)
    raise ValueError(m)


def fit_grouped(method, train, group_col, min_n, extra_cols=None):
    p = train["p"].values
    y = train["y"].values
    dates = train["date"].values if "date" in train.columns else None
    price = train["price"].values if "price" in train.columns else None
    extra = train[extra_cols].to_numpy(dtype=float) if extra_cols else None
    obj = {"method": method, "group_col": group_col, "extra_cols": extra_cols or [], "groups": {}}
    hier_base = None
    hier_k = None
    if method.startswith("hier_platt_"):
        hier_base, hier_k = "platt", float(method.split("hier_platt_")[1])
    elif method.startswith("hier_beta_"):
        hier_base, hier_k = "beta", float(method.split("hier_beta_")[1])
    if hier_base is not None:
        obj["shrink_k"] = hier_k
        obj["global"] = fit_map(hier_base, p, y)
    else:
        obj["global"] = fit_map(method, p, y, dates=dates, price=price, extra=extra)
    if group_col is not None:
        for g, sub in train.groupby(group_col, dropna=False):
            if len(sub) >= min_n:
                se = sub[extra_cols].to_numpy(dtype=float) if extra_cols else None
                if hier_base is not None:
                    mp = fit_map(hier_base, sub["p"].values, sub["y"].values)
                    mp["n"] = int(len(sub))
                else:
                    mp = fit_map(method, sub["p"].values, sub["y"].values,
                                 dates=sub["date"].values if "date" in sub.columns else None,
                                 price=sub["price"].values if "price" in sub.columns else None,
                                 extra=se)
                obj["groups"][str(g)] = mp
    return obj


def apply_grouped(obj, df):
    p = df["p"].values
    price = df["price"].values if "price" in df.columns else None
    extra_cols = obj.get("extra_cols") or []
    extra = df[extra_cols].to_numpy(dtype=float) if extra_cols else None
    method = obj.get("method", "")
    hier_base = None
    if method.startswith("hier_platt_"):
        hier_base = "platt"
    elif method.startswith("hier_beta_"):
        hier_base = "beta"
    if hier_base is not None:
        g = obj["global"]
        pred = apply_map(g, p, price, extra)
    else:
        pred = apply_map(obj["global"], p, price, extra)
    gcol = obj.get("group_col")
    if gcol is not None and gcol in df.columns and obj.get("groups"):
        gv = df[gcol].astype(str).values
        for g, mp in obj["groups"].items():
            mask = gv == g
            if not mask.any():
                continue
            if hier_base is not None:
                if mp.get("method") == "const":
                    pred[mask] = np.full(int(mask.sum()), float(mp["value"]))
                    continue
                gm = obj["global"]
                w = mp["n"] / (mp["n"] + obj["shrink_k"])
                coef = [w * mp["coef"][i] + (1.0 - w) * gm["coef"][i]
                        for i in range(len(gm["coef"]))]
                intercept = w * mp["intercept"] + (1.0 - w) * gm["intercept"]
                blended = {"method": hier_base, "coef": coef, "intercept": intercept}
                pred[mask] = apply_map(blended, p[mask], None if price is None else price[mask], None)
            else:
                se = extra[mask] if extra is not None else None
                pred[mask] = apply_map(mp, p[mask], None if price is None else price[mask], se)
    return pred


# ----------------------------------------------------------------------------- stats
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
    delta = np.asarray(delta, dtype=float)
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    if len(delta) == 0 or len(np.unique(cl)) < 2:
        return float("nan")
    df = pd.DataFrame({"d": delta, "c": cl})
    g = df.groupby("c")["d"].agg(["sum", "size"])
    m = len(g)
    n = g["size"].sum()
    if n == 0:
        return float("nan")
    mean = float(delta.mean())
    var = (m / (m - 1.0)) * float(((g["sum"] - g["size"] * mean) ** 2).sum()) / (n * n)
    if var <= 0:
        return 0.0 if mean > 0 else 1.0
    z = mean / math.sqrt(var)
    return float(1.0 - norm.cdf(z))


def logloss(y, p):
    p = np.clip(np.asarray(p, dtype=float), 0.001, 0.999)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def evaluate_preds(df, pred, prefix="", ref_raw=None, ref_price=None):
    y = df["y"].values.astype(float)
    pv = np.clip(pred, 0.001, 0.999)
    pr = np.clip(df["p"].values if ref_raw is None else ref_raw, 0.001, 0.999)
    pp = np.clip(df["price"].values if ref_price is None else ref_price, 0.001, 0.999)
    d_raw = (pr - y) ** 2 - (pv - y) ** 2
    d_price = (pp - y) ** 2 - (pv - y) ** 2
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
        prefix + "d_brier_vs_raw": float(d_raw.mean()),
        prefix + "d_brier_vs_price": float(d_price.mean()),
        prefix + "d_ll_vs_raw": float(logloss(y, pr) - logloss(y, pv)),
        prefix + "d_ll_vs_price": float(logloss(y, pp) - logloss(y, pv)),
        prefix + "p_game_raw": cluster_p(d_raw, df["game"].values),
        prefix + "p_date_raw": cluster_p(d_raw, df["date"].values),
        prefix + "p_game_price": cluster_p(d_price, df["game"].values),
        prefix + "p_date_price": cluster_p(d_price, df["date"].values),
    }
    out[prefix + "p_cons_raw"] = (np.nanmax([out[prefix + "p_game_raw"], out[prefix + "p_date_raw"]])
                                  if (np.isfinite(out[prefix + "p_game_raw"]) or
                                      np.isfinite(out[prefix + "p_date_raw"])) else float("nan"))
    out[prefix + "p_cons_price"] = (np.nanmax([out[prefix + "p_game_price"], out[prefix + "p_date_price"]])
                                    if (np.isfinite(out[prefix + "p_game_price"]) or
                                        np.isfinite(out[prefix + "p_date_price"])) else float("nan"))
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
        out[prefix + "fold_stable_raw"] = bool(len(valid_r) >= 2 and all(v > 0 for v in valid_r)
                                               and d_raw.mean() > 0)
        out[prefix + "fold_stable_price"] = bool(len(valid_p) >= 2 and all(v > 0 for v in valid_p)
                                                 and d_price.mean() > 0)
    return out


# ----------------------------------------------------------------------------- data prep
def _ask_bucket(price):
    return pd.cut(price, bins=[-0.001, 0.5, 0.7, 0.8, 0.85, 0.9, 0.95, 1.001],
                  labels=["<=0.50", "0.50-0.70", "0.70-0.80", "0.80-0.85",
                          "0.85-0.90", "0.90-0.95", "0.95+"], right=False).astype(str)


def prep_real_legs(holdout_val=None):
    flt = [("is_holdout", "==", int(holdout_val))] if holdout_val is not None else None
    d = pd.read_parquet(INP / "real_distinct_legs.parquet", filters=flt)
    c = d[d["sport"].astype(str).str.lower().isin(["cbb", "ncaab"])].copy()
    c["hit"] = pd.to_numeric(c["hit"], errors="coerce")
    c = c[c["hit"].isin([0, 1]) & c["price"].notna()].copy()
    c["y"] = c["hit"].astype(float)
    c["price"] = c["price"].astype(float)
    pdt = pd.to_datetime(c["placed"], utc=True, format="mixed", errors="coerce")
    c["placed_date"] = pdt.dt.tz_convert("America/New_York").dt.date.astype(str)
    c["game"] = c["game_key"].astype(str)
    c["date"] = c["placed_date"]
    c["mtype2"] = c["mtype2"].fillna("unknown").astype(str)
    fam_map = {"total": "game_total", "team_total": "game_total", "spread": "game_spread",
               "alt_spread": "game_spread", "moneyline": "game_ml"}
    c["family"] = c["mtype2"].map(fam_map).fillna("other")
    c["side_filled"] = c["side"].fillna("unknown").astype(str).str.lower()
    live = c["live"].astype(str).str.lower().isin(["true", "1"])
    c["live_seg"] = np.where(live, "live", "pregame")
    c["is_live"] = live.astype(float)
    c["is_yes_side"] = c["side_filled"].eq("yes").astype(float)
    c["is_total_mt"] = c["mtype2"].isin(["total", "team_total"]).astype(float)
    c["is_spread_mt"] = c["mtype2"].isin(["spread", "alt_spread"]).astype(float)
    c["model_p_num"] = pd.to_numeric(c["model_p"], errors="coerce")
    c["cal_p_num"] = pd.to_numeric(c["cal_p"], errors="coerce")
    c["series"] = c["series"].fillna("unknown").astype(str)
    c["period"] = c["period"].fillna("unknown").astype(str)
    c["ask_band"] = _ask_bucket(c["price"])
    lh = pd.to_numeric(c["lead_h"], errors="coerce")
    c["lead_bucket"] = pd.cut(lh, bins=[-1, 1, 4, 12, 48, 1e9],
                              labels=["<=1h", "1-4h", "4-12h", "12-48h", ">48h"]).astype(str)
    c.loc[lh.isna(), "lead_bucket"] = "unknown"
    c["log_lead"] = np.log1p(lh.clip(lower=0, upper=168).fillna(0.0)).astype(float)
    c["lead_missing"] = lh.isna().astype(float)
    nt = pd.to_numeric(c["n_tickets"], errors="coerce")
    c["ntickets_bucket"] = pd.cut(nt, bins=[0, 1, 2, 4, 1e9],
                                  labels=["1", "2", "3-4", "5+"]).astype(str)
    c.loc[nt.isna(), "ntickets_bucket"] = "unknown"
    hr = pdt.dt.tz_convert("America/New_York").dt.hour
    c["hour_bucket"] = pd.cut(hr, bins=[-1, 13, 17, 23],
                              labels=["<=13", "14-17", "18-23"]).astype(str)
    c.loc[hr.isna(), "hour_bucket"] = "unknown"
    c["ask_mtype"] = c["ask_band"].astype(str) + "|" + c["mtype2"].astype(str)
    return c


def prep_game_line(which="both"):
    o = pd.read_parquet(NCAAB_DIR / "oos_priced_legs.parquet").copy() if which in ("both", "disc") else None
    h = pd.read_parquet(NCAAB_DIR / "holdout_priced_legs.parquet").copy() if which in ("both", "hold") else None
    for d in [x for x in (o, h) if x is not None]:
        d["kind"] = d["kind"].astype(str)
        d["side"] = d["side"].astype(str)
        d["team"] = d["team"].astype(str)
        home = d["team"].values == "home"
        sgn = np.where(home, 1.0, -1.0)
        z_m = (d["line"].values - sgn * d["mm"].values) / d["sm"].values
        z_t = (d["line"].values - d["mt"].values) / d["st"].values
        py = 1.0 - norm.cdf(np.where(d["kind"].values == "TOTAL", z_t, z_m))
        d["p_model"] = np.where(d["side"].values == "YES", py, 1.0 - py)
        d["y"] = d["y"].astype(float)
        d["price"] = d["ask"].astype(float)
        d["date"] = d["gd"].astype(str)
        d["game"] = d["gid"].astype(str)
        d["is_total"] = (d["kind"] == "TOTAL").astype(float)
        d["is_spread"] = (d["kind"] == "SPREAD").astype(float)
        d["is_yes"] = (d["side"] == "YES").astype(float)
        d["is_home"] = (d["team"] == "home").astype(float)
        d["ask_bucket"] = _ask_bucket(d["price"])
        lb = np.full(len(d), "game", dtype=object)
        mt = d["kind"].values == "TOTAL"
        ms = d["kind"].values == "SPREAD"
        line = pd.to_numeric(d["line"], errors="coerce").values
        lb[mt] = pd.cut(line[mt], bins=[-1e9, 140, 155, 1e9],
                        labels=["total<140", "total140-155", "total>155"]).astype(str)
        lb[ms] = pd.cut(line[ms], bins=[-1e9, 7, 14, 1e9],
                        labels=["spread<=7", "spread7-14", "spread>14"]).astype(str)
        d["line_bucket"] = lb.astype(str)
        fav = (sgn * d["mm"].values) > 0
        d["fav_dog"] = np.where(fav, "backed_fav", "backed_dog")
        mg = pd.to_numeric(d["min_games"], errors="coerce") if "min_games" in d.columns else pd.Series(np.nan, index=d.index)
        d["min_games_bucket"] = pd.cut(mg, bins=[-1, 8, 9, 1e9],
                                       labels=["<=8", "9", "10+"]).astype(str)
        d.loc[mg.isna(), "min_games_bucket"] = "unknown"
        d["ask_kind"] = d["ask_bucket"].astype(str) + "|" + d["kind"].astype(str)
    if o is not None:
        o = o[o["date"] < HOLDOUT_START].copy()
        o = o.sort_values(["date", "game", "ticker", "side"]).reset_index(drop=True)
        dates = sorted(o["date"].unique())
        cnt = o["date"].value_counts()
        total = len(o)
        cum = 0
        fmap = {}
        for dd in dates:
            fmap[dd] = 1 + min(3, int(4 * cum / total))
            cum += int(cnt[dd])
        o["fold_i"] = o["date"].map(fmap).astype(int)
    if h is not None:
        h = h[h["date"] >= HOLDOUT_START].copy()
        h = h.sort_values(["date", "game", "ticker", "side"]).reset_index(drop=True)
    return o, h


def prep_kalshi85():
    k = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
    kn = k[k["sport"].astype(str).str.upper() == "NCAAB"].copy()
    kn["hit"] = pd.to_numeric(kn["outcome_hit"], errors="coerce")
    kn = kn[kn["hit"].isin([0, 1]) & kn["ask"].notna()].copy()
    kn["y"] = kn["hit"].astype(float)
    kn["p"] = kn["ask"].astype(float)
    kn["price"] = kn["ask"].astype(float)
    kn["date"] = kn["date"].astype(str)
    kn["game"] = kn["game"].astype(str)
    kn["side_filled"] = kn["side"].fillna("unknown").astype(str).str.lower()
    kn["stat_family"] = kn["stat_family"].fillna("unknown").astype(str)
    kn["leg_type"] = kn["leg_type"].fillna("unknown").astype(str)
    kn["is_yes"] = kn["side_filled"].eq("yes").astype(float)
    kn["is_total_sf"] = kn["stat_family"].eq("Total").astype(float)
    kn["is_spread_sf"] = kn["stat_family"].eq("Spread").astype(float)
    qm = pd.to_numeric(kn["quote_minutes_before_start"], errors="coerce")
    kn["log_quote"] = np.log1p(qm.clip(lower=0, upper=10080).fillna(0.0)).astype(float)
    kn["quote_missing"] = qm.isna().astype(float)
    kn["quote_bucket"] = pd.cut(qm, bins=[-1, 15, 60, 180, 1e9],
                                labels=["<=15m", "15-60m", "60-180m", ">180m"]).astype(str)
    kn["ask_band"] = pd.cut(kn["price"], bins=[0.8499, 0.88, 0.90, 0.92, 0.94, 0.9501],
                            labels=["0.85-0.88", "0.88-0.90", "0.90-0.92",
                                    "0.92-0.94", "0.94-0.95"]).astype(str)
    kn["season_year"] = np.where(kn["date"].astype(str) < "2026-07-01", "2025-26", "2026-27")
    dow = pd.to_datetime(kn["date"], errors="coerce").dt.dayofweek
    kn["dow_grp"] = np.where(dow >= 5, "weekend", np.where(dow < 0, "unknown", "weekday"))
    kn["ask_family"] = kn["ask_band"].astype(str) + "|" + kn["stat_family"].astype(str)
    kn["quote_family"] = kn["quote_bucket"].astype(str) + "|" + kn["stat_family"].astype(str)
    dates = sorted(kn["date"].unique())
    cnt = kn["date"].value_counts()
    total = len(kn)
    cum = 0
    fmap = {}
    for dd in dates:
        fmap[dd] = 1 + min(3, int(4 * cum / total))
        cum += int(cnt[dd])
    kn["fold_i"] = kn["date"].map(fmap).astype(int)
    kn = kn.sort_values(["date", "game", "kalshi_ticker", "side"]).reset_index(drop=True)
    return kn


def prep_hist_realvig():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "hit", "ask", "fair",
            "price_source", "f_is_conf", "f_neutral", "f_min_games"]
    f = pd.read_parquet(INP / "fs_parlay_legs.parquet", columns=cols,
                        filters=[("sport", "==", "NCAAB"), ("price_source", "==", "book_game_contract")])
    fn = f[f["hit"].isin([0, 1]) & f["fair"].notna() & f["ask"].notna()].copy()
    fn["y"] = fn["hit"].astype(float)
    fn["p"] = fn["fair"].astype(float)
    fn["price"] = fn["ask"].astype(float)
    fn["date"] = fn["date"].astype(str)
    fn["game"] = fn["gid"].astype(str)
    fn["market"] = fn["market"].astype(str)
    fn["side_filled"] = fn["side"].fillna("unknown").astype(str).str.upper()
    fn["season"] = fn["season"].astype(str)
    fn["is_yes"] = fn["side_filled"].eq("YES").astype(float)
    fn["is_total_m"] = fn["market"].eq("total").astype(float)
    fn["is_spread_m"] = fn["market"].eq("spread").astype(float)
    fn["season_2526"] = fn["season"].eq("2025-26").astype(float)
    fn["conf"] = np.where(pd.to_numeric(fn["f_is_conf"], errors="coerce").fillna(0) > 0,
                          "conf", "nonconf")
    fn["neutral"] = np.where(pd.to_numeric(fn["f_neutral"], errors="coerce").fillna(0) > 0,
                             "neutral", "home")
    lb = np.full(len(fn), "ml", dtype=object)
    line = pd.to_numeric(fn["line"], errors="coerce").values
    mk = fn["market"].values
    msp = mk == "spread"
    mtot = mk == "total"
    lb[msp] = pd.cut(np.abs(line[msp]), bins=[-1, 3, 8, 1e9],
                     labels=["spread<=3", "spread3-8", "spread>8"]).astype(str)
    lb[mtot] = pd.cut(line[mtot], bins=[-1e9, 142, 152, 1e9],
                      labels=["total<142", "total142-152", "total>152"]).astype(str)
    fn["line_bucket"] = lb.astype(str)
    fmg = pd.to_numeric(fn["f_min_games"], errors="coerce")
    fn["min_games_bucket"] = pd.cut(fmg, bins=[-1, 10, 20, 1e9],
                                    labels=["<=10", "11-20", "21+"]).astype(str)
    fn.loc[fmg.isna(), "min_games_bucket"] = "unknown"
    fn["ask_band"] = pd.cut(fn["price"], bins=[-0.001, 0.80, 0.85, 0.90, 0.95, 1.001],
                           labels=["<=0.80", "0.80-0.85", "0.85-0.90", "0.90-0.95", "0.95+"],
                           right=False).astype(str)
    dates = sorted(fn["date"].unique())
    cnt = fn["date"].value_counts()
    total = len(fn)
    cum = 0
    fmap = {}
    for dd in dates:
        fmap[dd] = 1 + min(3, int(4 * cum / total))
        cum += int(cnt[dd])
    fn["fold_i"] = fn["date"].map(fmap).astype(int)
    fn = fn.sort_values(["date", "game", "market", "side"]).reset_index(drop=True)
    return fn


# ----------------------------------------------------------------------------- variant sets
GL_CTX = ["is_total", "is_spread", "is_yes", "is_home"]
RM_CTX = ["is_live", "is_yes_side", "log_lead", "lead_missing"]
RP_CTX = ["is_yes_side", "log_lead", "lead_missing", "is_total_mt", "is_spread_mt"]
K_CTX = ["is_yes", "log_quote", "quote_missing", "is_total_sf", "is_spread_sf"]
H_CTX = ["is_yes", "is_total_m", "is_spread_m", "season_2526"]


def _v(vid, method, group_col=None, grouping="all", extra_cols=None):
    return {"id": vid, "method": method, "group_col": group_col, "grouping": grouping,
            "extra_cols": extra_cols}


P3_GLOB = ["platt_shift", "brier_platt", "probit_platt", "cloglog_platt", "platt_plus_p",
           "beta_ridge_0.1", "beta_ridge_1", "beta_ridge_10",
           "spline_logit_2k", "spline_logit_4",
           "iso_blend_0.25", "iso_blend_0.5",
           "bandfit_platt", "bandfit_beta", "bandfit_iso"]


def _with_groups(vs, groups):
    for gname, gcol, m in groups:
        vs.append(_v(f"{gname}|{m}", m, gcol, gname))
    return vs


def game_line_model_variants():
    vs = [_v(f"all|{m}", m) for m in P3_GLOB]
    return _with_groups(vs, [
        ("min_games_bucket", "min_games_bucket", "hier_platt_100"),
        ("min_games_bucket", "min_games_bucket", "brier_platt"),
        ("fav_dog", "fav_dog", "hier_platt_100"),
        ("fav_dog", "fav_dog", "platt"),
        ("ask_kind", "ask_kind", "hier_platt_150"),
        ("ask_kind", "ask_kind", "platt"),
        ("kind", "kind", "beta_ridge_1"),
        ("ask_band", "ask_bucket", "platt_shift"),
    ])


def game_line_price_variants():
    vs = [_v(f"all|{m}", m) for m in P3_GLOB]
    return _with_groups(vs, [
        ("min_games_bucket", "min_games_bucket", "hier_platt_100"),
        ("fav_dog", "fav_dog", "platt"),
        ("ask_kind", "ask_kind", "hier_platt_150"),
        ("ask_kind", "ask_kind", "platt"),
        ("kind", "kind", "beta_ridge_1"),
        ("ask_band", "ask_bucket", "platt_shift"),
    ])


def real_model_variants():
    vs = [_v(f"all|{m}", m) for m in P3_GLOB]
    return _with_groups(vs, [
        ("hour_bucket", "hour_bucket", "platt"),
        ("hour_bucket", "hour_bucket", "hier_platt_100"),
        ("series", "series", "platt"),
        ("series", "series", "hier_platt_100"),
        ("lead_bucket", "lead_bucket", "hier_platt_100"),
        ("ask_mtype", "ask_mtype", "hier_platt_100"),
        ("mtype2", "mtype2", "beta_ridge_1"),
        ("live_seg", "live_seg", "probit_platt"),
    ])


def real_price_variants():
    vs = [_v(f"all|{m}", m) for m in P3_GLOB]
    return _with_groups(vs, [
        ("hour_bucket", "hour_bucket", "platt"),
        ("hour_bucket", "hour_bucket", "hier_platt_100"),
        ("ask_mtype", "ask_mtype", "platt"),
        ("ask_mtype", "ask_mtype", "hier_platt_100"),
        ("lead_bucket", "lead_bucket", "platt"),
        ("series", "series", "beta_ridge_1"),
        ("mtype2", "mtype2", "beta_ridge_1"),
    ])


def kalshi85_variants():
    vs = [_v(f"all|{m}", m) for m in P3_GLOB]
    return _with_groups(vs, [
        ("season_year", "season_year", "platt"),
        ("season_year", "season_year", "hier_platt_500"),
        ("ask_family", "ask_family", "hier_platt_500"),
        ("quote_family", "quote_family", "hier_platt_500"),
        ("dow_grp", "dow_grp", "platt"),
        ("stat_family", "stat_family", "beta_ridge_1"),
        ("stat_family", "stat_family", "bandfit_platt"),
        ("ask_band", "ask_band", "bandfit_platt"),
        ("ask_band", "ask_band", "hier_beta_300"),
    ])


def hist_variants():
    vs = [_v(f"all|{m}", m) for m in P3_GLOB]
    return _with_groups(vs, [
        ("conf", "conf", "hier_platt_500"),
        ("neutral", "neutral", "platt"),
        ("line_bucket", "line_bucket", "hier_platt_500"),
        ("min_games_bucket", "min_games_bucket", "platt"),
        ("ask_band", "ask_band", "hier_platt_500"),
        ("market", "market", "beta_ridge_1"),
        ("market", "market", "bandfit_platt"),
    ])


# ----------------------------------------------------------------------------- band tables
def band_table(df, ycol="y", pcol="p", pricecol="price"):
    bands = [(0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.001)]
    out = []
    for lo, hi in bands:
        m = (df[pricecol].values >= lo) & (df[pricecol].values < hi)
        if m.sum() == 0:
            continue
        sub = df.loc[m]
        out.append({
            "band": f"{lo:.2f}-{min(hi,1.0):.2f}", "n": int(m.sum()),
            "games": int(sub["game"].nunique()),
            "dates": int(sub["date"].nunique()),
            "hit": float(sub[ycol].mean()),
            "price_mean": float(sub[pricecol].mean()),
            "model_mean": float(sub[pcol].mean()),
            "gap_hit_minus_price": float((sub[ycol] - sub[pricecol]).mean()),
            "brier_model": float(np.mean((np.clip(sub[pcol].values, .001, .999) - sub[ycol].values) ** 2)),
            "brier_price": float(np.mean((np.clip(sub[pricecol].values, .001, .999) - sub[ycol].values) ** 2)),
            "p_game_hit_minus_price": cluster_p((sub[ycol] - sub[pricecol]).values, sub["game"].values),
            "p_date_hit_minus_price": cluster_p((sub[ycol] - sub[pricecol]).values, sub["date"].values),
        })
    return out


def calib_slope_intercept(p, y):
    p = clip_p(p)
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(
        logit(p).reshape(-1, 1), np.asarray(y, float))
    return {"slope_logit": float(lr.coef_[0][0]), "intercept_logit": float(lr.intercept_[0])}


def mark_mt(led, raw_col="p_cons_raw"):
    led["bh_q_raw"] = bh_qvalues(led[raw_col].values)
    V = len(led)
    led["bonf05_raw"] = led[raw_col] <= 0.05 / V
    led["bonf10_raw"] = led[raw_col] <= 0.10 / V
    return led


# ----------------------------------------------------------------------------- generic discovery run
def run_family_walkforward(df_disc, variants, family, slices, oos_folds, min_n,
                           fold_col="fold_i", extra_cols=None):
    oos = df_disc[df_disc[fold_col].isin(oos_folds)].copy().reset_index(drop=True)
    oos_mask = df_disc[fold_col].isin(oos_folds).to_numpy()
    preds_by_variant = {}
    for v in variants:
        preds = np.full(len(df_disc), np.nan)
        v_extra = v.get("extra_cols")
        for k in oos_folds:
            tr = df_disc[df_disc[fold_col] < k]
            ev_idx = df_disc.index[df_disc[fold_col] == k].to_numpy()
            if len(tr) == 0 or len(ev_idx) == 0:
                continue
            obj = fit_grouped(v["method"], tr, v["group_col"], min_n, extra_cols=v_extra)
            preds[ev_idx] = apply_grouped(obj, df_disc.loc[ev_idx])
        preds_by_variant[v["id"]] = preds[oos_mask]
    rows = []
    for v in variants:
        for sname, mask in slices(oos):
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, preds_by_variant[v["id"]][mask],
                               ref_raw=sub["p"].values, ref_price=sub["price"].values)
            row = {"family": family, "sport": "NCAAB", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v["group_col"] else "",
                   "n_fit_full": int(len(df_disc)),
                   "n_eval_rows_fit": int(sum(len(df_disc[df_disc[fold_col] < k]) for k in oos_folds))}
            if extra_cols:
                row.update({k: v2 for k, v2 in extra_cols.items()})
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led = mark_mt(led)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["bonf10_price"] = led["p_cons_price"] <= 0.10 / V
    return led, preds_by_variant, oos


def candidate_mask(led, mode):
    if mode == "model":
        return ((led["bh_q_raw"] <= 0.10) & (led["bh_q_price"] <= 0.10)
                & (led["d_brier_vs_raw"] > 0) & (led["d_brier_vs_price"] > 0)
                & led["fold_stable_raw"] & led["fold_stable_price"])
    return ((led["bh_q_price"] <= 0.10) & (led["d_brier_vs_price"] > 0)
            & led["fold_stable_price"])


def freeze_maps(df_disc, variants, min_n, input_desc, family):
    frozen = {"family": family, "phase_created": "discovery", "holdout_start": HOLDOUT_START,
              "sport": "NCAAB", "input": input_desc, "fit_rows": int(len(df_disc)),
              "fit_date_min": str(df_disc["date"].min()), "fit_date_max": str(df_disc["date"].max()),
              "variants": []}
    for v in variants:
        obj = fit_grouped(v["method"], df_disc, v["group_col"], min_n,
                          extra_cols=v.get("extra_cols"))
        frozen["variants"].append({"id": v["id"], "method": v["method"], "grouping": v["grouping"],
                                   "group_col": v["group_col"] or "", "map": obj})
    return frozen


# ----------------------------------------------------------------------------- red-team pass-1 candidates
def _date_stability(dates, deltas):
    s = pd.DataFrame({"date": pd.Series(dates).astype(str).values, "d": np.asarray(deltas)})
    g = s.groupby("date")["d"].agg(["mean", "size"])
    p = float((g["mean"] > 0).mean()) if len(g) else float("nan")
    sw = sorted(g["mean"].tolist())
    trimmed = float(np.mean(sw[1:-1])) if len(sw) > 2 else float(np.mean(sw))
    los = []
    if len(sw) > 2:
        for dt in g.index:
            m = s["date"].values != dt
            los.append(float(s["d"].values[m].mean()))
    return {
        "n_dates": int(len(g)), "frac_dates_positive": p,
        "min_date_mean": float(min(sw)) if sw else float("nan"),
        "max_date_mean": float(max(sw)) if sw else float("nan"),
        "trimmed_mean_drop_best_worst": trimmed,
        "leave_one_date_out_all_positive": bool(len(los) > 0 and all(v > 0 for v in los)),
        "leave_one_date_out_min_mean": float(min(los)) if los else float("nan"),
        "pooled_mean": float(np.mean(deltas)),
    }


def redteam_r2(go, dp, dm, kn, fn):
    out = {}

    def wf_preds(df, method, group_col, folds, min_n):
        preds = np.full(len(df), np.nan)
        for k in folds:
            tr = df[df["fold_i"] < k]
            ev_idx = df.index[df["fold_i"] == k].to_numpy()
            if len(tr) == 0 or len(ev_idx) == 0:
                continue
            obj = fit_grouped(method, tr, group_col, min_n)
            preds[ev_idx] = apply_grouped(obj, df.loc[ev_idx])
        oos = df[df["fold_i"].isin(folds)].reset_index(drop=True)
        po = preds[df["fold_i"].isin(folds).to_numpy()]
        return oos, po

    # game-line model pass-2 top candidates
    out["game_line_model"] = []
    for vid, method, gcol in [("ask_band|hier_platt_100", "hier_platt_100", "ask_bucket"),
                              ("ask_band|platt", "platt", "ask_bucket")]:
        oos, po = wf_preds(go, method, gcol, [2, 3, 4], 100)
        for sname, mask in [("all", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.8) & (oos["price"].values < 0.95))]:
            y = oos["y"].values
            d = (np.clip(oos["price"].values, .001, .999) - y) ** 2 - (np.clip(po, .001, .999) - y) ** 2
            out["game_line_model"].append({
                "variant_id": vid, "slice": sname, "n": int(mask.sum()),
                "d_brier_vs_price": float(d[mask].mean()),
                "date_stability": _date_stability(oos.loc[mask, "date"].values, d[mask])})

    # game-line price pass-2 top candidates
    out["game_line_price"] = []
    for vid, method, gcol in [("all|spline_logit_5", "spline_logit_5", None),
                              ("ask_band|platt", "platt", "ask_bucket")]:
        oos, po = wf_preds(go, method, gcol, [2, 3, 4], 100)
        for sname, mask in [("all", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.8) & (oos["price"].values < 0.95))]:
            y = oos["y"].values
            d = (np.clip(oos["price"].values, .001, .999) - y) ** 2 - (np.clip(po, .001, .999) - y) ** 2
            out["game_line_price"].append({
                "variant_id": vid, "slice": sname, "n": int(mask.sum()),
                "d_brier_vs_price": float(d[mask].mean()),
                "date_stability": _date_stability(oos.loc[mask, "date"].values, d[mask])})

    # real price pass-2 top candidates
    out["real_price"] = []
    for vid, method, gcol in [("all|ensemble_platt_beta", "ensemble_platt_beta", None),
                              ("ntickets_bucket|platt", "platt", "ntickets_bucket")]:
        oos, po = wf_preds(dp, method, gcol, [2, 3, 4], PRIMARY_MIN_N)
        for sname, mask in [("all", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.8) & (oos["price"].values < 0.95))]:
            y = oos["y"].values
            d = (np.clip(oos["price"].values, .001, .999) - y) ** 2 - (np.clip(po, .001, .999) - y) ** 2
            out["real_price"].append({
                "variant_id": vid, "slice": sname, "n": int(mask.sum()),
                "d_brier_vs_price": float(d[mask].mean()),
                "date_stability": _date_stability(oos.loc[mask, "date"].values, d[mask])})

    # real model pass-2 top candidate
    out["real_model"] = []
    for vid, method, gcol in [("ntickets_bucket|platt", "platt", "ntickets_bucket")]:
        oos, po = wf_preds(dm, method, gcol, [2, 3], PRIMARY_MIN_N)
        for sname, mask in [("all", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.8) & (oos["price"].values < 0.95))]:
            y = oos["y"].values
            dp_ = (np.clip(oos["price"].values, .001, .999) - y) ** 2 - (np.clip(po, .001, .999) - y) ** 2
            dr_ = (np.clip(oos["p"].values, .001, .999) - y) ** 2 - (np.clip(po, .001, .999) - y) ** 2
            out["real_model"].append({
                "variant_id": vid, "slice": sname, "n": int(mask.sum()),
                "d_brier_vs_raw": float(dr_[mask].mean()),
                "d_brier_vs_price": float(dp_[mask].mean()),
                "date_stability_vs_price": _date_stability(oos.loc[mask, "date"].values, dp_[mask])})

    # kalshi85 pass-2 top candidate
    out["kalshi85"] = []
    for vid, method, gcol in [("quote_bucket|hier_platt_500", "hier_platt_500", "quote_bucket")]:
        oos, po = wf_preds(kn, method, gcol, [2, 3, 4], KALSHI_MIN_N)
        y = oos["y"].values
        d = (np.clip(oos["price"].values, .001, .999) - y) ** 2 - (np.clip(po, .001, .999) - y) ** 2
        ds = _date_stability(oos["date"].values, d)
        dates = sorted(oos["date"].unique())
        half = len(dates) // 2
        d1 = d[oos["date"].isin(dates[:half]).values]
        d2 = d[oos["date"].isin(dates[half:]).values]
        dr = d[oos["date"].isin(set(dates[-30:])).values]
        out["kalshi85"].append({
            "variant_id": vid, "n": int(len(oos)), "d_brier_vs_ask": float(d.mean()),
            "date_stability": ds, "first_half_d": float(d1.mean()),
            "second_half_d": float(d2.mean()), "last30dates_d": float(dr.mean()),
            "last30dates_n": int(len(dr))})

    # hist pass-2 top candidate
    out["hist_realvig"] = []
    for vid, method, gcol in [("season|hier_platt_500", "hier_platt_500", "season")]:
        oos, po = wf_preds(fn, method, gcol, [2, 3, 4], HIST_MIN_N)
        for sname, mask in [("all_mainlines", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.8) & (oos["price"].values < 0.95))]:
            y = oos["y"].values
            dp_ = (np.clip(oos["price"].values, .001, .999) - y) ** 2 - (np.clip(po, .001, .999) - y) ** 2
            dr_ = (np.clip(oos["p"].values, .001, .999) - y) ** 2 - (np.clip(po, .001, .999) - y) ** 2
            out["hist_realvig"].append({
                "variant_id": vid, "slice": sname, "n": int(mask.sum()),
                "d_brier_vs_fair": float(dr_[mask].mean()),
                "d_brier_vs_ask": float(dp_[mask].mean()),
                "date_stability_vs_fair": _date_stability(oos.loc[mask, "date"].values, dr_[mask]),
                "date_stability_vs_ask": _date_stability(oos.loc[mask, "date"].values, dp_[mask])})
    return out


# ----------------------------------------------------------------------------- discovery main
def run_discovery():
    r = {}
    # ---------------- Universe 1: game-line model & price
    go, _ = prep_game_line(which="disc")  # holdout file is NOT read in discovery
    disc = go.copy()
    disc["p"] = disc["p_model"].astype(float)
    disc["price"] = disc["ask"].astype(float)
    min_n = 100
    oos_folds = [2, 3, 4]
    slices = lambda o: [("all", np.ones(len(o), dtype=bool)),
                        ("band80_95", (o["price"].values >= 0.80) & (o["price"].values < 0.95))]
    led_m, _, oos_m = run_family_walkforward(disc, game_line_model_variants(),
                                             "model_game_line_recal", slices, oos_folds, min_n)
    led_m["disc_candidate"] = candidate_mask(led_m, "model")
    led_p, _, oos_p = run_family_walkforward(disc, game_line_price_variants(),
                                             "price_game_line_recal", slices, oos_folds, min_n)
    led_p["disc_candidate"] = candidate_mask(led_p, "price")
    fm_gl = freeze_maps(disc, game_line_model_variants(), min_n,
                        "research/gb200_zero_miss/ncaab/oos_priced_legs.parquet", "model_game_line_recal")
    fp_gl = freeze_maps(disc, game_line_price_variants(), min_n,
                        "research/gb200_zero_miss/ncaab/oos_priced_legs.parquet", "price_game_line_recal")
    gl_ref = {}
    for sname, mask in slices(oos_m):
        sub = oos_m.loc[mask].reset_index(drop=True)
        gl_ref[sname] = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values,
                                       ref_price=sub["price"].values)
        gl_ref[sname]["calib_model"] = calib_slope_intercept(sub["p"].values, sub["y"].values)
        gl_ref[sname]["calib_price"] = calib_slope_intercept(sub["price"].values, sub["y"].values)
    gl_desc = {
        "n_discovery_total": int(len(disc)), "dates": int(disc["date"].nunique()),
        "games": int(disc["game"].nunique()), "date_min": disc["date"].min(),
        "date_max": disc["date"].max(),
        "fold_counts": {f"F{k}": int((disc["fold_i"] == k).sum()) for k in [1, 2, 3, 4]},
        "band80_95_n": int(((disc["price"] >= 0.80) & (disc["price"] < 0.95)).sum()),
        "by_kind_band80_95": [], "by_kind": [], "by_band_discovery_oos": band_table(oos_m),
        "calib_model_all": calib_slope_intercept(disc["p"].values, disc["y"].values),
        "calib_price_all": calib_slope_intercept(disc["price"].values, disc["y"].values),
    }
    for kk, sub in disc.groupby("kind"):
        gl_desc["by_kind"].append({"kind": kk, "n": int(len(sub)), "hit": float(sub["y"].mean()),
                                   "ask_mean": float(sub["price"].mean()),
                                   "model_mean": float(sub["p_model"].mean()),
                                   "brier_model": float(np.mean((sub["p_model"] - sub["y"]) ** 2)),
                                   "brier_price": float(np.mean((sub["price"] - sub["y"]) ** 2))})
    for kk, sub in disc[(disc["price"] >= 0.8) & (disc["price"] < 0.95)].groupby("kind"):
        gl_desc["by_kind_band80_95"].append({
            "kind": kk, "n": int(len(sub)), "hit": float(sub["y"].mean()),
            "ask_mean": float(sub["price"].mean()), "model_mean": float(sub["p_model"].mean()),
            "gap_hit_minus_ask": float((sub["y"] - sub["price"]).mean()),
            "brier_model": float(np.mean((sub["p_model"] - sub["y"]) ** 2)),
            "brier_price": float(np.mean((sub["price"] - sub["y"]) ** 2))})
    r["game_line"] = {"desc": gl_desc, "ref": gl_ref,
                      "n_model_variants": len(game_line_model_variants()),
                      "n_price_variants": len(game_line_price_variants())}

    # ---------------- Universe 2: real_distinct_legs model
    cbb = prep_real_legs(holdout_val=0)
    dm = cbb[(cbb["is_holdout"] == 0) & cbb["model_p_num"].notna()].copy()
    dm["p"] = dm["model_p_num"].astype(float)
    dm["price"] = dm["price"].astype(float)
    dm["series"] = dm["series"].astype(str)
    dm["mtype2"] = dm["mtype2"].astype(str)
    dm = dm.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    dm["fold_i"] = np.where(dm["placed_date"] <= "2026-12-02", 1,
                            np.where(dm["placed_date"] <= "2026-12-04", 2, 3)).astype(int)
    slices_rm = lambda o: [("all", np.ones(len(o), dtype=bool)),
                           ("band80_95", (o["price"].values >= 0.80) & (o["price"].values < 0.95))]
    led_rm, _, oos_rm = run_family_walkforward(dm, real_model_variants(), "primary_real_model",
                                               slices_rm, [2, 3], PRIMARY_MIN_N)
    led_rm["disc_candidate"] = candidate_mask(led_rm, "model")
    fm_rm = freeze_maps(dm, real_model_variants(), PRIMARY_MIN_N,
                        "research/gb200_zero_miss/inputs/real_distinct_legs.parquet model rows",
                        "primary_real_model")
    rm_ref = {}
    for sname, mask in slices_rm(oos_rm):
        sub = oos_rm.loc[mask].reset_index(drop=True)
        rm_ref[sname] = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values,
                                       ref_price=sub["price"].values)
    r["real_model"] = {"n": len(dm), "dates": int(dm["placed_date"].nunique()),
                       "games": int(dm["game"].nunique()), "ref": rm_ref,
                       "n_variants": len(real_model_variants())}

    # ---------------- Universe 3: real_distinct_legs price recal
    dp = cbb[(cbb["is_holdout"] == 0) & (cbb["live_seg"] != "live")].copy()
    dp["p"] = dp["price"].astype(float)
    dp["price"] = dp["price"].astype(float)
    dp["series"] = dp["series"].astype(str)
    dp["mtype2"] = dp["mtype2"].astype(str)
    dp = dp.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    dp["fold_i"] = np.where(dp["placed_date"] <= "2026-12-02", 1,
                            np.where(dp["placed_date"] <= "2026-12-04", 2,
                                     np.where(dp["placed_date"] <= "2026-12-11", 3, 4))).astype(int)
    led_rp, _, oos_rp = run_family_walkforward(dp, real_price_variants(), "price_real_recal",
                                               slices_rm, [2, 3, 4], PRIMARY_MIN_N)
    led_rp["disc_candidate"] = candidate_mask(led_rp, "price")
    fp_rp = freeze_maps(dp, real_price_variants(), PRIMARY_MIN_N,
                        "research/gb200_zero_miss/inputs/real_distinct_legs.parquet pregame price rows",
                        "price_real_recal")
    rp_ref = {}
    for sname, mask in slices_rm(oos_rp):
        sub = oos_rp.loc[mask].reset_index(drop=True)
        rp_ref[sname] = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values,
                                       ref_price=sub["price"].values)
    r["real_price"] = {"n": len(dp), "dates": int(dp["placed_date"].nunique()),
                       "games": int(dp["game"].nunique()), "ref": rp_ref,
                       "n_variants": len(real_price_variants())}

    # ---------------- Universe 4: Kalshi 85-95 NCAAB
    kn = prep_kalshi85()
    led_k, _, oos_k = run_family_walkforward(kn, kalshi85_variants(), "kalshi85_new",
                                             lambda o: [("all_85_95", np.ones(len(o), dtype=bool))],
                                             [2, 3, 4], KALSHI_MIN_N)
    led_k["disc_candidate"] = candidate_mask(led_k, "price")
    r["kalshi85"] = {"n": len(kn), "dates": int(kn["date"].nunique()),
                     "games": int(kn["game"].nunique()),
                     "date_min": kn["date"].min(), "date_max": kn["date"].max(),
                     "n_variants": len(kalshi85_variants())}
    k_ref = {"n_oos": int(len(oos_k)), "hit": float(oos_k["y"].mean()),
             "ask": float(oos_k["price"].mean()),
             "brier_ask": float(np.mean((oos_k["price"].values - oos_k["y"].values) ** 2)),
             "calib_ask": calib_slope_intercept(oos_k["price"].values, oos_k["y"].values),
             "by_ask_bin": []}
    for lo, hi in [(0.85, 0.88), (0.88, 0.90), (0.90, 0.92), (0.92, 0.94), (0.94, 0.9501)]:
        sub = oos_k[(oos_k["price"] >= lo) & (oos_k["price"] < hi)]
        if len(sub):
            k_ref["by_ask_bin"].append({"ask_bin": f"{lo:.2f}-{hi:.2f}", "n": int(len(sub)),
                                        "hit": float(sub["y"].mean()),
                                        "ask": float(sub["price"].mean()),
                                        "gap_hit_minus_ask": float((sub["y"] - sub["price"]).mean())})
    r["kalshi85_ref"] = k_ref

    # ---------------- Universe 5: historical real-vig fair
    fn = prep_hist_realvig()
    led_h, _, oos_h = run_family_walkforward(
        fn, hist_variants(), "hist_realvig_new",
        lambda o: [("all_mainlines", np.ones(len(o), dtype=bool)),
                   ("band80_95", (o["price"].values >= 0.80) & (o["price"].values < 0.95))],
        [2, 3, 4], HIST_MIN_N)
    # historical real-vig fair: require beating BOTH raw fair and the vigged ask
    led_h["disc_candidate"] = candidate_mask(led_h, "model")
    r["hist_realvig"] = {"n": len(fn), "dates": int(fn["date"].nunique()),
                         "games": int(fn["game"].nunique()),
                         "date_min": fn["date"].min(), "date_max": fn["date"].max(),
                         "n_variants": len(hist_variants())}
    h_ref = {}
    for sname, mask in [("all_mainlines", np.ones(len(oos_h), bool)),
                        ("band80_95", (oos_h["price"].values >= 0.8) & (oos_h["price"].values < 0.95))]:
        sub = oos_h.loc[mask].reset_index(drop=True)
        h_ref[sname] = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values,
                                      ref_price=sub["price"].values)
    r["hist_realvig_ref"] = h_ref

    ledgers = {"game_line_model": led_m, "game_line_price": led_p,
               "real_model": led_rm, "real_price": led_rp,
               "kalshi85": led_k, "hist_realvig": led_h}
    for name, led in ledgers.items():
        led.to_csv(OUT / f"ledger_{name}_discovery.csv", index=False)
    frozen_all = {"game_line_model": fm_gl, "game_line_price": fp_gl,
                  "real_model": fm_rm, "real_price": fp_rp}
    for name, froz in frozen_all.items():
        (OUT / f"frozen_{name}.json").write_text(json.dumps(froz, allow_nan=True))
    manifest = {
        "study": "GB200-024", "refill_pass": 3, "theme": "H_calibration",
        "sport": "NCAAB", "holdout_start": HOLDOUT_START, "research_only": True,
        "families": {k: {"variants": int(led["variant_id"].nunique()),
                         "tests": int(len(led)),
                         "bh_q10_pass_raw": int((led["bh_q_raw"] <= 0.10).sum()),
                         "bh_q10_pass_price": int((led["bh_q_price"] <= 0.10).sum()),
                         "bonf05_pass_price": int(led["bonf05_price"].sum()),
                         "candidates": led[led["disc_candidate"]]["variant_id"].tolist()}
                     for k, led in ledgers.items()},
        "frozen_variant_ids": {k: [v["id"] for v in f["variants"]] for k, f in frozen_all.items()},
    }
    (OUT / "frozen_manifest.json").write_text(json.dumps(manifest, indent=1, allow_nan=True, default=str))
    summary = {
        "study": "GB200-024-R3", "theme": "H_calibration", "sport": "NCAAB",
        "research_only": True, "discovery_only": True,
        "variant_counts": {k: {"variants": int(led["variant_id"].nunique()),
                               "tests": int(len(led))} for k, led in ledgers.items()},
        "total_fitted_variants": int(sum(led["variant_id"].nunique() for led in ledgers.values())),
        "total_tests_logged": int(sum(len(led) for led in ledgers.values())),
        "desc": r,
        "top_tables": {},
    }
    for k, led in ledgers.items():
        cols = ["variant_id", "slice", "n_eval", "hit", "price_mean", "brier_var", "brier_raw",
                "brier_price", "d_brier_vs_raw", "d_brier_vs_price", "p_cons_price", "bh_q_price",
                "folds_pos_price", "folds_valid_price", "fold_stable_price", "disc_candidate"]
        cols = [c for c in cols if c in led.columns]
        summary["top_tables"][k] = led.sort_values("d_brier_vs_price", ascending=False).head(8)[cols].round(6).to_dict("records")
    (OUT / "discovery_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=True, default=str))

    rt = redteam_r2(disc, dp, dm, kn, fn)
    (OUT / "redteam_summary.json").write_text(json.dumps(rt, indent=1, allow_nan=True, default=str))

    print(json.dumps({"ok": True, "phase": "discovery",
                      "total_variants": summary["total_fitted_variants"],
                      "total_tests": summary["total_tests_logged"],
                      "candidates": {k: manifest["families"][k]["candidates"] for k in ledgers}},
                     default=str))


# ----------------------------------------------------------------------------- holdout (frozen once)
def run_holdout():
    def art(name):
        for base in [OUT, HERE, HERE / "out"]:
            p = base / name
            if p.exists():
                return p
        raise FileNotFoundError(name)

    frozen_manifest = json.loads(art("frozen_manifest.json").read_text())
    verdict_rows = []

    # ---------------- game-line universe holdout (model & price)
    _, gh = prep_game_line(which="hold")
    assert gh is not None and len(gh) > 0 and (gh["date"] >= HOLDOUT_START).all()
    gh_model = gh.copy()
    gh_model["p"] = gh_model["p_model"].astype(float)
    gh_model["price"] = gh_model["ask"].astype(float)
    gh_price = gh.copy()
    gh_price["p"] = gh_price["price"].astype(float)

    def hold_slices(o):
        return [("all", np.ones(len(o), dtype=bool)),
                ("band80_95", (o["price"].values >= 0.80) & (o["price"].values < 0.95))]

    gl_hold_ref = {}
    for sname, mask in hold_slices(gh_model):
        sub = gh_model.loc[mask].reset_index(drop=True)
        ref = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values, ref_price=sub["price"].values)
        ref["calib_model"] = calib_slope_intercept(sub["p"].values, sub["y"].values)
        ref["calib_price"] = calib_slope_intercept(sub["price"].values, sub["y"].values)
        if "p_cal" in sub.columns:
            pc = np.clip(sub["p_cal"].values, 0.001, 0.999)
            ref["existing_p_cal_brier"] = float(np.mean((pc - sub["y"].values) ** 2))
            ref["existing_p_cal_ll"] = logloss(sub["y"].values, pc)
            ref["existing_p_cal_d_brier_vs_price"] = float(np.mean(
                (np.clip(sub["price"].values, .001, .999) - sub["y"].values) ** 2 - (pc - sub["y"].values) ** 2))
        gl_hold_ref[sname] = ref
    gl_hold_desc = {
        "n": int(len(gh_model)), "dates": int(gh_model["date"].nunique()),
        "games": int(gh_model["game"].nunique()),
        "date_counts": gh_model["date"].value_counts().sort_index().to_dict(),
        "band80_95_n": int(((gh_model["price"] >= 0.8) & (gh_model["price"] < 0.95)).sum()),
        "by_band": band_table(gh_model),
        "by_kind_band80_95": [], "by_kind": [],
    }
    for kk, sub in gh_model.groupby("kind"):
        gl_hold_desc["by_kind"].append({
            "kind": kk, "n": int(len(sub)), "hit": float(sub["y"].mean()),
            "ask_mean": float(sub["price"].mean()), "model_mean": float(sub["p_model"].mean()),
            "brier_model": float(np.mean((sub["p_model"] - sub["y"]) ** 2)),
            "brier_price": float(np.mean((sub["price"] - sub["y"]) ** 2)),
        })
    bdh = gh_model[(gh_model["price"] >= 0.8) & (gh_model["price"] < 0.95)]
    for kk, sub in bdh.groupby("kind"):
        gl_hold_desc["by_kind_band80_95"].append({
            "kind": kk, "n": int(len(sub)), "hit": float(sub["y"].mean()),
            "ask_mean": float(sub["price"].mean()), "model_mean": float(sub["p_model"].mean()),
            "gap_hit_minus_ask": float((sub["y"] - sub["price"]).mean()),
            "brier_model": float(np.mean((sub["p_model"] - sub["y"]) ** 2)),
            "brier_price": float(np.mean((sub["price"] - sub["y"]) ** 2)),
            "p_game_hit_minus_ask": cluster_p((sub["y"] - sub["price"]).values, sub["game"].values),
        })

    def score_frozen(frozen_file, df, family, mode, frozen_manifest_key):
        froz = json.loads(art(frozen_file).read_text())
        disc_led = pd.read_csv(art(f"ledger_{frozen_manifest_key}_discovery.csv"))
        out_rows = []
        for v in froz["variants"]:
            for sname, mask in hold_slices(df):
                sub = df.loc[mask].reset_index(drop=True)
                pred = apply_grouped(v["map"], sub)
                m = evaluate_preds(sub, pred, ref_raw=sub["p"].values, ref_price=sub["price"].values)
                row = {"family": family, "sport": "NCAAB", "slice": sname,
                       "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                       "group_col": v["group_col"] if v.get("group_col") else ""}
                row.update({("holdout_" + k): vv for k, vv in m.items()})
                drow = disc_led[(disc_led["variant_id"] == v["id"]) & (disc_led["slice"] == sname)]
                if len(drow):
                    d = drow.iloc[0]
                    row["disc_n_eval"] = d["n_eval"]
                    row["disc_hit"] = d["hit"]
                    row["disc_price_mean"] = d["price_mean"]
                    row["disc_d_brier_vs_raw"] = d["d_brier_vs_raw"]
                    row["disc_d_brier_vs_price"] = d["d_brier_vs_price"]
                    row["disc_bh_q_raw"] = d["bh_q_raw"]
                    row["disc_bh_q_price"] = d["bh_q_price"]
                    row["disc_fold_stable_raw"] = d["fold_stable_raw"]
                    row["disc_fold_stable_price"] = d["fold_stable_price"]
                    row["disc_folds_pos_raw"] = d["folds_pos_raw"]
                    row["disc_folds_valid_raw"] = d["folds_valid_raw"]
                    row["disc_folds_pos_price"] = d["folds_pos_price"]
                    row["disc_folds_valid_price"] = d["folds_valid_price"]
                    row["disc_candidate"] = bool(d["disc_candidate"])
                else:
                    row["disc_candidate"] = False
                out_rows.append(row)
        return pd.DataFrame(out_rows)

    def apply_verdicts(df_led, mode, gate_hold_n=50):
        def verdict(r):
            if not bool(r.get("disc_candidate", False)):
                return "NOT CONFIRMED"
            hn = r.get("holdout_n_eval", 0)
            if not np.isfinite(hn) or hn < gate_hold_n:
                return "INCONCLUSIVE"
            dp = r.get("holdout_d_brier_vs_price", np.nan)
            if not np.isfinite(dp) or dp <= 0:
                return "NOT CONFIRMED"
            if mode == "model":
                dr = r.get("holdout_d_brier_vs_raw", np.nan)
                if not np.isfinite(dr) or dr <= 0:
                    return "NOT CONFIRMED"
            return "CONFIRMED"
        df_led["verdict"] = df_led.apply(verdict, axis=1)
        return df_led

    res_gl_model = score_frozen("frozen_game_line_model.json", gh_model,
                                "model_game_line_recal", "model", "game_line_model")
    res_gl_price = score_frozen("frozen_game_line_price.json", gh_price,
                                "price_game_line_recal", "price", "game_line_price")
    res_gl_model = apply_verdicts(res_gl_model, "model")
    res_gl_price = apply_verdicts(res_gl_price, "price")

    # ---------------- real_distinct_legs holdout (price maps only; model_p null)
    cbb = prep_real_legs(holdout_val=1)
    hold_real = cbb[cbb["is_holdout"] == 1].copy()
    assert len(hold_real) > 0 and (hold_real["placed_date"] >= HOLDOUT_START).all()
    hold_price = hold_real[hold_real["live_seg"] != "live"].copy()
    hold_price["p"] = hold_price["price"].astype(float)
    hold_price["series"] = hold_price["series"].astype(str)
    hold_price["mtype2"] = hold_price["mtype2"].astype(str)
    hr_slices = [("all", np.ones(len(hold_price), bool)),
                 ("band80_95", (hold_price["price"].values >= 0.80) & (hold_price["price"].values < 0.95))]
    froz_rp = json.loads(art("frozen_real_price.json").read_text())
    disc_rp = pd.read_csv(art("ledger_real_price_discovery.csv"))
    rows_rp = []
    for v in froz_rp["variants"]:
        for sname, mask in hr_slices:
            sub = hold_price.loc[mask].reset_index(drop=True)
            pred = apply_grouped(v["map"], sub)
            m = evaluate_preds(sub, pred, ref_raw=sub["p"].values, ref_price=sub["price"].values)
            row = {"family": "price_real_recal", "sport": "NCAAB", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v.get("group_col") else ""}
            row.update({("holdout_" + k): vv for k, vv in m.items()})
            drow = disc_rp[(disc_rp["variant_id"] == v["id"]) & (disc_rp["slice"] == sname)]
            if len(drow):
                d = drow.iloc[0]
                row["disc_n_eval"] = d["n_eval"]
                row["disc_hit"] = d["hit"]
                row["disc_price_mean"] = d["price_mean"]
                row["disc_d_brier_vs_raw"] = d["d_brier_vs_raw"]
                row["disc_d_brier_vs_price"] = d["d_brier_vs_price"]
                row["disc_bh_q_raw"] = d["bh_q_raw"]
                row["disc_bh_q_price"] = d["bh_q_price"]
                row["disc_fold_stable_price"] = d["fold_stable_price"]
                row["disc_folds_pos_price"] = d["folds_pos_price"]
                row["disc_folds_valid_price"] = d["folds_valid_price"]
                row["disc_candidate"] = bool(d["disc_candidate"])
            else:
                row["disc_candidate"] = False
            rows_rp.append(row)
    res_rp = apply_verdicts(pd.DataFrame(rows_rp), "price")

    # ---------------- real model holdout ledger (0 model_p rows; no scoring)
    disc_rm = pd.read_csv(art("ledger_real_model_discovery.csv"))
    rows_rm = []
    for _, d in disc_rm.iterrows():
        rows_rm.append({
            "family": "primary_real_model", "sport": "NCAAB", "slice": d["slice"],
            "variant_id": d["variant_id"], "method": d["method"], "grouping": d["grouping"],
            "group_col": d["group_col"] if isinstance(d["group_col"], str) else "",
            "disc_n_eval": d["n_eval"], "disc_hit": d["hit"], "disc_price_mean": d["price_mean"],
            "disc_d_brier_vs_raw": d["d_brier_vs_raw"], "disc_d_brier_vs_price": d["d_brier_vs_price"],
            "disc_bh_q_raw": d["bh_q_raw"], "disc_bh_q_price": d["bh_q_price"],
            "disc_fold_stable_raw": d["fold_stable_raw"],
            "disc_fold_stable_price": d["fold_stable_price"],
            "disc_folds_pos_raw": d["folds_pos_raw"], "disc_folds_valid_raw": d["folds_valid_raw"],
            "disc_folds_pos_price": d["folds_pos_price"],
            "disc_folds_valid_price": d["folds_valid_price"],
            "disc_candidate": bool(d["disc_candidate"]),
            "holdout_n_eval": 0, "holdout_note": "0/263 holdout rows have model_p",
        })
    res_rm = apply_verdicts(pd.DataFrame(rows_rm), "model")

    # ---------------- supporting universes: no holdout rows
    sup_rows = []
    for fname, fam in [("kalshi85", "kalshi85_new"), ("hist_realvig", "hist_realvig_new")]:
        dl = pd.read_csv(art(f"ledger_{fname}_discovery.csv"))
        for _, d in dl.iterrows():
            v = "NOT CONFIRMED"
            if bool(d["disc_candidate"]):
                v = "INCONCLUSIVE"
            rr = {"family": fam, "sport": "NCAAB", "slice": d["slice"], "variant_id": d["variant_id"],
                  "method": d["method"], "grouping": d["grouping"], "group_col": d["group_col"] if isinstance(d["group_col"], str) else "",
                  "disc_n_eval": d["n_eval"], "disc_hit": d["hit"], "disc_price_mean": d["price_mean"],
                  "disc_d_brier_vs_raw": d["d_brier_vs_raw"], "disc_d_brier_vs_price": d["d_brier_vs_price"],
                  "disc_bh_q_raw": d["bh_q_raw"], "disc_bh_q_price": d["bh_q_price"],
                  "disc_fold_stable_price": d["fold_stable_price"],
                  "disc_folds_pos_price": d["folds_pos_price"],
                  "disc_folds_valid_price": d["folds_valid_price"],
                  "disc_candidate": bool(d["disc_candidate"]),
                  "holdout_n_eval": 0, "holdout_note": "no rows on/after 2026-12-28",
                  "verdict": v}
            sup_rows.append(rr)
    res_sup = pd.DataFrame(sup_rows)

    final_frames = {"game_line_model": res_gl_model, "game_line_price": res_gl_price,
                    "real_model": res_rm, "real_price": res_rp}
    for name, f in final_frames.items():
        f.to_csv(OUT / f"final_ledger_{name}.csv", index=False)
    res_sup.to_csv(OUT / "final_ledger_supporting.csv", index=False)

    def ref_rows(df_ref, name):
        rows = []
        for sname, d in df_ref.items():
            rr = {"reference": name, "slice": sname}
            rr.update({k: vv for k, vv in d.items() if not isinstance(vv, dict)})
            rows.append(rr)
        return pd.DataFrame(rows)

    # real holdout references
    hr_ref = {}
    for sname, mask in hr_slices:
        sub = hold_price.loc[mask].reset_index(drop=True)
        hr_ref[sname] = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values,
                                       ref_price=sub["price"].values)
    ref_frames = [ref_rows(gl_hold_ref, "game_line_holdout"),
                  ref_rows(hr_ref, "real_price_holdout")]
    for df_ref, fname in [(ref_frames[0], "holdout_references_game_line.csv"),
                          (ref_frames[1], "holdout_references_real_price.csv")]:
        df_ref.to_csv(OUT / fname, index=False)

    # band-level holdout read-out on best model variants is in summary
    all_final = pd.concat([res_gl_model, res_gl_price, res_rp, res_sup], ignore_index=True)
    vc = all_final.groupby("family")["verdict"].value_counts().unstack(fill_value=0).to_dict("index")
    summary = {
        "study": "GB200-024-R3", "theme": "H_calibration", "sport": "NCAAB",
        "holdout_only": True, "holdout_start": HOLDOUT_START,
        "holdout_desc": {
            "game_line_n": int(len(gh)), "game_line_dates": sorted(gh["date"].unique().tolist()),
            "game_line_games": int(gh["game"].nunique()),
            "real_price_n": int(len(hold_real)),
            "real_price_pregame_n": int(len(hold_price)),
            "real_model_p_nonnull": int(hold_real["model_p_num"].notna().sum())},
        "game_line_holdout_desc": gl_hold_desc,
        "game_line_holdout_ref": gl_hold_ref,
        "real_price_holdout_ref": hr_ref,
        "verdict_counts": {
            "model_game_line_recal": res_gl_model["verdict"].value_counts().to_dict(),
            "price_game_line_recal": res_gl_price["verdict"].value_counts().to_dict(),
            "price_real_recal": res_rp["verdict"].value_counts().to_dict(),
            "primary_real_model": res_rm["verdict"].value_counts().to_dict(),
            "supporting_no_holdout": res_sup["verdict"].value_counts().to_dict(),
        },
        "confirmed_variants": {
            "model_game_line_recal": res_gl_model[res_gl_model["verdict"] == "CONFIRMED"]["variant_id"].tolist(),
            "price_game_line_recal": res_gl_price[res_gl_price["verdict"] == "CONFIRMED"]["variant_id"].tolist(),
            "price_real_recal": res_rp[res_rp["verdict"] == "CONFIRMED"]["variant_id"].tolist(),
            "primary_real_model": res_rm[res_rm["verdict"] == "CONFIRMED"]["variant_id"].tolist(),
        },
        "top_holdout_model_game_line": res_gl_model.sort_values("holdout_d_brier_vs_price", ascending=False)
            .head(10)[["variant_id", "slice", "disc_n_eval", "disc_d_brier_vs_price", "disc_candidate",
                       "holdout_n_eval", "holdout_hit", "holdout_price_mean",
                       "holdout_d_brier_vs_price", "holdout_d_brier_vs_raw", "verdict"]].round(6).to_dict("records"),
        "top_holdout_price_game_line": res_gl_price.sort_values("holdout_d_brier_vs_price", ascending=False)
            .head(10)[["variant_id", "slice", "disc_n_eval", "disc_d_brier_vs_price", "disc_candidate",
                       "holdout_n_eval", "holdout_hit", "holdout_price_mean",
                       "holdout_d_brier_vs_price", "verdict"]].round(6).to_dict("records"),
        "top_holdout_real_price": res_rp.sort_values("holdout_d_brier_vs_price", ascending=False)
            .head(10)[["variant_id", "slice", "disc_n_eval", "disc_d_brier_vs_price", "disc_candidate",
                       "holdout_n_eval", "holdout_hit", "holdout_price_mean",
                       "holdout_d_brier_vs_price", "verdict"]].round(6).to_dict("records"),
    }
    (OUT / "holdout_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=True, default=str))
    print(json.dumps({"ok": True, "phase": "holdout", "verdict_counts": summary["verdict_counts"],
                      "confirmed": summary["confirmed_variants"]}, default=str))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["discovery", "holdout"], required=True)
    args = ap.parse_args()
    if args.phase == "discovery":
        run_discovery()
    else:
        run_holdout()


if __name__ == "__main__":
    main()
