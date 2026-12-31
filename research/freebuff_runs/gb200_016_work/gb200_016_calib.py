#!/usr/bin/env python3
"""GB200-016 H_calibration (NHL) - calibration upgrades vs price.

Research only.  Reads derived research extracts only (no DB access, no trading).
Phases:
  --phase discovery : NHL discovery rows only (is_holdout==0); walk-forward
                      calibration sweeps + supporting analyses; writes compact
                      ledgers, summary JSON and frozen maps fitted on ALL
                      discovery rows.  Holdout rows are never read.
  --phase holdout   : reads only holdout rows (is_holdout==1) and applies the
                      previously frozen maps (no refitting).  Scores once.

Methods: isotonic, Platt, beta calibration, linear (OLS), L2-regularised Platt,
logit blend of model+price, shrinkage toward base rate/price, per-market /
per-side / per-live versions.  Inference: one-sided game- and date-cluster
robust z tests; p_cons = max(p_game,p_date).  Multiple testing: BH q=0.10 and
Bonferroni within each family.
"""
import argparse
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

HERE = Path(os.environ.get("AGENT37_INPUT_DIR") or Path(__file__).resolve().parent)
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR") or (HERE / "out"))
OUT.mkdir(parents=True, exist_ok=True)
HOLDOUT_START = "2026-12-28"
PRIMARY_MIN_N = 100
KALSHI_MIN_N = 200
HIST_MIN_N = 500


def find_file(name):
    for p in [HERE / name, HERE / "inputs" / name, HERE.parent / "inputs" / name,
              Path("/workspace/master-betting/research/gb200_zero_miss/inputs") / name]:
        if p.exists():
            return p
    raise FileNotFoundError(f"input not found: {name}")


# ----------------------------------------------------------------------------- calibration maps
def clip_p(p, eps=1e-4):
    return np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)


def logit(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))


def fit_map(method, p, y, price=None):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    if method == "isotonic":
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p, y)
        return {"method": "isotonic", "x": [float(v) for v in iso.X_thresholds_],
                "yvals": [float(v) for v in iso.y_thresholds_]}
    if method in ("platt", "platt_l2"):
        C = 1e6 if method == "platt" else 1.0
        X = logit(p).reshape(-1, 1)
        lr = LogisticRegression(C=C, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": method, "coef": [float(lr.coef_[0][0])], "intercept": float(lr.intercept_[0])}
    if method == "blend_logit":
        if price is None:
            raise ValueError("price required for blend_logit")
        X = np.c_[logit(p), logit(np.asarray(price, dtype=float))]
        lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "blend_logit", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method == "beta":
        X = np.c_[np.log(p), -np.log(1.0 - p)]
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(X, y)
        return {"method": "beta", "coef": [float(lr.coef_[0][0]), float(lr.coef_[0][1])],
                "intercept": float(lr.intercept_[0])}
    if method == "linear_ols":
        A = np.c_[np.ones(len(p)), p]
        coef = np.linalg.lstsq(A, y, rcond=None)[0]
        return {"method": "linear_ols", "a": float(coef[0]), "b": float(coef[1])}
    if method.startswith("shrink_base_"):
        w = float(method.split("shrink_base_")[1])
        return {"method": "shrink_base", "w": w, "base": float(y.mean())}
    if method.startswith("shrink_price_"):
        w = float(method.split("shrink_price_")[1])
        return {"method": "shrink_price", "w": w}
    raise ValueError(method)


def apply_map(mp, p, price=None):
    p = np.asarray(p, dtype=float)
    pc = clip_p(p)
    m = mp["method"]
    if m == "isotonic":
        x = np.asarray(mp["x"], dtype=float)
        yv = np.asarray(mp["yvals"], dtype=float)
        return np.clip(np.interp(pc, x, yv), 0.001, 0.999)
    if m in ("platt", "platt_l2"):
        return np.clip(sigmoid(mp["coef"][0] * logit(pc) + mp["intercept"]), 0.001, 0.999)
    if m == "blend_logit":
        if price is None:
            raise ValueError("price required for blend_logit")
        z = (mp["coef"][0] * logit(pc) + mp["coef"][1] * logit(np.asarray(price, dtype=float))
             + mp["intercept"])
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "beta":
        z = mp["coef"][0] * np.log(pc) + mp["coef"][1] * (-np.log(1.0 - pc)) + mp["intercept"]
        return np.clip(sigmoid(z), 0.001, 0.999)
    if m == "linear_ols":
        return np.clip(mp["a"] + mp["b"] * p, 0.001, 0.999)
    if m == "shrink_base":
        return np.clip((1.0 - mp["w"]) * p + mp["w"] * mp["base"], 0.001, 0.999)
    if m == "shrink_price":
        if price is None:
            raise ValueError("price required for shrink_price")
        return np.clip((1.0 - mp["w"]) * p + mp["w"] * np.asarray(price, dtype=float), 0.001, 0.999)
    raise ValueError(m)


def fit_grouped(method, train, group_col, min_n):
    p = train["p"].values
    y = train["y"].values
    price = train["price"].values if "price" in train else None
    obj = {"method": method, "group_col": group_col, "min_n": int(min_n),
           "global": fit_map(method, p, y, price=price), "groups": {}, "n_fit": int(len(train))}
    if group_col is not None:
        for g, sub in train.groupby(group_col, dropna=False):
            if len(sub) >= min_n:
                sp = sub["price"].values if "price" in sub else None
                obj["groups"][str(g)] = fit_map(method, sub["p"].values, sub["y"].values, price=sp)
    return obj


def apply_grouped(obj, df):
    p = df["p"].values
    price = df["price"].values if "price" in df else None
    pred = apply_map(obj["global"], p, price)
    gcol = obj.get("group_col")
    if gcol is not None and gcol in df.columns and obj.get("groups"):
        gv = df[gcol].astype(str).values
        for g, mp in obj["groups"].items():
            mask = (gv == g)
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
    qq = np.clip(ranked, 0.0, 1.0)
    out = np.empty(m)
    out[order] = qq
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


FOLD_MIN_N = 20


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
    live = c["live"]
    c["live_seg"] = np.where(live.astype(str).str.lower().isin(["true", "1"]), "live", "pregame")
    c["model_p_num"] = pd.to_numeric(c["model_p"], errors="coerce")
    c["cal_p_num"] = pd.to_numeric(c["cal_p"], errors="coerce")
    return c


def primary_variants():
    # 4 NEW variants not used in the prior NBA/NFL/NCAAB calibration lanes:
    # platt_l2 (regularised Platt), blend_logit (model+price logistic blend),
    # shrink_price_0.60, shrink_price_0.75.
    glob = (["isotonic", "platt", "beta", "linear_ols", "platt_l2", "blend_logit"]
            + [f"shrink_base_{w}" for w in ["0.05", "0.10", "0.20", "0.30", "0.50"]]
            + [f"shrink_price_{w}" for w in ["0.05", "0.10", "0.20", "0.30", "0.50", "0.60", "0.75"]])
    per = ["isotonic", "platt", "beta", "linear_ols", "shrink_base_0.10", "shrink_base_0.25"]
    vs = []
    for m in glob:
        vs.append({"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"})
    for gname, gcol in [("mtype2", "mtype2"), ("family", "family"),
                        ("side", "side_filled"), ("live_seg", "live_seg")]:
        for m in per:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def price_variants():
    glob = (["isotonic", "platt", "beta", "linear_ols"]
            + [f"shrink_base_{w}" for w in ["0.05", "0.10", "0.20", "0.30", "0.50"]])
    per = ["isotonic", "platt", "beta", "linear_ols", "shrink_base_0.10", "shrink_base_0.25"]
    vs = []
    for m in glob:
        vs.append({"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"})
    for gname, gcol in [("mtype2", "mtype2"), ("family", "family"), ("side", "side_filled")]:
        for m in per:
            vs.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})
    return vs


def band_table(df, ycol, pcol, pricecol, calcol=None):
    bands = [(0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]
    out = []
    for lo, hi in bands:
        sub = df[(df[pricecol] >= lo) & (df[pricecol] < hi)]
        if len(sub) == 0:
            continue
        y = sub[ycol].values.astype(float)
        p = np.clip(sub[pcol].values, 0.001, 0.999)
        pr = np.clip(sub[pricecol].values, 0.001, 0.999)
        rec = {
            "band": f"{lo:.2f}-{hi:.2f}", "n": int(len(sub)),
            "games": int(sub["game"].nunique()) if "game" in sub else None,
            "dates": int(sub["date"].nunique()) if "date" in sub else None,
            "hit": float(y.mean()), "price_mean": float(sub[pricecol].mean()),
            "model_mean": float(sub[pcol].mean()),
            "gap_model_minus_hit": float(sub[pcol].mean() - y.mean()),
            "gap_price_minus_hit": float(sub[pricecol].mean() - y.mean()),
            "brier_model": float(np.mean((p - y) ** 2)),
            "brier_price": float(np.mean((pr - y) ** 2)),
            "ll_model": logloss(y, p), "ll_price": logloss(y, pr),
        }
        if calcol and calcol in sub.columns:
            cc = sub[calcol].dropna()
            if len(cc) > 0:
                cy = sub.loc[cc.index, ycol].values.astype(float)
                rec["cal_n"] = int(len(cc))
                rec["cal_mean"] = float(cc.mean())
                rec["brier_cal"] = float(np.mean((np.clip(cc.values, 0.001, 0.999) - cy) ** 2))
        out.append(rec)
    return out


def model_bin_table(df, ycol, pcol, pricecol):
    bins = [(0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]
    out = []
    for lo, hi in bins:
        sub = df[(df[pcol] >= lo) & (df[pcol] < hi)]
        if len(sub) == 0:
            continue
        y = sub[ycol].values.astype(float)
        p = np.clip(sub[pcol].values, 0.001, 0.999)
        pr = np.clip(sub[pricecol].values, 0.001, 0.999)
        out.append({
            "model_bin": f"{lo:.2f}-{hi:.2f}", "n": int(len(sub)),
            "games": int(sub["game"].nunique()) if "game" in sub else None,
            "dates": int(sub["date"].nunique()) if "date" in sub else None,
            "hit": float(y.mean()), "model_mean": float(sub[pcol].mean()),
            "price_mean": float(sub[pricecol].mean()),
            "gap_model_minus_hit": float(sub[pcol].mean() - y.mean()),
            "brier_model": float(np.mean((p - y) ** 2)),
            "brier_price": float(np.mean((pr - y) ** 2)),
            "ll_model": logloss(y, p), "ll_price": logloss(y, pr),
        })
    return out


def mark_mt(led, raw_col="p_cons_raw"):
    led["bh_q_raw"] = bh_qvalues(led[raw_col].values)
    V = len(led)
    led["bonf05_raw"] = led[raw_col] <= 0.05 / V
    led["bonf10_raw"] = led[raw_col] <= 0.10 / V
    return led


# ----------------------------------------------------------------------------- primary discovery
def run_primary_discovery(nhl_all):
    disc = nhl_all[(nhl_all["is_holdout"] == 0) & nhl_all["model_p_num"].notna()].copy()
    disc["p"] = disc["model_p_num"].astype(float)
    disc = disc.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    disc["fold_i"] = np.where(disc["placed_date"] <= "2026-11-15", 1,
                              np.where(disc["placed_date"] <= "2026-11-30", 2,
                                       np.where(disc["placed_date"] <= "2026-12-07", 3, 4))).astype(int)
    variants = primary_variants()
    oos_folds = [2, 3, 4]

    oos = disc[disc["fold_i"].isin(oos_folds)].copy().reset_index(drop=True)
    for v in variants:
        preds = np.full(len(disc), np.nan)
        for k in oos_folds:
            tr = disc[disc["fold_i"] < k]
            ev_idx = disc.index[disc["fold_i"] == k].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], PRIMARY_MIN_N)
            preds[ev_idx] = apply_grouped(obj, disc.loc[ev_idx])
        oos[v["id"]] = preds[disc["fold_i"].isin(oos_folds).to_numpy()]

    band_mask = (oos["price"].values >= 0.80) & (oos["price"].values < 0.95)
    slices = [("all", np.ones(len(oos), dtype=bool)), ("band80_95", band_mask)]
    rows = []
    for v in variants:
        for sname, mask in slices:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values)
            row = {"family": "primary_real_model", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v["group_col"] else "",
                   "n_fit_full": int(len(disc)),
                   "n_eval_rows_fit": int(sum(len(disc[disc["fold_i"] < k]) for k in oos_folds))}
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led = mark_mt(led)
    led["bh_q_price"] = bh_qvalues(led["p_cons_price"].values)
    V = len(led)
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["bonf10_price"] = led["p_cons_price"] <= 0.10 / V
    led["disc_candidate"] = (
        (led["bh_q_raw"] <= 0.10) & (led["bh_q_price"] <= 0.10)
        & (led["d_brier_vs_price"] > 0) & (led["d_brier_vs_raw"] > 0)
        & led["fold_stable_price"] & led["fold_stable_raw"]
    )

    ref_rows = []
    for sname, mask in slices:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pr = np.clip(sub["p"].values, 0.001, 0.999)
        pp = np.clip(sub["price"].values, 0.001, 0.999)
        d_raw_vs_price = (pp - y) ** 2 - (pr - y) ** 2
        ref_rows.append({
            "reference": "raw_model_vs_price", "slice": sname, "n": int(len(sub)),
            "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
            "model_mean": float(sub["p"].mean()),
            "brier_model": float(np.mean((pr - y) ** 2)),
            "brier_price": float(np.mean((pp - y) ** 2)),
            "ll_model": logloss(y, pr), "ll_price": logloss(y, pp),
            "d_brier_model_vs_price": float(d_raw_vs_price.mean()),
            "p_game": cluster_p(d_raw_vs_price, sub["game"].values),
            "p_date": cluster_p(d_raw_vs_price, sub["date"].values),
        })

    # existing cal_p reference (discovery model rows)
    cal_disc = disc[disc["cal_p_num"].notna()].copy()
    ref_cal = []
    for sname, mask in [("all", np.ones(len(cal_disc), bool)),
                        ("band80_95", (cal_disc["price"].values >= 0.80) & (cal_disc["price"].values < 0.95))]:
        sub = cal_disc.loc[mask].reset_index(drop=True)
        if len(sub) == 0:
            continue
        y = sub["y"].values
        pr = np.clip(sub["p"].values, 0.001, 0.999)
        pc = np.clip(sub["cal_p_num"].values, 0.001, 0.999)
        pp = np.clip(sub["price"].values, 0.001, 0.999)
        d_cm = (pr - y) ** 2 - (pc - y) ** 2
        d_cp = (pp - y) ** 2 - (pc - y) ** 2
        ref_cal.append({
            "reference": "existing_cal_p_discovery_model_subset", "slice": sname,
            "n": int(len(sub)), "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "date_min": str(sub["placed_date"].min()), "date_max": str(sub["placed_date"].max()),
            "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
            "model_mean": float(sub["p"].mean()), "cal_mean": float(sub["cal_p_num"].mean()),
            "brier_model": float(np.mean((pr - y) ** 2)),
            "brier_cal": float(np.mean((pc - y) ** 2)),
            "brier_price": float(np.mean((pp - y) ** 2)),
            "ll_model": logloss(y, pr), "ll_cal": logloss(y, pc), "ll_price": logloss(y, pp),
            "d_brier_cal_vs_model": float(d_cm.mean()),
            "d_brier_cal_vs_price": float(d_cp.mean()),
            "p_game_cal_vs_model": cluster_p(d_cm, sub["game"].values),
            "p_game_cal_vs_price": cluster_p(d_cp, sub["game"].values),
        })

    # existing cal_p on all discovery rows where cal_p exists but model_p is null
    cal_only = nhl_all[(nhl_all["is_holdout"] == 0) & nhl_all["cal_p_num"].notna()
                       & nhl_all["model_p_num"].isna()].copy()
    cal_only_eq_price = float((np.abs(cal_only["cal_p_num"].values - cal_only["price"].values) < 1e-6).mean()) \
        if len(cal_only) else float("nan")

    band_tables = {"discovery_model_rows": band_table(disc, "y", "p", "price", "cal_p_num"),
                   "discovery_model_p_bins": model_bin_table(disc, "y", "p", "price")}
    frozen = {"phase_created": "discovery", "holdout_start": HOLDOUT_START,
              "sport": "NHL", "input": "real_distinct_legs.parquet",
              "fit_rows": int(len(disc)), "fit_date_min": str(disc["placed_date"].min()),
              "fit_date_max": str(disc["placed_date"].max()), "variants": []}
    for v in variants:
        obj = fit_grouped(v["method"], disc, v["group_col"], PRIMARY_MIN_N)
        frozen["variants"].append({
            "id": v["id"], "method": v["method"], "grouping": v["grouping"],
            "group_col": v["group_col"], "map": obj,
        })

    manifest = {
        "study": "GB200-016", "theme": "H_calibration", "sport": "NHL",
        "holdout_start": HOLDOUT_START, "research_only": True,
        "primary": {
            "universe": "real_distinct_legs.parquet NHL, model_p non-null, price non-null, hit in {0,1}",
            "discovery_rows": int(len(disc)),
            "discovery_dates": int(disc["placed_date"].nunique()),
            "discovery_games": int(disc["game"].nunique()),
            "discovery_date_min": str(disc["placed_date"].min()),
            "discovery_date_max": str(disc["placed_date"].max()),
            "fold_defs": {"F1": "<=2026-11-15", "F2": "2026-11-16..2026-11-30",
                          "F3": "2026-12-01..2026-12-07", "F4": ">=2026-12-08"},
            "oos_eval_folds": ["F2", "F3", "F4"],
            "fold_counts": {f"F{k}": int((disc["fold_i"] == k).sum()) for k in [1, 2, 3, 4]},
            "min_group_fit_n": PRIMARY_MIN_N,
            "n_variants": len(variants),
            "n_variant_slice_tests": len(led),
            "candidates_all": led[(led["slice"] == "all") & led["disc_candidate"]]["variant_id"].tolist(),
            "candidates_band80_95": led[(led["slice"] == "band80_95") & led["disc_candidate"]]["variant_id"].tolist(),
            "frozen_variant_ids": [v["id"] for v in variants],
            "cal_only_rows_eq_price_frac": cal_only_eq_price,
        },
        "criteria": {
            "test": "one-sided game- and date-cluster robust z on paired Brier-score difference; p_cons=max(p_game,p_date)",
            "mt": "BH q=0.10 and Bonferroni inside each family",
            "candidate": "BH q<=0.10 vs raw AND vs price, pooled d_brier>0 vs raw and price, and all valid OOS folds (n>=20) positive",
            "holdout_verdict": "CONFIRMED if discovery candidate and holdout d_brier vs price>0 (holdout n>=20); NOT CONFIRMED if discovery fails or holdout sign flips; INCONCLUSIVE if n<20",
        },
    }
    return led, ref_rows, ref_cal, band_tables, frozen, manifest, disc


# ----------------------------------------------------------------------------- price recal discovery (real NHL)
def run_price_discovery(nhl_all):
    disc = nhl_all[(nhl_all["is_holdout"] == 0) & (nhl_all["live_seg"] != "live")].copy()
    disc["p"] = disc["price"].astype(float)
    disc = disc.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)
    # 4 chronological date folds balanced by row count
    dates = sorted(disc["placed_date"].unique())
    cnt = disc["placed_date"].value_counts()
    total = len(disc)
    cum = 0
    fmap = {}
    for d in dates:
        fmap[d] = 1 + min(3, int(4 * cum / total))
        cum += int(cnt[d])
    disc["fold_i"] = disc["placed_date"].map(fmap).astype(int)
    variants = price_variants()
    oos_folds = [2, 3, 4]
    oos = disc[disc["fold_i"].isin(oos_folds)].copy().reset_index(drop=True)
    for v in variants:
        preds = np.full(len(disc), np.nan)
        for k in oos_folds:
            tr = disc[disc["fold_i"] < k]
            ev_idx = disc.index[disc["fold_i"] == k].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], PRIMARY_MIN_N)
            preds[ev_idx] = apply_grouped(obj, disc.loc[ev_idx])
        oos[v["id"]] = preds[disc["fold_i"].isin(oos_folds).to_numpy()]

    band_mask = (oos["price"].values >= 0.80) & (oos["price"].values < 0.95)
    slices = [("all", np.ones(len(oos), dtype=bool)), ("band80_95", band_mask)]
    rows = []
    for v in variants:
        for sname, mask in slices:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, sub[v["id"]].values)
            row = {"family": "support_realprice_recal", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v["group_col"] else "",
                   "n_fit_full": int(len(disc)),
                   "n_eval_rows_fit": int(sum(len(disc[disc["fold_i"] < k]) for k in oos_folds))}
            row.update(m)
            rows.append(row)
    led = pd.DataFrame(rows)
    led = mark_mt(led)
    V = len(led)
    led["bonf05_price"] = led["p_cons_price"] <= 0.05 / V
    led["bonf10_price"] = led["p_cons_price"] <= 0.10 / V
    led["disc_candidate"] = (
        (led["bh_q_raw"] <= 0.10) & (led["d_brier_vs_price"] > 0)
        & led["fold_stable_price"]
    )

    frozen = {"phase_created": "discovery", "holdout_start": HOLDOUT_START,
              "sport": "NHL", "input": "real_distinct_legs.parquet (price)",
              "fit_rows": int(len(disc)), "fit_date_min": str(disc["placed_date"].min()),
              "fit_date_max": str(disc["placed_date"].max()), "variants": []}
    for v in variants:
        obj = fit_grouped(v["method"], disc, v["group_col"], PRIMARY_MIN_N)
        frozen["variants"].append({
            "id": v["id"], "method": v["method"], "grouping": v["grouping"],
            "group_col": v["group_col"], "map": obj,
        })

    ref = []
    for sname, mask in slices:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pp = np.clip(sub["price"].values, 0.001, 0.999)
        d = sub["y"].values - sub["price"].values
        ref.append({
            "reference": "raw_price", "slice": sname, "n": int(len(sub)),
            "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
            "gap_hit_minus_price": float(d.mean()),
            "brier_price": float(np.mean((pp - y) ** 2)),
            "ll_price": logloss(y, pp),
            "p_game_hit_minus_price": cluster_p(d, sub["game"].values),
            "p_date_hit_minus_price": cluster_p(d, sub["date"].values),
        })
    desc = {
        "n": int(len(disc)), "dates": int(disc["placed_date"].nunique()), "games": int(disc["game"].nunique()),
        "date_min": str(disc["placed_date"].min()), "date_max": str(disc["placed_date"].max()),
        "hit": float(disc["y"].mean()), "price_mean": float(disc["price"].mean()),
        "gap_hit_minus_price": float((disc["y"] - disc["price"]).mean()),
        "fold_counts": {f"F{k}": int((disc["fold_i"] == k).sum()) for k in [1, 2, 3, 4]},
        "by_mtype_band80_95": [],
    }
    bd = disc[(disc["price"] >= 0.80) & (disc["price"] < 0.95)]
    for mt, sub in bd.groupby("mtype"):
        desc["by_mtype_band80_95"].append({
            "mtype": str(mt), "n": int(len(sub)), "games": int(sub["game"].nunique()),
            "hit": float(sub["y"].mean()), "price_mean": float(sub["price"].mean()),
            "gap_hit_minus_price": float((sub["y"] - sub["price"]).mean()),
            "p_game": cluster_p(sub["y"].values - sub["price"].values, sub["game"].values),
        })
    return led, ref, desc, frozen


# ----------------------------------------------------------------------------- supporting S1: kalshi 85-95 price calibration
def run_kalshi85():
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

    glob = (["isotonic", "platt", "beta", "linear_ols"]
            + [f"shrink_base_{w}" for w in ["0.05", "0.10", "0.20", "0.30", "0.50"]])
    per = ["isotonic", "platt", "beta", "linear_ols", "shrink_base_0.10", "shrink_base_0.25"]
    variants = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol in [("stat_family", "stat_family"), ("side", "side_filled")]:
        for m in per:
            variants.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})

    oos = kn[kn["fold_i"].isin([2, 3, 4])].copy().reset_index(drop=True)
    rows = []
    for v in variants:
        preds = np.full(len(kn), np.nan)
        for kf in [2, 3, 4]:
            tr = kn[kn["fold_i"] < kf]
            ev_idx = kn.index[kn["fold_i"] == kf].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], KALSHI_MIN_N)
            preds[ev_idx] = apply_grouped(obj, kn.loc[ev_idx])
        p_oos = preds[kn["fold_i"].isin([2, 3, 4]).to_numpy()]
        m = evaluate_preds(oos, p_oos, ref_raw=oos["p"].values, ref_price=oos["p"].values)
        row = {"family": "support_kalshi85_price", "sport": "NHL", "slice": "all_85_95",
               "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
               "group_col": v["group_col"] if v["group_col"] else "",
               "n_fit_full": int(len(kn)),
               "n_eval_rows_fit": int(sum(len(kn[kn["fold_i"] < kf]) for kf in [2, 3, 4]))}
        row.update(m)
        rows.append(row)
    led = pd.DataFrame(rows)
    led = mark_mt(led)
    led["disc_candidate"] = (led["bh_q_raw"] <= 0.10) & (led["d_brier_vs_raw"] > 0) & led["fold_stable_raw"]
    y = kn["y"].values
    p = np.clip(kn["p"].values, 1e-4, 1 - 1e-4)
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000).fit(logit(p).reshape(-1, 1), y)
    desc = {
        "n": int(len(kn)), "dates": int(kn["date"].nunique()), "games": int(kn["game"].nunique()),
        "date_min": str(kn["date"].min()), "date_max": str(kn["date"].max()),
        "hit": float(y.mean()), "ask_mean": float(kn["ask"].mean()),
        "gap_hit_minus_ask": float(y.mean() - kn["ask"].mean()),
        "p_game_hit_minus_ask": cluster_p(y - kn["ask"].values, kn["game"].values),
        "p_date_hit_minus_ask": cluster_p(y - kn["ask"].values, kn["date"].values),
        "brier_ask": float(np.mean((np.clip(kn["ask"].values, 0.001, 0.999) - y) ** 2)),
        "calibration_slope_logit": float(lr.coef_[0][0]),
        "calibration_intercept_logit": float(lr.intercept_[0]),
        "fold_counts": {f"F{k}": int((kn["fold_i"] == k).sum()) for k in [1, 2, 3, 4]},
        "by_stat_family": [],
        "by_ask_bin": [],
    }
    for sf, sub in kn.groupby("stat_family"):
        yy = sub["y"].values
        dd = yy - sub["ask"].values
        desc["by_stat_family"].append({
            "stat_family": sf, "n": int(len(sub)), "games": int(sub["game"].nunique()),
            "hit": float(yy.mean()), "ask_mean": float(sub["ask"].mean()),
            "gap_hit_minus_ask": float(dd.mean()),
            "p_game_hit_minus_ask": cluster_p(dd, sub["game"].values),
            "brier_ask": float(np.mean((np.clip(sub["ask"].values, 0.001, 0.999) - yy) ** 2)),
        })
    bins = [(0.85, 0.88), (0.88, 0.90), (0.90, 0.92), (0.92, 0.94), (0.94, 0.951)]
    for lo, hi in bins:
        sub = kn[(kn["ask"] >= lo) & (kn["ask"] < hi)]
        if len(sub) == 0:
            continue
        yy = sub["y"].values
        desc["by_ask_bin"].append({
            "ask_bin": f"{lo:.2f}-{hi:.2f}", "n": int(len(sub)),
            "hit": float(yy.mean()), "ask_mean": float(sub["ask"].mean()),
            "gap_hit_minus_ask": float((yy - sub["ask"].values).mean()),
        })
    ref = {
        "n_oos": int(len(oos)), "oos_hit": float(oos["y"].mean()), "oos_ask": float(oos["ask"].mean()),
        "oos_brier_ask": float(np.mean((oos["ask"].values - oos["y"].values) ** 2)),
        "oos_d_hit_minus_ask": float((oos["y"] - oos["ask"]).mean()),
        "p_game_hit_minus_ask": cluster_p(oos["y"].values - oos["ask"].values, oos["game"].values),
        "p_date_hit_minus_ask": cluster_p(oos["y"].values - oos["ask"].values, oos["date"].values),
    }
    return led, desc, ref


# ----------------------------------------------------------------------------- supporting S2: historical real-vig fair calibration
def run_hist_realvig():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "hit", "ask", "fair",
            "price_source"]
    f = pd.read_parquet(find_file("fs_parlay_legs.parquet"), columns=cols,
                        filters=[("sport", "==", "NHL")])
    # real-vig book contract only; exclude any translated_main_fair synthetic rows
    f = f[f["price_source"].astype(str) == "book_contract"].copy()
    fn = f[f["hit"].isin([0, 1]) & f["fair"].notna() & f["ask"].notna()].copy()
    fn["y"] = fn["hit"].astype(float)
    fn["p"] = fn["fair"].astype(float)
    fn["price"] = fn["ask"].astype(float)
    fn["date"] = fn["date"].astype(str)
    fn["game"] = fn["gid"].astype(str)
    fn["market"] = fn["market"].astype(str)
    fn["side_filled"] = fn["side"].fillna("unknown").astype(str).str.upper()

    # 4 chronological date folds across the 3 seasons (walk-forward OOS F2-F4)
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

    glob = (["isotonic", "platt", "beta", "linear_ols"]
            + [f"shrink_base_{w}" for w in ["0.05", "0.10", "0.20", "0.30", "0.50"]]
            + [f"shrink_price_{w}" for w in ["0.05", "0.10", "0.20", "0.30", "0.50"]])
    per = ["isotonic", "platt", "beta", "linear_ols", "shrink_base_0.10", "shrink_base_0.25"]
    variants = [{"id": f"all|{m}", "method": m, "group_col": None, "grouping": "all"} for m in glob]
    for gname, gcol in [("market", "market"), ("side", "side_filled")]:
        for m in per:
            variants.append({"id": f"{gname}|{m}", "method": m, "group_col": gcol, "grouping": gname})

    oos_folds = [2, 3, 4]
    oos = fn[fn["fold_i"].isin(oos_folds)].copy().reset_index(drop=True)
    rows = []
    for v in variants:
        preds = np.full(len(fn), np.nan)
        for kf in oos_folds:
            tr = fn[fn["fold_i"] < kf]
            ev_idx = fn.index[fn["fold_i"] == kf].to_numpy()
            obj = fit_grouped(v["method"], tr, v["group_col"], HIST_MIN_N)
            preds[ev_idx] = apply_grouped(obj, fn.loc[ev_idx])
        p_all = preds[fn["fold_i"].isin(oos_folds).to_numpy()]
        for sname, mask in [("all_mainlines", np.ones(len(oos), bool)),
                            ("band80_95", (oos["price"].values >= 0.80) & (oos["price"].values < 0.95))]:
            sub = oos.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, p_all[mask], ref_raw=sub["p"].values, ref_price=sub["price"].values)
            row = {"family": "support_hist_realvig_fair", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v["group_col"] else "",
                   "n_fit_full": int(len(fn)),
                   "n_eval_rows_fit": int(sum(len(fn[fn["fold_i"] < kf]) for kf in oos_folds))}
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

    ref = []
    for sname, mask in [("all_mainlines", np.ones(len(oos), bool)),
                        ("band80_95", (oos["price"].values >= 0.80) & (oos["price"].values < 0.95))]:
        sub = oos.loc[mask].reset_index(drop=True)
        y = sub["y"].values
        pr = np.clip(sub["p"].values, 0.001, 0.999)
        pp = np.clip(sub["price"].values, 0.001, 0.999)
        d = (pp - y) ** 2 - (pr - y) ** 2
        ref.append({
            "reference": "raw_fair_vs_ask", "slice": sname, "n": int(len(sub)),
            "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
            "hit": float(y.mean()), "fair_mean": float(sub["p"].mean()),
            "ask_mean": float(sub["price"].mean()),
            "brier_fair": float(np.mean((pr - y) ** 2)),
            "brier_ask": float(np.mean((pp - y) ** 2)),
            "ll_fair": logloss(y, pr), "ll_ask": logloss(y, pp),
            "d_brier_fair_vs_ask": float(d.mean()),
            "p_game": cluster_p(d, sub["game"].values),
            "p_date": cluster_p(d, sub["date"].values),
        })
    desc = {
        "n_total": int(len(fn)), "seasons": sorted(fn["season"].astype(str).unique().tolist()),
        "dates": int(fn["date"].nunique()), "games": int(fn["game"].nunique()),
        "markets": fn["market"].value_counts().to_dict(),
        "price_sources_used": "book_contract only (real-vig); translated_main_fair excluded",
        "ask_minus_fair_mean": float((fn["ask"] - fn["fair"]).mean()),
        "fold_counts": {f"F{k}": int((fn["fold_i"] == k).sum()) for k in [1, 2, 3, 4]},
        "by_market_band80_95": [],
        "by_band": [],
    }
    bd = fn[(fn["price"] >= 0.80) & (fn["price"] < 0.95)]
    for mk, sub in bd.groupby("market"):
        desc["by_market_band80_95"].append({
            "market": mk, "n": int(len(sub)), "hit": float(sub["y"].mean()),
            "fair_mean": float(sub["p"].mean()), "ask_mean": float(sub["price"].mean()),
            "gap_fair_minus_hit": float(sub["p"].mean() - sub["y"].mean()),
            "gap_ask_minus_hit": float(sub["price"].mean() - sub["y"].mean()),
        })
    for lo, hi in [(0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]:
        sub = fn[(fn["price"] >= lo) & (fn["price"] < hi)]
        if len(sub):
            desc["by_band"].append({
                "band": f"{lo:.2f}-{hi:.2f}", "n": int(len(sub)),
                "hit": float(sub["y"].mean()), "fair_mean": float(sub["p"].mean()),
                "ask_mean": float(sub["price"].mean()),
                "gap_fair_minus_hit": float(sub["p"].mean() - sub["y"].mean()),
                "gap_ask_minus_hit": float(sub["price"].mean() - sub["y"].mean()),
            })
    return led, desc, ref


# ----------------------------------------------------------------------------- discovery main
def run_discovery():
    nhl = prep_real_legs()
    disc = nhl[nhl["is_holdout"] == 0].copy()
    if len(disc) == 0:
        raise RuntimeError("no discovery rows")
    assert (disc["placed_date"] < HOLDOUT_START).all(), "discovery contains holdout dates"
    led, ref_rows, ref_cal, band_tables, frozen, manifest, disc_model = run_primary_discovery(nhl)
    price_led, price_ref, price_desc, frozen_price = run_price_discovery(nhl)
    k_led, k_desc, k_ref = run_kalshi85()
    h_led, h_desc, h_ref = run_hist_realvig()

    led.to_csv(OUT / "primary_variant_ledger_discovery.csv", index=False)
    pd.DataFrame(ref_rows).to_csv(OUT / "primary_reference_discovery.csv", index=False)
    pd.DataFrame(ref_cal).to_csv(OUT / "primary_existing_cal_reference_discovery.csv", index=False)
    price_led.to_csv(OUT / "price_recal_ledger_discovery.csv", index=False)
    pd.DataFrame(price_ref).to_csv(OUT / "price_recal_reference_discovery.csv", index=False)
    k_led.to_csv(OUT / "support_kalshi85_ledger.csv", index=False)
    h_led.to_csv(OUT / "support_hist_realvig_ledger.csv", index=False)
    (OUT / "frozen_maps.json").write_text(json.dumps(frozen, allow_nan=True))
    (OUT / "frozen_maps_price.json").write_text(json.dumps(frozen_price, allow_nan=True))
    (OUT / "frozen_manifest.json").write_text(json.dumps(manifest, indent=1, allow_nan=True))

    disc_price = nhl[(nhl["is_holdout"] == 0) & (nhl["live_seg"] != "live")].copy()
    disc_price["p"] = disc_price["price"]
    band_price = band_table(disc_price, "y", "p", "price")

    summary = {
        "study": "GB200-016", "theme": "H_calibration", "sport": "NHL", "research_only": True,
        "discovery_only": True,
        "universe": {
            "real_model_nhl_rows": int(nhl["model_p_num"].notna().sum()),
            "real_all_nhl_rows": int(len(nhl)),
            "discovery_model_rows": int(len(disc_model)),
            "discovery_model_dates": int(disc_model["placed_date"].nunique()),
            "discovery_model_games": int(disc_model["game"].nunique()),
            "discovery_model_date_min": str(disc_model["placed_date"].min()),
            "discovery_model_date_max": str(disc_model["placed_date"].max()),
            "discovery_model_band80_95_rows": int(((disc_model["price"] >= 0.80) & (disc_model["price"] < 0.95)).sum()),
            "discovery_pregame_price_rows": int(len(disc_price)),
            "discovery_pregame_band80_95_rows": int(((disc_price["price"] >= 0.80) & (disc_price["price"] < 0.95)).sum()),
        },
        "variant_counts": {
            "primary_variants": int(manifest["primary"]["n_variants"]),
            "primary_variant_slice_tests": int(len(led)),
            "price_recal_variants": int(len(price_led) // 2),
            "price_recal_variant_slice_tests": int(len(price_led)),
            "kalshi85_variants": int(len(k_led)),
            "hist_realvig_variants": int(len(h_led) // 2),
            "hist_realvig_variant_slice_tests": int(len(h_led)),
            "total_fitted_variants": int(len(led) // 2 + len(price_led) // 2 + len(k_led) + len(h_led) // 2),
            "total_tests_logged": int(len(led) + len(price_led) + len(k_led) + len(h_led)),
        },
        "primary_mt": {
            "bh_q10_pass_vs_raw": int((led["bh_q_raw"] <= 0.10).sum()),
            "bh_q10_pass_vs_price": int((led["bh_q_price"] <= 0.10).sum()),
            "bonf05_pass_vs_raw": int(led["bonf05_raw"].sum()),
            "bonf05_pass_vs_price": int(led["bonf05_price"].sum()),
            "candidates_all": manifest["primary"]["candidates_all"],
            "candidates_band80_95": manifest["primary"]["candidates_band80_95"],
        },
        "price_recal_mt": {
            "bh_q10_pass": int((price_led["bh_q_raw"] <= 0.10).sum()),
            "bonf05_pass": int(price_led["bonf05_raw"].sum()),
            "candidates_all": price_led[(price_led["slice"] == "all") & price_led["disc_candidate"]]["variant_id"].tolist(),
            "candidates_band80_95": price_led[(price_led["slice"] == "band80_95") & price_led["disc_candidate"]]["variant_id"].tolist(),
            "top_by_d_brier_all": price_led[price_led["slice"] == "all"].sort_values("d_brier_vs_price", ascending=False)
                .head(5)[["variant_id", "n_eval", "d_brier_vs_price", "p_cons_price", "bh_q_raw", "folds_pos_price", "folds_valid_price"]]
                .round(6).to_dict("records"),
            "top_by_d_brier_band": price_led[price_led["slice"] == "band80_95"].sort_values("d_brier_vs_price", ascending=False)
                .head(5)[["variant_id", "n_eval", "d_brier_vs_price", "p_cons_price", "bh_q_raw", "folds_pos_price", "folds_valid_price"]]
                .round(6).to_dict("records"),
        },
        "kalshi85_mt": {
            "variants": int(len(k_led)),
            "bh_q10_pass": int((k_led["bh_q_raw"] <= 0.10).sum()),
            "bonf05_pass": int(k_led["bonf05_raw"].sum()),
            "top_by_d_brier": k_led.sort_values("d_brier_vs_raw", ascending=False)
                .head(5)[["variant_id", "n_eval", "d_brier_vs_raw", "p_cons_raw", "bh_q_raw", "folds_pos_raw", "folds_valid_raw"]]
                .round(6).to_dict("records"),
        },
        "hist_realvig_mt": {
            "tests": int(len(h_led)),
            "bh_q10_pass_vs_raw": int((h_led["bh_q_raw"] <= 0.10).sum()),
            "bh_q10_pass_vs_price": int((h_led["bh_q_price"] <= 0.10).sum()),
            "bonf05_pass_vs_raw": int(h_led["bonf05_raw"].sum()),
            "bonf05_pass_vs_price": int(h_led["bonf05_price"].sum()),
            "top_by_d_brier_vs_raw": h_led.sort_values("d_brier_vs_raw", ascending=False)
                .head(5)[["variant_id", "slice", "n_eval", "d_brier_vs_raw", "d_brier_vs_price", "p_cons_raw", "bh_q_raw"]]
                .round(6).to_dict("records"),
        },
        "primary_band_table_discovery": band_tables,
        "price_band_table_discovery": band_price,
        "discovery_all_pregame_hit_minus_price": {
            "n": int(len(disc_price)), "hit": float(disc_price["y"].mean()),
            "price_mean": float(disc_price["price"].mean()),
            "gap": float((disc_price["y"] - disc_price["price"]).mean()),
            "p_game": cluster_p(disc_price["y"].values - disc_price["price"].values, disc_price["game"].values),
            "p_date": cluster_p(disc_price["y"].values - disc_price["price"].values, disc_price["date"].values),
        },
        "price_recal_descriptive": price_desc,
        "price_recal_reference": price_ref,
        "kalshi85_descriptive": k_desc,
        "kalshi85_reference": k_ref,
        "hist_realvig_descriptive": h_desc,
        "hist_realvig_reference": h_ref,
        "top_primary_by_d_brier_vs_price": led[led["slice"] == "all"].sort_values("d_brier_vs_price", ascending=False)
            .head(8)[["variant_id", "n_eval", "d_brier_vs_raw", "d_brier_vs_price", "p_cons_price", "bh_q_price",
                       "folds_pos_price", "folds_valid_price", "fold_stable_price"]].round(6).to_dict("records"),
        "top_primary_by_d_brier_vs_raw": led[led["slice"] == "all"].sort_values("d_brier_vs_raw", ascending=False)
            .head(8)[["variant_id", "n_eval", "d_brier_vs_raw", "d_brier_vs_price", "p_cons_raw", "bh_q_raw",
                       "folds_pos_raw", "folds_valid_raw", "fold_stable_raw"]].round(6).to_dict("records"),
    }
    (OUT / "discovery_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=True, default=str))
    print(json.dumps({"ok": True, "phase": "discovery", "variant_counts": summary["variant_counts"],
                      "primary_candidates": {k: v for k, v in summary["primary_mt"].items() if k.startswith("candidates")},
                      "price_candidates": summary["price_recal_mt"]["candidates_all"]}, default=str))


# ----------------------------------------------------------------------------- holdout (frozen once)
def run_holdout():
    nhl = prep_real_legs()
    hold = nhl[nhl["is_holdout"] == 1].copy()
    if len(hold) == 0:
        raise RuntimeError("no holdout rows")
    assert (hold["placed_date"] >= HOLDOUT_START).all(), "holdout contains pre-holdout dates"
    hold = hold.sort_values(["placed_date", "game", "market_ticker", "side"]).reset_index(drop=True)

    def art(name):
        for base in [OUT, HERE, HERE / "out"]:
            p = base / name
            if p.exists():
                return p
        raise FileNotFoundError(name)
    frozen = json.loads(art("frozen_maps.json").read_text())
    frozen_price = json.loads(art("frozen_maps_price.json").read_text())
    disc_led = pd.read_csv(art("primary_variant_ledger_discovery.csv"))
    price_disc_led = pd.read_csv(art("price_recal_ledger_discovery.csv"))

    # ---- primary model maps on holdout rows where model_p exists
    hold_m = hold[hold["model_p_num"].notna()].copy().reset_index(drop=True)
    hold_m["p"] = hold_m["model_p_num"].astype(float)
    bmask = (hold_m["price"].values >= 0.80) & (hold_m["price"].values < 0.95)
    slices = [("all", np.ones(len(hold_m), dtype=bool)), ("band80_95", bmask)]
    model_rows = []
    for v in frozen["variants"]:
        pred = apply_grouped(v["map"], hold_m)
        for sname, mask in slices:
            sub = hold_m.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, pred[mask])
            row = {"family": "primary_real_model", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v.get("group_col") else ""}
            row.update(m)
            model_rows.append(row)
    hled = pd.DataFrame(model_rows)
    hled["holdout_d_brier_vs_raw"] = hled["d_brier_vs_raw"]
    hled["holdout_d_brier_vs_price"] = hled["d_brier_vs_price"]
    hled = hled.rename(columns={
        "n_eval": "holdout_n", "games": "holdout_games", "dates": "holdout_dates",
        "hit": "holdout_hit", "price_mean": "holdout_price_mean", "pred_mean": "holdout_pred_mean",
        "brier_var": "holdout_brier_var", "brier_raw": "holdout_brier_raw", "brier_price": "holdout_brier_price",
        "ll_var": "holdout_ll_var", "ll_raw": "holdout_ll_raw", "ll_price": "holdout_ll_price",
    })
    dcols = disc_led.copy().add_prefix("disc_")
    dcols = dcols.rename(columns={"disc_variant_id": "variant_id", "disc_slice": "slice"})
    merge_cols = ["variant_id", "slice", "n_eval", "hit", "price_mean", "brier_var", "brier_raw", "brier_price",
                  "ll_var", "ll_raw", "ll_price", "d_brier_vs_raw", "d_brier_vs_price", "p_cons_raw", "p_cons_price",
                  "bh_q_raw", "bh_q_price", "bonf05_raw", "bonf05_price", "folds_pos_raw", "folds_valid_raw",
                  "folds_pos_price", "folds_valid_price", "fold_stable_raw", "fold_stable_price",
                  "disc_candidate", "fold_d_raw", "fold_d_price", "fold_ns"]
    dcols = dcols[[c for c in dcols.columns if c.replace("disc_", "") in merge_cols or c in ("variant_id", "slice")]]
    merged = dcols.merge(hled, on=["variant_id", "slice"], how="left")

    def verdict_model(r):
        if not np.isfinite(r.get("disc_n_eval", np.nan)) or r["disc_n_eval"] < 50:
            return "INCONCLUSIVE"
        if not bool(r.get("disc_disc_candidate", False)):
            return "NOT CONFIRMED"
        if not np.isfinite(r.get("holdout_n", np.nan)) or r["holdout_n"] < 20:
            return "INCONCLUSIVE"
        return "CONFIRMED" if r["holdout_d_brier_vs_price"] > 0 else "NOT CONFIRMED"
    merged["verdict"] = merged.apply(verdict_model, axis=1)
    merged.to_csv(OUT / "primary_final_ledger.csv", index=False)

    # ---- frozen price maps scored ONCE on holdout (all pregame holdout rows)
    hold_p = hold[hold["live_seg"] != "live"].copy().reset_index(drop=True)
    hold_p["p"] = hold_p["price"].astype(float)
    pbmask = (hold_p["price"].values >= 0.80) & (hold_p["price"].values < 0.95)
    pslices = [("all", np.ones(len(hold_p), dtype=bool)), ("band80_95", pbmask)]
    price_rows = []
    for v in frozen_price["variants"]:
        pred = apply_grouped(v["map"], hold_p)
        for sname, mask in pslices:
            sub = hold_p.loc[mask].reset_index(drop=True)
            m = evaluate_preds(sub, pred[mask])
            row = {"family": "support_realprice_recal", "sport": "NHL", "slice": sname,
                   "variant_id": v["id"], "method": v["method"], "grouping": v["grouping"],
                   "group_col": v["group_col"] if v.get("group_col") else ""}
            row.update(m)
            price_rows.append(row)
    phled = pd.DataFrame(price_rows)
    phled["holdout_d_brier_vs_raw"] = phled["d_brier_vs_raw"]
    phled["holdout_d_brier_vs_price"] = phled["d_brier_vs_price"]
    phled = phled.rename(columns={
        "n_eval": "holdout_n", "games": "holdout_games", "dates": "holdout_dates",
        "hit": "holdout_hit", "price_mean": "holdout_price_mean", "pred_mean": "holdout_pred_mean",
        "brier_var": "holdout_brier_var", "brier_raw": "holdout_brier_raw", "brier_price": "holdout_brier_price",
        "ll_var": "holdout_ll_var", "ll_raw": "holdout_ll_raw", "ll_price": "holdout_ll_price",
    })
    pdcols = price_disc_led.copy().add_prefix("disc_")
    pdcols = pdcols.rename(columns={"disc_variant_id": "variant_id", "disc_slice": "slice"})
    pdcols = pdcols[[c for c in pdcols.columns if c.replace("disc_", "") in merge_cols or c in ("variant_id", "slice")]]
    pmerged = pdcols.merge(phled, on=["variant_id", "slice"], how="left")

    def verdict_price(r):
        if not np.isfinite(r.get("disc_n_eval", np.nan)) or r["disc_n_eval"] < 50:
            return "INCONCLUSIVE"
        if not bool(r.get("disc_disc_candidate", False)):
            return "NOT CONFIRMED"
        if not np.isfinite(r.get("holdout_n", np.nan)) or r["holdout_n"] < 20:
            return "INCONCLUSIVE"
        return "CONFIRMED" if r["holdout_d_brier_vs_price"] > 0 else "NOT CONFIRMED"
    pmerged["verdict"] = pmerged.apply(verdict_price, axis=1)
    pmerged.to_csv(OUT / "price_recal_final_ledger.csv", index=False)

    # holdout references (all holdout + model holdout)
    ref_rows = []
    for label, df in [("holdout_all_rows", hold), ("holdout_model_rows", hold_m)]:
        if label == "holdout_model_rows":
            df2 = df.copy()
            df2["p"] = df2["model_p_num"].astype(float)
        else:
            df2 = df.copy()
            df2["p"] = df2["price"].astype(float)
        for sname, mask in [("all", np.ones(len(df2), bool)),
                            ("band80_95", (df2["price"].values >= 0.80) & (df2["price"].values < 0.95))]:
            sub = df2.loc[mask].reset_index(drop=True)
            if len(sub) == 0:
                continue
            y = sub["y"].values
            pp = np.clip(sub["price"].values, 0.001, 0.999)
            pr = np.clip(sub["p"].values, 0.001, 0.999)
            d = y - sub["price"].values
            rec = {
                "reference": label, "slice": sname, "n": int(len(sub)),
                "games": int(sub["game"].nunique()), "dates": int(sub["date"].nunique()),
                "hit": float(y.mean()), "price_mean": float(sub["price"].mean()),
                "pred_mean": float(sub["p"].mean()),
                "gap_hit_minus_price": float(d.mean()),
                "brier_height": float(np.mean((pp - y) ** 2)),
                "brier_pred": float(np.mean((pr - y) ** 2)),
                "ll_price": logloss(y, pp), "ll_pred": logloss(y, pr),
                "p_game_hit_minus_price": cluster_p(d, sub["game"].values),
                "p_date_hit_minus_price": cluster_p(d, sub["date"].values),
            }
            ref_rows.append(rec)
    pd.DataFrame(ref_rows).to_csv(OUT / "holdout_references.csv", index=False)

    band_table_h = band_table(hold_m, "y", "p", "price") if len(hold_m) else []
    model_bin_h = model_bin_table(hold_m, "y", "p", "price") if len(hold_m) else []
    hold_price_band = band_table(hold_p, "y", "p", "price")
    by_mtype = []
    hb = hold_m[bmask] if len(hold_m) else hold_m
    for mt, sub in hb.groupby("mtype"):
        d = sub["y"].values - sub["price"].values
        by_mtype.append({
            "mtype": str(mt), "n": int(len(sub)), "games": int(sub["game"].nunique()),
            "hit": float(sub["y"].mean()), "price_mean": float(sub["price"].mean()),
            "gap_hit_minus_price": float(d.mean()),
            "p_game_hit_minus_price": cluster_p(d, sub["game"].values),
        })

    summary = {
        "study": "GB200-016", "theme": "H_calibration", "sport": "NHL", "research_only": True,
        "holdout_scored_once": True,
        "holdout": {
            "rows": int(len(hold)), "dates": sorted(hold["placed_date"].unique().tolist()),
            "games": int(hold["game"].nunique()),
            "band80_95_rows": int(((hold["price"] >= 0.80) & (hold["price"] < 0.95)).sum()),
            "model_p_rows": int(hold["model_p_num"].notna().sum()),
            "cal_p_rows": int(hold["cal_p_num"].notna().sum()),
            "model_maps_scorable": bool(hold["model_p_num"].notna().any()),
        },
        "verdict_counts_all_slice": merged[merged["slice"] == "all"]["verdict"].value_counts().to_dict(),
        "verdict_counts_band80_95_slice": merged[merged["slice"] == "band80_95"]["verdict"].value_counts().to_dict(),
        "price_verdict_counts_all_slice": pmerged[pmerged["slice"] == "all"]["verdict"].value_counts().to_dict(),
        "price_verdict_counts_band80_95_slice": pmerged[pmerged["slice"] == "band80_95"]["verdict"].value_counts().to_dict(),
        "confirmed_variants_model": merged[merged["verdict"] == "CONFIRMED"][["variant_id", "slice"]].to_dict("records"),
        "confirmed_variants_price": pmerged[pmerged["verdict"] == "CONFIRMED"][["variant_id", "slice"]].to_dict("records"),
        "holdout_band_table": band_table_h,
        "holdout_model_bin_table": model_bin_h,
        "holdout_price_band_table": hold_price_band,
        "holdout_by_mtype_band80_95": by_mtype,
        "holdout_references": ref_rows,
    }
    (OUT / "holdout_summary.json").write_text(json.dumps(summary, indent=1, allow_nan=True, default=str))
    print(json.dumps({"ok": True, "phase": "holdout", "verdicts_all": summary["verdict_counts_all_slice"],
                      "verdicts_band": summary["verdict_counts_band80_95_slice"],
                      "price_verdicts_all": summary["price_verdict_counts_all_slice"],
                      "price_verdicts_band": summary["price_verdict_counts_band80_95_slice"]}, default=str))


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
