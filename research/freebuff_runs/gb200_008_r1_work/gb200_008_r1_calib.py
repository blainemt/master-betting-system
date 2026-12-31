#!/usr/bin/env python3
"""
GB200-008 REFILL PASS 1 — NBA calibration upgrades (H_calibration).
Research only. Reads derived extract real_distinct_legs.parquet (read-only).
NEW variants not tested in the prior GB200-008 pass:
  - temperature scaling (1-param)
  - polynomial (degree 2) and 3-knot linear-spline logistic in logit(model_p)
  - model+price stacking (logistic on [logit(model_p), logit(price)])
  - learned convex blend weight (Brier and log-loss objectives)
  - per-price-band grouped recalibration (isotonic, Platt, shrink_base)
  - recency-window fits (last 7/14/21 days) for Platt/beta/isotonic/temperature
  - exponential time-decay weighted Platt/beta (half-life 7/14 days)
Discovery = is_holdout==0, expanding walk-forward OOS on folds F2-F4.
Holdout = is_holdout==1, scored once with maps fitted on all discovery rows.
"""
import json
import math
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import norm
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


# ---------------------------------------------------------------- base maps (prior methods)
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
    if method == "temp_only":
        z = logit(p)

        def obj(T):
            return logloss(y, sigmoid(z / T))

        res = minimize_scalar(obj, bounds=(0.2, 5.0), method="bounded")
        return {"method": "temp_only", "T": float(res.x)}
    if method == "poly_logit2":
        z = logit(p)
        X = np.c_[z, z * z]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        lr.fit(X, y, sample_weight=sw)
        return {"method": "poly_logit2", "coef": [float(c) for c in lr.coef_[0]],
                "intercept": float(lr.intercept_[0])}
    if method == "spline_logit3":
        z = logit(p)
        knots = [float(np.quantile(z, q)) for q in (0.25, 0.5, 0.75)]
        X = np.column_stack([z] + [np.maximum(0.0, z - k) for k in knots])
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
        lr.fit(X, y, sample_weight=sw)
        return {"method": "spline_logit3", "knots": knots,
                "coef": [float(c) for c in lr.coef_[0]], "intercept": float(lr.intercept_[0])}
    if method.startswith("shrink_base_"):
        w = float(method.split("shrink_base_")[1])
        base = float(np.average(y, weights=sw)) if sw is not None else float(y.mean())
        return {"method": "shrink_base", "w": w, "base": base}
    raise ValueError(method)


def apply_map(mp, p, price=None):
    p = np.asarray(p, dtype=float)
    pc = clip_p(p)
    m = mp["method"]
    if m == "isotonic":
        x = np.asarray(mp["x"], dtype=float)
        yv = np.asarray(mp["yvals"], dtype=float)
        return np.clip(np.interp(pc, x, yv), 0.001, 0.999)
    if m == "platt":
        return np.clip(sigmoid(mp["coef"][0] * logit(pc) + mp["intercept"]), 0.001, 0.999)
    if m == "beta":
        z = mp["coef"][0] * np.log(pc) + mp["coef"][1] * (-np.log(1.0 - pc)) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "temp_only":
        return np.clip(sigmoid(logit(pc) / mp["T"]), 0.001, 0.999)
    if m == "poly_logit2":
        z = logit(pc)
        return np.clip(sigmoid(mp["coef"][0] * z + mp["coef"][1] * z * z + mp["intercept"]), 0.001, 0.999)
    if m == "spline_logit3":
        z = logit(pc)
        X = np.column_stack([z] + [np.maximum(0.0, z - k) for k in mp["knots"]])
        return np.clip(sigmoid(X @ np.asarray(mp["coef"]) + mp["intercept"]), 0.001, 0.999)
    if m == "shrink_base":
        return np.clip((1.0 - mp["w"]) * p + mp["w"] * mp["base"], 0.001, 0.999)
    raise ValueError(m)


def price_band_of(price):
    pr = np.asarray(price, dtype=float)
    b = np.full(len(pr), "lt080", dtype=object)
    b[(pr >= 0.80) & (pr < 0.85)] = "080_085"
    b[(pr >= 0.85) & (pr < 0.90)] = "085_090"
    b[(pr >= 0.90) & (pr < 0.95)] = "090_095"
    b[pr >= 0.95] = "ge095"
    return b


# ---------------------------------------------------------------- variant fit/apply
def fit_variant(spec, tr):
    kind = spec["kind"]
    p = tr["p"].values
    y = tr["y"].values
    if kind == "global":
        return {"kind": "global", "mp": fit_map(spec["method"], p, y)}
    if kind == "recent":
        d = pd.to_datetime(tr["placed_date"])
        maxd = d.max()
        mask = (d >= (maxd - pd.Timedelta(days=spec["window_days"]))).values
        t = tr.loc[mask]
        if len(t) < 30:  # guard: fall back to full train
            t = tr
        return {"kind": "global", "mp": fit_map(spec["method"], t["p"].values, t["y"].values),
                "n_fit": int(len(t))}
    if kind == "decay":
        d = pd.to_datetime(tr["placed_date"])
        age = (d.max() - d).dt.days.values.astype(float)
        sw = np.power(0.5, age / float(spec["half_life"]))
        return {"kind": "global", "mp": fit_map(spec["method"], p, y, sw=sw), "n_fit": int(len(tr))}
    if kind == "price_band":
        bands = price_band_of(tr["price"].values)
        obj = {"kind": "price_band", "min_n": PRIMARY_MIN_N,
               "global": fit_map(spec["method"], p, y),
               "groups": {}, "n_fit": int(len(tr))}
        for g in np.unique(bands):
            m = (bands == g)
            if m.sum() >= PRIMARY_MIN_N:
                obj["groups"][str(g)] = fit_map(spec["method"], p[m], y[m])
        return obj
    if kind == "stack":
        zm = logit(p)
        zp = logit(tr["price"].values)
        X = np.c_[zm, zp]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"kind": "stack", "coef": [float(c) for c in lr.coef_[0]],
                "intercept": float(lr.intercept_[0]), "n_fit": int(len(tr))}
    if kind == "blend":
        pm = np.asarray(p, dtype=float)
        pp = np.clip(tr["price"].values, 0.001, 0.999)
        if spec["objective"] == "brier":
            # closed-form least squares for y ~ w*pm + (1-w)*pp = pp + w*(pm-pp)
            diff = pm - pp
            denom = float(np.sum(diff * diff))
            w = float(np.clip(np.sum(diff * (y - pp)) / denom, 0.0, 1.0)) if denom > 0 else 0.0
        else:
            def obj(w):
                pred = np.clip(w * pm + (1.0 - w) * pp, 0.001, 0.999)
                return logloss(y, pred)
            res = minimize_scalar(obj, bounds=(0.0, 1.0), method="bounded")
            w = float(res.x)
        return {"kind": "blend", "w": w, "n_fit": int(len(tr))}
    raise ValueError(kind)


def apply_variant(obj, df):
    p = df["p"].values
    price = df["price"].values if "price" in df else None
    kind = obj["kind"]
    if kind == "global":
        return apply_map(obj["mp"], p, price)
    if kind == "price_band":
        bands = price_band_of(price)
        pred = apply_map(obj["global"], p, price)
        for g, mp in obj["groups"].items():
            m = (bands == g)
            if m.any():
                pred[m] = apply_map(mp, p[m], price[m])
        return pred
    if kind == "stack":
        zm = logit(p)
        zp = logit(price)
        z = obj["coef"][0] * zm + obj["coef"][1] * zp + obj["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if kind == "blend":
        w = obj["w"]
        return np.clip(w * np.asarray(p, float) + (1.0 - w) * np.clip(price, 0.001, 0.999), 0.001, 0.999)
    raise ValueError(kind)


def variant_specs():
    vs = []
    # --- new global recalibration methods
    for m in ["temp_only", "poly_logit2", "spline_logit3"]:
        vs.append({"id": f"all|{m}", "kind": "global", "method": m,
                   "grouping": "all", "group_col": ""})
    # --- per-price-band grouped recalibration
    for m in ["isotonic", "platt", "shrink_base_0.10"]:
        vs.append({"id": f"price_band|{m}", "kind": "price_band", "method": m,
                   "grouping": "price_band", "group_col": "price_band"})
    # --- model + price stacking / learned blend
    vs.append({"id": "stack|logit_model_plus_price", "kind": "stack", "method": "stack",
               "grouping": "all", "group_col": ""})
    vs.append({"id": "all|blend_brier_w", "kind": "blend", "objective": "brier", "method": "blend_brier",
               "grouping": "all", "group_col": ""})
    vs.append({"id": "all|blend_ll_w", "kind": "blend", "objective": "ll", "method": "blend_ll",
               "grouping": "all", "group_col": ""})
    # --- recency-window fits
    for w in [7, 14, 21]:
        for m in ["platt", "beta", "isotonic", "temp_only"]:
            vs.append({"id": f"recent{w}d|{m}", "kind": "recent", "method": m,
                       "window_days": w, "grouping": f"recent{w}d", "group_col": ""})
    # --- exponential time-decay weighted fits
    for hl in [7, 14]:
        for m in ["platt", "beta"]:
            vs.append({"id": f"decay_hl{hl}|{m}", "kind": "decay", "method": m,
                       "half_life": hl, "grouping": f"decay_hl{hl}", "group_col": ""})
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
            row = {"family": "refill1_new_calibration", "sport": "NBA", "slice": sname,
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
    led.to_csv(HERE / "r1_discovery_ledger.csv", index=False)

    # references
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
    pd.DataFrame(ref_rows).to_csv(HERE / "r1_discovery_references.csv", index=False)

    # freeze maps fitted on ALL discovery rows
    frozen = {"variants": []}
    for v in variants:
        obj = fit_variant(v, disc)
        frozen["variants"].append({"id": v["id"], "method": v.get("method", ""),
                                   "grouping": v["grouping"], "group_col": v.get("group_col", ""),
                                   "kind": v["kind"], "obj": obj})
    (HERE / "r1_frozen_maps.json").write_text(json.dumps(frozen, indent=1, default=str))

    # fitted coefficients of the stacking / blend variants (diagnostic)
    coef_diag = {}
    for v in variants:
        if v["kind"] in ("stack", "blend"):
            obj = fit_variant(v, disc)
            coef_diag[v["id"]] = obj
    (HERE / "r1_fitted_params_diagnostic.json").write_text(json.dumps(coef_diag, indent=1, default=str))

    summary = {
        "study": "GB200-008-R1", "theme": "H_calibration", "sport": "NBA",
        "discovery_rows": int(len(disc)),
        "discovery_folds": {int(k): int((disc["fold_i"] == k).sum()) for k in [1, 2, 3, 4]},
        "oos_rows": int(len(oos)), "band_oos_rows": int(band_mask.sum()),
        "n_variants": len(variants), "n_tests": int(len(led)),
        "bh_pass_raw": int((led["bh_q_raw"] <= 0.10).sum()),
        "bh_pass_price": int((led["bh_q_price"] <= 0.10).sum()),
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
    (HERE / "r1_discovery_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({"ok": True, "phase": "discovery", "n_variants": len(variants),
                      "n_tests": int(len(led)), "bh_pass_price": summary["bh_pass_price"],
                      "discovery_candidates": len(summary["discovery_candidates"])}, default=str))


# ---------------------------------------------------------------- holdout (frozen once)
def run_holdout():
    nba = prep_real_legs()
    hold = nba[nba["is_holdout"] == 1].copy()
    assert (hold["placed_date"] >= HOLDOUT_START).all(), "holdout contains pre-holdout dates"
    hold = hold.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    frozen = json.loads((HERE / "r1_frozen_maps.json").read_text())
    disc_led = pd.read_csv(HERE / "r1_discovery_ledger.csv")

    band_mask = (hold["price"].values >= 0.80) & (hold["price"].values < 0.95)
    slices = [("all", np.ones(len(hold), dtype=bool)), ("band80_95", band_mask)]
    rows = []
    for v in frozen["variants"]:
        pred = apply_variant(v["obj"], hold)
        for sname, mask in slices:
            sub = hold.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, pred[mask])
            row = {"family": "refill1_new_calibration", "sport": "NBA", "slice": sname,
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
    merged.to_csv(HERE / "r1_final_ledger.csv", index=False)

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
    pd.DataFrame(ref_rows).to_csv(HERE / "r1_holdout_references.csv", index=False)

    summary = {
        "study": "GB200-008-R1", "theme": "H_calibration", "sport": "NBA",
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
    (HERE / "r1_holdout_summary.json").write_text(json.dumps(summary, indent=1, default=str))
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
