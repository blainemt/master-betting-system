#!/usr/bin/env python3
"""GB200-016-R3 H_calibration (NHL only) - refill pass 3.

Refill pass 3: NEW calibration variants (Venn-Abers, kernel-weighted local
Platt around the 80-95 band, hierarchical partial-pooling Platt per series,
rolling-window Platt, offset-logit residual stack on price, probability
ensemble, quadratic logit, L2 beta, covariate Platt with lead/rest) +
pre-specified red-team checks on earlier candidates (3+ points props, 94-95c
overpricing, 91c tick spike, GOAL side=no, raw band edges, sub-bins).

Research only. Read-only derived inputs; no DB access, no trading, no writes
outside this work directory. Run phases separately so discovery never uses
holdout rows:
  --phase discovery  (is_holdout == 0 only; writes frozen maps + ledgers)
  --phase holdout    (is_holdout == 1 only; applies frozen maps once)
"""
import argparse
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out"))
OUT.mkdir(parents=True, exist_ok=True)
INPUT_DIR = Path("/workspace/master-betting/research/gb200_zero_miss/inputs")
HOLDOUT_START = "2026-12-28"
PRIMARY_MIN_N = 100
KALSHI_MIN_N = 200
HIST_MIN_N = 500
FOLD_MIN_N = 20
BIN_EDGES = np.array([0.0, 0.5, 0.7, 0.80, 0.85, 0.90, 0.95, 1.0001])


def find_file(name):
    for p in [HERE / name, HERE / "inputs" / name, HERE.parent / "inputs" / name, INPUT_DIR / name]:
        if p.exists():
            return p
    raise FileNotFoundError(f"input not found: {name}")


# ----------------------------------------------------------------------------- helpers
def clip_p(p, eps=1e-4):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))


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


def cluster_boot(delta, clusters, rng, B=2000):
    delta = np.asarray(delta, dtype=float)
    cl = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))[0]
    m = int(cl.max()) + 1
    sums = np.bincount(cl, weights=delta, minlength=m)
    sizes = np.bincount(cl, minlength=m).astype(float)
    idx = rng.integers(0, m, size=(B, m))
    means = sums[idx].sum(axis=1) / np.maximum(sizes[idx].sum(axis=1), 1.0)
    return {"mean": float(delta.mean()),
            "ci95": [float(v) for v in np.percentile(means, [2.5, 97.5])],
            "p_one_sided_le0": float(np.mean(means <= 0)),
            "n_clusters": int(m)}


def loo_cluster(delta, clusters):
    delta = np.asarray(delta, dtype=float)
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    out = []
    tot_sum = float(delta.sum())
    for c in np.unique(cl):
        m = cl == c
        rest = ~m
        out.append((str(c), int(m.sum()), float(delta[rest].mean()) if rest.sum() else float("nan"),
                    float(delta[m].sum())))
    vals = [v for _, _, v, _ in out if np.isfinite(v)]
    infl = sorted(out, key=lambda x: abs(x[3]), reverse=True)
    abs_sum = sum(abs(x[3]) for x in out)
    return {
        "loo_min": float(min(vals)) if vals else float("nan"),
        "loo_max": float(max(vals)) if vals else float("nan"),
        "loo_pos": int(sum(1 for v in vals if v > 0)),
        "loo_valid": int(len(vals)),
        "top_cluster": infl[0][0] if infl else None,
        "top_cluster_n": infl[0][1] if infl else None,
        "top_cluster_share_abs": float(abs(infl[0][3]) / abs_sum) if infl and abs_sum > 0 else float("nan"),
        "top_cluster_loo_mean": float(out[[x[0] for x in out].index(str(infl[0][0]))][2]) if infl else float("nan"),
    }


# ----------------------------------------------------------------------------- calibration methods
def fit_logit_offset(X, y, offset):
    beta = np.zeros(X.shape[1])
    for _ in range(80):
        eta = X @ beta + offset
        mu = 1.0 / (1.0 + np.exp(-np.clip(eta, -40, 40)))
        W = np.clip(mu * (1.0 - mu), 1e-8, None)
        H = X.T @ (X * W[:, None])
        g = X.T @ (y - mu)
        step = np.linalg.solve(H + 1e-8 * np.eye(len(beta)), g)
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    return beta


def _va_pav_at(us, su, cu, s, extra_y):
    pos = int(np.searchsorted(us, s))
    if pos < len(us) and abs(float(us[pos]) - float(s)) < 1e-12:
        su2 = su.copy()
        cu2 = cu.copy()
        su2[pos] += extra_y
        cu2[pos] += 1.0
        xpos = pos
    else:
        su2 = np.insert(su, pos, extra_y)
        cu2 = np.insert(cu, pos, 1.0)
        xpos = pos
    stack = []
    for i in range(len(su2)):
        ss = float(su2[i])
        cc = float(cu2[i])
        while stack and (stack[-1][0] / stack[-1][1]) > (ss / cc):
            ps, pc, _ = stack.pop()
            ss += ps
            cc += pc
        stack.append((ss, cc, i))
    prev_end = -1
    for ss, cc, end in stack:
        if prev_end < xpos <= end:
            return ss / cc
        prev_end = end
    return stack[-1][0] / stack[-1][1]


def venn_abers_apply(train_s, train_y, test_s):
    ts = np.round(np.clip(np.asarray(train_s, dtype=float), 0.0, 1.0), 6)
    ty = np.asarray(train_y, dtype=float)
    us, inv = np.unique(ts, return_inverse=True)
    su = np.bincount(inv, weights=ty, minlength=len(us)).astype(float)
    cu = np.bincount(inv, minlength=len(us)).astype(float)
    out = np.empty(len(test_s))
    for j, s in enumerate(np.clip(np.asarray(test_s, dtype=float), 0.0, 1.0)):
        sr = float(round(float(s), 6))
        p0 = _va_pav_at(us, su, cu, sr, 0.0)
        p1 = _va_pav_at(us, su, cu, sr, 1.0)
        denom = 1.0 - p0 + p1
        out[j] = p1 / denom if denom > 1e-12 else sr
    return np.clip(out, 0.001, 0.999)


def fit_map(method, tr):
    """tr must have p, y, price, date columns (date as YYYY-MM-DD string)."""
    p = clip_p(tr["p"].values)
    y = tr["y"].values.astype(float)
    if len(p) == 0:
        raise ValueError("empty train")
    price = clip_p(tr["price"].values) if "price" in tr else None

    if method == "temp":
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000, fit_intercept=False)
        lr.fit(logit(p).reshape(-1, 1), y)
        return {"method": "temp", "a": float(lr.coef_[0][0])}
    if method == "platt":
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        lr.fit(logit(p).reshape(-1, 1), y)
        return {"method": "platt", "coef": float(lr.coef_[0][0]), "intercept": float(lr.intercept_[0])}
    if method == "beta":
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "beta", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method == "spline2_logit":
        if len(p) < 40:
            return fit_map("temp", tr)
        x = logit(p)
        k1, k2 = [float(v) for v in np.quantile(x, [1.0 / 3.0, 2.0 / 3.0])]
        X = np.c_[x, np.maximum(0.0, x - k1), np.maximum(0.0, x - k2)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=3000).fit(X, y)
        return {"method": "spline2_logit", "knots": [k1, k2],
                "coef": [float(v) for v in lr.coef_[0]], "intercept": float(lr.intercept_[0])}
    if method.startswith("logit_shrink_price_"):
        return {"method": "logit_shrink_price", "w": float(method.split("logit_shrink_price_")[1])}
    if method.startswith("logit_blend_fixed_"):
        return {"method": "logit_blend_fixed", "w": float(method.split("logit_blend_fixed_")[1])}
    if method.startswith("shrink_price_"):
        return {"method": "shrink_price", "w": float(method.split("shrink_price_")[1])}
    if method.startswith("logit_shrink_base_"):
        return {"method": "logit_shrink_base", "w": float(method.split("logit_shrink_base_")[1]),
                "base": float(y.mean())}
    if method.startswith("shrink_base_"):
        return {"method": "shrink_base", "w": float(method.split("shrink_base_")[1]),
                "base": float(y.mean())}
    if method == "fitted_shrink_price":
        if price is None:
            raise ValueError("price required")
        grid = np.linspace(0.0, 1.0, 21)
        briers = [np.mean(((1 - w) * p + w * price - y) ** 2) for w in grid]
        return {"method": "shrink_price", "w": float(grid[int(np.argmin(briers))])}
    if method == "fitted_shrink_base":
        base = float(y.mean())
        grid = np.linspace(0.0, 1.0, 21)
        briers = [np.mean(((1 - w) * p + w * base - y) ** 2) for w in grid]
        return {"method": "shrink_base", "w": float(grid[int(np.argmin(briers))]), "base": base}
    if method.startswith("bin_emp_w"):
        w = float(method.split("bin_emp_w")[1])
        rates = []
        for i in range(len(BIN_EDGES) - 1):
            lo, hi = BIN_EDGES[i], BIN_EDGES[i + 1]
            m = (p >= lo) & (p < hi)
            if m.sum() > 0:
                rates.append(float((y[m].sum() + 5.0 * p[m].mean()) / (m.sum() + 5.0)))
            else:
                rates.append(float("nan"))
        return {"method": "bin_emp", "w": w, "edges": BIN_EDGES.tolist(), "rates": rates}
    if method.startswith("platt_recency_hl"):
        hl = float(method.split("platt_recency_hl")[1])
        dts = pd.to_datetime(tr["date"].astype(str), errors="coerce")
        days = (dts.max() - dts).dt.days.astype(float).values
        days = np.where(np.isfinite(days), days, 0.0)
        wts = 0.5 ** (days / max(hl, 1e-6))
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        lr.fit(logit(p).reshape(-1, 1), y, sample_weight=wts)
        return {"method": "platt", "coef": float(lr.coef_[0][0]), "intercept": float(lr.intercept_[0])}
    if method == "stack_logit_price_c0.1":
        if price is None:
            raise ValueError("price required")
        X = np.c_[logit(p), logit(price)]
        lr = LogisticRegression(C=0.1, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "stack_logit_price", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method == "stack_logit_price_nc":
        if price is None:
            raise ValueError("price required")
        X = np.c_[logit(p), logit(price)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000, fit_intercept=False).fit(X, y)
        return {"method": "stack_logit_price_nc", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])]}
    if method.startswith("band_"):
        inner = method[len("band_"):]
        if price is not None:
            bm = (price >= 0.80) & (price < 0.95)
        else:
            bm = np.zeros(len(p), dtype=bool)
        tr3 = tr.loc[bm] if bm.sum() >= 40 else tr
        return {"method": "wrapped", "inner": fit_map(inner, tr3)}
    # ---- NEW R3 methods ----
    if method == "venn_abers":
        if len(p) < 20:
            return fit_map("platt", tr)
        return {"method": "venn_abers", "train_s": [float(v) for v in p],
                "train_y": [float(v) for v in y]}
    if method.startswith("kernel_platt_bw"):
        bw = float(method.split("kernel_platt_bw")[1])
        if price is None:
            raise ValueError("price required")
        wts = np.exp(-0.5 * ((price - 0.875) / max(bw, 1e-6)) ** 2)
        wts = np.maximum(wts, 1e-3)
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        lr.fit(logit(p).reshape(-1, 1), y, sample_weight=wts)
        return {"method": "platt", "coef": float(lr.coef_[0][0]), "intercept": float(lr.intercept_[0])}
    if method == "offset_stack":
        if price is None:
            raise ValueError("price required")
        x = logit(p) - logit(price)
        X = np.c_[np.ones(len(x)), x]
        b = fit_logit_offset(X, y, logit(price))
        return {"method": "offset_stack", "coef": [float(b[0]), float(b[1])]}
    if method.startswith("rolling_platt_"):
        win = float(method.split("rolling_platt_")[1].replace("d", ""))
        dts = pd.to_datetime(tr["date"].astype(str), errors="coerce")
        if dts.notna().any():
            mx = dts.max()
            keep = ((mx - dts).dt.days < win).values
            if keep.sum() >= 30:
                tr2 = tr.loc[keep]
                p2 = clip_p(tr2["p"].values)
                y2 = tr2["y"].values.astype(float)
                lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
                lr.fit(logit(p2).reshape(-1, 1), y2)
                return {"method": "platt", "coef": float(lr.coef_[0][0]),
                        "intercept": float(lr.intercept_[0])}
        return fit_map("platt", tr)
    if method == "ens_platt_shrink50":
        return {"method": "ens", "parts": [fit_map("platt", tr),
                {"method": "shrink_price", "w": 0.50,
                 "base": float(y.mean())}]}
    if method.startswith("quad_logit_c"):
        c = float(method.split("quad_logit_c")[1])
        x = logit(p)
        X = np.c_[x, x * x]
        lr = LogisticRegression(C=c, solver="lbfgs", max_iter=3000).fit(X, y)
        return {"method": "quad_logit", "coef": [float(v) for v in lr.coef_[0]],
                "intercept": float(lr.intercept_[0])}
    if method.startswith("beta_l2_c"):
        c = float(method.split("beta_l2_c")[1])
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=c, solver="lbfgs", max_iter=3000).fit(X, y)
        return {"method": "beta", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method.startswith("platt_ctx_"):
        ctx = method.split("platt_ctx_")[1]
        x = logit(p)
        cols = [x]
        if ctx == "lead":
            if "lead_h" not in tr.columns:
                return fit_map("platt", tr)
            v = pd.to_numeric(tr["lead_h"], errors="coerce").values
            if np.isfinite(v).sum() < 20:
                return fit_map("platt", tr)
            med = float(np.nanmedian(v))
            v = np.where(np.isfinite(v), v, med)
            mu, sd = float(v.mean()), float(v.std() + 1e-9)
            cols.append((v - mu) / sd)
            ci = {"ctx": "lead", "mu": mu, "sd": sd, "med": med}
        else:
            if "rest_days" not in tr.columns:
                return fit_map("platt", tr)
            rv = pd.to_numeric(tr["rest_days"], errors="coerce").values
            if np.isfinite(rv).sum() < 20:
                return fit_map("platt", tr)
            rv = np.where(np.isfinite(rv), rv, 3.0)
            b2 = (tr["b2b"].astype(str).str.lower().isin(["true", "1"]).values.astype(float)
                  if "b2b" in tr.columns else np.zeros(len(rv)))
            cols.append((rv - 3.0) / 2.0)
            cols.append(b2)
            ci = {"ctx": "rest"}
        X = np.column_stack(cols)
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=3000).fit(X, y)
        return {"method": "platt_ctx", "ctx": ctx, "ctxinfo": ci,
                "coef": [float(v) for v in lr.coef_[0]], "intercept": float(lr.intercept_[0])}
    raise ValueError(method)


def apply_map(mp, df):
    p = clip_p(df["p"].values)
    price = clip_p(df["price"].values) if "price" in df else None
    m = mp["method"]
    if m == "wrapped":
        return apply_map(mp["inner"], df)
    if m == "temp":
        return np.clip(sigmoid(mp["a"] * logit(p)), 0.001, 0.999)
    if m == "platt":
        return np.clip(sigmoid(mp["coef"] * logit(p) + mp["intercept"]), 0.001, 0.999)
    if m == "beta":
        z = mp["coef"][0] * np.log(p) + mp["coef"][1] * (-np.log(1.0 - p)) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "spline2_logit":
        x = logit(p)
        k1, k2 = mp["knots"]
        X = np.c_[x, np.maximum(0.0, x - k1), np.maximum(0.0, x - k2)]
        z = X @ np.asarray(mp["coef"], dtype=float) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m in ("logit_shrink_price", "logit_blend_fixed"):
        if price is None:
            raise ValueError("price required")
        z = (1.0 - mp["w"]) * logit(p) + mp["w"] * logit(price)
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "shrink_price":
        if price is None:
            raise ValueError("price required")
        return np.clip((1.0 - mp["w"]) * p + mp["w"] * price, 0.001, 0.999)
    if m == "logit_shrink_base":
        b = clip_p(mp["base"])
        z = (1.0 - mp["w"]) * logit(p) + mp["w"] * logit(b)
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "shrink_base":
        return np.clip((1.0 - mp["w"]) * p + mp["w"] * mp["base"], 0.001, 0.999)
    if m == "venn_abers":
        return venn_abers_apply(mp["train_s"], mp["train_y"], p)
    if m == "offset_stack":
        z = logit(price) + mp["coef"][0] + mp["coef"][1] * (logit(p) - logit(price))
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "ens":
        preds = [apply_map(part, df) for part in mp["parts"]]
        return np.clip(np.mean(preds, axis=0), 0.001, 0.999)
    if m == "quad_logit":
        x = logit(p)
        z = mp["coef"][0] * x + mp["coef"][1] * x * x + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "platt_ctx":
        x = logit(p)
        cols = [x]
        ctx = mp["ctx"]
        ci = mp["ctxinfo"]
        if ctx == "lead":
            v = pd.to_numeric(df["lead_h"], errors="coerce").values
            v = np.where(np.isfinite(v), v, ci["med"])
            cols.append((v - ci["mu"]) / ci["sd"])
        else:
            rv = pd.to_numeric(df["rest_days"], errors="coerce").values
            rv = np.where(np.isfinite(rv), rv, 3.0)
            b2 = df["b2b"].astype(str).str.lower().isin(["true", "1"]).values.astype(float)
            cols.append((rv - 3.0) / 2.0)
            cols.append(b2)
        X = np.column_stack(cols)
        z = X @ np.asarray(mp["coef"], dtype=float) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "bin_emp":
        edges = np.asarray(mp["edges"], dtype=float)
        rates = np.asarray(mp["rates"], dtype=float)
        idx = np.clip(np.searchsorted(edges[1:-1], p, side="right"), 0, len(rates) - 1)
        mapped = rates[idx]
        mapped = np.where(np.isfinite(mapped), mapped, p)
        return np.clip((1.0 - mp["w"]) * p + mp["w"] * mapped, 0.001, 0.999)
    if m == "stack_logit_price":
        if price is None:
            raise ValueError("price required")
        z = mp["coef"][0] * logit(p) + mp["coef"][1] * logit(price) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "stack_logit_price_nc":
        if price is None:
            raise ValueError("price required")
        z = mp["coef"][0] * logit(p) + mp["coef"][1] * logit(price)
        return np.clip(sigmoid(z), 0.001, 0.999)
    raise ValueError(m)


def fit_grouped(method, train, group_col, min_n):
    if method.startswith("hier_platt_k") and group_col is not None:
        kk = float(method.split("hier_platt_k")[1])
        base = fit_map("platt", train)
        groups = {}
        for g, sub in train.groupby(group_col, dropna=False):
            if len(sub) >= min_n:
                groups[str(g)] = {"map": fit_map("platt", sub), "n": int(len(sub))}
        return {"method": "hier_platt", "group_col": group_col, "min_n": int(min_n),
                "k": kk, "global_map": base, "groups": groups, "n_fit": int(len(train))}
    p = train["p"].values
    y = train["y"].values
    price = train["price"].values if "price" in train else None
    obj = {"method": method, "group_col": group_col, "min_n": int(min_n),
           "global": fit_map(method, train), "groups": {}, "n_fit": int(len(train))}
    if group_col is not None:
        for g, sub in train.groupby(group_col, dropna=False):
            if len(sub) >= min_n:
                obj["groups"][str(g)] = fit_map(method, sub)
    return obj


def apply_grouped(obj, df):
    if obj.get("method") == "hier_platt":
        pred = apply_map(obj["global_map"], df)
        gcol = obj.get("group_col")
        if gcol is not None and gcol in df.columns:
            gv = df[gcol].astype(str).values
            for g, info in obj["groups"].items():
                mask = (gv == g)
                if mask.any():
                    pg = apply_map(info["map"], df.loc[mask])
                    w = info["n"] / (info["n"] + obj["k"])
                    pred[mask] = (1.0 - w) * pred[mask] + w * pg
        return pred
    pred = apply_map(obj["global"], df)
    gcol = obj.get("group_col")
    if gcol is not None and gcol in df.columns and obj.get("groups"):
        gv = df[gcol].astype(str).values
        p = df["p"].values
        price = df["price"].values if "price" in df else None
        for g, mp in obj["groups"].items():
            mask = (gv == g)
            if mask.any():
                sub = df.loc[mask]
                pred[mask] = apply_map(mp, sub)
    return pred


# ----------------------------------------------------------------------------- evaluation
def evaluate_preds(df, pred, prefix="", ref_raw=None, ref_price=None):
    y = df["y"].values.astype(float)
    pv = np.clip(pred, 0.001, 0.999)
    pr = np.clip(df["p"].values if ref_raw is None else ref_raw, 0.001, 0.999)
    pp = np.clip(df["price"].values if ref_price is None else ref_price, 0.001, 0.999)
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
    out[prefix + "p_game_raw"] = cluster_p(d_raw, df["game"].values)
    out[prefix + "p_date_raw"] = cluster_p(d_raw, df["date"].values)
    out[prefix + "p_cons_raw"] = np.nanmax([out[prefix + "p_game_raw"], out[prefix + "p_date_raw"]]) \
        if np.isfinite(out[prefix + "p_game_raw"]) or np.isfinite(out[prefix + "p_date_raw"]) else float("nan")
    out[prefix + "p_game_price"] = cluster_p(d_price, df["game"].values)
    out[prefix + "p_date_price"] = cluster_p(d_price, df["date"].values)
    out[prefix + "p_cons_price"] = np.nanmax([out[prefix + "p_game_price"], out[prefix + "p_date_price"]]) \
        if np.isfinite(out[prefix + "p_game_price"]) or np.isfinite(out[prefix + "p_date_price"]) else float("nan")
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


# ----------------------------------------------------------------------------- data prep
def prep_real_legs():
    d = pd.read_parquet(find_file("real_distinct_legs.parquet"))
    c = d[d["sport"].astype(str).str.lower() == "nhl"].copy()
    c["hit"] = pd.to_numeric(c["hit"], errors="coerce")
    c = c[c["hit"].isin([0, 1]) & c["price"].notna()].copy()
    c["y"] = c["hit"].astype(float)
    c["price"] = c["price"].astype(float)
    pdt = pd.to_datetime(c["placed"], utc=True, format="mixed", errors="coerce")
    et_date = pdt.dt.tz_convert("America/New_York").dt.date.astype(str)
    et_date = et_date.where(pdt.notna(), c["placed_date"].astype(str))
    c["placed_date"] = et_date
    c["game"] = c["game_key"].astype(str)
    c["date"] = c["placed_date"]
    c["mtype2"] = c["mtype2"].fillna("unknown").astype(str)
    fam_map = {"prop_pts": "prop_pts", "prop_goal": "prop_goal", "prop_ast": "prop_other",
               "total": "game_total", "team_total": "game_total", "spread": "game_spread",
               "alt_spread": "game_spread", "moneyline": "game_ml"}
    c["family"] = c["mtype2"].map(fam_map).fillna("other")
    c["side_filled"] = c["side"].fillna("unknown").astype(str).str.lower()
    c["live_seg"] = np.where(c["live"].astype(str).str.lower().isin(["true", "1"]), "live", "pregame")
    c["model_p_num"] = pd.to_numeric(c["model_p"], errors="coerce")
    c["cal_p_num"] = pd.to_numeric(c["cal_p"], errors="coerce")
    mt = c["market_ticker"].astype(str)
    c["threshold"] = pd.to_numeric(mt.str.rsplit("-", n=1).str[-1], errors="coerce")
    c["series2"] = mt.str.split("-").str[0]
    return c


def assign_primary_folds(disc):
    disc = disc.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    disc["fold_i"] = np.where(disc["placed_date"] <= "2026-11-15", 1,
                              np.where(disc["placed_date"] <= "2026-11-30", 2,
                                       np.where(disc["placed_date"] <= "2026-12-07", 3, 4))).astype(int)
    return disc


def assign_row_folds(disc):
    disc = disc.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    dates = sorted(disc["placed_date"].unique())
    cnt = disc["placed_date"].value_counts()
    total = len(disc)
    cum = 0
    fmap = {}
    for d in dates:
        fmap[d] = 1 + min(3, int(4 * cum / total))
        cum += int(cnt[d])
    disc["fold_i"] = disc["placed_date"].map(fmap).astype(int)
    return disc


# ----------------------------------------------------------------------------- variant sets (all NEW vs R1)
def primary_variants_r3():
    glob = ["venn_abers", "kernel_platt_bw0.03", "kernel_platt_bw0.06", "kernel_platt_bw0.10",
            "offset_stack", "rolling_platt_14d", "rolling_platt_21d", "ens_platt_shrink50",
            "quad_logit_c1.0", "quad_logit_c0.1", "beta_l2_c0.1", "platt_ctx_lead", "platt_ctx_rest"]
    per = [("series2", "hier_platt_k50"), ("series2", "hier_platt_k150"),
           ("family", "hier_platt_k50"), ("series2", "kernel_platt_bw0.06")]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, m in per:
        vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gname, "grouping": gname})
    return vs


def price_variants_r3():
    glob = ["venn_abers", "kernel_platt_bw0.03", "kernel_platt_bw0.06", "kernel_platt_bw0.10",
            "rolling_platt_14d", "rolling_platt_21d", "ens_platt_shrink50", "quad_logit_c1.0",
            "quad_logit_c0.1", "beta_l2_c0.1"]
    per = [("series2", "hier_platt_k50"), ("family", "hier_platt_k50"),
           ("series2", "kernel_platt_bw0.06"), ("side_filled", "kernel_platt_bw0.06")]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, m in per:
        vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gname, "grouping": gname})
    return vs


def hybrid_variants_r3():
    specs = [("venn_abers", "venn_abers"), ("kernel_platt_bw0.06", "kernel_platt_bw0.06"),
             ("offset_stack", "raw_price"), ("rolling_platt_21d", "rolling_platt_21d")]
    return [{"id": f"hybrid|{a}_else_{b}", "model_method": a, "price_method": b}
            for a, b in specs]


def kalshi_variants_r3():
    glob = ["venn_abers", "kernel_platt_bw0.03", "kernel_platt_bw0.06", "kernel_platt_bw0.10",
            "rolling_platt_14d", "rolling_platt_21d", "quad_logit_c1.0", "quad_logit_c0.1",
            "beta_l2_c0.1"]
    per = [("stat_family", "hier_platt_k50"), ("side_filled", "hier_platt_k50"),
           ("stat_family", "kernel_platt_bw0.06"), ("side_filled", "kernel_platt_bw0.06")]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, m in per:
        vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gname, "grouping": gname})
    return vs


def hist_variants_r3():
    glob = ["kernel_platt_bw0.03", "kernel_platt_bw0.06", "kernel_platt_bw0.10",
            "offset_stack", "rolling_platt_14d", "rolling_platt_21d", "ens_platt_shrink50",
            "quad_logit_c1.0", "quad_logit_c0.1", "beta_l2_c0.1"]
    per = [("market", "hier_platt_k50"), ("side_filled", "hier_platt_k50"),
           ("market", "kernel_platt_bw0.06"), ("side_filled", "kernel_platt_bw0.06")]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, m in per:
        vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gname, "grouping": gname})
    return vs


# ----------------------------------------------------------------------------- discovery runners
def run_primary_discovery(nhl):
    disc = nhl[(nhl["is_holdout"] == 0) & nhl["model_p_num"].notna()].copy()
    disc["p"] = disc["model_p_num"].astype(float)
    disc = assign_primary_folds(disc)
    variants = primary_variants_r3()
    oos_folds = [2, 3, 4]
    oos = disc[disc["fold_i"].isin(oos_folds)].copy().reset_index(drop=True)
    for v in variants:
        preds = np.full(len(disc), np.nan)
        for k in oos_folds:
            tr = disc[disc["fold_i"] < k]
            ev_idx = disc.index[disc["fold_i"] == k].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], PRIMARY_MIN_N)
            preds[ev_idx] = apply_grouped(obj, disc.loc[ev_idx].reset_index(drop=True))
        oos[v["id"]] = preds[disc["fold_i"].isin(oos_folds).to_numpy()]
    band = (oos["price"].values >= 0.80) & (oos["price"].values < 0.95)
    slices = [("all", np.ones(len(oos), dtype=bool)), ("band80_95", band)]
    rows = []
    for v in variants:
        for sname, mask in slices:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values)
            row = {"family": "primary_real_model_r3", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v["group_col"] else "",
                   "n_fit_full": int(len(disc)), "n_eval": int(len(sub))}
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["bonf10_raw"] = led["p_cons_raw"] <= 0.10 / V
    led["bonf10_price"] = led["p_cons_price"] <= 0.10 / V
    led["disc_candidate"] = (
        (led["bh_q_raw"] <= 0.10) & (led["bh_q_price"] <= 0.10)
        & (led["d_brier_vs_price"] > 0) & (led["d_brier_vs_raw"] > 0)
        & led["fold_stable_price"] & led["fold_stable_raw"]
    )
    frozen = {"family": "primary_real_model_r3", "fit_rows": int(len(disc)),
              "fit_date_min": str(disc["placed_date"].min()), "fit_date_max": str(disc["placed_date"].max()),
              "variants": [{"id": v["id"], "method": v["method"], "grouping": v["grouping"],
                            "group_col": v["group_col"],
                            "map": fit_grouped(v["method"], disc, v["group_col"], PRIMARY_MIN_N)}
                           for v in variants]}
    refs = []
    for sname, mask in slices:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pr = clip_p(sub["p"].values)
        pp = clip_p(sub["price"].values)
        d = (pp - y) ** 2 - (pr - y) ** 2
        dh = y - sub["price"].values
        refs.append({"reference": "raw_model_vs_price_r3", "slice": sname, "n": int(len(sub)),
                     "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
                     "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
                     "model_mean": float(sub["p"].mean()),
                     "brier_model": float(np.mean((pr - y) ** 2)), "brier_price": float(np.mean((pp - y) ** 2)),
                     "ll_model": logloss(y, pr), "ll_price": logloss(y, pp),
                     "d_brier_model_vs_price": float(d.mean()),
                     "hit_minus_price": float(dh.mean()),
                     "p_game": cluster_p(d, sub["game"].values),
                     "p_date": cluster_p(d, sub["date"].values),
                     "p_game_hit_minus_price": cluster_p(dh, sub["game"].values),
                     "p_date_hit_minus_price": cluster_p(dh, sub["date"].values)})
    return led, frozen, refs, disc, oos


def run_price_discovery(nhl):
    disc = nhl[(nhl["is_holdout"] == 0) & (nhl["live_seg"] != "live")].copy()
    disc["p"] = disc["price"].astype(float)
    disc = assign_row_folds(disc)
    variants = price_variants_r3()
    oos_folds = [2, 3, 4]
    oos = disc[disc["fold_i"].isin(oos_folds)].copy().reset_index(drop=True)
    for v in variants:
        preds = np.full(len(disc), np.nan)
        for k in oos_folds:
            tr = disc[disc["fold_i"] < k]
            ev_idx = disc.index[disc["fold_i"] == k].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], PRIMARY_MIN_N)
            preds[ev_idx] = apply_grouped(obj, disc.loc[ev_idx].reset_index(drop=True))
        oos[v["id"]] = preds[disc["fold_i"].isin(oos_folds).to_numpy()]
    band = (oos["price"].values >= 0.80) & (oos["price"].values < 0.95)
    slices = [("all", np.ones(len(oos), dtype=bool)), ("band80_95", band)]
    rows = []
    for v in variants:
        for sname, mask in slices:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values)
            row = {"family": "support_realprice_recal_r3", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v["group_col"] else "",
                   "n_fit_full": int(len(disc)), "n_eval": int(len(sub))}
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["bonf10_raw"] = led["p_cons_raw"] <= 0.10 / V
    led["bonf10_price"] = led["p_cons_price"] <= 0.10 / V
    led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["d_brier_vs_price"] > 0)
                             & led["fold_stable_price"])
    frozen = {"family": "support_realprice_recal_r3", "fit_rows": int(len(disc)),
              "fit_date_min": str(disc["placed_date"].min()), "fit_date_max": str(disc["placed_date"].max()),
              "variants": [{"id": v["id"], "method": v["method"], "grouping": v["grouping"],
                            "group_col": v["group_col"],
                            "map": fit_grouped(v["method"], disc, v["group_col"], PRIMARY_MIN_N)}
                           for v in variants]}
    refs = []
    for sname, mask in slices:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pp = clip_p(sub["price"].values)
        dh = y - sub["price"].values
        refs.append({"reference": "raw_price_r3", "slice": sname, "n": int(len(sub)),
                     "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
                     "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
                     "gap_hit_minus_price": float(dh.mean()),
                     "brier_price": float(np.mean((pp - y) ** 2)),
                     "p_game_hit_minus_price": cluster_p(dh, sub["game"].values),
                     "p_date_hit_minus_price": cluster_p(dh, sub["date"].values)})
    return led, frozen, refs, disc, oos


def fit_hybrid_full(disc, model_method, price_method, min_n=PRIMARY_MIN_N):
    trm = disc[disc["model_p_num"].notna()].copy()
    trm["p"] = trm["model_p_num"].astype(float)
    model_obj = fit_grouped(model_method, trm, None, min_n)
    trp = disc.copy()
    trp["p"] = trp["price"].astype(float)
    price_obj = None if price_method == "raw_price" else fit_grouped(price_method, trp, None, min_n)
    return {"model_method": model_method, "price_method": price_method,
            "model_map": model_obj, "price_map": price_obj}


def apply_hybrid(obj, df):
    out = np.empty(len(df), dtype=float)
    has_m = df["model_p_num"].notna().values
    if has_m.any():
        sub = df.loc[has_m].copy()
        sub["p"] = sub["model_p_num"].astype(float)
        out[has_m] = apply_grouped(obj["model_map"], sub.reset_index(drop=True))
    if (~has_m).any():
        sub = df.loc[~has_m].copy()
        sub["p"] = sub["price"].astype(float)
        if obj["price_map"] is None:
            out[~has_m] = sub["price"].values
        else:
            out[~has_m] = apply_grouped(obj["price_map"], sub.reset_index(drop=True))
    return np.clip(out, 0.001, 0.999)


def run_hybrid_discovery(nhl):
    disc = nhl[(nhl["is_holdout"] == 0) & (nhl["live_seg"] != "live")].copy()
    disc = assign_row_folds(disc)
    disc["p"] = disc["price"].astype(float)  # baseline reference for all rows = raw price
    variants = hybrid_variants_r3()
    oos_folds = [2, 3, 4]
    oos = disc[disc["fold_i"].isin(oos_folds)].copy().reset_index(drop=True)
    for v in variants:
        preds = np.full(len(disc), np.nan)
        for k in oos_folds:
            tr = disc[disc["fold_i"] < k]
            trm = tr[tr["model_p_num"].notna()].copy()
            trm["p"] = trm["model_p_num"].astype(float)
            model_obj = fit_grouped(v["model_method"], trm, None, PRIMARY_MIN_N)
            trp = tr.copy()
            trp["p"] = trp["price"].astype(float)
            price_obj = None if v["price_method"] == "raw_price" else fit_grouped(
                v["price_method"], trp, None, PRIMARY_MIN_N)
            ans = apply_hybrid({"model_map": model_obj, "price_map": price_obj},
                               disc.loc[disc["fold_i"] == k].copy())
            preds[disc["fold_i"].values == k] = ans
        oos[v["id"]] = preds[disc["fold_i"].isin(oos_folds).to_numpy()]
    band = (oos["price"].values >= 0.80) & (oos["price"].values < 0.95)
    slices = [("all", np.ones(len(oos), dtype=bool)), ("band80_95", band)]
    rows = []
    for v in variants:
        for sname, mask in slices:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values)
            row = {"family": "hybrid_realprice_model_r3", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": f"{v['model_method']}_else_{v['price_method']}",
                   "grouping": "all", "group_col": "",
                   "n_fit_full": int(len(disc)), "n_eval": int(len(sub))}
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["bonf10_raw"] = led["p_cons_raw"] <= 0.10 / V
    led["bonf10_price"] = led["p_cons_price"] <= 0.10 / V
    led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["d_brier_vs_price"] > 0)
                             & led["fold_stable_price"])
    frozen = {"family": "hybrid_realprice_model_r3", "fit_rows": int(len(disc)),
              "fit_date_min": str(disc["placed_date"].min()), "fit_date_max": str(disc["placed_date"].max()),
              "variants": [{"id": v["id"], "model_method": v["model_method"],
                            "price_method": v["price_method"],
                            "map": fit_hybrid_full(disc, v["model_method"], v["price_method"])}
                           for v in variants]}
    refs = []
    for sname, mask in slices:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pp = clip_p(sub["price"].values)
        # reference: raw model where available else price
        raw_h = np.where(sub["model_p_num"].notna().values, sub["model_p_num"].fillna(0).values,
                         sub["price"].values)
        raw_h = clip_p(raw_h)
        d = (pp - y) ** 2 - (raw_h - y) ** 2
        dh = y - sub["price"].values
        refs.append({"reference": "raw_hybrid_vs_price_r3", "slice": sname, "n": int(len(sub)),
                     "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
                     "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
                     "brier_hybrid": float(np.mean((raw_h - y) ** 2)),
                     "brier_price": float(np.mean((pp - y) ** 2)),
                     "d_brier_hybrid_vs_price": float(d.mean()),
                     "gap_hit_minus_price": float(dh.mean()),
                     "p_game": cluster_p(d, sub["game"].values),
                     "p_date": cluster_p(d, sub["date"].values)})
    return led, frozen, refs, disc, oos


def run_kalshi_discovery():
    k = pd.read_csv(find_file("kalshi_legs_85_95.csv.gz"))
    kn = k[k["sport"].astype(str).str.upper() == "NHL"].copy()
    kn["hit"] = pd.to_numeric(kn["outcome_hit"], errors="coerce")
    kn = kn[kn["hit"].isin([0, 1]) & kn["ask"].notna()].copy()
    kn["y"] = kn["hit"].astype(float)
    kn["p"] = kn["ask"].astype(float)
    kn["price"] = kn["ask"].astype(float)
    kn["date"] = kn["date"].astype(str)
    kn["game"] = kn["game"].astype(str)
    kn["side_filled"] = kn["side"].fillna("unknown").astype(str).str.lower()
    kn["stat_family"] = kn["stat_family"].fillna("unknown").astype(str)
    kn["series2"] = kn["kalshi_ticker"].astype(str).str.split("-").str[0]
    assert kn["date"].max() < HOLDOUT_START
    dates = sorted(kn["date"].unique())
    cnt = kn["date"].value_counts()
    total = len(kn)
    cum = 0
    fmap = {}
    for d in dates:
        fmap[d] = 1 + min(3, int(4 * cum / total))
        cum += int(cnt[d])
    kn["fold_i"] = kn["date"].map(fmap).astype(int)
    kn = kn.sort_values(["date", "game", "kalshi_ticker", "side"]).reset_index(drop=True)
    variants = kalshi_variants_r3()
    oos_folds = [2, 3, 4]
    oos = kn[kn["fold_i"].isin(oos_folds)].copy().reset_index(drop=True)
    for v in variants:
        preds = np.full(len(kn), np.nan)
        for kf in oos_folds:
            tr = kn[kn["fold_i"] < kf]
            ev_idx = kn.index[kn["fold_i"] == kf].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], KALSHI_MIN_N)
            preds[ev_idx] = apply_grouped(obj, kn.loc[ev_idx].reset_index(drop=True))
        oos[v["id"]] = preds[kn["fold_i"].isin(oos_folds).to_numpy()]
    slices = [("all_85_95", np.ones(len(oos), dtype=bool)),
              ("ask92_95", (oos["ask"].values >= 0.92) & (oos["ask"].values < 0.95))]
    rows = []
    for v in variants:
        for sname, mask in slices:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values, ref_raw=sub["p"].values,
                               ref_price=sub["price"].values)
            row = {"family": "support_kalshi85_price_r3", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v["group_col"] else "",
                   "n_fit_full": int(len(kn)), "n_eval": int(len(sub))}
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["bonf10_raw"] = led["p_cons_raw"] <= 0.10 / V
    led["bonf10_price"] = led["p_cons_price"] <= 0.10 / V
    led["disc_candidate"] = ((led["bh_q_raw"] <= 0.10) & (led["d_brier_vs_raw"] > 0)
                             & led["fold_stable_raw"])
    frozen = {"family": "support_kalshi85_price_r3", "fit_rows": int(len(kn)),
              "fit_date_min": str(kn["date"].min()), "fit_date_max": str(kn["date"].max()),
              "variants": [{"id": v["id"], "method": v["method"], "grouping": v["grouping"],
                            "group_col": v["group_col"],
                            "map": fit_grouped(v["method"], kn, v["group_col"], KALSHI_MIN_N)}
                           for v in variants]}
    refs = []
    for sname, mask in slices:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pp = clip_p(sub["ask"].values)
        dh = y - sub["ask"].values
        refs.append({"reference": "raw_ask_r3", "slice": sname, "n": int(len(sub)),
                     "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
                     "hit": float(y.mean()), "ask_mean": float(sub["ask"].mean()),
                     "gap_hit_minus_ask": float(dh.mean()),
                     "brier_ask": float(np.mean((pp - y) ** 2)),
                     "p_game_hit_minus_ask": cluster_p(dh, sub["game"].values),
                     "p_date_hit_minus_ask": cluster_p(dh, sub["date"].values)})
    desc = {"n": int(len(kn)), "dates": int(kn["date"].nunique()), "games": int(kn["game"].nunique()),
            "date_min": str(kn["date"].min()), "date_max": str(kn["date"].max()),
            "hit": float(kn["y"].mean()), "ask_mean": float(kn["ask"].mean()),
            "brier_ask": float(np.mean((clip_p(kn["ask"].values) - kn["y"].values) ** 2)),
            "fold_counts": {f"F{k}": int((kn["fold_i"] == k).sum()) for k in [1, 2, 3, 4]},
            "by_ask_bin": []}
    for lo, hi in [(0.85, 0.88), (0.88, 0.90), (0.90, 0.92), (0.92, 0.94), (0.94, 0.951)]:
        sub = kn[(kn["ask"] >= lo) & (kn["ask"] < hi)]
        if len(sub):
            desc["by_ask_bin"].append({
                "ask_bin": f"{lo:.2f}-{hi:.2f}", "n": int(len(sub)),
                "hit": float(sub["y"].mean()), "ask_mean": float(sub["ask"].mean()),
                "gap_hit_minus_ask": float((sub["y"] - sub["ask"]).mean())})
    return led, frozen, refs, desc, kn, oos


def run_hist_discovery():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "hit", "ask", "fair", "price_source"]
    f = pd.read_parquet(find_file("fs_parlay_legs.parquet"), columns=cols,
                        filters=[("sport", "==", "NHL")])
    f = f[f["price_source"].astype(str) == "book_contract"].copy()
    fn = f[f["hit"].isin([0, 1]) & f["fair"].notna() & f["ask"].notna()].copy()
    fn["y"] = fn["hit"].astype(float)
    fn["p"] = fn["fair"].astype(float)
    fn["price"] = fn["ask"].astype(float)
    fn["date"] = fn["date"].astype(str)
    fn["game"] = fn["gid"].astype(str)
    fn["market"] = fn["market"].astype(str)
    fn["side_filled"] = fn["side"].fillna("unknown").astype(str).str.upper()
    assert fn["date"].max() < HOLDOUT_START
    dates = sorted(fn["date"].unique())
    cnt = fn["date"].value_counts()
    total = len(fn)
    cum = 0
    fmap = {}
    for d in dates:
        fmap[d] = 1 + min(3, int(4 * cum / total))
        cum += int(cnt[d])
    fn["fold_i"] = fn["date"].map(fmap).astype(int)
    fn = fn.sort_values(["date", "game", "market", "side"]).reset_index(drop=True)
    variants = hist_variants_r3()
    oos_folds = [2, 3, 4]
    oos = fn[fn["fold_i"].isin(oos_folds)].copy().reset_index(drop=True)
    for v in variants:
        preds = np.full(len(fn), np.nan)
        for kf in oos_folds:
            tr = fn[fn["fold_i"] < kf]
            ev_idx = fn.index[fn["fold_i"] == kf].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], HIST_MIN_N)
            preds[ev_idx] = apply_grouped(obj, fn.loc[ev_idx].reset_index(drop=True))
        oos[v["id"]] = preds[fn["fold_i"].isin(oos_folds).to_numpy()]
    band = (oos["price"].values >= 0.80) & (oos["price"].values < 0.95)
    slices = [("all_mainlines", np.ones(len(oos), dtype=bool)), ("band80_95", band)]
    rows = []
    for v in variants:
        for sname, mask in slices:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values)
            row = {"family": "support_hist_realvig_fair_r3", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v["group_col"] else "",
                   "n_fit_full": int(len(fn)), "n_eval": int(len(sub))}
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led["bh_q_raw"] = bh_qvalues(led["p_cons_raw"].values)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_raw"] = led["p_cons_raw"] <= 0.05 / V
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["bonf10_raw"] = led["p_cons_raw"] <= 0.10 / V
    led["bonf10_price"] = led["p_cons_price"] <= 0.10 / V
    led["disc_candidate"] = (
        (led["bh_q_raw"] <= 0.10) & (led["bh_q_price"] <= 0.10)
        & (led["d_brier_vs_raw"] > 0) & (led["d_brier_vs_price"] > 0)
        & led["fold_stable_raw"] & led["fold_stable_price"]
    )
    frozen = {"family": "support_hist_realvig_fair_r3", "fit_rows": int(len(fn)),
              "fit_date_min": str(fn["date"].min()), "fit_date_max": str(fn["date"].max()),
              "variants": [{"id": v["id"], "method": v["method"], "grouping": v["grouping"],
                            "group_col": v["group_col"],
                            "map": fit_grouped(v["method"], fn, v["group_col"], HIST_MIN_N)}
                           for v in variants]}
    refs = []
    for sname, mask in slices:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pr = clip_p(sub["p"].values)
        pp = clip_p(sub["price"].values)
        d = (pp - y) ** 2 - (pr - y) ** 2
        dh = y - sub["price"].values
        refs.append({"reference": "raw_fair_vs_ask_r3", "slice": sname, "n": int(len(sub)),
                     "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
                     "hit": float(y.mean()), "fair_mean": float(sub["p"].mean()),
                     "ask_mean": float(sub["price"].mean()),
                     "brier_fair": float(np.mean((pr - y) ** 2)), "brier_ask": float(np.mean((pp - y) ** 2)),
                     "ll_fair": logloss(y, pr), "ll_ask": logloss(y, pp),
                     "d_brier_fair_vs_ask": float(d.mean()),
                     "gap_hit_minus_ask": float(dh.mean()),
                     "p_game": cluster_p(d, sub["game"].values),
                     "p_date": cluster_p(d, sub["date"].values)})
    desc = {"n_total": int(len(fn)), "seasons": sorted(fn["season"].astype(str).unique().tolist()),
            "dates": int(fn["date"].nunique()), "games": int(fn["game"].nunique()),
            "markets": fn["market"].value_counts().to_dict(),
            "price_sources_used": "book_contract only (real-vig); translated_main_fair excluded",
            "ask_minus_fair_mean": float((fn["ask"] - fn["fair"]).mean()),
            "fold_counts": {f"F{k}": int((fn["fold_i"] == k).sum()) for k in [1, 2, 3, 4]}}
    return led, frozen, refs, desc, fn, oos


# ----------------------------------------------------------------------------- red-team checks
def irls_logit(X, y):
    beta = np.zeros(X.shape[1])
    for _ in range(60):
        eta = X @ beta
        mu = 1.0 / (1.0 + np.exp(-np.clip(eta, -40, 40)))
        W = np.clip(mu * (1.0 - mu), 1e-8, None)
        H = X.T @ (X * W[:, None])
        g = X.T @ (y - mu)
        step = np.linalg.solve(H + 1e-8 * np.eye(len(beta)), g)
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    eta = X @ beta
    mu = 1.0 / (1.0 + np.exp(-np.clip(eta, -40, 40)))
    W = np.clip(mu * (1.0 - mu), 1e-8, None)
    H = X.T @ (X * W[:, None])
    Hi = np.linalg.inv(H + 1e-8 * np.eye(len(beta)))
    return beta, mu, Hi


def cluster_sandwich(X, y, mu, Hi, clusters):
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    meat = np.zeros((X.shape[1], X.shape[1]))
    for c in np.unique(cl):
        m = cl == c
        sc = X[m].T @ (y[m] - mu[m])
        meat += np.outer(sc, sc)
    V = Hi @ meat @ Hi
    return np.sqrt(np.maximum(np.diag(V), 1e-12))


def _diff_boot(hi_v, hi_c, lo_v, lo_c, rng, B=1500):
    hi_v = np.asarray(hi_v, dtype=float)
    lo_v = np.asarray(lo_v, dtype=float)
    if len(hi_v) == 0 or len(lo_v) == 0:
        return {"diff": float("nan"), "n_hi": int(len(hi_v)), "n_lo": int(len(lo_v))}
    cl = pd.factorize(pd.Series(list(map(str, hi_c)) + list(map(str, lo_c))).astype(str))[0]
    m = int(cl.max()) + 1
    g = np.r_[np.ones(len(hi_v)), np.zeros(len(lo_v))]
    v = np.r_[hi_v, lo_v]
    sh = np.bincount(cl, weights=v * g, minlength=m)
    ch = np.bincount(cl, weights=g, minlength=m)
    sl = np.bincount(cl, weights=v * (1 - g), minlength=m)
    cn = np.bincount(cl, weights=1 - g, minlength=m)
    idx = rng.integers(0, m, size=(B, m))
    hb = sh[idx].sum(1) / np.maximum(ch[idx].sum(1), 1.0)
    lb = sl[idx].sum(1) / np.maximum(cn[idx].sum(1), 1.0)
    d = hb - lb
    return {"diff": float(hi_v.mean() - lo_v.mean()), "n_hi": int(len(hi_v)), "n_lo": int(len(lo_v)),
            "n_date_clusters": m,
            "ci95": [float(vv) for vv in np.percentile(d, [2.5, 97.5])],
            "p_le0": float(np.mean(d <= 0)), "p_ge0": float(np.mean(d >= 0))}


def _cell_gap(sub, rng):
    """Compact hit-minus-price cell summary with clustered p, folds, LOO."""
    if len(sub) == 0:
        return {"n": 0}
    y = sub["y"].values.astype(float)
    p = sub["price"].values.astype(float)
    dh = y - p
    rec = {"n": int(len(sub)), "games": int(sub["game"].nunique()),
           "dates": int(sub["date"].nunique()),
           "hit": float(y.mean()), "price_mean": float(p.mean()),
           "gap_hit_minus_price": float(dh.mean()),
           "p_game": cluster_p(dh, sub["game"].values),
           "p_date": cluster_p(dh, sub["date"].values),
           "p_cons": float(np.nanmax([cluster_p(dh, sub["game"].values),
                                      cluster_p(dh, sub["date"].values)])),
           "loo_date": loo_cluster(dh, sub["date"].values)}
    if "fold_i" in sub.columns:
        rec["fold_gap"] = {str(int(k)): float(dh[sub["fold_i"].values == k].mean())
                           for k in sorted(sub["fold_i"].dropna().unique())}
    if "model_p_num" in sub.columns:
        mm = sub[sub["model_p_num"].notna()]
        rec["model_n"] = int(len(mm))
        if len(mm):
            ym = mm["y"].values.astype(float)
            pm = clip_p(mm["model_p_num"].values.astype(float))
            pp = clip_p(mm["price"].values.astype(float))
            rec["model_mean"] = float(mm["model_p_num"].mean())
            rec["model_hit"] = float(ym.mean())
            rec["model_price_mean"] = float(mm["price"].mean())
            rec["model_gap_hit_minus_price"] = float((ym - mm["price"].values).mean())
            rec["model_d_brier_vs_price"] = float(np.mean((pp - ym) ** 2 - (pm - ym) ** 2))
            rec["model_p_cons_brier"] = float(np.nanmax([cluster_p((pp - ym) ** 2 - (pm - ym) ** 2, mm["game"].values),
                                                         cluster_p((pp - ym) ** 2 - (pm - ym) ** 2, mm["date"].values)]))
            rec["model_p_cons_gap"] = float(np.nanmax([cluster_p(ym - mm["price"].values, mm["game"].values),
                                                       cluster_p(ym - mm["price"].values, mm["date"].values)]))
    return rec


def redteam_all(primary_disc, primary_oos, price_oos, kalshi_kn, hist_oos, nhl, rng):
    rt = {}

    # ---- RT1 raw band edges with sub-bins (discovery OOS; model + all-pregame)
    rt["raw_band_subbins"] = {}
    for name, oos in [("model_rows", primary_oos), ("all_pregame", price_oos)]:
        rec = {}
        for bname, lo, hi in [("b80_85", 0.80, 0.85), ("b85_90", 0.85, 0.90),
                              ("b90_95", 0.90, 0.95), ("band80_95", 0.80, 0.95),
                              ("ge95", 0.95, 1.01)]:
            m = (oos["price"].values >= lo) & (oos["price"].values < hi)
            sub = oos.loc[m].reset_index(drop=True)
            rec[bname] = _cell_gap(sub, rng)
        rt["raw_band_subbins"][name] = rec

    # ---- RT2 threshold=3 prop points extended (all discovery pregame real legs)
    preg = nhl[(nhl["live_seg"] != "live")].copy()
    preg = assign_primary_folds(preg)
    preg = preg.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    pts = preg[preg["series2"].astype(str) == "KXNHLPTS"]
    thr3 = pts[pts["threshold"].values == 3]
    thr2 = pts[pts["threshold"].values == 2]
    thr_other = pts[~pts["threshold"].isin([2, 3]).values]
    goal = preg[preg["series2"].astype(str) == "KXNHLGOAL"]
    game_mk = preg[preg["series2"].astype(str) != "KXNHLPTS"]
    rt["threshold3_extended"] = {
        "all_discovery": {
            "threshold3": _cell_gap(thr3, rng),
            "threshold2": _cell_gap(thr2, rng),
            "threshold_other": _cell_gap(thr_other, rng),
            "game_markets_non_pts": _cell_gap(game_mk, rng),
        },
        "threshold3_oos_f2_f4": _cell_gap(thr3[thr3["fold_i"].isin([2, 3, 4])].reset_index(drop=True), rng),
        "threshold3_by_side": {str(s): _cell_gap(thr3[thr3["side"].astype(str).str.lower() == s.lower()], rng)
                               for s in sorted(thr3["side"].astype(str).str.lower().unique())},
        "threshold3_by_month": {},
        "threshold3_player_concentration": {},
        "paired_threshold3_vs_2_same_date": {},
        "kalshi_quote_pts3_vs_pts2": {},
        "hist_points_3plus": {},
    }
    if len(thr3):
        t3 = thr3.copy()
        t3["month"] = t3["placed_date"].astype(str).str[:7]
        for mo, ss in t3.groupby("month"):
            rt["threshold3_extended"]["threshold3_by_month"][str(mo)] = _cell_gap(ss, rng)
        vc = thr3["player"].astype(str).value_counts()
        rt["threshold3_extended"]["threshold3_player_concentration"] = {
            "n_players": int(len(vc)), "top_player": str(vc.index[0]) if len(vc) else None,
            "top_player_n": int(vc.iloc[0]) if len(vc) else 0,
            "top_player_share": float(vc.iloc[0] / len(thr3)) if len(vc) else 0.0}
    # paired same-date difference (only dates with both thresholds)
    dates_both = sorted(set(thr3["placed_date"]) & set(thr2["placed_date"]))
    hi_v, lo_v, hi_c, lo_c = [], [], [], []
    for d0 in dates_both:
        a = thr3[thr3["placed_date"] == d0]
        b = thr2[thr2["placed_date"] == d0]
        if len(a) and len(b):
            hi_v.append(float((a["y"] - a["price"]).mean()))
            lo_v.append(float((b["y"] - b["price"]).mean()))
            hi_c.append(d0); lo_c.append(d0)
    if hi_v:
        rt["threshold3_extended"]["paired_threshold3_vs_2_same_date"] = _diff_boot(hi_v, hi_c, lo_v, lo_c, rng)
    # kalshi quote universe pts suffix 3 vs 2
    kq = kalshi_kn.copy()
    kq["suffix"] = pd.to_numeric(kq["kalshi_ticker"].astype(str).str.rsplit("-", n=1).str[-1], errors="coerce")
    kp = kq[kq["series2"].astype(str) == "KXNHLPTS"]
    for nm, ss in [("pts3", kp[kp["suffix"] == 3]), ("pts2", kp[kp["suffix"] == 2])]:
        y = ss["y"].values.astype(float)
        p = ss["ask"].values.astype(float)
        if len(ss):
            rt["threshold3_extended"]["kalshi_quote_pts3_vs_pts2"][nm] = {
                "n": int(len(ss)), "games": int(ss["game"].nunique()), "dates": int(ss["date"].nunique()),
                "hit": float(y.mean()), "ask_mean": float(p.mean()),
                "gap_hit_minus_ask": float((y - p).mean()),
                "p_game": cluster_p(y - p, ss["game"].values),
                "p_date": cluster_p(y - p, ss["date"].values),
                "folds": {str(int(k)): float((y - p)[ss["fold_i"].values == k].mean())
                          for k in sorted(ss["fold_i"].unique())}}
    # hist points 3+ (line 2.5) vs 2+ (1.5) vs 1+ (0.5)
    if "line" in hist_oos.columns and "market" in hist_oos.columns:
        hp = hist_oos[hist_oos["market"].astype(str) == "player_points"]
        for nm, lv in [("line2.5_3plus", 2.5), ("line1.5_2plus", 1.5), ("line0.5_1plus", 0.5)]:
            ss = hp[np.isclose(pd.to_numeric(hp["line"], errors="coerce").values, lv)]
            if len(ss):
                y = ss["y"].values.astype(float)
                fa = ss["p"].values.astype(float)
                ak = ss["price"].values.astype(float)
                rt["threshold3_extended"]["hist_points_3plus"][nm] = {
                    "n": int(len(ss)), "games": int(ss["game"].nunique()),
                    "dates": int(ss["date"].nunique()),
                    "seasons": ss["season"].astype(str).value_counts().to_dict(),
                    "hit": float(y.mean()), "fair_mean": float(fa.mean()),
                    "ask_mean": float(ak.mean()),
                    "gap_hit_minus_fair": float((y - fa).mean()),
                    "gap_hit_minus_ask": float((y - ak).mean()),
                    "p_game_ask": cluster_p(y - ak, ss["game"].values),
                    "p_date_ask": cluster_p(y - ak, ss["date"].values)}
    # ---- RT3 price tick curve (real pregame discovery + kalshi quotes)
    tick = {"real_all_pregame": {}, "real_model_rows": {}, "kalshi_quotes": {}}
    preg["tick"] = np.round(preg["price"].values.astype(float) * 100).astype(int)
    pm = preg[preg["model_p_num"].notna()]
    for t0 in range(85, 96):
        s = preg[preg["tick"] == t0]
        if len(s):
            tick["real_all_pregame"][str(t0)] = _cell_gap(s, rng)
        s2 = pm[np.round(pm["price"].values.astype(float) * 100).astype(int) == t0]
        if len(s2):
            tick["real_model_rows"][str(t0)] = _cell_gap(s2, rng)
    kq2 = kalshi_kn.copy()
    kq2["tick"] = np.round(kq2["ask"].values.astype(float) * 100).astype(int)
    for t0 in range(85, 96):
        s = kq2[kq2["tick"] == t0]
        if len(s):
            y = s["y"].values.astype(float); p = s["ask"].values.astype(float)
            tick["kalshi_quotes"][str(t0)] = {
                "n": int(len(s)), "games": int(s["game"].nunique()), "dates": int(s["date"].nunique()),
                "hit": float(y.mean()), "ask_mean": float(p.mean()),
                "gap_hit_minus_ask": float((y - p).mean()),
                "p_game": cluster_p(y - p, s["game"].values),
                "p_date": cluster_p(y - p, s["date"].values),
                "folds": {str(int(k)): float((y - p)[s["fold_i"].values == k].mean())
                          for k in sorted(s["fold_i"].unique())}}
    # 94-95 vs rest and 91 vs rest
    for tname, mask_hi in [("94_95", preg["tick"].values >= 94),
                           ("91", preg["tick"].values == 91),
                           ("90_92", preg["tick"].values == 91)]:
        hi = preg.loc[mask_hi]; lo = preg.loc[~mask_hi]
        if len(hi) and len(lo):
            tick["real_all_pregame"][f"{tname}_vs_rest"] = _diff_boot(
                (hi["y"] - hi["price"]).values, hi["placed_date"].values,
                (lo["y"] - lo["price"]).values, lo["placed_date"].values, rng)
    for tname, mask_hi in [("94_95", kq2["tick"].values >= 94),
                           ("91", kq2["tick"].values == 91)]:
        hi = kq2.loc[mask_hi]; lo = kq2.loc[~mask_hi]
        if len(hi) and len(lo):
            tick["kalshi_quotes"][f"{tname}_vs_rest"] = _diff_boot(
                (hi["y"] - hi["ask"]).values, hi["date"].values,
                (lo["y"] - lo["ask"]).values, lo["date"].values, rng)
    # 94-95 by stat_family in kalshi
    tick["kalshi_quotes"]["94_95_by_stat_family"] = {}
    for fam, ss in kq2[kq2["tick"].values >= 94].groupby("stat_family"):
        y = ss["y"].values.astype(float); p = ss["ask"].values.astype(float)
        tick["kalshi_quotes"]["94_95_by_stat_family"][str(fam)] = {
            "n": int(len(ss)), "hit": float(y.mean()), "ask_mean": float(p.mean()),
            "gap": float((y - p).mean()), "p_game": cluster_p(y - p, ss["game"].values)}
    # 94-95 by series on real legs
    tick["real_all_pregame"]["94_95_by_series2"] = {}
    for ser, ss in preg[preg["tick"].values >= 94].groupby("series2"):
        y = ss["y"].values.astype(float); p = ss["price"].values.astype(float)
        tick["real_all_pregame"]["94_95_by_series2"][str(ser)] = {
            "n": int(len(ss)), "hit": float(y.mean()), "price_mean": float(p.mean()),
            "gap": float((y - p).mean()), "p_game": cluster_p(y - p, ss["game"].values)}
    rt["price_tick_curve"] = tick

    # ---- RT4 GOAL side=no candidate (earlier T5 sweep cell) + series x side cells
    rt["goal_and_series_cells"] = {}
    for nm, msk in [
        ("goal_side_no", (preg["series2"].astype(str) == "KXNHLGOAL") & (preg["side"].astype(str).str.lower() == "no")),
        ("goal_side_yes", (preg["series2"].astype(str) == "KXNHLGOAL") & (preg["side"].astype(str).str.lower() == "yes")),
        ("pts_side_no", (preg["series2"].astype(str) == "KXNHLPTS") & (preg["side"].astype(str).str.lower() == "no")),
        ("pts_side_yes", (preg["series2"].astype(str) == "KXNHLPTS") & (preg["side"].astype(str).str.lower() == "yes")),
        ("total_side_no", (preg["series2"].astype(str) == "KXNHLTOTAL") & (preg["side"].astype(str).str.lower() == "no")),
        ("spread_side_no", (preg["series2"].astype(str) == "KXNHLSPREAD") & (preg["side"].astype(str).str.lower() == "no")),
    ]:
        rt["goal_and_series_cells"][nm] = _cell_gap(preg.loc[msk].reset_index(drop=True), rng)

    # ---- RT5 integrity
    rt["integrity"] = {
        "nhl_rows_discovery": int(len(nhl)),
        "pregame_rows_discovery": int(len(preg)),
        "model_rows_discovery": int(nhl["model_p_num"].notna().sum()),
        "date_min": str(nhl["placed_date"].min()),
        "date_max": str(nhl["placed_date"].max()),
        "duplicates_ticket_market_side": int(nhl.duplicated(subset=["market_ticker", "side", "ticket"]).sum())
        if "ticket" in nhl.columns else None,
        "model_p_eq_price_share": float((np.abs(nhl["model_p_num"] - nhl["price"]) < 1e-9).mean())
        if nhl["model_p_num"].notna().any() else None,
        "cal_p_fallback_share_no_model": float(
            (np.abs(nhl.loc[nhl["model_p_num"].isna() & nhl["cal_p_num"].notna(), "cal_p_num"]
                    - nhl.loc[nhl["model_p_num"].isna() & nhl["cal_p_num"].notna(), "price"]) < 1e-9).mean()),
        "nhl_series2_counts_pregame": preg["series2"].astype(str).value_counts().to_dict(),
    }
    return rt


def run_discovery():
    nhl = prep_real_legs()
    # discovery only: never touch holdout rows
    nhl = nhl[nhl["is_holdout"] == 0].copy()
    assert (nhl["placed_date"] < HOLDOUT_START).all(), "discovery contains holdout dates"
    led_p, frozen_p, refs_p, disc_m, oos_m = run_primary_discovery(nhl)
    led_pr, frozen_pr, refs_pr, disc_pr, oos_pr = run_price_discovery(nhl)
    led_h, frozen_h, refs_h, disc_h, oos_h = run_hybrid_discovery(nhl)
    led_k, frozen_k, refs_k, desc_k, kn, oos_k = run_kalshi_discovery()
    led_hi, frozen_hi, refs_hi, desc_hi, fn, oos_hi = run_hist_discovery()

    led_p.to_csv(OUT / "primary_r3_ledger_discovery.csv", index=False)
    led_pr.to_csv(OUT / "price_r3_ledger_discovery.csv", index=False)
    led_h.to_csv(OUT / "hybrid_r3_ledger_discovery.csv", index=False)
    led_k.to_csv(OUT / "kalshi_r3_ledger_discovery.csv", index=False)
    led_hi.to_csv(OUT / "hist_r3_ledger_discovery.csv", index=False)
    pd.DataFrame(refs_p).to_csv(OUT / "primary_r3_references.csv", index=False)
    pd.DataFrame(refs_pr).to_csv(OUT / "price_r3_references.csv", index=False)
    pd.DataFrame(refs_h).to_csv(OUT / "hybrid_r3_references.csv", index=False)
    pd.DataFrame(refs_k).to_csv(OUT / "kalshi_r3_references.csv", index=False)
    pd.DataFrame(refs_hi).to_csv(OUT / "hist_r3_references.csv", index=False)
    (OUT / "frozen_maps_r3.json").write_text(json.dumps(
        {"primary": frozen_p, "price": frozen_pr, "hybrid": frozen_h,
         "kalshi": frozen_k, "hist": frozen_hi}, allow_nan=True))

    rng = np.random.default_rng(20261230)
    rt = redteam_all(disc_m, oos_m, oos_pr, kn, fn, nhl, rng)
    (OUT / "redteam_r3.json").write_text(json.dumps(rt, indent=1, allow_nan=True, default=str))

    def fam_summary(led, name):
        return {
            "family": name, "variants": int(led["variant_id"].nunique()),
            "tests": int(len(led)),
            "bh_q10_pass_vs_raw": int((led["bh_q_raw"] <= 0.10).sum()),
            "bh_q10_pass_vs_price": int((led["bh_q_price"] <= 0.10).sum()),
            "bonf05_vs_raw": int(led["bonf05_raw"].sum()),
            "bonf05_vs_price": int(led["bonf05_price"].sum()),
            "candidates": int(led["disc_candidate"].sum()),
            "candidate_ids": led[led["disc_candidate"]][["variant_id", "slice"]].to_dict("records"),
            "top_vs_price": led.sort_values("d_brier_vs_price", ascending=False).head(6)[
                ["slice", "variant_id", "n_eval", "hit", "price_mean", "d_brier_vs_price",
                 "d_brier_vs_raw", "p_cons_price", "bh_q_price", "folds_pos_price", "folds_valid_price",
                 "fold_stable_price"]].round(6).to_dict("records"),
            "top_vs_raw": led.sort_values("d_brier_vs_raw", ascending=False).head(6)[
                ["slice", "variant_id", "n_eval", "hit", "price_mean", "d_brier_vs_raw",
                 "d_brier_vs_price", "p_cons_raw", "bh_q_raw", "folds_pos_raw", "folds_valid_raw",
                 "fold_stable_raw"]].round(6).to_dict("records"),
        }

    summary = {
        "study": "GB200-016-R3", "theme": "H_calibration refill pass 3", "sport": "NHL",
        "research_only": True, "discovery_only": True,
        "universe": {
            "discovery_model_rows": int(len(disc_m)), "discovery_model_dates": int(disc_m["placed_date"].nunique()),
            "discovery_model_games": int(disc_m["game"].nunique()),
            "discovery_model_date_min": str(disc_m["placed_date"].min()),
            "discovery_model_date_max": str(disc_m["placed_date"].max()),
            "discovery_model_band80_95": int(((disc_m["price"] >= 0.80) & (disc_m["price"] < 0.95)).sum()),
            "primary_oos_rows": int(len(oos_m)),
            "primary_oos_band_rows": int(((oos_m["price"] >= 0.80) & (oos_m["price"] < 0.95)).sum()),
            "discovery_pregame_rows": int(len(disc_pr)),
            "discovery_pregame_band80_95": int(((disc_pr["price"] >= 0.80) & (disc_pr["price"] < 0.95)).sum()),
            "price_oos_rows": int(len(oos_pr)),
            "price_oos_band_rows": int(((oos_pr["price"] >= 0.80) & (oos_pr["price"] < 0.95)).sum()),
            "kalshi_n": int(len(kn)), "hist_n": int(len(fn)),
        },
        "families": {
            "primary_real_model_r3": fam_summary(led_p, "primary_real_model_r3"),
            "support_realprice_recal_r3": fam_summary(led_pr, "support_realprice_recal_r3"),
            "hybrid_realprice_model_r3": fam_summary(led_h, "hybrid_realprice_model_r3"),
            "support_kalshi85_price_r3": fam_summary(led_k, "support_kalshi85_price_r3"),
            "support_hist_realvig_fair_r3": fam_summary(led_hi, "support_hist_realvig_fair_r3"),
        },
        "variant_counts": {
            "primary_variants": int((led_p["slice"] == "all").sum()),
            "price_variants": int((led_pr["slice"] == "all").sum()),
            "hybrid_variants": int((led_h["slice"] == "all").sum()),
            "kalshi_variants": int((led_k["slice"] == "all_85_95").sum()),
            "hist_variants": int((led_hi["slice"] == "all_mainlines").sum()),
            "total_fitted_variants": int((led_p["slice"] == "all").sum() + (led_pr["slice"] == "all").sum()
                                         + (led_h["slice"] == "all").sum()
                                         + (led_k["slice"] == "all_85_95").sum()
                                         + (led_hi["slice"] == "all_mainlines").sum()),
            "total_logged_tests": int(len(led_p) + len(led_pr) + len(led_h) + len(led_k) + len(led_hi)),
        },
        "references": {"primary": refs_p, "price": refs_pr, "hybrid": refs_h,
                       "kalshi": refs_k, "hist": refs_hi},
        "kalshi_desc": desc_k, "hist_desc": desc_hi,
        "redteam": rt,
    }
    (OUT / "discovery_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=True, default=str))
    print(json.dumps({"ok": True, "phase": "discovery",
                      "variant_counts": summary["variant_counts"],
                      "candidates": {k: v["candidate_ids"] for k, v in summary["families"].items()}},
                     default=str))


# ----------------------------------------------------------------------------- phase: holdout (frozen once)
def run_holdout():
    nhl = prep_real_legs()
    hold = nhl[nhl["is_holdout"] == 1].copy()
    assert (hold["placed_date"] >= HOLDOUT_START).all(), "holdout contains pre-holdout dates"
    frozen = json.loads((OUT / "frozen_maps_r3.json").read_text())

    def score_family(fam, led, hpred_df, slices):
        out_rows = []
        for v in frozen[fam]["variants"]:
            for sname, mask in slices:
                sub = hpred_df.loc[mask].reset_index(drop=True)
                if sname == "band80_95":
                    pass
                if len(sub) == 0:
                    out_rows.append({"family": led["family"].iloc[0], "slice": sname, "variant_id": v["id"],
                                     "hold_n": 0})
                    continue
                if fam == "hybrid":
                    pred = apply_hybrid(v["map"], sub.copy())
                    ref_raw = sub["price"].values
                    ref_price = sub["price"].values
                else:
                    sub["p"] = (sub["model_p_num"].astype(float) if fam == "primary"
                                else (sub["price"].astype(float) if fam == "price"
                                      else (sub["fair"].astype(float) if fam == "hist"
                                            else sub["price"].astype(float))))
                    sub["price"] = sub["ask"].astype(float) if fam == "kalshi" else sub["price"].astype(float)
                    # handle hist fair vs ask carefully below
                    if fam == "hist":
                        pred = apply_grouped(v["map"], sub)
                        ref_raw = sub["p"].values
                        ref_price = sub["price"].values
                    else:
                        pred = apply_grouped(v["map"], sub)
                        ref_raw = sub["p"].values
                        ref_price = sub["price"].values
                m = evaluate_preds(sub, pred, ref_raw=ref_raw, ref_price=ref_price)
                m["n"] = m.pop("n_eval")
                row = {"family": led["family"].iloc[0], "slice": sname, "variant_id": v["id"],
                       "hold_n": int(len(sub))}
                row.update({"hold_" + k: v for k, v in m.items()})
                out_rows.append(row)
        return pd.DataFrame(out_rows)

    # primary holdout: model rows
    hold_m = hold[hold["model_p_num"].notna()].copy().reset_index(drop=True)
    prim_rows = score_family("primary", pd.DataFrame({"family": ["primary_real_model_r3"]}), hold_m,
                             [("all", np.ones(len(hold_m), dtype=bool)),
                              ("band80_95", (hold_m["price"].values >= 0.80) & (hold_m["price"].values < 0.95))])
    # price holdout: pregame all
    hold_pr = hold[hold["live_seg"] != "live"].copy().reset_index(drop=True)
    pr_rows = score_family("price", pd.DataFrame({"family": ["support_realprice_recal_r3"]}), hold_pr,
                           [("all", np.ones(len(hold_pr), dtype=bool)),
                            ("band80_95", (hold_pr["price"].values >= 0.80) & (hold_pr["price"].values < 0.95))])
    # hybrid holdout: pregame all
    hy_rows = score_family("hybrid", pd.DataFrame({"family": ["hybrid_realprice_model_r3"]}), hold_pr,
                           [("all", np.ones(len(hold_pr), dtype=bool)),
                            ("band80_95", (hold_pr["price"].values >= 0.80) & (hold_pr["price"].values < 0.95))])
    # kalshi: no holdout rows (data ends 12-26) -> empty
    kalshi_rows = pd.DataFrame([{"family": "support_kalshi85_price_r3", "slice": "all_85_95",
                                 "variant_id": v["id"], "hold_n": 0}
                                for v in frozen["kalshi"]["variants"]])
    # hist: no Dec-2026 holdout -> internal OOS only
    hist_rows = pd.DataFrame([{"family": "support_hist_realvig_fair_r3", "slice": "all_mainlines",
                               "variant_id": v["id"], "hold_n": 0}
                              for v in frozen["hist"]["variants"]])

    merged = pd.concat([prim_rows, pr_rows, hy_rows], ignore_index=True)
    disc_leds = {
        "primary_real_model_r3": pd.read_csv(OUT / "primary_r3_ledger_discovery.csv"),
        "support_realprice_recal_r3": pd.read_csv(OUT / "price_r3_ledger_discovery.csv"),
        "hybrid_realprice_model_r3": pd.read_csv(OUT / "hybrid_r3_ledger_discovery.csv"),
        "support_kalshi85_price_r3": pd.read_csv(OUT / "kalshi_r3_ledger_discovery.csv"),
        "support_hist_realvig_fair_r3": pd.read_csv(OUT / "hist_r3_ledger_discovery.csv"),
    }
    disc_all = pd.concat(disc_leds.values(), ignore_index=True)
    dkey = disc_all.set_index(["family", "slice", "variant_id"])
    merged["disc_n"] = [dkey.loc[(r.family, r.slice, r.variant_id), "n_eval"] if (r.family, r.slice, r.variant_id)
                        in dkey.index else None for r in merged.itertuples()]
    merged["disc_hit"] = [dkey.loc[(r.family, r.slice, r.variant_id), "hit"] if (r.family, r.slice, r.variant_id)
                          in dkey.index else None for r in merged.itertuples()]
    merged["disc_price_mean"] = [dkey.loc[(r.family, r.slice, r.variant_id), "price_mean"]
                                 if (r.family, r.slice, r.variant_id) in dkey.index else None
                                 for r in merged.itertuples()]
    merged["disc_d_brier_vs_price"] = [dkey.loc[(r.family, r.slice, r.variant_id), "d_brier_vs_price"]
                                       if (r.family, r.slice, r.variant_id) in dkey.index else None
                                       for r in merged.itertuples()]
    merged["disc_d_brier_vs_raw"] = [dkey.loc[(r.family, r.slice, r.variant_id), "d_brier_vs_raw"]
                                     if (r.family, r.slice, r.variant_id) in dkey.index else None
                                     for r in merged.itertuples()]
    merged["disc_candidate"] = [bool(dkey.loc[(r.family, r.slice, r.variant_id), "disc_candidate"])
                                if (r.family, r.slice, r.variant_id) in dkey.index else False
                                for r in merged.itertuples()]
    merged["fold_stable_price"] = [bool(dkey.loc[(r.family, r.slice, r.variant_id), "fold_stable_price"])
                                   if (r.family, r.slice, r.variant_id) in dkey.index else False
                                   for r in merged.itertuples()]
    merged["fold_stable_raw"] = [bool(dkey.loc[(r.family, r.slice, r.variant_id), "fold_stable_raw"])
                                 if (r.family, r.slice, r.variant_id) in dkey.index else False
                                 for r in merged.itertuples()]

    def verdict_row(r):
        if not r.disc_candidate:
            return "NOT CONFIRMED"
        if not np.isfinite(r.hold_n) or r.hold_n < 20:
            return "INCONCLUSIVE"
        if r.family == "primary_real_model_r3":
            if r.hold_d_brier_vs_price > 0 and r.hold_d_brier_vs_raw > 0:
                return "CONFIRMED"
            return "NOT CONFIRMED"
        if r.family == "hybrid_realprice_model_r3":
            if r.hold_d_brier_vs_price > 0 and r.hold_d_brier_vs_raw > 0:
                return "CONFIRMED"
            return "NOT CONFIRMED"
        if r.hold_d_brier_vs_price > 0:
            return "CONFIRMED"
        return "NOT CONFIRMED"

    merged["verdict"] = [verdict_row(r) for r in merged.itertuples()]
    merged.to_csv(OUT / "holdout_r3_ledger.csv", index=False)

    # holdout references (raw only)
    refs = {}
    if len(hold_m):
        band = (hold_m["price"].values >= 0.80) & (hold_m["price"].values < 0.95)
        for sname, mask in [("all", np.ones(len(hold_m), dtype=bool)), ("band80_95", band)]:
            sub = hold_m.loc[mask].reset_index(drop=True)
            if len(sub):
                y = sub["y"].values
                pm = clip_p(sub["p"].values) if "p" in sub else clip_p(sub["model_p_num"].values)
                pp = clip_p(sub["price"].values)
                refs[f"holdout_primary_{sname}"] = {
                    "n": int(len(sub)), "games": int(sub["game"].nunique()),
                    "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
                    "model_mean": float(sub["model_p_num"].mean()),
                    "brier_model": float(np.mean((clip_p(sub["model_p_num"].values) - y) ** 2)),
                    "brier_price": float(np.mean((pp - y) ** 2)),
                    "d_brier_model_vs_price": float(np.mean((pp - y) ** 2 - (clip_p(sub["model_p_num"].values) - y) ** 2)),
                }
    if len(hold_pr):
        band = (hold_pr["price"].values >= 0.80) & (hold_pr["price"].values < 0.95)
        for sname, mask in [("all", np.ones(len(hold_pr), dtype=bool)), ("band80_95", band)]:
            sub = hold_pr.loc[mask].reset_index(drop=True)
            if len(sub):
                y = sub["y"].values
                pp = clip_p(sub["price"].values)
                refs[f"holdout_price_{sname}"] = {
                    "n": int(len(sub)), "games": int(sub["game"].nunique()),
                    "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
                    "gap_hit_minus_price": float((y - sub["price"].values).mean()),
                    "brier_price": float(np.mean((pp - y) ** 2)),
                }
        hh = hold_pr[hold_pr["price"] >= 0.94]
        hr = hold_pr[hold_pr["price"] < 0.94]
        if len(hh) and len(hr):
            refs["holdout_price_94_95_vs_rest"] = {
                "n_hi": int(len(hh)), "hi_hit": float(hh["y"].mean()),
                "hi_price": float(hh["price"].mean()),
                "hi_gap": float((hh["y"] - hh["price"]).mean()),
                "n_rest": int(len(hr)), "rest_hit": float(hr["y"].mean()),
                "rest_price": float(hr["price"].mean()),
                "rest_gap": float((hr["y"] - hr["price"]).mean()),
            }

    # combined compact multiple-testing ledger (discovery + holdout verdicts)
    comb = disc_all.copy()
    comb = comb.merge(merged[["family", "slice", "variant_id", "hold_n", "hold_hit", "hold_price_mean",
                              "hold_pred_mean", "hold_d_brier_vs_raw", "hold_d_brier_vs_price", "verdict"]],
                      on=["family", "slice", "variant_id"], how="left")
    for fam in ["support_kalshi85_price_r3", "support_hist_realvig_fair_r3"]:
        m = comb["family"] == fam
        comb.loc[m, "hold_n"] = 0
        comb.loc[m, "verdict"] = np.where(comb.loc[m, "disc_candidate"], "INCONCLUSIVE", "NOT CONFIRMED")
    comb["verdict"] = comb["verdict"].fillna("NOT CONFIRMED")
    comb.to_csv(OUT / "multiple_testing_ledger_r3.csv", index=False)

    summary = {
        "study": "GB200-016-R3", "holdout_scored_once": True, "sport": "NHL",
        "holdout_rows": int(len(hold)), "holdout_dates": sorted(hold["placed_date"].unique().tolist()),
        "holdout_games": int(hold["game"].nunique()),
        "holdout_band_rows": int(((hold["price"] >= 0.80) & (hold["price"] < 0.95)).sum()),
        "holdout_model_rows": int(hold["model_p_num"].notna().sum()),
        "holdout_pregame_rows": int((hold["live_seg"] != "live").sum()),
        "verdict_counts_primary": {str(k): int(v) for k, v in
                                   merged[merged["family"] == "primary_real_model_r3"]["verdict"].value_counts().items()},
        "verdict_counts_price": {str(k): int(v) for k, v in
                                 merged[merged["family"] == "support_realprice_recal_r3"]["verdict"].value_counts().items()},
        "verdict_counts_hybrid": {str(k): int(v) for k, v in
                                  merged[merged["family"] == "hybrid_realprice_model_r3"]["verdict"].value_counts().items()},
        "confirmed": merged[merged["verdict"] == "CONFIRMED"][["family", "slice", "variant_id"]].to_dict("records"),
        "holdout_references": refs,
        "kalshi_holdout": "none (kalshi_legs_85_95 ends 2026-12-26, before 2026-12-28 holdout start)",
        "hist_holdout": "none (historical real-vig panel ends 2026-04-16; internal temporal OOS only)",
    }
    (OUT / "holdout_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=True, default=str))
    print(json.dumps({"ok": True, "phase": "holdout", "holdout_rows": len(hold),
                      "verdicts_primary": summary["verdict_counts_primary"],
                      "verdicts_price": summary["verdict_counts_price"],
                      "verdicts_hybrid": summary["verdict_counts_hybrid"]}, default=str))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["discovery", "holdout"])
    a = ap.parse_args()
    if a.phase == "discovery":
        run_discovery()
    else:
        run_holdout()


if __name__ == "__main__":
    main()
