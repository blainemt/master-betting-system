#!/usr/bin/env python3
"""GB200-016-R2 H_calibration (NHL only) - refill pass 2.

New calibration variants (temperature, spline-logit, logit-space shrinkage,
fixed logit blends, binned empirical, recency-weighted Platt, fitted shrinkage,
stronger/non-intercept stacks, band-restricted fits) + pre-specified red-team
checks on R1 candidates and on the raw model/price band edges.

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
        tr2 = tr.loc[bm] if bm.sum() >= 40 else tr
        return {"method": "wrapped", "inner": fit_map(inner, tr2)}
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
def primary_variants_r2():
    glob = ["temp", "spline2_logit", "logit_shrink_price_0.10", "logit_shrink_price_0.25",
            "logit_shrink_price_0.50", "logit_blend_fixed_0.10", "logit_blend_fixed_0.25",
            "logit_blend_fixed_0.50", "bin_emp_w0.5", "bin_emp_w1.0", "platt_recency_hl7",
            "platt_recency_hl14", "fitted_shrink_price", "fitted_shrink_base",
            "stack_logit_price_c0.1", "stack_logit_price_nc", "band_platt", "band_temp",
            "band_beta", "band_logit_shrink_price_0.25"]
    per = ["temp", "spline2_logit", "logit_shrink_price_0.25", "platt_recency_hl14", "band_platt"]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol in [("mtype2", "mtype2"), ("family", "family"), ("side", "side_filled")]:
        for m in per:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def price_variants_r2():
    glob = ["temp", "spline2_logit", "logit_shrink_base_0.10", "logit_shrink_base_0.25",
            "logit_shrink_base_0.50", "bin_emp_w0.5", "bin_emp_w1.0", "platt_recency_hl7",
            "platt_recency_hl14", "fitted_shrink_base", "band_platt", "band_temp", "band_beta"]
    per = ["temp", "spline2_logit", "logit_shrink_base_0.25", "platt_recency_hl14", "band_platt"]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol in [("family", "family"), ("side", "side_filled")]:
        for m in per:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def hybrid_variants_r2():
    specs = [("platt", "platt"), ("temp", "temp"), ("band_platt", "band_platt"),
             ("fitted_shrink_price", "raw_price")]
    return [{"id": f"hybrid|{a}_else_{b}", "model_method": a, "price_method": b}
            for a, b in specs]


def kalshi_variants_r2():
    glob = ["temp", "spline2_logit", "logit_shrink_base_0.10", "logit_shrink_base_0.25",
            "logit_shrink_base_0.50", "bin_emp_w0.5", "bin_emp_w1.0", "platt_recency_hl7",
            "platt_recency_hl14", "fitted_shrink_base", "band_platt"]
    per = ["temp", "spline2_logit", "logit_shrink_base_0.25", "platt_recency_hl14"]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol in [("stat_family", "stat_family"), ("side", "side_filled")]:
        for m in per:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def hist_variants_r2():
    glob = ["temp", "spline2_logit", "logit_shrink_base_0.10", "logit_shrink_base_0.25",
            "logit_shrink_base_0.50", "logit_shrink_price_0.10", "logit_shrink_price_0.25",
            "bin_emp_w1.0", "platt_recency_hl14", "fitted_shrink_base", "band_platt", "band_temp"]
    per = ["temp", "spline2_logit", "logit_shrink_price_0.25", "band_platt"]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol in [("market", "market"), ("side", "side_filled")]:
        for m in per:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


# ----------------------------------------------------------------------------- discovery runners
def run_primary_discovery(nhl):
    disc = nhl[(nhl["is_holdout"] == 0) & nhl["model_p_num"].notna()].copy()
    disc["p"] = disc["model_p_num"].astype(float)
    disc = assign_primary_folds(disc)
    variants = primary_variants_r2()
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
            row = {"family": "primary_real_model_r2", "sport": "NHL", "slice": sname,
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
    frozen = {"family": "primary_real_model_r2", "fit_rows": int(len(disc)),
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
        refs.append({"reference": "raw_model_vs_price_r2", "slice": sname, "n": int(len(sub)),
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
    variants = price_variants_r2()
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
            row = {"family": "support_realprice_recal_r2", "sport": "NHL", "slice": sname,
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
    frozen = {"family": "support_realprice_recal_r2", "fit_rows": int(len(disc)),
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
        refs.append({"reference": "raw_price_r2", "slice": sname, "n": int(len(sub)),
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
    variants = hybrid_variants_r2()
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
            row = {"family": "hybrid_realprice_model_r2", "sport": "NHL", "slice": sname,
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
    frozen = {"family": "hybrid_realprice_model_r2", "fit_rows": int(len(disc)),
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
        refs.append({"reference": "raw_hybrid_vs_price_r2", "slice": sname, "n": int(len(sub)),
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
    variants = kalshi_variants_r2()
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
            row = {"family": "support_kalshi85_price_r2", "sport": "NHL", "slice": sname,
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
    frozen = {"family": "support_kalshi85_price_r2", "fit_rows": int(len(kn)),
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
        refs.append({"reference": "raw_ask_r2", "slice": sname, "n": int(len(sub)),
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
    variants = hist_variants_r2()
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
            row = {"family": "support_hist_realvig_fair_r2", "sport": "NHL", "slice": sname,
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
    frozen = {"family": "support_hist_realvig_fair_r2", "fit_rows": int(len(fn)),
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
        refs.append({"reference": "raw_fair_vs_ask_r2", "slice": sname, "n": int(len(sub)),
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


def redteam_all(primary_disc, primary_oos, price_oos, kalshi_kn, hist_oos, nhl, rng):
    rt = {}

    # ---- RT1 primary raw model vs price band edge (discovery OOS)
    band = (primary_oos["price"].values >= 0.80) & (primary_oos["price"].values < 0.95)
    for sname, mask in [("all", np.ones(len(primary_oos), dtype=bool)), ("band80_95", band)]:
        sub = primary_oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pm = clip_p(sub["p"].values)
        pp = clip_p(sub["price"].values)
        d_brier = (pp - y) ** 2 - (pm - y) ** 2
        dh = y - sub["price"].values
        rec = {
            "n": int(len(sub)), "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
            "model_mean": float(sub["p"].mean()),
            "d_brier_model_vs_price": float(d_brier.mean()),
            "d_brier_boot_date": cluster_boot(d_brier, sub["date"].values, rng),
            "d_brier_boot_game": cluster_boot(d_brier, sub["game"].values, rng),
            "d_brier_loo_date": loo_cluster(d_brier, sub["date"].values),
            "hit_minus_price": float(dh.mean()),
            "hit_minus_price_boot_date": cluster_boot(dh, sub["date"].values, rng),
            "hit_minus_price_loo_date": loo_cluster(dh, sub["date"].values),
            "fold_brier_mean": {}, "fold_hit_minus_price": {},
            "cal_slope_intercept_by_fold": {},
        }
        for k in sorted(sub["fold_i"].unique()):
            mk = sub["fold_i"].values == k
            if mk.sum() < 5:
                continue
            rec["fold_brier_mean"][str(int(k))] = float(d_brier[mk].mean())
            rec["fold_hit_minus_price"][str(int(k))] = float(dh[mk].mean())
            lrf = LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000)
            lrf.fit(logit(sub["p"].values[mk]).reshape(-1, 1), y[mk])
            rec["cal_slope_intercept_by_fold"][str(int(k))] = {
                "n": int(mk.sum()),
                "intercept": float(lrf.intercept_[0]), "slope": float(lrf.coef_[0][0])}
        # full-sample calibration slope/intercept in this slice
        X = np.c_[np.ones(len(sub)), logit(sub["p"].values)]
        b, _, Hi = irls_logit(X, y)
        se = cluster_sandwich(X, y, 1 / (1 + np.exp(-(X @ b))), Hi, sub["game"].values)
        rec["cal_slope_game"] = float(b[1])
        rec["cal_slope_game_se"] = float(se[1])
        rec["cal_intercept"] = float(b[0])
        rt[f"primary_raw_{sname}"] = rec

    # incremental value of model_p over price (walk-forward OOS + full robust fit)
    disc_model = primary_disc.copy()
    y = disc_model["y"].values
    lp = logit(disc_model["price"].values)
    lm = logit(disc_model["p"].values)
    Xp = np.c_[np.ones(len(y)), lp]
    Xb = np.c_[np.ones(len(y)), lp, lm]
    bp, mup, Hip = irls_logit(Xp, y)
    bb, mub, Hib = irls_logit(Xb, y)
    se_b = cluster_sandwich(Xb, y, mub, Hib, disc_model["game"].values)
    se_bd = cluster_sandwich(Xb, y, mub, Hib, disc_model["date"].values)
    inc = {"full_discovery_fit": {
        "n": int(len(y)),
        "price_only_coef": [float(v) for v in bp],
        "price_plus_model_coef": [float(v) for v in bb],
        "model_coef_game_se": float(se_b[2]), "model_coef_date_se": float(se_bd[2]),
        "model_coef_z_game": float(bb[2] / se_b[2]),
        "model_coef_p_game_one_sided": float(1 - norm.cdf(bb[2] / se_b[2])),
        "model_coef_p_date_one_sided": float(1 - norm.cdf(bb[2] / se_bd[2])),
        "brier_price_in_sample": float(np.mean((1 / (1 + np.exp(-(Xp @ bp))) - y) ** 2)),
        "brier_price_model_in_sample": float(np.mean((1 / (1 + np.exp(-(Xb @ bb))) - y) ** 2)),
    }}
    # walk-forward OOS comparison of price-only vs price+model logistic (F1 trains F2 etc.)
    # L2-regularised (C=1) to avoid fold-2 separation on the small F1 training fold.
    pred_p = np.full(len(disc_model), np.nan)
    pred_b = np.full(len(disc_model), np.nan)
    fold_coefs = {}
    for k in [2, 3, 4]:
        tr = disc_model["fold_i"].values < k
        ev = disc_model["fold_i"].values == k
        if tr.sum() < 20 or ev.sum() == 0:
            continue
        lrp = LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000)
        lrp.fit(np.c_[lp[tr], lm[tr]][:, :1], y[tr])
        lrb = LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000)
        lrb.fit(np.c_[lp[tr], lm[tr]], y[tr])
        pred_p[ev] = lrp.predict_proba(np.c_[lp[ev]])[:, 1]
        pred_b[ev] = lrb.predict_proba(np.c_[lp[ev], lm[ev]])[:, 1]
        fold_coefs[str(int(k))] = {
            "price_only": [float(lrp.intercept_[0]), float(lrp.coef_[0][0])],
            "price_plus_model": [float(lrb.intercept_[0]), float(lrb.coef_[0][0]), float(lrb.coef_[0][1])]}
    oos_mask = disc_model["fold_i"].isin([2, 3, 4]).values
    ok = np.isfinite(pred_p) & np.isfinite(pred_b) & oos_mask
    d_inc = (pred_p[ok] - y[ok]) ** 2 - (pred_b[ok] - y[ok]) ** 2
    inc["walk_forward_oos"] = {
        "n": int(ok.sum()), "fold_coefs": fold_coefs,
        "brier_price_only": float(np.mean((pred_p[ok] - y[ok]) ** 2)),
        "brier_price_plus_model": float(np.mean((pred_b[ok] - y[ok]) ** 2)),
        "d_brier_plus_model_vs_price_only": float(d_inc.mean()),
        "p_game": cluster_p(d_inc, disc_model["game"].values[ok]),
        "p_date": cluster_p(d_inc, disc_model["date"].values[ok]),
    }
    for sname, sl in [("band80_95", (disc_model["price"].values >= 0.80) & (disc_model["price"].values < 0.95))]:
        msk = sl & ok
        if msk.sum() > 0:
            d2 = (pred_p[msk] - y[msk]) ** 2 - (pred_b[msk] - y[msk]) ** 2
            inc[f"walk_forward_oos_{sname}"] = {
                "n": int(msk.sum()),
                "brier_price_only": float(np.mean((pred_p[msk] - y[msk]) ** 2)),
                "brier_price_plus_model": float(np.mean((pred_b[msk] - y[msk]) ** 2)),
                "d_brier": float(d2.mean()),
                "p_game": cluster_p(d2, disc_model["game"].values[msk]),
                "p_date": cluster_p(d2, disc_model["date"].values[msk]),
            }
    rt["model_incremental_over_price"] = inc

    # R1 top variants red-team (recomputed with identical walk-forward logic)
    r1vars = [("all|shrink_price_0.75", "shrink_price_0.75", None),
              ("all|shrink_price_0.20", "shrink_price_0.20", None),
              ("all|shrink_price_0.10", "shrink_price_0.10", None),
              ("all|platt", "platt", None)]
    disc_full = nhl[(nhl["is_holdout"] == 0) & nhl["model_p_num"].notna()].copy()
    disc_full["p"] = disc_full["model_p_num"].astype(float)
    disc_full = assign_primary_folds(disc_full)
    r1check = {}
    for vid, meth, gcol in r1vars:
        preds = np.full(len(disc_full), np.nan)
        for k in [2, 3, 4]:
            tr = disc_full[disc_full["fold_i"] < k]
            ev_idx = disc_full.index[disc_full["fold_i"] == k].to_numpy()
            obj = fit_grouped(meth, tr, gcol, PRIMARY_MIN_N)
            preds[ev_idx] = apply_grouped(obj, disc_full.loc[ev_idx].reset_index(drop=True))
        oos = disc_full[disc_full["fold_i"].isin([2, 3, 4])].copy().reset_index(drop=True)
        pv = preds[disc_full["fold_i"].isin([2, 3, 4]).to_numpy()]
        oos["pred"] = pv
        rec = {}
        for sname, mask in [("all", np.ones(len(oos), dtype=bool)),
                            ("band80_95", (oos["price"].values >= 0.80) & (oos["price"].values < 0.95))]:
            sub = oos.loc[mask].reset_index(drop=True)
            yy = sub["y"].values
            pvv = clip_p(sub["pred"].values)
            pp = clip_p(sub["price"].values)
            pr = clip_p(sub["p"].values)
            dp = (pp - yy) ** 2 - (pvv - yy) ** 2
            dr = (pr - yy) ** 2 - (pvv - yy) ** 2
            rec[sname] = {"n": int(len(sub)),
                          "d_brier_vs_price": float(dp.mean()),
                          "d_brier_vs_raw": float(dr.mean()),
                          "loo_date_vs_price": loo_cluster(dp, sub["date"].values),
                          "loo_date_vs_raw": loo_cluster(dr, sub["date"].values),
                          "p_cons_vs_price": float(np.nanmax([cluster_p(dp, sub["game"].values),
                                                              cluster_p(dp, sub["date"].values)])),
                          "fold_d_price": [float(dp[sub["fold_i"].values == k].mean())
                                           for k in sorted(sub["fold_i"].unique())]}
        r1check[vid] = rec
    rt["r1_top_variants_redteam"] = r1check

    # threshold=3 (lane 009 candidate) calibration/red-team in model rows
    thr_rows = {}
    for sname, mask in [("all", np.ones(len(primary_oos), dtype=bool)),
                        ("band80_95", band)]:
        rec = {}
        for name, mthr in [("threshold3_prop_pts", (primary_oos["series"].astype(str) == "KXNHLPTS")
                            & (primary_oos["threshold"].values == 3)),
                           ("threshold2_prop_pts", (primary_oos["series"].astype(str) == "KXNHLPTS")
                            & (primary_oos["threshold"].values == 2)),
                           ("prop_pts_other", (primary_oos["series"].astype(str) == "KXNHLPTS")
                            & (~primary_oos["threshold"].isin([2, 3])).values),
                           ("game_markets", (primary_oos["series"].astype(str) != "KXNHLPTS").values)]:
            m = mask & np.asarray(mthr)
            sub = primary_oos.loc[m].reset_index(drop=True)
            if len(sub) == 0:
                rec[name] = {"n": 0}
                continue
            yy = sub["y"].values
            pmm = clip_p(sub["p"].values)
            pp = clip_p(sub["price"].values)
            dp = (pp - yy) ** 2 - (pmm - yy) ** 2
            rec[name] = {
                "n": int(len(sub)), "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
                "hit": float(yy.mean()), "price_mean": float(sub["price"].mean()),
                "model_mean": float(sub["p"].mean()),
                "d_brier_model_vs_price": float(dp.mean()),
                "hit_minus_price": float((yy - sub["price"].values).mean()),
                "p_cons_brier": float(np.nanmax([cluster_p(dp, sub["game"].values),
                                                 cluster_p(dp, sub["date"].values)])),
                "loo_date_d_brier": loo_cluster(dp, sub["date"].values),
                "p_cons_hit_minus_price": float(np.nanmax([
                    cluster_p(yy - sub["price"].values, sub["game"].values),
                    cluster_p(yy - sub["price"].values, sub["date"].values)])),
            }
        thr_rows[sname] = rec
    rt["threshold_slices_model"] = thr_rows

    # ---- RT2 price raw band edge
    rec = {}
    for sname, mask in [("all", np.ones(len(price_oos), dtype=bool)),
                        ("band80_95", (price_oos["price"].values >= 0.80) & (price_oos["price"].values < 0.95))]:
        sub = price_oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        dh = y - sub["price"].values
        rec[sname] = {
            "n": int(len(sub)), "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
            "gap_hit_minus_price": float(dh.mean()),
            "boot_date": cluster_boot(dh, sub["date"].values, rng),
            "boot_game": cluster_boot(dh, sub["game"].values, rng),
            "loo_date": loo_cluster(dh, sub["date"].values),
            "by_family": [], "by_side": [],
        }
        for fam, ss in sub.groupby("family"):
            d = ss["y"].values - ss["price"].values
            rec[sname]["by_family"].append({"family": str(fam), "n": int(len(ss)),
                                            "hit": float(ss["y"].mean()), "price_mean": float(ss["price"].mean()),
                                            "gap": float(d.mean()),
                                            "p_cons": float(np.nanmax([cluster_p(d, ss["game"].values),
                                                                       cluster_p(d, ss["date"].values)]))})
        for sd, ss in sub.groupby("side_filled"):
            d = ss["y"].values - ss["price"].values
            rec[sname]["by_side"].append({"side": str(sd), "n": int(len(ss)),
                                          "hit": float(ss["y"].mean()), "price_mean": float(ss["price"].mean()),
                                          "gap": float(d.mean()),
                                          "p_cons": float(np.nanmax([cluster_p(d, ss["game"].values),
                                                                     cluster_p(d, ss["date"].values)]))})
    rt["price_raw_edges"] = rec

    # ---- RT3 kalshi 85-95 red-team
    kn = kalshi_kn.copy()
    y = kn["y"].values
    d = y - kn["ask"].values
    krec = {"overall": {"n": int(len(kn)), "hit": float(y.mean()), "ask_mean": float(kn["ask"].mean()),
                        "gap": float(d.mean()),
                        "boot_date": cluster_boot(d, kn["date"].values, rng),
                        "boot_game": cluster_boot(d, kn["game"].values, rng),
                        "loo_date": loo_cluster(d, kn["date"].values)},
            "overprice_94_95_vs_rest": {}, "bins_by_fold": [], "cal_slope_by_fold": {}}
    hi = kn["ask"].values >= 0.94
    if hi.sum() and (~hi).sum():
        diff = float(d[hi].mean() - d[~hi].mean())
        krec["overprice_94_95_vs_rest"] = {
            "n_hi": int(hi.sum()), "gap_hi": float(d[hi].mean()),
            "n_rest": int((~hi).sum()), "gap_rest": float(d[~hi].mean()),
            "diff_hi_minus_rest": diff,
        }
        # direct cluster bootstrap of diff (date blocks)
        cl = pd.factorize(kn["date"].astype(str))[0]
        m = int(cl.max()) + 1
        rng2 = np.random.default_rng(20261230)
        B = 2000
        idx = rng2.integers(0, m, size=(B, m))
        hi_vals = np.where(hi, d, 0.0)
        lo_vals = np.where(~hi, d, 0.0)
        hi_cnt = hi.astype(float)
        lo_cnt = (~hi).astype(float)
        bs = np.bincount(cl, weights=hi_vals, minlength=m)[idx].sum(1) / np.maximum(
            np.bincount(cl, weights=hi_cnt, minlength=m)[idx].sum(1), 1)
        br = np.bincount(cl, weights=lo_vals, minlength=m)[idx].sum(1) / np.maximum(
            np.bincount(cl, weights=lo_cnt, minlength=m)[idx].sum(1), 1)
        bd = bs - br
        krec["overprice_94_95_vs_rest"]["diff_ci95_date_boot"] = [float(v) for v in np.percentile(bd, [2.5, 97.5])]
        krec["overprice_94_95_vs_rest"]["p_one_sided_ge0_date_boot"] = float(np.mean(bd >= 0))
        krec["overprice_94_95_vs_rest"]["loo_date_df"] = {
            "hi_gap_by_date": {str(dd): float(d[(kn["date"].values == dd) & hi].mean())
                               for dd in sorted(kn.loc[hi, "date"].unique())}}
    for lo, hi2 in [(0.85, 0.88), (0.88, 0.90), (0.90, 0.92), (0.92, 0.94), (0.94, 0.951)]:
        row = {"ask_bin": f"{lo:.2f}-{hi2:.2f}"}
        for k in [1, 2, 3, 4]:
            m = (kn["ask"].values >= lo) & (kn["ask"].values < hi2) & (kn["fold_i"].values == k)
            row[f"F{k}_n"] = int(m.sum())
            row[f"F{k}_gap"] = float(d[m].mean()) if m.sum() else None
        krec["bins_by_fold"].append(row)
    for k in [1, 2, 3, 4]:
        m = kn["fold_i"].values == k
        if m.sum() >= 30:
            X = np.c_[np.ones(int(m.sum())), logit(kn["ask"].values[m])]
            b, _, _ = irls_logit(X, y[m])
            krec["cal_slope_by_fold"][str(k)] = {"n": int(m.sum()), "intercept": float(b[0]),
                                                 "slope": float(b[1])}
    krec["cal_slope_full"] = {}
    X = np.c_[np.ones(len(kn)), logit(kn["ask"].values)]
    b, mu, Hi = irls_logit(X, y)
    se_g = cluster_sandwich(X, y, mu, Hi, kn["game"].values)
    se_d = cluster_sandwich(X, y, mu, Hi, kn["date"].values)
    krec["cal_slope_full"] = {"intercept": float(b[0]), "slope": float(b[1]),
                              "slope_se_game": float(se_g[1]), "slope_z_game": float(b[1] / se_g[1]),
                              "slope_se_date": float(se_d[1]), "slope_z_date": float(b[1] / se_d[1])}
    rt["kalshi85_redteam"] = krec

    # ---- RT4 hist real-vig band red-team
    rec = {}
    for sname, mask in [("all_mainlines", np.ones(len(hist_oos), dtype=bool)),
                        ("band80_95", (hist_oos["price"].values >= 0.80) & (hist_oos["price"].values < 0.95))]:
        sub = hist_oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pr = clip_p(sub["p"].values)
        pp = clip_p(sub["price"].values)
        d = (pp - y) ** 2 - (pr - y) ** 2
        dh = y - sub["price"].values
        rec[sname] = {
            "n": int(len(sub)), "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "hit": float(y.mean()), "fair_mean": float(sub["p"].mean()),
            "ask_mean": float(sub["price"].mean()),
            "d_brier_fair_vs_ask": float(d.mean()),
            "d_brier_boot_date": cluster_boot(d, sub["date"].values, rng),
            "gap_hit_minus_ask": float(dh.mean()),
            "loo_date_d_brier": loo_cluster(d, sub["date"].values),
            "loo_date_gap": loo_cluster(dh, sub["date"].values),
            "by_season": [], "by_market": [],
        }
        for ssn, ss in sub.groupby("season"):
            yy = ss["y"].values
            rec[sname]["by_season"].append({
                "season": str(ssn), "n": int(len(ss)), "hit": float(yy.mean()),
                "fair_mean": float(ss["p"].mean()), "ask_mean": float(ss["price"].mean()),
                "d_brier": float(np.mean((clip_p(ss["price"].values) - yy) ** 2
                                         - (clip_p(ss["p"].values) - yy) ** 2)),
                "gap": float(np.mean(yy - ss["price"].values))})
        for mk, ss in sub.groupby("market"):
            yy = ss["y"].values
            rec[sname]["by_market"].append({
                "market": str(mk), "n": int(len(ss)), "hit": float(yy.mean()),
                "fair_mean": float(ss["p"].mean()), "ask_mean": float(ss["price"].mean()),
                "d_brier": float(np.mean((clip_p(ss["price"].values) - yy) ** 2
                                         - (clip_p(ss["p"].values) - yy) ** 2)),
                "gap": float(np.mean(yy - ss["price"].values))})
    rt["hist_realvig_redteam"] = rec

    # ---- RT4b real pregame price sub-band 94-95 vs rest (red-team)
    ps = price_oos.copy()
    y = ps["y"].values
    gap = y - ps["price"].values
    hi = ps["price"].values >= 0.94
    subrec = {"n_hi": int(hi.sum()), "n_rest": int((~hi).sum())}
    if hi.sum() and (~hi).sum():
        subrec.update({
            "hi_hit": float(y[hi].mean()), "hi_price": float(ps["price"].values[hi].mean()),
            "hi_gap": float(gap[hi].mean()), "rest_gap": float(gap[~hi].mean()),
            "diff_hi_minus_rest": float(gap[hi].mean() - gap[~hi].mean()),
            "p_cons_hi_lt0": float(1 - np.nanmax([cluster_p(-gap[hi], ps["game"].values[hi]),
                                                   cluster_p(-gap[hi], ps["date"].values[hi])])),
            "by_fold_hi_gap": {str(int(k)): (float(gap[hi & (ps["fold_i"].values == k)].mean())
                                              if (hi & (ps["fold_i"].values == k)).sum() else None)
                               for k in [2, 3, 4]},
            "hi_gap_boot_date": cluster_boot(gap[hi], ps["date"].values[hi], rng),
        })
    rt["price_94_95_redteam"] = subrec

    # ---- RT5 integrity checks
    nhl_d = nhl[nhl["is_holdout"] == 0]
    dm = nhl_d[nhl_d["model_p_num"].notna()]
    dm_cal = dm[dm["cal_p_num"].notna()]
    cal_only = nhl_d[nhl_d["cal_p_num"].notna() & nhl_d["model_p_num"].isna()]
    integrity = {
        "nhl_discovery_total": int(len(nhl_d)), "nhl_discovery_model": int(len(dm)),
        "nhl_discovery_pregame": int((nhl_d["live_seg"] != "live").sum()),
        "duplicates_ticket_market_side_model": int(dm.duplicated(["ticket", "market_ticker", "side"]).sum()),
        "model_eq_price_frac": float((np.abs(dm["model_p_num"].values - dm["price"].values) < 1e-9).mean()),
        "cal_p_rows_model": int(len(dm_cal)),
        "cal_p_eq_price_frac_model": float((np.abs(dm_cal["cal_p_num"].values - dm_cal["price"].values) < 1e-9).mean())
            if len(dm_cal) else float("nan"),
        "cal_p_eq_model_frac_model": float((np.abs(dm_cal["cal_p_num"].values - dm_cal["model_p_num"].values) < 1e-9).mean())
            if len(dm_cal) else float("nan"),
        "cal_p_only_rows": int(len(cal_only)),
        "cal_p_only_eq_price_frac": float((np.abs(cal_only["cal_p_num"].values - cal_only["price"].values) < 1e-9).mean())
            if len(cal_only) else float("nan"),
        "model_p_min": float(dm["model_p_num"].min()), "model_p_max": float(dm["model_p_num"].max()),
        "price_min": float(dm["price"].min()), "price_max": float(dm["price"].max()),
        "date_min": str(nhl_d["placed_date"].min()), "date_max": str(nhl_d["placed_date"].max()),
        "live_model_rows": int((dm["live_seg"] == "live").sum()),
        "threshold_nonnumeric_model": int(dm["threshold"].isna().sum()),
        "holdout_boundary_ok": bool(str(nhl_d["placed_date"].max()) < HOLDOUT_START),
    }
    rt["integrity"] = integrity
    return rt


# ----------------------------------------------------------------------------- phase: discovery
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

    led_p.to_csv(OUT / "primary_r2_ledger_discovery.csv", index=False)
    led_pr.to_csv(OUT / "price_r2_ledger_discovery.csv", index=False)
    led_h.to_csv(OUT / "hybrid_r2_ledger_discovery.csv", index=False)
    led_k.to_csv(OUT / "kalshi_r2_ledger_discovery.csv", index=False)
    led_hi.to_csv(OUT / "hist_r2_ledger_discovery.csv", index=False)
    pd.DataFrame(refs_p).to_csv(OUT / "primary_r2_references.csv", index=False)
    pd.DataFrame(refs_pr).to_csv(OUT / "price_r2_references.csv", index=False)
    pd.DataFrame(refs_h).to_csv(OUT / "hybrid_r2_references.csv", index=False)
    pd.DataFrame(refs_k).to_csv(OUT / "kalshi_r2_references.csv", index=False)
    pd.DataFrame(refs_hi).to_csv(OUT / "hist_r2_references.csv", index=False)
    (OUT / "frozen_maps_r2.json").write_text(json.dumps(
        {"primary": frozen_p, "price": frozen_pr, "hybrid": frozen_h,
         "kalshi": frozen_k, "hist": frozen_hi}, allow_nan=True))

    rng = np.random.default_rng(20261230)
    rt = redteam_all(disc_m, oos_m, oos_pr, kn, oos_hi, nhl, rng)
    (OUT / "redteam_r2.json").write_text(json.dumps(rt, indent=1, allow_nan=True, default=str))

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
        "study": "GB200-016-R2", "theme": "H_calibration refill pass 2", "sport": "NHL",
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
            "primary_real_model_r2": fam_summary(led_p, "primary_real_model_r2"),
            "support_realprice_recal_r2": fam_summary(led_pr, "support_realprice_recal_r2"),
            "hybrid_realprice_model_r2": fam_summary(led_h, "hybrid_realprice_model_r2"),
            "support_kalshi85_price_r2": fam_summary(led_k, "support_kalshi85_price_r2"),
            "support_hist_realvig_fair_r2": fam_summary(led_hi, "support_hist_realvig_fair_r2"),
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
    frozen = json.loads((OUT / "frozen_maps_r2.json").read_text())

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
    prim_rows = score_family("primary", pd.DataFrame({"family": ["primary_real_model_r2"]}), hold_m,
                             [("all", np.ones(len(hold_m), dtype=bool)),
                              ("band80_95", (hold_m["price"].values >= 0.80) & (hold_m["price"].values < 0.95))])
    # price holdout: pregame all
    hold_pr = hold[hold["live_seg"] != "live"].copy().reset_index(drop=True)
    pr_rows = score_family("price", pd.DataFrame({"family": ["support_realprice_recal_r2"]}), hold_pr,
                           [("all", np.ones(len(hold_pr), dtype=bool)),
                            ("band80_95", (hold_pr["price"].values >= 0.80) & (hold_pr["price"].values < 0.95))])
    # hybrid holdout: pregame all
    hy_rows = score_family("hybrid", pd.DataFrame({"family": ["hybrid_realprice_model_r2"]}), hold_pr,
                           [("all", np.ones(len(hold_pr), dtype=bool)),
                            ("band80_95", (hold_pr["price"].values >= 0.80) & (hold_pr["price"].values < 0.95))])
    # kalshi: no holdout rows (data ends 12-26) -> empty
    kalshi_rows = pd.DataFrame([{"family": "support_kalshi85_price_r2", "slice": "all_85_95",
                                 "variant_id": v["id"], "hold_n": 0}
                                for v in frozen["kalshi"]["variants"]])
    # hist: no Dec-2026 holdout -> internal OOS only
    hist_rows = pd.DataFrame([{"family": "support_hist_realvig_fair_r2", "slice": "all_mainlines",
                               "variant_id": v["id"], "hold_n": 0}
                              for v in frozen["hist"]["variants"]])

    merged = pd.concat([prim_rows, pr_rows, hy_rows], ignore_index=True)
    disc_leds = {
        "primary_real_model_r2": pd.read_csv(OUT / "primary_r2_ledger_discovery.csv"),
        "support_realprice_recal_r2": pd.read_csv(OUT / "price_r2_ledger_discovery.csv"),
        "hybrid_realprice_model_r2": pd.read_csv(OUT / "hybrid_r2_ledger_discovery.csv"),
        "support_kalshi85_price_r2": pd.read_csv(OUT / "kalshi_r2_ledger_discovery.csv"),
        "support_hist_realvig_fair_r2": pd.read_csv(OUT / "hist_r2_ledger_discovery.csv"),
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
        if r.family == "primary_real_model_r2":
            if r.hold_d_brier_vs_price > 0 and r.hold_d_brier_vs_raw > 0:
                return "CONFIRMED"
            return "NOT CONFIRMED"
        if r.family == "hybrid_realprice_model_r2":
            if r.hold_d_brier_vs_price > 0 and r.hold_d_brier_vs_raw > 0:
                return "CONFIRMED"
            return "NOT CONFIRMED"
        if r.hold_d_brier_vs_price > 0:
            return "CONFIRMED"
        return "NOT CONFIRMED"

    merged["verdict"] = [verdict_row(r) for r in merged.itertuples()]
    merged.to_csv(OUT / "holdout_r2_ledger.csv", index=False)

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
    for fam in ["support_kalshi85_price_r2", "support_hist_realvig_fair_r2"]:
        m = comb["family"] == fam
        comb.loc[m, "hold_n"] = 0
        comb.loc[m, "verdict"] = np.where(comb.loc[m, "disc_candidate"], "INCONCLUSIVE", "NOT CONFIRMED")
    comb["verdict"] = comb["verdict"].fillna("NOT CONFIRMED")
    comb.to_csv(OUT / "multiple_testing_ledger_r2.csv", index=False)

    summary = {
        "study": "GB200-016-R2", "holdout_scored_once": True, "sport": "NHL",
        "holdout_rows": int(len(hold)), "holdout_dates": sorted(hold["placed_date"].unique().tolist()),
        "holdout_games": int(hold["game"].nunique()),
        "holdout_band_rows": int(((hold["price"] >= 0.80) & (hold["price"] < 0.95)).sum()),
        "holdout_model_rows": int(hold["model_p_num"].notna().sum()),
        "holdout_pregame_rows": int((hold["live_seg"] != "live").sum()),
        "verdict_counts_primary": {str(k): int(v) for k, v in
                                   merged[merged["family"] == "primary_real_model_r2"]["verdict"].value_counts().items()},
        "verdict_counts_price": {str(k): int(v) for k, v in
                                 merged[merged["family"] == "support_realprice_recal_r2"]["verdict"].value_counts().items()},
        "verdict_counts_hybrid": {str(k): int(v) for k, v in
                                  merged[merged["family"] == "hybrid_realprice_model_r2"]["verdict"].value_counts().items()},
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
