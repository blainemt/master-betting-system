#!/usr/bin/env python3
"""GB200-024 REFILL PASS 1 (H_calibration, NCAAB only) - new calibration upgrades
and red-team of prior candidates.  Research only; derived extracts only; no DB.

Two phases:
  --phase discovery : discovery rows only (< 2026-12-28); walk-forward OOS
                      sweeps for NEW methods/groupings/universes, frozen maps
                      fitted on all discovery rows, red-team checks of prior
                      candidates.  Holdout files are NOT read.
  --phase holdout   : reads only holdout (>= 2026-12-28) and applies previously
                      frozen maps once, without refitting.

New methods (not tested in GB200-024 pass 0):
  temp_scale, beta_nointercept, spline_logit_3, bagged_isotonic,
  hist_binning_10, platt_quad, recency_platt_{7,14,30,60},
  logit_blend_model_price_{0.05,0.10,0.20,0.30,0.50},
  logit_stack, logit_stack_b1.
New grouped variants: series, ask_band, lead_bucket, kind, leg_type,
  quote_bucket, season.
New universe: NCAAB game-line model full pregame quote universe
  (research/gb200_zero_miss/ncaab/oos_priced_legs.parquet discovery,
   holdout_priced_legs.parquet holdout) with a real Dec 28-29 holdout.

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
PRIOR_OUT = ROOT / "research/freebuff_runs/gb200_024_work/out"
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


def bspline_basis(z, knots):
    cols = [z]
    for k in knots:
        cols.append(np.maximum(z - k, 0.0))
    return np.column_stack(cols)


# ----------------------------------------------------------------------------- calibration maps
def fit_map(method, p, y, dates=None, price=None):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    if method == "isotonic":
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p, y)
        return {"method": "isotonic", "x": [float(v) for v in iso.X_thresholds_],
                "yvals": [float(v) for v in iso.y_thresholds_]}
    if method == "platt":
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(logit(p).reshape(-1, 1), y)
        return {"method": "platt", "coef": [float(lr.coef_[0][0])], "intercept": float(lr.intercept_[0])}
    if method == "beta":
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "beta", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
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
    if method.startswith("spline_logit_"):
        z = logit(p)
        ks = [float(v) for v in np.quantile(z, [0.25, 0.5, 0.75])]
        lr = LogisticRegression(C=1e3, solver="lbfgs", max_iter=2000).fit(bspline_basis(z, ks), y)
        return {"method": "spline_logit", "knots": ks, "coef": [float(v) for v in lr.coef_[0]],
                "intercept": float(lr.intercept_[0])}
    if method.startswith("bagged_isotonic"):
        rng = np.random.default_rng(20261230)
        models = []
        for _ in range(5):
            idx = rng.integers(0, len(p), len(p))
            iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p[idx], y[idx])
            models.append({"x": [float(v) for v in iso.X_thresholds_],
                           "yvals": [float(v) for v in iso.y_thresholds_]})
        return {"method": "bagged_isotonic", "models": models}
    if method.startswith("hist_binning_"):
        k = int(method.split("hist_binning_")[1])
        edges = np.unique(np.quantile(p, np.linspace(0, 1, k + 1)))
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
        dd = pd.to_datetime(pd.Series(dates), errors="coerce")
        dnum = dd.map(pd.Timestamp.toordinal).values.astype(float)
        ref = np.nanmax(dnum)
        w = 0.5 ** ((ref - dnum) / hl)
        w = np.where(np.isfinite(w), w, 1.0)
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
    raise ValueError(method)


def apply_map(mp, p, price=None):
    p = np.asarray(p, dtype=float)
    pc = clip_p(p)
    m = mp["method"]
    if m == "isotonic":
        return np.clip(np.interp(pc, mp["x"], mp["yvals"]), 0.001, 0.999)
    if m == "platt":
        return np.clip(sigmoid(mp["coef"][0] * logit(pc) + mp["intercept"]), 0.001, 0.999)
    if m == "beta":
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
    if m == "bagged_isotonic":
        acc = np.zeros(len(pc))
        for md in mp["models"]:
            acc += np.interp(pc, md["x"], md["yvals"])
        return np.clip(acc / len(mp["models"]), 0.001, 0.999)
    if m == "hist_binning":
        return np.clip(np.interp(pc, mp["x"], mp["yvals"]), 0.001, 0.999)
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
            return np.clip(sigmoid(a * logit(pc) + mp["coef"][1] * lp + mp["intercept"]), 0.001, 0.999)
        return np.clip(sigmoid(a * logit(pc) + lp + mp["intercept"]), 0.001, 0.999)
    raise ValueError(m)


def fit_grouped(method, train, group_col, min_n):
    p = train["p"].values
    y = train["y"].values
    dates = train["date"].values if "date" in train.columns else None
    price = train["price"].values if "price" in train.columns else None
    obj = {"method": method, "group_col": group_col, "min_n": int(min_n),
           "global": fit_map(method, p, y, dates=dates, price=price),
           "groups": {}, "n_fit": int(len(train))}
    if group_col is not None:
        for g, sub in train.groupby(group_col, dropna=False):
            if len(sub) >= min_n:
                obj["groups"][str(g)] = fit_map(
                    method, sub["p"].values, sub["y"].values,
                    dates=sub["date"].values if "date" in sub.columns else None,
                    price=sub["price"].values if "price" in sub.columns else None)
    return obj


def apply_grouped(obj, df):
    p = df["p"].values
    price = df["price"].values if "price" in df.columns else None
    pred = apply_map(obj["global"], p, price)
    gcol = obj.get("group_col")
    if gcol is not None and gcol in df.columns and obj.get("groups"):
        gv = df[gcol].astype(str).values
        for g, mp in obj["groups"].items():
            mask = gv == g
            if mask.any():
                pred[mask] = apply_map(mp, p[mask], None if price is None else price[mask])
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
    c["model_p_num"] = pd.to_numeric(c["model_p"], errors="coerce")
    c["cal_p_num"] = pd.to_numeric(c["cal_p"], errors="coerce")
    c["series"] = c["series"].fillna("unknown").astype(str)
    c["period"] = c["period"].fillna("unknown").astype(str)
    # price bands / lead buckets (known at prediction time)
    c["ask_band"] = pd.cut(c["price"], bins=[-0.001, 0.5, 0.7, 0.8, 0.85, 0.9, 0.95, 1.001],
                           labels=["<=0.50", "0.50-0.70", "0.70-0.80", "0.80-0.85",
                                   "0.85-0.90", "0.90-0.95", "0.95+"], right=False).astype(str)
    lh = pd.to_numeric(c["lead_h"], errors="coerce")
    c["lead_bucket"] = pd.cut(lh, bins=[-1, 1, 4, 12, 48, 1e9],
                              labels=["<=1h", "1-4h", "4-12h", "12-48h", ">48h"]).astype(str)
    c.loc[lh.isna(), "lead_bucket"] = "unknown"
    return c


def prep_game_line(which="both"):
    o = pd.read_parquet(NCAAB_DIR / "oos_priced_legs.parquet").copy() if which in ("both", "disc") else None
    h = pd.read_parquet(NCAAB_DIR / "holdout_priced_legs.parquet").copy() if which in ("both", "hold") else None
    for d in [x for x in (o, h) if x is not None]:
        d["kind"] = d["kind"].astype(str)
        d["side"] = d["side"].astype(str)
        d["team"] = d["team"].astype(str)
        # derived raw model side probability (matches frozen p_raw on holdout exactly)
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
    if o is not None:
        o = o[o["date"] < HOLDOUT_START].copy()
        o = o.sort_values(["date", "game", "ticker", "side"]).reset_index(drop=True)
        # 4 chronological date folds by cumulative row count (same method as prior Kalshi)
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
    qm = pd.to_numeric(kn["quote_minutes_before_start"], errors="coerce")
    kn["quote_bucket"] = pd.cut(qm, bins=[-1, 15, 60, 180, 1e9],
                                labels=["<=15m", "15-60m", "60-180m", ">180m"]).astype(str)
    kn["ask_band"] = pd.cut(kn["price"], bins=[0.8499, 0.88, 0.90, 0.92, 0.94, 0.9501],
                            labels=["0.85-0.88", "0.88-0.90", "0.90-0.92",
                                    "0.92-0.94", "0.94-0.95"]).astype(str)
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
            "price_source"]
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
def game_line_model_variants():
    glob = (["isotonic", "platt", "beta", "linear_ols", "temp_scale", "beta_nointercept",
             "spline_logit_3", "bagged_isotonic", "hist_binning_10",
             "recency_platt_14", "recency_platt_30", "platt_quad",
             "logit_blend_model_price_0.05", "logit_blend_model_price_0.10",
             "logit_blend_model_price_0.20", "logit_blend_model_price_0.30",
             "logit_blend_model_price_0.50", "logit_stack", "logit_stack_b1"])
    per = ["isotonic", "platt", "temp_scale", "beta_nointercept", "linear_ols",
           "shrink_base_0.10", "bagged_isotonic"]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol in [("kind", "kind"), ("side", "side")]:
        for m in per:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def game_line_price_variants():
    glob = (["isotonic", "platt", "beta", "linear_ols", "temp_scale", "beta_nointercept",
             "spline_logit_3", "bagged_isotonic", "hist_binning_10",
             "recency_platt_14", "recency_platt_30", "platt_quad",
             "shrink_base_0.05", "shrink_base_0.10"])
    per = ["platt", "temp_scale", "beta_nointercept"]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol in [("kind", "kind"), ("side", "side")]:
        for m in per:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def primary_real_variants():
    glob = (["temp_scale", "beta_nointercept", "spline_logit_3", "bagged_isotonic",
             "hist_binning_10", "recency_platt_14", "recency_platt_30", "platt_quad",
             "logit_blend_model_price_0.05", "logit_blend_model_price_0.10",
             "logit_blend_model_price_0.20", "logit_blend_model_price_0.30",
             "logit_blend_model_price_0.50", "logit_stack", "logit_stack_b1"])
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol, ms in [
        ("series", "series", ["temp_scale", "platt", "beta_nointercept"]),
        ("ask_band", "ask_band", ["temp_scale", "platt"]),
        ("lead_bucket", "lead_bucket", ["temp_scale", "platt"]),
        ("mtype2", "mtype2", ["temp_scale", "beta_nointercept", "bagged_isotonic"]),
    ]:
        for m in ms:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def price_real_variants():
    glob = (["temp_scale", "beta_nointercept", "spline_logit_3", "bagged_isotonic",
             "hist_binning_10", "recency_platt_7", "recency_platt_14", "recency_platt_30",
             "platt_quad"])
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol, ms in [
        ("series", "series", ["temp_scale", "platt", "beta_nointercept"]),
        ("lead_bucket", "lead_bucket", ["temp_scale", "platt"]),
        ("ask_band", "ask_band", ["temp_scale", "platt"]),
        ("mtype2", "mtype2", ["temp_scale", "beta_nointercept"]),
    ]:
        for m in ms:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def kalshi85_variants():
    glob = (["temp_scale", "beta_nointercept", "spline_logit_3", "bagged_isotonic",
             "hist_binning_10", "platt_quad", "recency_platt_30", "recency_platt_60"])
    per = ["platt", "temp_scale", "beta_nointercept"]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol, ms in [
        ("leg_type", "leg_type", per),
        ("quote_bucket", "quote_bucket", ["platt", "temp_scale"]),
        ("ask_band", "ask_band", ["platt", "temp_scale"]),
    ]:
        for m in ms:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def hist_variants():
    glob = (["temp_scale", "beta_nointercept", "spline_logit_3", "bagged_isotonic",
             "hist_binning_10", "platt_quad", "recency_platt_60"])
    per = ["platt", "temp_scale", "beta_nointercept"]
    vs = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol, ms in [
        ("season", "season", per),
        ("market", "market", ["temp_scale", "beta_nointercept"]),
    ]:
        for m in ms:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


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
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(logit(p).reshape(-1, 1), np.asarray(y, float))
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
    preds_by_variant = {}
    for v in variants:
        preds = np.full(len(df_disc), np.nan)
        for k in oos_folds:
            tr = df_disc[df_disc[fold_col] < k]
            ev_idx = df_disc.index[df_disc[fold_col] == k].to_numpy()
            if len(tr) == 0 or len(ev_idx) == 0:
                continue
            obj = fit_grouped(v["method"], tr, v["group_col"], min_n)
            preds[ev_idx] = apply_grouped(obj, df_disc.loc[ev_idx])
        preds_by_variant[v["id"]] = preds[df_disc[fold_col].isin(oos_folds).to_numpy()]
    rows = []
    for v in variants:
        for sname, mask in slices(oos):
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values if v["id"] in sub.columns else
                               preds_by_variant[v["id"]][mask], ref_raw=sub["p"].values,
                               ref_price=sub["price"].values)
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
        obj = fit_grouped(v["method"], df_disc, v["group_col"], min_n)
        frozen["variants"].append({"id": v["id"], "method": v["method"], "grouping": v["grouping"],
                                   "group_col": v["group_col"] or "", "map": obj})
    return frozen


# ----------------------------------------------------------------------------- discovery main
def run_discovery():
    r = {}
    # ---------------- Universe 1: game-line model (new universe, real holdout)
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
    # references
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
                                   "brier_model": float(np.mean((sub["p_model"] - sub["y"]) ** 2)),
                                   "brier_price": float(np.mean((sub["price"] - sub["y"]) ** 2))})
    bd = disc[(disc["price"] >= 0.80) & (disc["price"] < 0.95)]
    for kk, sub in bd.groupby("kind"):
        gl_desc["by_kind_band80_95"].append({
            "kind": kk, "n": int(len(sub)), "hit": float(sub["y"].mean()),
            "ask_mean": float(sub["price"].mean()), "model_mean": float(sub["p_model"].mean()),
            "gap_hit_minus_ask": float((sub["y"] - sub["price"]).mean()),
            "brier_model": float(np.mean((sub["p_model"] - sub["y"]) ** 2)),
            "brier_price": float(np.mean((sub["price"] - sub["y"]) ** 2)),
        })
    r["game_line"] = {"desc": gl_desc, "ref": gl_ref,
                      "n_model_variants": len(game_line_model_variants()),
                      "n_price_variants": len(game_line_price_variants())}

    # ---------------- Universe 2: real_distinct_legs model (new variants)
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
    led_rm, _, oos_rm = run_family_walkforward(dm, primary_real_variants(), "primary_real_model",
                                               slices_rm, [2, 3], PRIMARY_MIN_N)
    led_rm["disc_candidate"] = candidate_mask(led_rm, "model")
    fm_rm = freeze_maps(dm, primary_real_variants(), PRIMARY_MIN_N,
                        "research/gb200_zero_miss/inputs/real_distinct_legs.parquet model rows",
                        "primary_real_model")
    rm_ref = {}
    for sname, mask in slices_rm(oos_rm):
        sub = oos_rm.loc[mask].reset_index(drop=True)
        rm_ref[sname] = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values,
                                       ref_price=sub["price"].values)
    r["real_model"] = {"n": len(dm), "dates": int(dm["placed_date"].nunique()),
                       "games": int(dm["game"].nunique()), "ref": rm_ref,
                       "n_variants": len(primary_real_variants())}

    # ---------------- Universe 3: real_distinct_legs price recal (new variants)
    dp = cbb[(cbb["is_holdout"] == 0) & (cbb["live_seg"] != "live")].copy()
    dp["p"] = dp["price"].astype(float)
    dp["price"] = dp["price"].astype(float)
    dp["series"] = dp["series"].astype(str)
    dp["mtype2"] = dp["mtype2"].astype(str)
    dp = dp.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    dp["fold_i"] = np.where(dp["placed_date"] <= "2026-12-02", 1,
                            np.where(dp["placed_date"] <= "2026-12-04", 2,
                                     np.where(dp["placed_date"] <= "2026-12-11", 3, 4))).astype(int)
    led_rp, _, oos_rp = run_family_walkforward(dp, price_real_variants(), "price_real_recal",
                                               slices_rm, [2, 3, 4], PRIMARY_MIN_N)
    led_rp["disc_candidate"] = candidate_mask(led_rp, "price")
    fp_rp = freeze_maps(dp, price_real_variants(), PRIMARY_MIN_N,
                        "research/gb200_zero_miss/inputs/real_distinct_legs.parquet pregame price rows",
                        "price_real_recal")
    rp_ref = {}
    for sname, mask in slices_rm(oos_rp):
        sub = oos_rp.loc[mask].reset_index(drop=True)
        rp_ref[sname] = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values,
                                       ref_price=sub["price"].values)
    r["real_price"] = {"n": len(dp), "dates": int(dp["placed_date"].nunique()),
                       "games": int(dp["game"].nunique()), "ref": rp_ref,
                       "n_variants": len(price_real_variants())}

    # ---------------- Universe 4: Kalshi 85-95 NCAAB (new variants)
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

    # ---------------- Universe 5: historical real-vig fair (new variants)
    fn = prep_hist_realvig()
    led_h, _, oos_h = run_family_walkforward(fn, hist_variants(), "hist_realvig_new",
                                             lambda o: [("all_mainlines", np.ones(len(o), dtype=bool)),
                                                        ("band80_95", (o["price"].values >= 0.80) & (o["price"].values < 0.95))],
                                             [2, 3, 4], HIST_MIN_N)
    led_h["disc_candidate"] = candidate_mask(led_h, "model")
    r["hist_realvig"] = {"n": len(fn), "dates": int(fn["date"].nunique()),
                         "games": int(fn["game"].nunique()),
                         "seasons": sorted(fn["season"].unique().tolist()),
                         "n_variants": len(hist_variants())}
    h_ref = {}
    for sname, mask in [("all_mainlines", np.ones(len(oos_h), bool)),
                        ("band80_95", (oos_h["price"].values >= 0.80) & (oos_h["price"].values < 0.95))]:
        sub = oos_h.loc[mask].reset_index(drop=True)
        h_ref[sname] = evaluate_preds(sub, sub["p"].values, ref_raw=sub["p"].values,
                                      ref_price=sub["price"].values)
        h_ref[sname]["calib_fair"] = calib_slope_intercept(sub["p"].values, sub["y"].values)
        h_ref[sname]["calib_ask"] = calib_slope_intercept(sub["price"].values, sub["y"].values)
    r["hist_realvig_ref"] = h_ref

    # ---------------- write ledgers and frozen maps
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
        "study": "GB200-024", "refill_pass": 1, "theme": "H_calibration",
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
        "study": "GB200-024-R1", "theme": "H_calibration", "sport": "NCAAB",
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
        summary["top_tables"][k] = led.sort_values("d_brier_vs_price", ascending=False).head(6)[cols].round(6).to_dict("records")
    (OUT / "discovery_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=True, default=str))

    # ---------------- red-team prior candidates (date stability)
    rt = redteam_prior(cbb, kn, fn)
    (OUT / "redteam_summary.json").write_text(json.dumps(rt, indent=1, allow_nan=True, default=str))

    print(json.dumps({"ok": True, "phase": "discovery",
                      "total_variants": summary["total_fitted_variants"],
                      "total_tests": summary["total_tests_logged"],
                      "candidates": {k: manifest["families"][k]["candidates"] for k in ledgers}},
                     default=str))


def redteam_prior(cbb, kn, fn):
    """Recompute selected previously logged top variants with date-level stability."""
    out = {}

    def date_stability(df_oos, deltas, col="date"):
        s = pd.DataFrame({"date": df_oos[col].astype(str).values, "d": deltas})
        g = s.groupby("date")["d"].agg(["mean", "size"])
        p = float((g["mean"] > 0).mean()) if len(g) else float("nan")
        sw = sorted(g["mean"].tolist())
        trimmed = float(np.mean(sw[1:-1])) if len(sw) > 2 else float(np.mean(sw))
        total = float(deltas.mean())
        best = float(max(sw)) if sw else float("nan")
        worst = float(min(sw)) if sw else float("nan")
        # leave-one-date-out mean sign
        los = []
        if len(sw) > 2:
            dd = s.copy()
            for dt in g.index:
                m = dd["date"].values != dt
                los.append(float(dd["d"].values[m].mean()))
        return {
            "n_dates": int(len(g)), "frac_dates_positive": p,
            "min_date_mean": worst, "max_date_mean": best,
            "trimmed_mean_drop_best_worst": trimmed,
            "leave_one_date_out_all_positive": bool(len(los) > 0 and all(v > 0 for v in los)),
            "leave_one_date_out_min_mean": float(min(los)) if los else float("nan"),
            "pooled_mean": total,
        }

    # --- real price recal prior: same folds (F1<=12-02, F2<=12-04, F3<=12-11, F4 rest)
    dp = cbb[(cbb["is_holdout"] == 0) & (cbb["live_seg"] != "live")].copy()
    dp["p"] = dp["price"].astype(float)
    dp["price"] = dp["price"].astype(float)
    dp["series"] = dp["series"].astype(str)
    dp["mtype2"] = dp["mtype2"].astype(str)
    dp = dp.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    dp["fold_i"] = np.where(dp["placed_date"] <= "2026-12-02", 1,
                            np.where(dp["placed_date"] <= "2026-12-04", 2,
                                     np.where(dp["placed_date"] <= "2026-12-11", 3, 4))).astype(int)
    rt_price = [
        {"id": "side|linear_ols", "method": "linear_ols", "group_col": "side_filled"},
        {"id": "all|beta", "method": "beta", "group_col": None},
        {"id": "all|platt", "method": "platt", "group_col": None},
        {"id": "mtype2|shrink_base_0.10", "method": "shrink_base_0.10", "group_col": "mtype2"},
    ]
    out["price_real_recal"] = []
    for v in rt_price:
        preds = np.full(len(dp), np.nan)
        for k in [2, 3, 4]:
            tr = dp[dp["fold_i"] < k]
            ev_idx = dp.index[dp["fold_i"] == k].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], PRIMARY_MIN_N)
            preds[ev_idx] = apply_grouped(obj, dp.loc[ev_idx])
        oos = dp[dp["fold_i"].isin([2, 3, 4])].reset_index(drop=True)
        po = preds[dp["fold_i"].isin([2, 3, 4]).to_numpy()]
        d = (oos["price"].values - oos["y"].values) ** 2 - (po - oos["y"].values) ** 2
        for sname, mask in [("all", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.8) & (oos["price"].values < 0.95))]:
            out["price_real_recal"].append({
                "variant_id": v["id"], "slice": sname, "n": int(mask.sum()),
                "d_brier_vs_price": float(d[mask].mean()),
                "date_stability": date_stability(oos.loc[mask].reset_index(drop=True), d[mask]),
            })

    # --- real model prior
    dm = cbb[(cbb["is_holdout"] == 0) & cbb["model_p_num"].notna()].copy()
    dm["p"] = dm["model_p_num"].astype(float)
    dm["price"] = dm["price"].astype(float)
    dm = dm.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    dm["fold_i"] = np.where(dm["placed_date"] <= "2026-12-02", 1,
                            np.where(dm["placed_date"] <= "2026-12-04", 2, 3)).astype(int)
    rt_model = [
        {"id": "family|linear_ols", "method": "linear_ols", "group_col": "family"},
        {"id": "all|linear_ols", "method": "linear_ols", "group_col": None},
        {"id": "all|platt", "method": "platt", "group_col": None},
        {"id": "all|shrink_price_0.50", "method": "shrink_price_0.50", "group_col": None},
    ]
    out["real_model"] = []
    for v in rt_model:
        preds = np.full(len(dm), np.nan)
        for k in [2, 3]:
            tr = dm[dm["fold_i"] < k]
            ev_idx = dm.index[dm["fold_i"] == k].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], PRIMARY_MIN_N)
            preds[ev_idx] = apply_grouped(obj, dm.loc[ev_idx])
        oos = dm[dm["fold_i"].isin([2, 3])].reset_index(drop=True)
        po = preds[dm["fold_i"].isin([2, 3]).to_numpy()]
        for sname, mask in [("all", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.8) & (oos["price"].values < 0.95))]:
            dp_ = (oos["price"].values - oos["y"].values) ** 2 - (po - oos["y"].values) ** 2
            dr_ = (oos["p"].values - oos["y"].values) ** 2 - (po - oos["y"].values) ** 2
            out["real_model"].append({
                "variant_id": v["id"], "slice": sname, "n": int(mask.sum()),
                "d_brier_vs_raw": float(dr_[mask].mean()),
                "d_brier_vs_price": float(dp_[mask].mean()),
                "date_stability_vs_price": date_stability(oos.loc[mask].reset_index(drop=True), dp_[mask]),
            })

    # --- kalshi85 prior BH-passing
    rt_k = [
        {"id": "all|shrink_base_0.05", "method": "shrink_base_0.05"},
        {"id": "all|shrink_base_0.10", "method": "shrink_base_0.10"},
    ]
    out["kalshi85"] = []
    for v in rt_k:
        preds = np.full(len(kn), np.nan)
        for k in [2, 3, 4]:
            tr = kn[kn["fold_i"] < k]
            ev_idx = kn.index[kn["fold_i"] == k].to_numpy()
            obj = fit_grouped(v["method"], tr, None, KALSHI_MIN_N)
            preds[ev_idx] = apply_grouped(obj, kn.loc[ev_idx])
        oos = kn[kn["fold_i"].isin([2, 3, 4])].reset_index(drop=True)
        po = preds[kn["fold_i"].isin([2, 3, 4]).to_numpy()]
        d = (oos["price"].values - oos["y"].values) ** 2 - (po - oos["y"].values) ** 2
        ds = date_stability(oos, d)
        # split OOS dates into halves & last 30 dates
        dates = sorted(oos["date"].unique())
        half = len(dates) // 2
        d1 = d[oos["date"].isin(dates[:half]).values]
        d2 = d[oos["date"].isin(dates[half:]).values]
        recent_dates = set(dates[-30:])
        dr = d[oos["date"].isin(recent_dates).values]
        out["kalshi85"].append({
            "variant_id": v["id"], "n": int(len(oos)), "d_brier_vs_ask": float(d.mean()),
            "date_stability": ds,
            "first_half_d": float(d1.mean()), "second_half_d": float(d2.mean()),
            "first_half_n": int(len(d1)), "second_half_n": int(len(d2)),
            "last30dates_d": float(dr.mean()), "last30dates_n": int(len(dr)),
        })

    # --- hist prior
    rt_h = [
        {"id": "all|shrink_price_0.05", "method": "shrink_price_0.05"},
        {"id": "all|shrink_price_0.50", "method": "shrink_price_0.50"},
    ]
    out["hist_realvig"] = []
    for v in rt_h:
        preds = np.full(len(fn), np.nan)
        for k in [2, 3, 4]:
            tr = fn[fn["fold_i"] < k]
            ev_idx = fn.index[fn["fold_i"] == k].to_numpy()
            obj = fit_grouped(v["method"], tr, None, HIST_MIN_N)
            preds[ev_idx] = apply_grouped(obj, fn.loc[ev_idx])
        oos = fn[fn["fold_i"].isin([2, 3, 4])].reset_index(drop=True)
        po = preds[fn["fold_i"].isin([2, 3, 4]).to_numpy()]
        for sname, mask in [("all_mainlines", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.8) & (oos["price"].values < 0.95))]:
            dr_ = (oos["p"].values - oos["y"].values) ** 2 - (po - oos["y"].values) ** 2
            dp_ = (oos["price"].values - oos["y"].values) ** 2 - (po - oos["y"].values) ** 2
            out["hist_realvig"].append({
                "variant_id": v["id"], "slice": sname, "n": int(mask.sum()),
                "d_brier_vs_fair": float(dr_[mask].mean()),
                "d_brier_vs_ask": float(dp_[mask].mean()),
                "date_stability_vs_fair": date_stability(oos.loc[mask].reset_index(drop=True), dr_[mask]),
            })
    return out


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

    # references on holdout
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
        "by_kind_band80_95": [],
        "by_kind": [],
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
        # discovery ledger for merge/candidate/verdict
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
                row["disc_fold_stable_raw"] = d["fold_stable_raw"]
                row["disc_fold_stable_price"] = d["fold_stable_price"]
                row["disc_folds_pos_raw"] = d["folds_pos_raw"]
                row["disc_folds_valid_raw"] = d["folds_valid_raw"]
                row["disc_folds_pos_price"] = d["folds_pos_price"]
                row["disc_folds_valid_price"] = d["folds_valid_price"]
                row["disc_candidate"] = bool(d["disc_candidate"])
            else:
                row["disc_candidate"] = False
            rows_rp.append(row)
    res_rp = apply_verdicts(pd.DataFrame(rows_rp), "price")
    # model holdout has 0 model_p rows
    froz_rm = json.loads(art("frozen_real_model.json").read_text())
    disc_rm = pd.read_csv(art("ledger_real_model_discovery.csv"))
    rows_rm = []
    for v in froz_rm["variants"]:
        for sname in ["all", "band80_95"]:
            drow = disc_rm[(disc_rm["variant_id"] == v["id"]) & (disc_rm["slice"] == sname)]
            d = drow.iloc[0] if len(drow) else None
            rows_rm.append({
                "family": "primary_real_model", "sport": "NCAAB", "slice": sname,
                "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                "group_col": v["group_col"] if v.get("group_col") else "",
                "holdout_n_eval": 0, "holdout_d_brier_vs_price": np.nan,
                "holdout_d_brier_vs_raw": np.nan,
                "disc_n_eval": d["n_eval"] if d is not None else np.nan,
                "disc_hit": d["hit"] if d is not None else np.nan,
                "disc_price_mean": d["price_mean"] if d is not None else np.nan,
                "disc_d_brier_vs_raw": d["d_brier_vs_raw"] if d is not None else np.nan,
                "disc_d_brier_vs_price": d["d_brier_vs_price"] if d is not None else np.nan,
                "disc_bh_q_raw": d["bh_q_raw"] if d is not None else np.nan,
                "disc_bh_q_price": d["bh_q_price"] if d is not None else np.nan,
                "disc_fold_stable_raw": d["fold_stable_raw"] if d is not None else False,
                "disc_fold_stable_price": d["fold_stable_price"] if d is not None else False,
                "disc_candidate": bool(d["disc_candidate"]) if d is not None else False,
            })
    res_rm = pd.DataFrame(rows_rm)
    res_rm["verdict"] = np.where(res_rm["disc_candidate"], "INCONCLUSIVE", "NOT CONFIRMED")

    # ---------------- write final ledgers
    for name, led in [("game_line_model", res_gl_model), ("game_line_price", res_gl_price),
                      ("real_price", res_rp), ("real_model", res_rm)]:
        led.to_csv(OUT / f"final_ledger_{name}.csv", index=False)

    # references files
    pd.DataFrame([{"reference": "game_line_model_raw_vs_price", "slice": k,
                   **{kk: vv for kk, vv in val.items() if not isinstance(vv, dict)}}
                  for k, val in gl_hold_ref.items()]).to_csv(OUT / "holdout_references_game_line.csv", index=False)
    refs_real = []
    for sname, mask in [("all", np.ones(len(hold_price), bool)),
                        ("band80_95", (hold_price["price"].values >= 0.8) & (hold_price["price"].values < 0.95))]:
        sub = hold_price.loc[mask].reset_index(drop=True)
        refs_real.append({"reference": "real_price_holdout", "slice": sname,
                          "n": int(len(sub)), "hit": float(sub["y"].mean()),
                          "price_mean": float(sub["price"].mean()),
                          "gap_hit_minus_price": float((sub["y"] - sub["price"]).mean()),
                          "brier_price": float(np.mean((sub["price"] - sub["y"]) ** 2))})
    pd.DataFrame(refs_real).to_csv(OUT / "holdout_references_real_price.csv", index=False)

    summary = {
        "study": "GB200-024-R1", "theme": "H_calibration", "sport": "NCAAB",
        "research_only": True, "holdout_scored_once": True,
        "holdout_window": {"start": HOLDOUT_START, "game_line_dates": sorted(gh["date"].unique().tolist()),
                           "game_line_n": int(len(gh)), "game_line_games": int(gh["game"].nunique()),
                           "real_price_n": int(len(hold_real)),
                           "real_price_pregame_n": int(len(hold_price)),
                           "real_model_p_nonnull": int(hold_real["model_p_num"].notna().sum())},
        "game_line_holdout_desc": gl_hold_desc,
        "game_line_holdout_ref": gl_hold_ref,
        "verdict_counts": {
            "model_game_line_recal": res_gl_model["verdict"].value_counts().to_dict(),
            "price_game_line_recal": res_gl_price["verdict"].value_counts().to_dict(),
            "price_real_recal": res_rp["verdict"].value_counts().to_dict(),
            "primary_real_model": res_rm["verdict"].value_counts().to_dict(),
        },
        "confirmed_variants": {
            "model_game_line_recal": res_gl_model[res_gl_model["verdict"] == "CONFIRMED"]["variant_id"].tolist(),
            "price_game_line_recal": res_gl_price[res_gl_price["verdict"] == "CONFIRMED"]["variant_id"].tolist(),
            "price_real_recal": res_rp[res_rp["verdict"] == "CONFIRMED"]["variant_id"].tolist(),
            "primary_real_model": res_rm[res_rm["verdict"] == "CONFIRMED"]["variant_id"].tolist(),
        },
        "top_holdout_model_game_line": res_gl_model.sort_values("holdout_d_brier_vs_price", ascending=False)
            .head(8)[["variant_id", "slice", "disc_n_eval", "disc_d_brier_vs_price", "disc_candidate",
                      "holdout_n_eval", "holdout_hit", "holdout_price_mean",
                      "holdout_d_brier_vs_price", "holdout_d_brier_vs_raw", "verdict"]].round(6).to_dict("records"),
        "top_holdout_price_game_line": res_gl_price.sort_values("holdout_d_brier_vs_price", ascending=False)
            .head(8)[["variant_id", "slice", "disc_n_eval", "disc_d_brier_vs_price", "disc_candidate",
                      "holdout_n_eval", "holdout_hit", "holdout_price_mean",
                      "holdout_d_brier_vs_price", "verdict"]].round(6).to_dict("records"),
        "top_holdout_real_price": res_rp.sort_values("holdout_d_brier_vs_price", ascending=False)
            .head(8)[["variant_id", "slice", "disc_n_eval", "disc_d_brier_vs_price", "disc_candidate",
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
