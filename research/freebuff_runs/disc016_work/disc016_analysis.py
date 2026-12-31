#!/usr/bin/env python3
"""DISC-016: TTE calibration drift on Kalshi prop legs (Agent37 compute-plane)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/freebuff_runs/disc016_work"))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/disc016_work/out"))
OUT.mkdir(parents=True, exist_ok=True)
SEED = 20261230
B = 1000
BINS = ["gt60", "m10_60", "lt10"]
RNG = np.random.default_rng(SEED)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def fit_platt(p, y, ridge=1.0):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, dtype=float)
    x = logit(p)
    n = max(len(p), 1)
    a, b = 0.0, 1.0
    for _ in range(12):
        z = a + b * x
        pr = sigmoid(z)
        w = pr * (1.0 - pr)
        r = pr - y
        h00 = np.mean(w) + ridge / n
        h01 = np.mean(w * x)
        h11 = np.mean(w * x * x) + ridge / n
        det = h00 * h11 - h01 * h01
        if det <= 1e-12:
            break
        g0 = np.mean(r) + ridge * a / n
        g1 = np.mean(r * x) + ridge * (b - 1.0) / n
        da = (h11 * g0 - h01 * g1) / det
        db = (-h01 * g0 + h00 * g1) / det
        a = float(np.clip(a - da, -3.0, 3.0))
        b = float(np.clip(b - db, 0.2, 3.0))
    return np.array([a, b], dtype=float)


def pred_platt(th, p):
    return sigmoid(th[0] + th[1] * logit(p))


def fit_beta(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, dtype=float)
    lp, lq = np.log(p), np.log1p(-p)

    def obj(th):
        al, be = th
        z = al * lp - be * lq
        return np.mean(np.logaddexp(0, z) - y * z)

    r = minimize(obj, [1.0, 1.0], method="L-BFGS-B", bounds=[(0.25, 3.0), (0.25, 3.0)])
    return np.array(r.x, dtype=float)


def pred_beta(th, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return sigmoid(th[0] * np.log(p) - th[1] * np.log1p(-p))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return float(-np.mean(np.asarray(y, float) * np.log(p) + (1 - np.asarray(y, float)) * np.log1p(-p)))


def bh(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank, idx in enumerate(order[::-1]):
        k = m - rank
        prev = min(prev, p[idx] * m / k)
        q[idx] = prev
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    prev = 0.0
    for k, idx in enumerate(order):
        prev = max(prev, (m - k) * p[idx])
        adj[idx] = min(1.0, prev)
    return adj


def cluster_boot(dates, fn, B=B, seed=SEED):
    """Date-cluster percentile bootstrap of an arbitrary vector statistic fn(mask)."""
    rng = np.random.default_rng(seed)
    dates = np.asarray(dates)
    uniq = np.unique(dates)
    idx_by_date = {d: np.where(dates == d)[0] for d in uniq}
    point = np.asarray(fn(np.ones(len(dates), dtype=bool)), dtype=float)
    nd = len(uniq)
    draws = np.empty((B, point.size), dtype=float)
    for b in range(B):
        pick = rng.integers(0, nd, nd)
        idx = np.concatenate([idx_by_date[uniq[j]] for j in pick])
        m = np.zeros(len(dates), dtype=bool)
        m[idx] = True
        try:
            draws[b] = np.asarray(fn(m), dtype=float)
        except Exception:
            draws[b] = np.nan
    lo = np.nanpercentile(draws, 2.5, axis=0)
    hi = np.nanpercentile(draws, 97.5, axis=0)
    p = np.nanmean(np.abs(draws - point[None, :]) >= np.abs(point[None, :]), axis=0)
    p = np.clip(p, 1.0 / B, 1.0)
    return {"point": point.tolist(), "ci_lo": lo.tolist(), "ci_hi": hi.tolist(), "p": p.tolist(),
            "n_dates": int(nd)}


def band_a(p, mode):
    if mode == "consensus":
        return np.where(p < 0.45, "A", np.where(p < 0.55, "B", np.where(p < 0.70, "C", "D")))
    return np.where(p < 0.70, "A", np.where(p < 0.85, "B", np.where(p < 0.95, "C", "D")))


def fit_fbq033_style(df, pcol="ask", ycol="hit", global_th=None, min_n=200):
    """FBQ-033 faithful reconstruction: sport x stat x side x price-band Platt map, ridge-shrunk to global."""
    gth = global_th if global_th is not None else fit_platt(df[pcol].values, df[ycol].values)
    cells = {}
    key = df["sport"].astype(str) + "|" + df["stat"].astype(str) + "|" + df["side"].astype(str) + "|" + df["band"].astype(str)
    for k, g in df.groupby(key, sort=False):
        if len(g) >= min_n:
            th = fit_platt(g[pcol].values, g[ycol].values, ridge=2.0)
            w = min(1.0, (len(g) - min_n) / (4.0 * min_n))
            cells[k] = gth * (1 - w) + th * w
    return {"global": gth, "cells": cells}


def pred_fbq033_style(m, df, pcol="ask"):
    key = df["sport"].astype(str) + "|" + df["stat"].astype(str) + "|" + df["side"].astype(str) + "|" + df["band"].astype(str)
    p = np.asarray(df[pcol], float)
    out = pred_platt(m["global"], p)
    for k, idx in enumerate(key):
        th = m["cells"].get(k)
        if th is not None:
            out[idx] = pred_platt(th, p[idx])
    return out


def stat_from_key(series, market_type, market=""):
    s = str(series).upper()
    mt = str(market_type).lower()
    m = str(market).lower()
    if "3PT" in s or "threes" in m or "3pm" in m:
        return "threes"
    if "REB" in s or "rebound" in m:
        return "rebounds"
    if "AST" in s or "assist" in m:
        return "assists"
    if "PTS" in s or "points" in m:
        return "points"
    if "SOG" in s or "shots_on_goal" in m:
        return "sog"
    if "TOTAL" in s or mt == "total":
        return "total"
    if "SPREAD" in s or mt == "spread":
        return "spread"
    return "moneyline"


def main():
    f3 = pd.read_csv(IN / "f3_selected.csv.gz")
    cons = pd.read_csv(IN / "consensus_selected.csv.gz")
    f3["stat"] = [stat_from_key(s, mt) for s, mt in zip(f3["series"], f3["market_type"])]
    f3["band"] = band_a(f3["ask"].values, "f3")
    f3["is_prop"] = f3["market_type"].astype(str).str.startswith("prop_")
    cons["stat"] = [stat_from_key("", "", m) for m in cons["market"]]
    cons["side"] = "over"
    cons["band"] = band_a(cons["p"].values, "consensus")
    cons["ask"] = cons["p"]
    cons["hit"] = cons["outcome"].astype(float)

    out = {"seed": SEED, "B": B}

    # ---------- Coverage ----------
    out["coverage"] = {
        "f3_rows": int(len(f3)), "f3_tickers": int(f3.ticker.nunique()),
        "f3_dates": int(f3.slate_date.nunique()),
        "f3_bins": {k: int(v) for k, v in f3["bin"].value_counts().items()},
        "f3_prop_rows": int(f3.is_prop.sum()),
        "f3_prop_tickers": int(f3.loc[f3.is_prop, "ticker"].nunique()),
        "f3_prop_dates": int(f3.loc[f3.is_prop, "slate_date"].nunique()),
        "f3_prop_bins": {k: int(v) for k, v in f3.loc[f3.is_prop, "bin"].value_counts().items()},
        "f3_lt10_by_side": {k: int(v) for k, v in f3.loc[f3["bin"].eq("lt10"), "side"].value_counts().items()},
        "f3_m10_60_by_side": {k: int(v) for k, v in f3.loc[f3["bin"].eq("m10_60"), "side"].value_counts().items()},
        "consensus_rows": int(len(cons)),
        "consensus_dates": int(cons.slate_date.nunique()),
        "consensus_seasons_bins": {f"{s}|{b}": int(v) for (s, b), v in
                                   cons.groupby(["season", "bin"]).size().items()},
    }

    # ---------- Panel A: multi-season consensus calibration walk-forward ----------
    panelA = {}
    confirm_A = []
    cons["slate_date"] = cons["slate_date"].astype(str)
    cons = cons[~cons["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    folds_A = [
        ("2025-26", ["2023-24", "2024-25"]),
        ("2026-27", ["2024-25", "2025-26"]),
        ("2024-25_secondary", ["2023-24"]),
    ]
    for testname, trainseasons in folds_A:
        ts = "2024-25" if testname.startswith("2024-25") else testname
        tr = cons[cons.season.isin(trainseasons)]
        te = cons[cons.season.eq(ts)]
        if len(tr) < 500 or len(te) < 500:
            continue
        gth = fit_platt(tr.p.values, tr.hit.values)
        tte_th = {b: fit_platt(g.p.values, g.hit.values) for b, g in tr.groupby("bin")}
        beta_th = {b: fit_beta(g.p.values, g.hit.values) for b, g in tr.groupby("bin")}
        fmap = fit_fbq033_style(tr, pcol="p", ycol="hit", global_th=gth)
        y = te.hit.values
        p = te.p.values
        preds = {
            "raw": p,
            "global_platt": pred_platt(gth, p),
            "fbq033_style_map": pred_fbq033_style(fmap, te, pcol="p"),
            "tte_beta": np.array([pred_beta(beta_th[b], pv) for b, pv in zip(te["bin"], p)]),
        }
        preds["tte_platt"] = np.array([pred_platt(tte_th[b], pv) for b, pv in zip(te["bin"], p)])
        res = {"train_seasons": trainseasons, "test_season": ts,
               "train_rows": int(len(tr)), "test_rows": int(len(te)),
               "test_dates": int(te.slate_date.nunique()),
               "train_slopes": {b: [float(x) for x in th] for b, th in tte_th.items()},
               "train_global_slope": [float(x) for x in gth],
               "brier": {k: brier(v, y) for k, v in preds.items()},
               "logloss": {k: logloss(v, y) for k, v in preds.items()},
               "bins": {}, "tests": {}}
        # per-bin calibration departure and slope/gap
        for b in BINS:
            mb = te["bin"].eq(b).values
            if mb.sum() < 100:
                continue
            def stat_fn(mask, mb=mb, y=y, p=p, pred=preds["tte_platt"]):
                mm = mask & mb
                if mm.sum() < 50:
                    return np.array([np.nan, np.nan, np.nan])
                return np.array([float(np.mean(y[mm] - p[mm])), float(np.mean(y[mm] - p[mm])),
                                 float(brier(pred[mm], y[mm]) - brier(p[mm], y[mm]))])
            cb = cluster_boot(te.slate_date.values, stat_fn, seed=SEED + len(confirm_A))
            res["bins"][b] = {
                "n": int(mb.sum()), "dates": int(te.loc[mb, "slate_date"].nunique()),
                "mean_p": float(np.mean(p[mb])), "hit_rate": float(np.mean(y[mb])),
                "departure_hit_minus_p": cb["point"][0],
                "departure_ci": [cb["ci_lo"][0], cb["ci_hi"][0]], "departure_p": cb["p"][0],
                "brier_delta_tte_vs_raw": cb["point"][2],
                "brier_delta_ci": [cb["ci_lo"][2], cb["ci_hi"][2]],
            }
            confirm_A.append({"fold": testname, "test": f"departure_{b}",
                              "est": cb["point"][0], "ci": [cb["ci_lo"][0], cb["ci_hi"][0]], "p": cb["p"][0]})
        # slope gaps via date bootstrap on slope fit within test? Fit slopes on test bootstrap for diagnostic
        def slope_fn(mask, te=te):
            sub = te.loc[mask]
            out_s = []
            for b in BINS:
                g = sub[sub["bin"].eq(b)]
                out_s.append(float(fit_platt(g.p.values, g.hit.values)[1]) if len(g) >= 100 else np.nan)
            out_s.append(out_s[2] - out_s[0])
            out_s.append(out_s[1] - out_s[0])
            return np.array(out_s)
        csl = cluster_boot(te.slate_date.values, slope_fn, seed=SEED + 100 + len(confirm_A))
        res["tests"]["slopes_bootstrap"] = dict(zip(["b_gt60", "b_m10_60", "b_lt10", "gap_lt10_gt60", "gap_m10_60_gt60"],
                                                   [{"est": e, "ci": [lo, hi], "p": pv}
                                                    for e, lo, hi, pv in zip(csl["point"], csl["ci_lo"], csl["ci_hi"], csl["p"])]))
        for j, nm in [(3, "gap_lt10_gt60"), (4, "gap_m10_60_gt60")]:
            confirm_A.append({"fold": testname, "test": nm, "est": csl["point"][j],
                              "ci": [csl["ci_lo"][j], csl["ci_hi"][j]], "p": csl["p"][j]})
        # Brier deltas vs baselines
        for base in ["raw", "global_platt", "fbq033_style_map"]:
            def bfn(mask, y=y, pred=preds["tte_platt"], basep=preds[base]):
                return np.array([brier(pred[mask], y[mask]) - brier(basep[mask], y[mask])])
            cb = cluster_boot(te.slate_date.values, bfn, seed=SEED + 200 + len(confirm_A))
            res["tests"][f"brier_tte_vs_{base}"] = {"est": cb["point"][0], "ci": [cb["ci_lo"][0], cb["ci_hi"][0]], "p": cb["p"][0]}
            if base in ("global_platt", "fbq033_style_map"):
                confirm_A.append({"fold": testname, "test": f"brier_tte_vs_{base}",
                                  "est": cb["point"][0], "ci": [cb["ci_lo"][0], cb["ci_hi"][0]], "p": cb["p"][0]})
        # price-band departure in lt10
        lt = te[te["bin"].eq("lt10")]
        res["lt10_bands"] = {}
        for bd, g in lt.groupby("band"):
            if len(g) < 100:
                continue
            cb = cluster_boot(g.slate_date.values,
                              lambda m, yy=g.hit.values, pp=g.p.values: np.array([float(np.mean(yy[m] - pp[m]))]),
                              seed=SEED + 300 + len(confirm_A))
            res["lt10_bands"][bd] = {"n": int(len(g)), "dates": int(g.slate_date.nunique()),
                                     "departure": cb["point"][0], "ci": [cb["ci_lo"][0], cb["ci_hi"][0]], "p": cb["p"][0]}
        panelA[testname] = res
    confirm_A = [t for t in confirm_A if np.isfinite(t["est"]) and np.isfinite(t["p"])]
    if confirm_A:
        q = bh([t["p"] for t in confirm_A])
        h = holm([t["p"] for t in confirm_A])
        for t, qq, hh in zip(confirm_A, q, h):
            t["bh_q"] = float(qq)
            t["holm_p"] = float(hh)
    out["panelA_consensus"] = {"folds": panelA, "confirmatory_family": confirm_A}

    # ---------- Panel B: executable real Kalshi asks ----------
    all_dates = sorted(f3.slate_date.unique())
    panelB = {}
    confirm_B = []
    # Strict walk-forward folds: train only earlier dates, >=14 held-out ET dates
    folds_B = [
        ("F1", all_dates[:8], all_dates[8:]),      # 8 train / 14 test
        ("F2", all_dates[:12], all_dates[12:]),    # 12 train / 10 test (secondary, <14)
        ("F3", all_dates[:11], all_dates[11:]),    # 11 train / 11 test (secondary, <14)
    ]
    for fname, trd, ted in folds_B:
        tr = f3[f3.slate_date.isin(trd)]
        te = f3[f3.slate_date.isin(ted)]
        pcol = "ask"
        gth = fit_platt(tr[pcol].values, tr.hit.values)
        tte_th = {b: fit_platt(g[pcol].values, g.hit.values) for b, g in tr.groupby("bin")}
        beta_th = {b: fit_beta(g[pcol].values, g.hit.values) for b, g in tr.groupby("bin")}
        fmap = fit_fbq033_style(tr, pcol=pcol, ycol="hit", global_th=gth)
        y = te.hit.values
        p = te[pcol].values
        fee = te.fee.values
        preds = {
            "raw": p,
            "global_platt": pred_platt(gth, p),
            "fbq033_style_map": pred_fbq033_style(fmap, te, pcol=pcol),
            "tte_beta": np.array([pred_beta(beta_th[b], pv) for b, pv in zip(te["bin"], p)]),
        }
        preds["tte_platt"] = np.array([pred_platt(tte_th[b], pv) for b, pv in zip(te["bin"], p)])
        res = {"train_dates": len(trd), "test_dates": len(ted),
               "train_rows": int(len(tr)), "test_rows": int(len(te)),
               "train_slopes": {b: [float(x) for x in th] for b, th in tte_th.items()},
               "brier": {k: brier(v, y) for k, v in preds.items()},
               "logloss": {k: logloss(v, y) for k, v in preds.items()},
               "bins": {}, "slices": {}, "tests": {}}
        for base in ["raw", "global_platt", "fbq033_style_map"]:
            def bfn(mask, y=y, pred=preds["tte_platt"], basep=preds[base]):
                return np.array([brier(pred[mask], y[mask]) - brier(basep[mask], y[mask])])
            cb = cluster_boot(te.slate_date.values, bfn, seed=SEED + 400 + len(confirm_B))
            res["tests"][f"brier_tte_vs_{base}"] = {"est": cb["point"][0], "ci": [cb["ci_lo"][0], cb["ci_hi"][0]], "p": cb["p"][0]}
        # prop-only brier comparison
        prop = te.is_prop.values
        for k in ["raw", "global_platt", "fbq033_style_map", "tte_platt"]:
            res["tests"][f"prop_brier_{k}"] = brier(preds[k][prop], y[prop])
        # bin x side summary and fee-adjusted ROI
        for b in BINS:
            for sd in ["yes", "no"]:
                mb = (te["bin"].eq(b) & te.side.eq(sd)).values
                if mb.sum() < 50:
                    res["bins"][f"{b}|{sd}"] = {"n": int(mb.sum())}
                    continue
                def sfn(mask, mb=mb, y=y, p=p, fee=fee, pred=preds["tte_platt"]):
                    mm = mask & mb
                    if mm.sum() < 20:
                        return np.array([np.nan] * 4)
                    roi = (y[mm] - p[mm] - fee[mm])
                    return np.array([float(np.mean(y[mm] - p[mm])), float(np.mean(roi)),
                                     float(np.mean(roi - 0.01)), float(brier(pred[mm], y[mm]) - brier(p[mm], y[mm]))])
                cb = cluster_boot(te.slate_date.values, sfn, seed=SEED + 500 + len(confirm_B))
                res["bins"][f"{b}|{sd}"] = {
                    "n": int(mb.sum()), "dates": int(te.loc[mb, "slate_date"].nunique()),
                    "mean_ask": float(np.mean(p[mb])), "hit_rate": float(np.mean(y[mb])),
                    "departure_hit_minus_ask": cb["point"][0], "departure_ci": [cb["ci_lo"][0], cb["ci_hi"][0]],
                    "roi_post_fee": cb["point"][1], "roi_ci": [cb["ci_lo"][1], cb["ci_hi"][1]], "roi_p": cb["p"][1],
                    "roi_post_fee_1c": cb["point"][2], "roi_1c_ci": [cb["ci_lo"][2], cb["ci_hi"][2]],
                    "brier_delta": cb["point"][3],
                }
                if fname == "F1" and sd == "no":
                    confirm_B.append({"fold": fname, "test": f"no_roi_{b}",
                                      "est": cb["point"][1], "ci": [cb["ci_lo"][1], cb["ci_hi"][1]], "p": cb["p"][1]})
        # Pre-registered NO-side high-ask slices (C/D) by bin
        for b in BINS:
            mb = (te["bin"].eq(b) & te.side.eq("no") & te["band"].isin(["C", "D"])).values
            if mb.sum() < 50:
                res["slices"][f"noCD|{b}"] = {"n": int(mb.sum())}
                continue
            def sfn(mask, mb=mb, y=y, p=p, fee=fee):
                mm = mask & mb
                if mm.sum() < 20:
                    return np.array([np.nan, np.nan, np.nan])
                roi = y[mm] - p[mm] - fee[mm]
                return np.array([float(np.mean(roi)), float(np.mean(roi - 0.01)), float(np.mean(y[mm] - p[mm]))])
            cb = cluster_boot(te.slate_date.values, sfn, seed=SEED + 700 + len(confirm_B))
            res["slices"][f"noCD|{b}"] = {
                "n": int(mb.sum()), "dates": int(te.loc[mb, "slate_date"].nunique()),
                "roi_post_fee": cb["point"][0], "roi_ci": [cb["ci_lo"][0], cb["ci_hi"][0]], "roi_p": cb["p"][0],
                "roi_post_fee_1c": cb["point"][1], "roi_1c_ci": [cb["ci_lo"][1], cb["ci_hi"][1]],
                "departure_hit_minus_ask": cb["point"][2],
            }
            confirm_B.append({"fold": fname, "test": f"noCD_roi_{b}",
                              "est": cb["point"][0], "ci": [cb["ci_lo"][0], cb["ci_hi"][0]], "p": cb["p"][0]})
        # Calibrated selection rule: predicted p > ask + fee (both TTE and FBQ-033 map)
        for nm in ["tte_platt", "fbq033_style_map", "global_platt"]:
            sel = preds[nm] > (p + fee)
            if sel.sum() >= 30:
                roi = y[sel] - p[sel] - fee[sel]
                res["tests"][f"sel_{nm}"] = {"n": int(sel.sum()), "roi": float(np.mean(roi)),
                                             "roi_1c": float(np.mean(roi - 0.01))}
            else:
                res["tests"][f"sel_{nm}"] = {"n": int(sel.sum()), "roi": None}
        panelB[fname] = res
    confirm_B = [t for t in confirm_B if np.isfinite(t["est"]) and np.isfinite(t["p"])]
    if confirm_B:
        q = bh([t["p"] for t in confirm_B])
        h = holm([t["p"] for t in confirm_B])
        for t, qq, hh in zip(confirm_B, q, h):
            t["bh_q"] = float(qq)
            t["holm_p"] = float(hh)
    out["panelB_kalshi"] = {"folds": panelB, "confirmatory_family": confirm_B}

    # ---------- Full F3 descriptive: bins x side x band, prop vs moneyline ----------
    desc = {}
    for scope, dsub in [("all", f3), ("prop", f3[f3.is_prop]), ("moneyline", f3[f3.market_type.eq("moneyline")])]:
        tab = {}
        for (b, sd), g in dsub.groupby(["bin", "side"]):
            key = f"{b}|{sd}"
            tab[key] = {"n": int(len(g)), "dates": int(g.slate_date.nunique()),
                        "mean_ask": float(g.ask.mean()), "hit": float(g.hit.mean()),
                        "dep": float((g.hit - g.ask).mean()),
                        "roi_fee": float((g.hit - g.ask - g.fee).mean())}
        desc[scope] = tab
    out["f3_descriptive"] = desc
    out["f3_lt10_prop_detail"] = {
        "n": int(f3.loc[f3.is_prop & f3["bin"].eq("lt10")].shape[0]),
        "by_market": {k: int(v) for k, v in
                      f3.loc[f3.is_prop & f3["bin"].eq("lt10"), "market_type"].value_counts().items()},
        "by_side": {k: int(v) for k, v in
                    f3.loc[f3.is_prop & f3["bin"].eq("lt10"), "side"].value_counts().items()},
    }

    (OUT / "disc016_results.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "f3_rows": out["coverage"]["f3_rows"], "f3_dates": out["coverage"]["f3_dates"],
        "f3_lt10": out["coverage"]["f3_bins"].get("lt10"),
        "consensus_rows": out["coverage"]["consensus_rows"],
        "A_2025_26": panelA.get("2025-26", {}).get("bins", {}),
        "B_F1_brier": panelB.get("F1", {}).get("tests", {}),
    }, indent=2))


if __name__ == "__main__":
    main()
