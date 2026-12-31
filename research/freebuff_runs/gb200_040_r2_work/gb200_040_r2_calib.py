#!/usr/bin/env python3
"""GB200-040-R2 NCAAF calibration (H_calibration) — discovery + frozen holdout scoring.

NCAAF only. Never pools sports.
Universes:
  A_model : 2026 NCAAF real ticket legs with model_prob (discovery 52 settled, 9 holdout settled)
  A_price : same legs, recalibrate the fill price itself
  C_ask   : kalshi_legs_85_95 NCAAF ask recalibration (10,816 legs / 58 dates / 1,306 games; no holdout rows)
  C_mid   : same rows, recalibrate the bid-ask mid
  H_ml / H_spread / H_total : 2023-2024 pregame-only closing consensus fair probability
      (2023 discovery via LODO; 2024 temporal validation; live-odds book excluded)
All OOS predictions are cross-fitted out of sample. BH q=0.10 and Bonferroni are logged.
No databases are opened; research inputs only.
"""
import argparse
import json
import math
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out"))
OUT.mkdir(parents=True, exist_ok=True)
EPS = 1e-4
PRED_EPS = 0.001
SEED = 40


def find_file(name):
    for p in [HERE / "inputs" / name, HERE / name, HERE.parent / "inputs" / name,
              Path("/workspace/master-betting/research/freebuff_runs/gb200_040_r2_work/inputs") / name]:
        if p.exists():
            return p
    raise FileNotFoundError(name)


# ------------------------------------------------------------------ helpers
def clip_p(p):
    return np.clip(np.asarray(p, float), EPS, 1.0 - EPS)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(z, float), -30.0, 30.0)))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), PRED_EPS, 1.0 - PRED_EPS)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def ece(p, y, bins=10):
    p = np.clip(np.asarray(p, float), PRED_EPS, 1 - PRED_EPS)
    y = np.asarray(y, float)
    if len(p) == 0:
        return float("nan")
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    edges = np.unique(edges)
    if len(edges) < 2:
        return abs(float(p.mean() - y.mean()))
    b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(edges) - 2)
    tot = 0.0
    for k in range(len(edges) - 1):
        m = b == k
        if m.sum() > 0:
            tot += (m.sum() / len(p)) * abs(float(p[m].mean() - y[m].mean()))
    return float(tot)


# ------------------------------------------------------------------ fitting
def fit_logit(X, y, prior, lam, offset=None, w=None, max_iter=80):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    prior = np.asarray(prior, float)
    lam = np.asarray(lam, float)
    w = np.ones(n) if w is None else np.asarray(w, float)
    off = np.zeros(n) if offset is None else np.asarray(offset, float)
    th = prior.copy()
    for _ in range(max_iter):
        eta = X @ th + off
        q = sigmoid(eta)
        g = X.T @ (w * (y - q)) - lam * (th - prior)
        wv = w * q * (1.0 - q)
        H = (X * wv[:, None]).T @ X + np.diag(lam + 1e-9)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        th = th + step
        if not np.all(np.isfinite(th)):
            return prior.copy()
        if np.max(np.abs(step)) < 1e-9:
            break
    return th


def fit_iso(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    ux, inv = np.unique(x, return_inverse=True)
    sums = np.bincount(inv, weights=y)
    cnts = np.bincount(inv).astype(float)
    stack = []  # [sum, cnt]
    for i in range(len(ux)):
        s = float(sums[i]); c = float(cnts[i])
        while stack and (stack[-1][0] / stack[-1][1]) > (s / c):
            ps, pc = stack.pop()
            s += ps; c += pc
        stack.append([s, c])
    vals = []
    for s, c in stack:
        vals.extend([s / c] * int(round(c)))
    vals = np.asarray(vals[: len(ux)], float)
    return ux.tolist(), vals.tolist()


def fit_hist_bin(x, y, bins=10, prior=2.0):
    x = np.asarray(x, float); y = np.asarray(y, float)
    edges = np.unique(np.quantile(x, np.linspace(0, 1, bins + 1)))
    if len(edges) < 2:
        return {"kind": "hist_bin", "edges": [float(x.min()), float(x.max()) + 1e-6],
                "vals": [float((y.sum() + prior) / (len(y) + 2 * prior))]}
    b = np.clip(np.searchsorted(edges, x, side="right") - 1, 0, len(edges) - 2)
    vals = []
    for k in range(len(edges) - 1):
        m = b == k
        vals.append(float((y[m].sum() + prior) / (m.sum() + 2 * prior)))
    return {"kind": "hist_bin", "edges": edges.tolist(), "vals": vals}


def recency_weights(dates, hl):
    d = pd.to_datetime(pd.Series(dates), errors="coerce")
    if d.notna().sum() == 0:
        return np.ones(len(d))
    age = (d.max() - d).dt.days.fillna(9999).values.astype(float)
    return np.power(0.5, age / float(hl))


def fit_params(spec, tr):
    kind = spec["kind"]
    if kind == "blend_price":
        return {"kind": "blend_price", "alpha": float(spec["alpha"])}
    if kind == "shrink_half":
        return {"kind": "shrink_half", "alpha": float(spec["alpha"]), "base": 0.5}
    if kind == "shrink_base":
        y = tr["y"].values.astype(float)
        if len(y) == 0:
            return None
        return {"kind": "shrink_base", "alpha": float(spec["alpha"]), "base": float(y.mean())}
    if len(tr) < 15:
        return None
    p = clip_p(tr["p"].values)
    y = tr["y"].values.astype(float)
    if y.sum() == 0 or y.sum() == len(y):
        return None
    n = len(tr)
    z = logit(p)
    ones = np.ones(n)
    if kind == "platt":
        th = fit_logit(np.column_stack([ones, z]), y, [0.0, 1.0], [1e-6 * n, 1e-6 * n])
        return {"kind": "lin", "b0": float(th[0]), "b1": float(th[1])}
    if kind == "platt_quad":
        th = fit_logit(np.column_stack([ones, z, z * z]), y, [0.0, 1.0, 0.0],
                       [1e-5 * n, 1e-5 * n, 1e-5 * n])
        return {"kind": "quad", "b0": float(th[0]), "b1": float(th[1]), "b2": float(th[2])}
    if kind == "ridge_id":
        lam = float(spec["lam"]) * n / 1000.0
        th = fit_logit(np.column_stack([ones, z]), y, [0.0, 0.0], [lam, lam], offset=z)
        return {"kind": "lin", "b0": float(th[0]), "b1": float(1.0 + th[1])}
    if kind == "beta":
        f1 = np.log(p); f2 = -np.log(1.0 - p)
        th = fit_logit(np.column_stack([ones, f1, f2]), y, [0.0, 0.0, 0.0],
                       [1e-6 * n, 1e-6 * n, 1e-6 * n])
        return {"kind": "beta", "c": float(th[0]), "a": float(th[1]), "b": float(th[2])}
    if kind == "temp_mle":
        b = 1.0
        lam = 1e-6 * n
        for _ in range(80):
            q = sigmoid(b * z)
            g = float(np.sum((y - q) * z)) - lam * (b - 1.0)
            h = float(np.sum(q * (1.0 - q) * z * z)) + lam + 1e-9
            step = g / h
            b += step
            if abs(step) < 1e-9:
                break
        return {"kind": "lin", "b0": 0.0, "b1": float(b)}
    if kind == "iso":
        xs, ys = fit_iso(p, y)
        return {"kind": "iso", "xs": xs, "ys": ys}
    if kind == "iso_blend":
        xs, ys = fit_iso(p, y)
        return {"kind": "iso_blend", "xs": xs, "ys": ys, "w": float(spec.get("w", 0.5))}
    if kind == "hist_bin_10":
        return fit_hist_bin(p, y, 10, 2.0)
    if kind == "linear_ols":
        if np.std(p) < 1e-12:
            return {"kind": "ols", "a0": float(y.mean()), "a1": 0.0}
        c = np.polyfit(p, y, 1)
        return {"kind": "ols", "a0": float(c[1]), "a1": float(c[0])}
    if kind == "recency_platt":
        w = recency_weights(tr["date"].values, float(spec["hl"]))
        n_eff = max(1.0, float(w.sum()))
        th = fit_logit(np.column_stack([ones, z]), y, [0.0, 1.0],
                       [1e-6 * n_eff, 1e-6 * n_eff], w=w)
        return {"kind": "lin", "b0": float(th[0]), "b1": float(th[1])}
    if kind == "per_group":
        col = spec["col"]; child = spec["child"]
        pooled = fit_params(child, tr)
        maps = {}
        vals = tr[col].astype(str).values
        for gval in pd.unique(vals):
            sub = tr[vals == gval]
            if len(sub) >= int(spec.get("min_n", 40)):
                mpg = fit_params(child, sub)
            else:
                mpg = None
            maps[str(gval)] = mpg
        return {"kind": "per_group", "col": col, "maps": maps, "pooled": pooled}
    raise ValueError(kind)


def apply_params(mp, p):
    if mp is None:
        return np.full(len(p), np.nan)
    kind = mp["kind"]
    p = clip_p(p)
    if kind == "lin":
        q = sigmoid(mp["b0"] + mp["b1"] * logit(p))
    elif kind == "quad":
        z = logit(p)
        q = sigmoid(mp["b0"] + mp["b1"] * z + mp["b2"] * z * z)
    elif kind == "beta":
        q = sigmoid(mp["c"] + mp["a"] * np.log(p) + mp["b"] * (-np.log(1.0 - p)))
    elif kind == "iso":
        q = np.interp(p, np.asarray(mp["xs"]), np.asarray(mp["ys"]))
    elif kind == "iso_blend":
        iso = np.interp(p, np.asarray(mp["xs"]), np.asarray(mp["ys"]))
        q = (1.0 - mp["w"]) * p + mp["w"] * iso
    elif kind == "hist_bin":
        edges = np.asarray(mp["edges"]); vals = np.asarray(mp["vals"])
        b = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(vals) - 1)
        q = vals[b]
    elif kind == "ols":
        q = mp["a0"] + mp["a1"] * p
    elif kind in ("shrink_base", "shrink_half"):
        q = (1.0 - mp["alpha"]) * p + mp["alpha"] * mp["base"]
    else:
        raise ValueError(kind)
    return np.clip(q, PRED_EPS, 1.0 - PRED_EPS)


def is_fixed(spec):
    return spec["kind"] in ("blend_price", "shrink_half")


def apply_spec(mp, spec, df):
    if mp is None:
        return np.full(len(df), np.nan)
    if mp["kind"] == "blend_price":
        p = clip_p(df["p"].values); pr = clip_p(df["price"].values)
        return np.clip((1.0 - mp["alpha"]) * p + mp["alpha"] * pr, PRED_EPS, 1.0 - PRED_EPS)
    if mp["kind"] == "per_group":
        col = mp["col"]
        vals = df[col].astype(str).values
        out = np.full(len(df), np.nan)
        pooled = apply_params(mp["pooled"], df["p"].values)
        for gval in pd.unique(vals):
            m = vals == gval
            mpg = mp["maps"].get(str(gval))
            out[m] = pooled[m] if mpg is None else apply_params(mpg, df["p"].values[m])
        return out
    return apply_params(mp, df["p"].values)


# ------------------------------------------------------------------ stats
def bh_qvalues(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    idx = np.where(ok)[0]
    ps = p[idx]; m = len(ps)
    order = np.argsort(ps)
    ranked = ps[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.clip(ranked, 0, 1)
    q[idx] = out
    return q


def cluster_p(delta, clusters):
    delta = np.asarray(delta, float)
    cl = pd.Series(np.asarray(clusters)).astype(str).values
    if len(delta) == 0 or len(np.unique(cl)) < 2:
        return float("nan")
    g = pd.DataFrame({"d": delta, "c": cl}).groupby("c")["d"].agg(["sum", "size"])
    m = len(g); n = int(g["size"].sum())
    mean = float(delta.mean())
    var = (m / (m - 1.0)) * float(((g["sum"] - g["size"] * mean) ** 2).sum()) / (n * n)
    if abs(mean) < 1e-8:
        return 1.0
    if var <= 1e-18:
        return 0.0 if mean > 0 else 1.0
    return float(norm_sf(mean / math.sqrt(var)))


def cons_p(delta, df):
    vals = []
    if df["game"].nunique() >= 2:
        vals.append(cluster_p(delta, df["game"].values))
    if df["date"].nunique() >= 2:
        vals.append(cluster_p(delta, df["date"].values))
    vals = [v for v in vals if np.isfinite(v)]
    if not vals or df["game"].nunique() < 2 or df["date"].nunique() < 2:
        return 1.0
    return float(max(vals))


def fold_stability(pred, raw, df, unit_col):
    y = df["y"].values.astype(float)
    pv = np.clip(pred, PRED_EPS, 1 - PRED_EPS)
    pr = np.clip(raw, PRED_EPS, 1 - PRED_EPS)
    d_raw = (pr - y) ** 2 - (pv - y) ** 2
    unit = df[unit_col].astype(str).values
    pos = valid = 0; fdp = []
    for u in pd.unique(unit):
        m = unit == u
        fdp.append(float(d_raw[m].mean()))
        if m.sum() >= 20:
            valid += 1; pos += int(d_raw[m].mean() > 0)
    dates = df["date"].astype(str).values
    pos10 = val10 = 0
    for u in pd.unique(dates):
        m = dates == u
        if m.sum() >= 10:
            val10 += 1; pos10 += int(d_raw[m].mean() > 0)
    mean_pos = bool(d_raw.mean() > 0)
    return {
        "folds_pos_raw": int(pos), "folds_valid_raw": int(valid),
        "fold_d_raw": ";".join(f"{v:+.6f}" for v in fdp),
        "fold_stable_raw": bool(valid >= 2 and pos == valid and mean_pos),
        "unit_pos_n10": int(pos10), "unit_valid_n10": int(val10),
        "unit_pos_frac_n10": float(pos10 / val10) if val10 else float("nan"),
    }


def evaluate(df, pred, raw, price, unit_col):
    y = df["y"].values.astype(float)
    pv = np.clip(np.asarray(pred, float), PRED_EPS, 1 - PRED_EPS)
    pr = np.clip(np.asarray(raw, float), PRED_EPS, 1 - PRED_EPS)
    pp = np.clip(np.asarray(price, float), PRED_EPS, 1 - PRED_EPS)
    d_raw = (pr - y) ** 2 - (pv - y) ** 2
    d_price = (pp - y) ** 2 - (pv - y) ** 2
    out = {
        "n_eval": int(len(df)), "games": int(df["game"].nunique()),
        "dates": int(df["date"].nunique()), "hit": float(y.mean()),
        "raw_mean": float(pr.mean()), "price_mean": float(pp.mean()), "pred_mean": float(pv.mean()),
        "brier_raw": brier(pr, y), "brier_price": brier(pp, y), "brier_var": brier(pv, y),
        "ll_raw": logloss(y, pr), "ll_price": logloss(y, pp), "ll_var": logloss(y, pv),
        "d_brier_vs_raw": float(d_raw.mean()), "d_brier_vs_price": float(d_price.mean()),
        "d_ll_vs_raw": logloss(y, pr) - logloss(y, pv),
        "d_ll_vs_price": logloss(y, pp) - logloss(y, pv),
        "p_cons_raw": cons_p(d_raw, df), "p_cons_price": cons_p(d_price, df),
        "ece_raw": ece(pr, y), "ece_pred": ece(pv, y),
    }
    out.update(fold_stability(pv, pr, df, unit_col))
    return out


# ------------------------------------------------------------------ specs
LAMS = [0.5, 2, 10, 50]


def specs_kalshi():
    S = [
        ("platt", {"kind": "platt"}),
        ("platt_quad", {"kind": "platt_quad"}),
    ]
    S += [(f"ridge_id_{l:g}", {"kind": "ridge_id", "lam": l}) for l in LAMS]
    S += [
        ("beta", {"kind": "beta"}),
        ("temp_mle", {"kind": "temp_mle"}),
        ("iso", {"kind": "iso"}),
        ("iso_blend_0.5", {"kind": "iso_blend", "w": 0.5}),
        ("hist_bin_10", {"kind": "hist_bin_10"}),
        ("linear_ols", {"kind": "linear_ols"}),
    ]
    S += [(f"shrink_base_{a:g}", {"kind": "shrink_base", "alpha": a}) for a in [0.05, 0.10, 0.25]]
    S += [(f"shrink_half_{a:g}", {"kind": "shrink_half", "alpha": a}) for a in [0.10, 0.25]]
    S += [(f"recency_platt_hl{h}", {"kind": "recency_platt", "hl": h}) for h in [14, 28]]
    S += [
        ("per_market_platt", {"kind": "per_group", "col": "stat_family", "child": {"kind": "platt"}, "min_n": 40}),
        ("per_market_beta", {"kind": "per_group", "col": "stat_family", "child": {"kind": "beta"}, "min_n": 40}),
        ("per_market_ridge10", {"kind": "per_group", "col": "stat_family", "child": {"kind": "ridge_id", "lam": 10}, "min_n": 40}),
        ("per_market_shrink10", {"kind": "per_group", "col": "stat_family", "child": {"kind": "shrink_base", "alpha": 0.10}, "min_n": 40}),
        ("per_side_platt", {"kind": "per_group", "col": "side", "child": {"kind": "platt"}, "min_n": 40}),
        ("per_side_shrink10", {"kind": "per_group", "col": "side", "child": {"kind": "shrink_base", "alpha": 0.10}, "min_n": 40}),
        ("per_quote_platt", {"kind": "per_group", "col": "quote_grp", "child": {"kind": "platt"}, "min_n": 40}),
        ("per_market_side_platt", {"kind": "per_group", "col": "market_side", "child": {"kind": "platt"}, "min_n": 40}),
    ]
    return S


def specs_hist(ml=False):
    S = [
        ("platt", {"kind": "platt"}),
        ("platt_quad", {"kind": "platt_quad"}),
    ]
    S += [(f"ridge_id_{l:g}", {"kind": "ridge_id", "lam": l}) for l in LAMS]
    S += [
        ("beta", {"kind": "beta"}),
        ("temp_mle", {"kind": "temp_mle"}),
        ("iso", {"kind": "iso"}),
        ("iso_blend_0.5", {"kind": "iso_blend", "w": 0.5}),
        ("hist_bin_10", {"kind": "hist_bin_10"}),
        ("linear_ols", {"kind": "linear_ols"}),
    ]
    S += [(f"shrink_base_{a:g}", {"kind": "shrink_base", "alpha": a}) for a in [0.05, 0.10, 0.25]]
    S += [(f"shrink_half_{a:g}", {"kind": "shrink_half", "alpha": a}) for a in [0.10, 0.25]]
    S += [(f"recency_platt_hl{h}", {"kind": "recency_platt", "hl": h}) for h in [14, 28]]
    if ml:
        S += [
            ("per_ranked_platt", {"kind": "per_group", "col": "fav_ranked", "child": {"kind": "platt"}, "min_n": 40}),
            ("per_favfbs_platt", {"kind": "per_group", "col": "fav_fbs", "child": {"kind": "platt"}, "min_n": 40}),
        ]
    return S


def specs_model(model=True):
    S = [
        ("platt", {"kind": "platt"}),
        ("ridge_id_2", {"kind": "ridge_id", "lam": 2}),
        ("ridge_id_10", {"kind": "ridge_id", "lam": 10}),
        ("ridge_id_50", {"kind": "ridge_id", "lam": 50}),
        ("beta", {"kind": "beta"}),
        ("temp_mle", {"kind": "temp_mle"}),
        ("iso", {"kind": "iso"}),
        ("hist_bin_10", {"kind": "hist_bin_10"}),
        ("linear_ols", {"kind": "linear_ols"}),
        ("shrink_base_0.10", {"kind": "shrink_base", "alpha": 0.10}),
        ("shrink_half_0.10", {"kind": "shrink_half", "alpha": 0.10}),
    ]
    if model:
        S += [(f"blend_price_{a:g}", {"kind": "blend_price", "alpha": a}) for a in [0.25, 0.50, 0.75]]
    return S


# ------------------------------------------------------------------ OOS engine
def build_folds(df, scheme):
    idx = np.arange(len(df))
    if scheme == "lodo":
        vals = df["date"].astype(str).values
        return [(idx[vals != u], idx[vals == u], u) for u in sorted(pd.unique(vals))]
    if scheme == "logo":
        vals = df["game"].astype(str).values
        return [(idx[vals != u], idx[vals == u], u) for u in sorted(pd.unique(vals))]
    raise ValueError(scheme)


def oos_predictions(df, specs, scheme):
    preds, masks = {}, {}
    folds = build_folds(df, scheme)
    for sid, spec in specs:
        pv = np.full(len(df), np.nan)
        if is_fixed(spec):
            mp = fit_params(spec, df)
            pv[:] = apply_spec(mp, spec, df)
        else:
            for tr, ev, _ in folds:
                if len(tr) < 15 or len(ev) == 0:
                    continue
                mp = fit_params(spec, df.iloc[tr])
                if mp is None:
                    continue
                pv[ev] = apply_spec(mp, spec, df.iloc[ev])
        preds[sid] = pv
        masks[sid] = np.isfinite(pv)
    return preds, masks


def run_universe(df, base_col, secondary_col, specs, family, scheme, slices,
                 unit_col="fold", val_df=None):
    d = df.copy()
    d["p"] = d[base_col].astype(float)
    d["price"] = d[secondary_col].astype(float)
    pv_all, masks = oos_predictions(d, specs, scheme)
    rows, refs = [], []
    for sname, sm in slices.items():
        if sm.sum() == 0:
            continue
        sub0 = d.loc[sm].reset_index(drop=True)
        y0 = sub0["y"].values.astype(float)
        refs.append({
            "family": family, "scheme": scheme, "slice": sname, "n": int(len(sub0)),
            "games": int(sub0["game"].nunique()), "dates": int(sub0["date"].nunique()),
            "hit": float(y0.mean()), "raw_mean": float(sub0["p"].mean()),
            "price_mean": float(sub0["price"].mean()),
            "brier_raw": brier(sub0["p"].values, y0),
            "brier_price": brier(sub0["price"].values, y0),
            "ll_raw": logloss(y0, sub0["p"].values),
            "ll_price": logloss(y0, sub0["price"].values),
            "ece_raw": ece(sub0["p"].values, y0),
            "ece_price": ece(sub0["price"].values, y0),
        })
        for sid, spec in specs:
            m = sm & masks.get(sid, np.isfinite(pv_all[sid]))
            if m.sum() == 0:
                continue
            sub = d.loc[m].reset_index(drop=True)
            rec = {"family": family, "scheme": scheme, "slice": sname, "variant_id": sid,
                   "base_col": base_col, "secondary_col": secondary_col, "spec": json.dumps(spec)}
            rec.update(evaluate(sub, pv_all[sid][m], sub["p"].values, sub["price"].values, unit_col))
            rows.append(rec)
    led = pd.DataFrame(rows)
    if len(led) and val_df is not None:
        val = val_df.copy()
        val["p"] = val[base_col].astype(float)
        val["price"] = val[secondary_col].astype(float)
        for sname, sm in slices.items():
            if sname not in led["slice"].unique():
                continue
            sval = val.loc[sm].reset_index(drop=True) if len(sm) == len(val) else None
            if sval is None or len(sval) == 0:
                continue
            for sid, spec in specs:
                mp = fit_params(spec, d)
                if mp is None:
                    continue
                qv = apply_spec(mp, spec, sval)
                yv = sval["y"].values.astype(float)
                d_raw = (np.clip(sval["p"].values, PRED_EPS, 1 - PRED_EPS) - yv) ** 2 - (np.clip(qv, PRED_EPS, 1 - PRED_EPS) - yv) ** 2
                mask_led = (led["variant_id"] == sid) & (led["slice"] == sname)
                if not mask_led.any():
                    continue
                rec = {
                    "val_n": int(len(sval)), "val_games": int(sval["game"].nunique()),
                    "val_hit": float(yv.mean()), "val_pred_mean": float(np.clip(qv, PRED_EPS, 1 - PRED_EPS).mean()),
                    "val_brier_raw": brier(sval["p"].values, yv), "val_brier_var": brier(qv, yv),
                    "val_ll_raw": logloss(yv, sval["p"].values), "val_ll_var": logloss(yv, qv),
                    "val_d_brier_raw": float(d_raw.mean()),
                    "val_d_ll_raw": logloss(yv, sval["p"].values) - logloss(yv, qv),
                    "val_d_brier_price": brier(sval["price"].values, yv) - brier(qv, yv),
                    "val_p_cons_raw": cons_p(d_raw, sval),
                }
                for k, v in rec.items():
                    led.loc[mask_led, k] = v
    return led, refs, d


def bh_family(led):
    led = led.copy()
    led["bh_q_raw_fam"] = np.nan; led["bh_q_price_fam"] = np.nan
    led["bonf05_raw_fam"] = False; led["bonf05_price_fam"] = False
    for fam, idx in led.groupby("family").groups.items():
        p = led.loc[idx, "p_cons_raw"].values
        pp = led.loc[idx, "p_cons_price"].values
        led.loc[idx, "bh_q_raw_fam"] = bh_qvalues(p)
        led.loc[idx, "bh_q_price_fam"] = bh_qvalues(pp)
        m = len(idx)
        led.loc[idx, "bonf05_raw_fam"] = p <= 0.05 / m
        led.loc[idx, "bonf05_price_fam"] = pp <= 0.05 / m
    led["bh_q_raw_global"] = bh_qvalues(led["p_cons_raw"].values)
    led["bh_q_price_global"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_raw_global"] = led["p_cons_raw"] <= 0.05 / V
    led["bonf05_price_global"] = led["p_cons_price"] <= 0.05 / V
    return led


def mark_candidates(led):
    fc = []
    for _, r in led.iterrows():
        fam = r["family"]
        stable = bool(r.get("fold_stable_raw", False))
        upos = (np.isnan(r.get("unit_pos_frac_n10", np.nan)) or r.get("unit_valid_n10", 0) == 0
                or r.get("unit_pos_frac_n10", 0) >= 0.60)
        base_ok = (r.get("bh_q_raw_fam", 1) <= 0.10 and r.get("d_brier_vs_raw", -1) > 1e-5
                   and r.get("d_ll_vs_raw", -1) >= -1e-6 and stable and upos)
        if fam in ("C_ask", "C_mid"):
            cand = base_ok
            verdict = "INCONCLUSIVE (discovery only; no 2026 holdout rows)" if cand else "NOT CONFIRMED"
        elif fam.startswith("H_"):
            val_ok = (r.get("val_d_brier_raw", -1) > 0 and r.get("val_d_ll_raw", -1) >= -1e-6
                      and r.get("val_n", 0) >= 100)
            cand = base_ok and val_ok
            if cand:
                verdict = "INCONCLUSIVE (no 2026 holdout; 2024 temporal validation only)"
            elif base_ok and not val_ok:
                verdict = "NOT CONFIRMED (fails 2024 temporal validation)"
            else:
                verdict = "NOT CONFIRMED"
        elif fam == "A_model":
            cand = (base_ok and r.get("bh_q_price_fam", 1) <= 0.10
                    and r.get("d_brier_vs_price", -1) > 1e-5 and r.get("d_ll_vs_price", -1) >= -1e-6)
            verdict = "INCONCLUSIVE (discovery only; score frozen on 1-game holdout)" if cand else "NOT CONFIRMED"
        else:  # A_price
            cand = base_ok
            verdict = "INCONCLUSIVE (discovery only; score frozen on 1-game holdout)" if cand else "NOT CONFIRMED"
        fc.append((bool(cand), verdict))
    led["disc_candidate"] = [x[0] for x in fc]
    led["verdict"] = [x[1] for x in fc]
    return led


def fit_frozen(df, base_col, specs, key_prefix):
    d = df.copy(); d["p"] = d[base_col].astype(float)
    out = {}
    for sid, spec in specs:
        mp = fit_params(spec, d)
        out[f"{key_prefix}::{sid}"] = {"spec": spec, "params": mp}
    return out


# ------------------------------------------------------------------ discovery
def discovery_phase():
    refs = []
    leds = []
    frozen = {}
    diag = {}

    # ---- Kalshi 85-95: ask and mid
    k = pd.read_csv(find_file("kalshi_ncaaf.csv"))
    k["market_side"] = k["stat_family"].astype(str) + "|" + k["side"].astype(str)
    k["fold"] = k["fold"].astype(int)
    slices_k = {
        "all": np.ones(len(k), bool),
        "narrow60m": (k["narrow60m"].values == 1),
        "side_no": (k["side"].astype(str).values == "no"),
    }
    ks = specs_kalshi()
    for base_col, secondary, fam in [("ask", "mid", "C_ask"), ("mid", "ask", "C_mid")]:
        led, rf, d = run_universe(k, base_col, secondary, ks, fam, "lodo", slices_k, unit_col="fold")
        leds.append(led); refs += rf
        frozen.update(fit_frozen(k, base_col, ks, fam))
    diag["kalshi"] = {
        "n": int(len(k)), "dates": int(k.date.nunique()), "games": int(k.game.nunique()),
        "hit": float(k.y.mean()), "ask_mean": float(k.ask.mean()), "mid_mean": float(k.mid.mean()),
        "brier_ask": brier(k.ask, k.y), "brier_mid": brier(k.mid, k.y),
        "ll_ask": logloss(k.y, k.ask), "ll_mid": logloss(k.y, k.mid),
        "ece_ask": ece(k.ask, k.y), "ece_mid": ece(k.mid, k.y),
    }

    # ---- Historical NCAAF closing lines (pregame-only)
    for name, fam, ml in [("hist_ml.csv", "H_ml", True), ("hist_spread.csv", "H_spread", False),
                          ("hist_total.csv", "H_total", False)]:
        h = pd.read_csv(find_file(name))
        h["game"] = h["game_id"].astype(str)
        disc = h[h["season"] == 2023].reset_index(drop=True)
        val = h[h["season"] == 2024].reset_index(drop=True)
        disc["fold5"] = disc["fold5"].astype(int)
        val["fold5"] = val["fold5"].astype(int)
        slices = {"all": np.ones(len(disc), bool)}
        slices_val = {"all": np.ones(len(val), bool)}
        if ml:
            slices["band80_95"] = ((disc["p"].values >= 0.80) & (disc["p"].values <= 0.95))
            slices_val["band80_95"] = ((val["p"].values >= 0.80) & (val["p"].values <= 0.95))
            slices["band85_95"] = ((disc["p"].values >= 0.85) & (disc["p"].values <= 0.95))
            slices_val["band85_95"] = ((val["p"].values >= 0.85) & (val["p"].values <= 0.95))
        hs = specs_hist(ml=ml)
        # run discovery, then temporal validation manually (slice masks differ between 2023 and 2024)
        led, rf, d = run_universe(disc, "p", "price_vig", hs, fam, "lodo", slices, unit_col="fold5")
        # temporal validation: fit on 2023, apply 2024
        vrows = []
        for sname in slices:
            # recompute validation mask on val using same definition
            if sname == "all":
                sm = np.ones(len(val), bool)
            else:
                lo = 0.80 if sname == "band80_95" else 0.85
                sm = (val["p"].values >= lo) & (val["p"].values <= 0.95)
            if sm.sum() == 0:
                continue
            sval = val.loc[sm].reset_index(drop=True)
            yv = sval["y"].values.astype(float)
            for sid, spec in hs:
                mp = fit_params(spec, disc)
                if mp is None:
                    continue
                qv = apply_spec(mp, spec, sval)
                d_raw = (np.clip(sval["p"].values, PRED_EPS, 1 - PRED_EPS) - yv) ** 2 - (np.clip(qv, PRED_EPS, 1 - PRED_EPS) - yv) ** 2
                vrows.append({
                    "family": fam, "slice": sname, "variant_id": sid,
                    "val_n": int(len(sval)), "val_games": int(sval["game"].nunique()),
                    "val_hit": float(yv.mean()), "val_pred_mean": float(np.clip(qv, PRED_EPS, 1 - PRED_EPS).mean()),
                    "val_brier_raw": brier(sval["p"].values, yv), "val_brier_var": brier(qv, yv),
                    "val_ll_raw": logloss(yv, sval["p"].values), "val_ll_var": logloss(yv, qv),
                    "val_d_brier_raw": float(d_raw.mean()),
                    "val_d_ll_raw": logloss(yv, sval["p"].values) - logloss(yv, qv),
                    "val_d_brier_price": brier(sval["price_vig"].values, yv) - brier(qv, yv),
                    "val_p_cons_raw": cons_p(d_raw, sval),
                })
        vled = pd.DataFrame(vrows)
        if len(vled):
            led = led.merge(vled, on=["family", "slice", "variant_id"], how="left")
        leds.append(led); refs += rf
        diag[fam] = {
            "disc_n": int(len(disc)), "disc_games": int(disc.game.nunique()),
            "disc_hit": float(disc.y.mean()), "disc_fair_mean": float(disc.p.mean()),
            "disc_vig_mean": float(disc.price_vig.mean()),
            "disc_brier_fair": brier(disc.p, disc.y), "disc_brier_vig": brier(disc.price_vig, disc.y),
            "disc_ece_fair": ece(disc.p, disc.y), "disc_ece_vig": ece(disc.price_vig, disc.y),
            "val_n": int(len(val)), "val_games": int(val.game.nunique()),
            "val_hit": float(val.y.mean()), "val_fair_mean": float(val.p.mean()),
            "val_vig_mean": float(val.price_vig.mean()),
            "val_brier_fair": brier(val.p, val.y), "val_brier_vig": brier(val.price_vig, val.y),
            "val_ece_fair": ece(val.p, val.y), "val_ece_vig": ece(val.price_vig, val.y),
        }
        # validation reference rows (for report)
        for sname in slices:
            if sname == "all":
                sm = np.ones(len(val), bool)
            else:
                lo = 0.80 if sname == "band80_95" else 0.85
                sm = (val["p"].values >= lo) & (val["p"].values <= 0.95)
            sval = val.loc[sm].reset_index(drop=True)
            yv = sval["y"].values.astype(float)
            refs.append({
                "family": fam, "scheme": "temporal_2024", "slice": sname,
                "n": int(len(sval)), "games": int(sval["game"].nunique()),
                "dates": int(sval["date"].nunique()), "hit": float(yv.mean()),
                "raw_mean": float(sval["p"].mean()), "price_mean": float(sval["price_vig"].mean()),
                "brier_raw": brier(sval["p"], yv), "brier_price": brier(sval["price_vig"], yv),
                "ll_raw": logloss(yv, sval["p"]), "ll_price": logloss(yv, sval["price_vig"]),
                "ece_raw": ece(sval["p"], yv), "ece_price": ece(sval["price_vig"], yv),
            })

    # ---- Model universe (tiny; LOGO cross-fitting)
    m = pd.read_csv(find_file("model_ncaaf_discovery.csv"))
    m["fold"] = m["date"].astype(str)
    slices_m = {"all": np.ones(len(m), bool),
                "band80_95": ((m["model_p"].values >= 0.80) & (m["model_p"].values <= 0.95))}
    ms_model = specs_model(model=True)
    led, rf, d = run_universe(m, "model_p", "price", ms_model, "A_model", "logo", slices_m, unit_col="fold")
    leds.append(led); refs += rf
    frozen.update(fit_frozen(m, "model_p", ms_model, "A_model"))
    ms_price = specs_model(model=False)
    ledp, rfp, dp = run_universe(m, "price", "model_p", ms_price, "A_price", "logo", slices_m, unit_col="fold")
    leds.append(ledp); refs += rfp
    frozen.update(fit_frozen(m, "price", ms_price, "A_price"))
    diag["A_model"] = {
        "n": int(len(m)), "dates": int(m.date.nunique()), "games": int(m.game.nunique()),
        "hit": float(m.y.mean()), "model_mean": float(m.model_p.mean()), "price_mean": float(m.price.mean()),
        "corr_model_price": float(np.corrcoef(m.model_p, m.price)[0, 1]),
        "mean_model_minus_price": float((m.model_p - m.price).mean()),
        "brier_model": brier(m.model_p, m.y), "brier_price": brier(m.price, m.y),
        "ll_model": logloss(m.y, m.model_p), "ll_price": logloss(m.y, m.price),
        "ece_model": ece(m.model_p, m.y),
        "band80_95_n": int(slices_m["band80_95"].sum()),
    }

    led = pd.concat(leds, ignore_index=True)
    led = bh_family(led)
    led = mark_candidates(led)
    led.to_csv(OUT / "variant_ledger.csv", index=False)
    pd.DataFrame(refs).to_csv(OUT / "references.csv", index=False)
    (OUT / "frozen_maps.json").write_text(json.dumps(frozen, indent=1, default=float))
    (OUT / "discovery_summary.json").write_text(json.dumps({
        "diag": diag,
        "tests": int(len(led)),
        "fitted_variants": int(led.groupby(["family", "variant_id"]).ngroups),
        "candidates": int(led["disc_candidate"].sum()),
        "candidate_rows": led.loc[led["disc_candidate"], ["family", "slice", "variant_id", "n_eval",
             "d_brier_vs_raw", "d_brier_vs_price", "bh_q_raw_fam", "bh_q_raw_global", "fold_stable_raw",
             "unit_pos_frac_n10", "verdict"]].to_dict("records"),
    }, indent=1, default=float))

    # ---- red-team: live-odds contamination in prior historical closing-line baseline
    rt = []
    for name, tag in [("hist_ml.csv", "pregame_only"), ("hist_ml_liveinj.csv", "prior_includes_live")]:
        h = pd.read_csv(find_file(name))
        for scope, sub in [("all", h), ("2023", h[h.season == 2023]), ("2024", h[h.season == 2024]),
                           ("band80_95", h[(h.p >= 0.80) & (h.p <= 0.95)]),
                           ("fair_ge_095", h[h.p >= 0.95]), ("fair_ge_097", h[h.p >= 0.97])]:
            if len(sub) == 0:
                continue
            rt.append({
                "dataset": tag, "scope": scope, "n": int(len(sub)),
                "hit": float(sub.y.mean()), "fair_mean": float(sub.p.mean()),
                "vig_mean": float(sub.price_vig.mean()),
                "brier_fair": brier(sub.p, sub.y), "brier_vig": brier(sub.price_vig, sub.y),
                "edge_vs_fair": float(sub.y.mean() - sub.p.mean()),
                "edge_vs_vig": float(sub.y.mean() - sub.price_vig.mean()),
            })
    pd.DataFrame(rt).to_csv(OUT / "redteam_live_contamination.csv", index=False)
    print("DISCOVERY_DONE", json.dumps({
        "tests": int(len(led)), "fitted_variants": int(led.groupby(["family", "variant_id"]).ngroups),
        "candidates": int(led["disc_candidate"].sum()),
        "by_family": led.groupby("family").size().to_dict(),
    }, default=float))


# ------------------------------------------------------------------ holdout
def holdout_phase():
    frozen = json.loads((OUT / "frozen_maps.json").read_text())
    h = pd.read_csv(find_file("holdout_model.csv"))
    rows = []
    y = h["y"].values.astype(float)
    h["game"] = h["game"].astype(str); h["date"] = h["date"].astype(str)
    for prefix, base_col, secondary in [("A_model", "model_p", "price"),
                                         ("A_price", "price", "model_p"),
                                         ("C_ask", "price", "model_p"),
                                         ("C_mid", "price", "model_p")]:
        hd = h.copy(); hd["p"] = hd[base_col].astype(float); hd["price"] = hd[secondary].astype(float)
        if "mtype" in hd.columns:
            hd["stat_family"] = hd["mtype"].map({"Moneyline": "ML", "Spread": "Spread",
                                                  "Total": "Total", "TeamTotal": "Total"}).fillna("unknown")
        if "side" in hd.columns:
            hd["market_side"] = hd["stat_family"].astype(str) + "|" + hd["side"].astype(str)
        if "quote_grp" not in hd.columns:
            hd["quote_grp"] = "unknown"
        for key, item in frozen.items():
            if not key.startswith(prefix + "::"):
                continue
            sid = key.split("::", 1)[1]
            spec = item["spec"]; mp = item["params"]
            if mp is None:
                continue
            if base_col == "price" and prefix.startswith("C_"):
                # C maps expect column named p = ask/mid; holdout has only fill price
                pass
            q = apply_spec(mp, spec, hd)
            if not np.all(np.isfinite(q)):
                continue
            rec = {"family": prefix, "holdout_base": base_col, "variant_id": sid,
                   "n": int(len(hd)), "games": int(hd["game"].nunique()),
                   "hit": float(y.mean()), "raw_mean": float(hd["p"].mean()),
                   "price_mean": float(hd["price"].mean()), "pred_mean": float(q.mean()),
                   "brier_raw": brier(hd["p"], y), "brier_var": brier(q, y),
                   "brier_price": brier(hd["price"], y),
                   "d_brier_vs_raw": brier(hd["p"], y) - brier(q, y),
                   "d_ll_vs_raw": logloss(y, hd["p"]) - logloss(y, q),
                   "d_brier_vs_price": brier(hd["price"], y) - brier(q, y),
                   "d_ll_vs_price": logloss(y, hd["price"]) - logloss(y, q)}
            rows.append(rec)
    led = pd.DataFrame(rows)
    led.to_csv(OUT / "holdout_ledger.csv", index=False)
    summary = {
        "holdout_rows": int(len(h)), "holdout_games": int(h.game.nunique()),
        "holdout_dates": sorted(h.date.unique().tolist()),
        "holdout_hit": float(y.mean()),
        "holdout_model_mean": float(h.model_p.mean()), "holdout_price_mean": float(h.price.mean()),
        "holdout_brier_model": brier(h.model_p, y), "holdout_brier_price": brier(h.price, y),
        "holdout_ll_model": logloss(y, h.model_p), "holdout_ll_price": logloss(y, h.price),
        "frozen_ledger_rows": int(len(led)),
    }
    (OUT / "holdout_summary.json").write_text(json.dumps(summary, indent=1, default=float))
    print("HOLDOUT_DONE", json.dumps(summary, default=float))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["discovery", "holdout"], required=True)
    args = ap.parse_args()
    if args.phase == "discovery":
        discovery_phase()
    else:
        holdout_phase()
