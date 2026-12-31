#!/usr/bin/env python3
"""DISC-016 v3 (bug-fix rerun of v2): TTE calibration drift on Kalshi prop legs.
Fixes vs v2:
 (1) pred_fbq033_style key lookup (v2 enumerate bug collapsed map to global Platt).
 (2) date-cluster bootstrap resamples clusters WITH multiplicity (v2 mask deduped dates).
 (3) Panel B prop-only training/scoring, pooled expanding date-block walk-forward
     (init train 5 ET dates, then 3-date blocks; pooled OOS >=14 held-out dates).
 (4) Panel A consensus deduped one-per-line x bin (prep_disc016_v3.py).
Panel A: multi-season real-vig consensus (calibration only, no ROI claims).
Panel B: Dec-2026 real Kalshi asks (ROI claims only here; fee exact ceil, 1c haircut)."""
from __future__ import annotations
import json, os
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/freebuff_runs/disc016_work"))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/disc016_work/out_v3"))
OUT.mkdir(parents=True, exist_ok=True)
SEED, B = 20261230, 1000
BINS = ["gt60", "m10_60", "lt10"]
NOV = {"2026-11-28", "2026-11-29"}

def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1-1e-4); return np.log(p/(1-p))
def sigmoid(z): return 1.0/(1.0+np.exp(-np.clip(z, -30, 30)))
def fit_platt(p, y, ridge=1.0):
    p = np.clip(np.asarray(p, float), 1e-4, 1-1e-4); y = np.asarray(y, float); x = logit(p)
    n = max(len(p), 1); a, b = 0.0, 1.0
    for _ in range(12):
        pr = sigmoid(a+b*x); w = pr*(1-pr); r = pr-y
        h00 = np.mean(w)+ridge/n; h01 = np.mean(w*x); h11 = np.mean(w*x*x)+ridge/n
        det = h00*h11-h01*h01
        if det <= 1e-12: break
        g0 = np.mean(r)+ridge*a/n; g1 = np.mean(r*x)+ridge*(b-1.0)/n
        a = float(np.clip(a-(h11*g0-h01*g1)/det, -3, 3)); b = float(np.clip(b-(-h01*g0+h00*g1)/det, 0.2, 3.0))
    return np.array([a, b])
def pred_platt(th, p): return sigmoid(th[0]+th[1]*logit(p))
def fit_beta(p, y):
    p = np.clip(np.asarray(p, float), 1e-4, 1-1e-4); y = np.asarray(y, float)
    lp, lq = np.log(p), np.log1p(-p)
    def obj(th):
        z = th[0]*lp-th[1]*lq; return np.mean(np.logaddexp(0, z)-y*z)
    r = minimize(obj, [1.0, 1.0], method="L-BFGS-B", bounds=[(0.25, 3.0), (0.25, 3.0)])
    return np.array(r.x)
def pred_beta(th, p):
    p = np.clip(np.asarray(p, float), 1e-4, 1-1e-4); return sigmoid(th[0]*np.log(p)-th[1]*np.log1p(-p))
def brier(p, y): return float(np.mean((np.asarray(p, float)-np.asarray(y, float))**2))
def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-5, 1-1e-5)
    return float(-np.mean(np.asarray(y, float)*np.log(p)+(1-np.asarray(y, float))*np.log1p(-p)))
def bh(pvals):
    p = np.asarray(pvals, float); m = len(p); order = np.argsort(p); q = np.empty(m); prev = 1.0
    for rank, idx in enumerate(order[::-1]):
        prev = min(prev, p[idx]*m/(m-rank)); q[idx] = prev
    return q
def holm(pvals):
    p = np.asarray(pvals, float); m = len(p); order = np.argsort(p); adj = np.empty(m); prev = 0.0
    for k, idx in enumerate(order):
        prev = max(prev, (m-k)*p[idx]); adj[idx] = min(1.0, prev)
    return adj

def cluster_boot(dates, fn, seed=SEED):
    """Date-cluster bootstrap; fn(idx_array) with duplicated cluster indices."""
    rng = np.random.default_rng(seed)
    dates = np.asarray(dates); uniq = np.unique(dates)
    idx_by = {d: np.where(dates == d)[0] for d in uniq}
    point = np.asarray(fn(np.arange(len(dates))), float)
    nd = len(uniq); draws = np.empty((B, point.size))
    for b in range(B):
        pick = rng.integers(0, nd, nd)
        idx = np.concatenate([idx_by[uniq[j]] for j in pick])
        try: draws[b] = np.asarray(fn(idx), float)
        except Exception: draws[b] = np.nan
    lo = np.nanpercentile(draws, 2.5, axis=0); hi = np.nanpercentile(draws, 97.5, axis=0)
    p = np.clip(np.nanmean(np.abs(draws-point[None, :]) >= np.abs(point[None, :]), axis=0), 1.0/B, 1.0)
    return {"point": point.tolist(), "ci_lo": lo.tolist(), "ci_hi": hi.tolist(), "p": p.tolist(), "n_dates": int(nd)}

def band_vals(p, mode):
    if mode == "consensus": return np.where(p < 0.45, "A", np.where(p < 0.55, "B", np.where(p < 0.70, "C", "D")))
    return np.where(p < 0.70, "A", np.where(p < 0.85, "B", np.where(p < 0.95, "C", "D")))

def fit_map(df, pcol, ycol, global_th, min_n=200):
    cells = {}
    key = df["sport"].astype(str)+"|"+df["stat"].astype(str)+"|"+df["side"].astype(str)+"|"+df["band"].astype(str)
    for k, g in df.groupby(key, sort=False):
        if len(g) >= min_n:
            th = fit_platt(g[pcol].values, g[ycol].values, ridge=2.0)
            w = min(1.0, (len(g)-min_n)/(4.0*min_n)); cells[k] = global_th*(1-w)+th*w
    return {"global": global_th, "cells": cells}
def pred_map(m, df, pcol):
    key = (df["sport"].astype(str)+"|"+df["stat"].astype(str)+"|"+df["side"].astype(str)+"|"+df["band"].astype(str)).tolist()
    p = np.asarray(df[pcol], float); out = pred_platt(m["global"], p)
    for i, k in enumerate(key):
        th = m["cells"].get(k)
        if th is not None: out[i] = pred_platt(th, p[i])
    return out

def stat_from(s, mt):
    s = str(s).upper(); mt = str(mt).lower()
    if "3PT" in s or mt == "prop_threes": return "threes"
    if "REB" in s or mt == "prop_rebounds": return "rebounds"
    if "AST" in s or mt == "prop_assists": return "assists"
    if "PTS" in s or mt == "prop_points": return "points"
    if "SOG" in s or "SHOT" in s: return "sog"
    if "TOTAL" in s or mt == "total": return "total"
    if "SPR" in s or mt == "spread": return "spread"
    return "moneyline"
def stat_cons(m):
    m = str(m).lower()
    if "three" in m: return "threes"
    if "rebound" in m: return "rebounds"
    if "assist" in m: return "assists"
    if "points" in m: return "points"
    if "shot" in m: return "sog"
    if "reception" in m: return "receiving"
    if "rush" in m: return "rushing"
    return "other"

def fit_all(tr, pcol, ycol):
    gth = fit_platt(tr[pcol].values, tr[ycol].values)
    tte, beta = {}, {}
    for b in BINS:
        g = tr[tr["bin"].eq(b)]
        if len(g) >= 200:
            tte[b] = fit_platt(g[pcol].values, g[ycol].values); beta[b] = fit_beta(g[pcol].values, g[ycol].values)
        else:
            tte[b] = gth; beta[b] = np.array([1.0, 1.0])
    return gth, tte, beta, fit_map(tr, pcol, ycol, gth)
def preds_all(models, te, pcol):
    gth, tte, beta, fmap = models; p = te[pcol].values
    return {"raw": p, "global_platt": pred_platt(gth, p), "fbq033_style_map": pred_map(fmap, te, pcol),
            "tte_beta": np.array([pred_beta(beta[b], pv) for b, pv in zip(te["bin"], p)]),
            "tte_platt": np.array([pred_platt(tte[b], pv) for b, pv in zip(te["bin"], p)])}

def find_file(name):
    hits = sorted(IN.rglob(name))
    if not hits: raise FileNotFoundError(f"{name} not under {IN}")
    return hits[0]

def main():
    f3 = pd.read_csv(find_file("f3_selected.csv.gz"))
    cons = pd.read_csv(find_file("consensus_selected_v3.csv.gz"))
    f3["stat"] = [stat_from(s, mt) for s, mt in zip(f3["series"], f3["market_type"])]
    f3["band"] = band_vals(f3["ask"].values, "f3")
    f3["is_prop"] = f3["market_type"].astype(str).str.startswith("prop_")
    cons["stat"] = [stat_cons(m) for m in cons["market"]]; cons["side"] = "over"
    cons["band"] = band_vals(cons["p"].values, "consensus"); cons["ask"] = cons["p"]
    cons["hit"] = cons["outcome"].astype(float)
    cons = cons[~cons["slate_date"].astype(str).isin(NOV)].copy()
    out = {"seed": SEED, "B": B, "version": "v3_bugfix"}
    out["coverage"] = {
        "f3_rows": int(len(f3)), "f3_tickers": int(f3.ticker.nunique()), "f3_dates": int(f3.slate_date.nunique()),
        "f3_bins": {k: int(v) for k, v in f3["bin"].value_counts().items()},
        "f3_prop_rows": int(f3.is_prop.sum()), "f3_prop_tickers": int(f3.loc[f3.is_prop, "ticker"].nunique()),
        "f3_prop_dates": int(f3.loc[f3.is_prop, "slate_date"].nunique()),
        "f3_prop_bins": {k: int(v) for k, v in f3.loc[f3.is_prop, "bin"].value_counts().items()},
        "f3_lt10_prop": int((f3.is_prop & f3["bin"].eq("lt10")).sum()),
        "consensus_rows": int(len(cons)), "consensus_dates": int(cons.slate_date.nunique()),
        "consensus_seasons_bins": {f"{s}|{b}": int(v) for (s, b), v in cons.groupby(["season", "bin"]).size().items()}}

    # ---------- Panel A ----------
    panelA, confirmA = {}, []
    for testname, ts, trseasons, main_fold in [
            ("2025-26", "2025-26", ["2023-24", "2024-25"], True),
            ("2026-27", "2026-27", ["2024-25", "2025-26"], True),
            ("2024-25_secondary", "2024-25", ["2023-24"], False)]:
        tr = cons[cons.season.isin(trseasons)]; te = cons[cons.season.eq(ts)].reset_index(drop=True)
        models = fit_all(tr, "p", "hit"); gth, tte_th, beta_th, fmap = models
        y, p = te.hit.values, te.p.values; pr = preds_all(models, te, "p")
        res = {"main_fold": main_fold, "train_seasons": trseasons, "test_season": ts,
               "train_rows": int(len(tr)), "test_rows": int(len(te)), "test_dates": int(te.slate_date.nunique()),
               "train_slopes": {b: [float(x) for x in tte_th[b]] for b in BINS},
               "train_global": [float(x) for x in gth],
               "brier": {k: brier(v, y) for k, v in pr.items()}, "logloss": {k: logloss(v, y) for k, v in pr.items()},
               "bins": {}, "tests": {}}
        bmasks = {b: te["bin"].eq(b).values for b in BINS}
        def fnA(idx, y=y, p=p, pr=pr, bmasks=bmasks):
            dep = []
            for b in BINS:
                sub = idx[bmasks[b][idx]]
                dep.append(float(np.mean(y[sub]-p[sub])) if len(sub) >= 50 else np.nan)
            bd = [brier(pr["tte_platt"][idx], y[idx])-brier(pr[k][idx], y[idx]) for k in ["raw", "global_platt", "fbq033_style_map"]]
            return np.array(dep+[dep[2]-dep[0], dep[1]-dep[0]]+bd)
        cb = cluster_boot(te.slate_date.values, fnA, seed=SEED+11)
        namesA = ["dep_gt60", "dep_m10_60", "dep_lt10", "gap_lt10_gt60", "gap_m10_60_gt60",
                  "brier_tte_raw", "brier_tte_global", "brier_tte_fbq033"]
        for nm, e, lo, hi, pv in zip(namesA, cb["point"], cb["ci_lo"], cb["ci_hi"], cb["p"]):
            res["tests"][nm] = {"est": float(e), "ci": [float(lo), float(hi)], "p": float(pv)}
        for b in BINS:
            mb = bmasks[b]
            res["bins"][b] = {"n": int(mb.sum()), "dates": int(te.loc[mb, "slate_date"].nunique()),
                              "mean_p": float(np.mean(p[mb])) if mb.sum() else None,
                              "hit_rate": float(np.mean(y[mb])) if mb.sum() else None}
        # slope gaps (fit Platt within resampled test rows per bin)
        def fnS(idx, te=te):
            sub = te.iloc[idx]; o = []
            for b in BINS:
                g = sub[sub["bin"].eq(b)]
                o.append(float(fit_platt(g.p.values, g.hit.values)[1]) if len(g) >= 100 else np.nan)
            return np.array(o+[o[2]-o[0], o[1]-o[0]])
        cs = cluster_boot(te.slate_date.values, fnS, seed=SEED+22)
        for nm, e, lo, hi, pv in zip(["b_gt60", "b_m10_60", "b_lt10", "slope_gap_lt10_gt60", "slope_gap_m10_60_gt60"],
                                     cs["point"], cs["ci_lo"], cs["ci_hi"], cs["p"]):
            res["tests"][nm] = {"est": float(e), "ci": [float(lo), float(hi)], "p": float(pv)}
        # lt10 price-band departures (point + date boot within subset)
        res["lt10_bands"] = {}
        lt = te[te["bin"].eq("lt10")]
        for bd, g in lt.groupby("band"):
            if len(g) < 200: continue
            g = g.reset_index(drop=True)
            cb2 = cluster_boot(g.slate_date.values,
                               lambda idx, yy=g.hit.values, pp=g.p.values: np.array([float(np.mean(yy[idx]-pp[idx]))]),
                               seed=SEED+33)
            res["lt10_bands"][str(bd)] = {"n": int(len(g)), "dates": int(g.slate_date.nunique()),
                                          "dep": float(cb2["point"][0]), "ci": [float(cb2["ci_lo"][0]), float(cb2["ci_hi"][0])], "p": float(cb2["p"][0])}
        panelA[testname] = res
        if main_fold:
            for nm in ["dep_m10_60", "dep_lt10", "gap_lt10_gt60", "gap_m10_60_gt60", "brier_tte_global", "brier_tte_fbq033"]:
                t = res["tests"][nm]
                if np.isfinite(t["est"]): confirmA.append({"fold": testname, "test": nm, **t})
    if confirmA:
        for t, q, h in zip(confirmA, bh([t["p"] for t in confirmA]), holm([t["p"] for t in confirmA])):
            t["bh_q"], t["holm_p"] = float(q), float(h)
    out["panelA_consensus"] = {"folds": panelA, "confirmatory_family": confirmA}

    # ---------- Panel B: prop-only pooled expanding walk-forward ----------
    prop = f3[f3.is_prop].reset_index(drop=True)
    pdates = sorted(prop.slate_date.unique())
    oos_idx, oos_pred = [], {k: [] for k in ["raw", "global_platt", "fbq033_style_map", "tte_beta", "tte_platt"]}
    foldinfo = []
    for blk in range(5):
        trd, ted = pdates[:5+3*blk], pdates[5+3*blk:8+3*blk]
        tr = prop[prop.slate_date.isin(trd)]; te = prop[prop.slate_date.isin(ted)]
        models = fit_all(tr, "ask", "hit"); pr = preds_all(models, te, "ask")
        oos_idx.append(te.index.values)
        for k in oos_pred: oos_pred[k].append(pr[k])
        foldinfo.append({"train_dates": len(trd), "test_dates": len(ted), "train_rows": int(len(tr)), "test_rows": int(len(te)),
                         "train_slopes": {b: [float(x) for x in models[1][b]] for b in BINS}})
    idx_all = np.concatenate(oos_idx); oos = prop.iloc[idx_all].reset_index(drop=True)
    for k in oos_pred: oos_pred[k] = np.concatenate(oos_pred[k])
    y, p, fee = oos.hit.values, oos.ask.values, oos.fee.values
    resB = {"n_prop_dates_total": len(pdates), "pooled_oos_dates": int(oos.slate_date.nunique()),
            "pooled_oos_rows": int(len(oos)), "pooled_oos_tickers": int(oos.ticker.nunique()),
            "folds": foldinfo,
            "brier": {k: brier(v, y) for k, v in oos_pred.items()},
            "logloss": {k: logloss(v, y) for k, v in oos_pred.items()},
            "bin_side": {}, "noCD": {}, "tests": {}}
    side_bin = oos["bin"].values; sidev = oos.side.values; bandv = oos["band"].values
    combos = [(b, s) for b in BINS for s in ["yes", "no"]]
    def fnB(idx):
        out_v = []
        for b in BINS:
            for nm in ["raw", "global_platt", "fbq033_style_map"]:
                pass
            out_v.append(brier(oos_pred["tte_platt"][idx], y[idx])-brier(oos_pred["raw"][idx], y[idx]))
            out_v.append(brier(oos_pred["tte_platt"][idx], y[idx])-brier(oos_pred["global_platt"][idx], y[idx]))
            out_v.append(brier(oos_pred["tte_platt"][idx], y[idx])-brier(oos_pred["fbq033_style_map"][idx], y[idx]))
            break
        for b, s in combos:
            m = (side_bin == b) & (sidev == s); sub = idx[m[idx]]
            if len(sub) >= 20:
                out_v += [float(np.mean(y[sub]-p[sub])), float(np.mean(y[sub]-p[sub]-fee[sub])), float(np.mean(y[sub]-p[sub]-fee[sub]-0.01))]
            else: out_v += [np.nan]*3
        for b in BINS:
            m = (side_bin == b) & (sidev == "no") & np.isin(bandv, ["C", "D"]); sub = idx[m[idx]]
            if len(sub) >= 20:
                out_v += [float(np.mean(y[sub]-p[sub]-fee[sub])), float(np.mean(y[sub]-p[sub]-fee[sub]-0.01)), float(np.mean(y[sub]-p[sub]))]
            else: out_v += [np.nan]*3
        for nm in ["tte_platt", "fbq033_style_map"]:
            sel = oos_pred[nm] > (p+fee); sub = idx[sel[idx]]
            out_v.append(float(np.mean(y[sub]-p[sub]-fee[sub])) if len(sub) >= 20 else np.nan)
        return np.array(out_v)
    cbB = cluster_boot(oos.slate_date.values, fnB, seed=SEED+44)
    namesB = (["brier_tte_raw", "brier_tte_global", "brier_tte_fbq033"]
              + [f"{b}|{s}_{k}" for b, s in combos for k in ["dep", "roi_fee", "roi_1c"]]
              + [f"noCD_{b}_{k}" for b in BINS for k in ["roi_fee", "roi_1c", "dep"]]
              + ["sel_tte_roi", "sel_fbq033_roi"])
    for nm, e, lo, hi, pv in zip(namesB, cbB["point"], cbB["ci_lo"], cbB["ci_hi"], cbB["p"]):
        resB["tests"][nm] = {"est": float(e), "ci": [float(lo), float(hi)], "p": float(pv)}
    for b, s in combos:
        m = (side_bin == b) & (sidev == s)
        resB["bin_side"][f"{b}|{s}"] = {"n": int(m.sum()), "dates": int(oos.loc[m, "slate_date"].nunique()) if m.sum() else 0,
                                        "mean_ask": float(np.mean(p[m])) if m.sum() else None,
                                        "hit_rate": float(np.mean(y[m])) if m.sum() else None}
    for b in BINS:
        m = (side_bin == b) & (sidev == "no") & np.isin(bandv, ["C", "D"])
        resB["noCD"][b] = {"n": int(m.sum()), "dates": int(oos.loc[m, "slate_date"].nunique()) if m.sum() else 0}
        resB["bin_side"][f"{b}|no"]["noCD_n"] = int(m.sum())
    for nm, key in [("tte_platt", "tte_platt"), ("fbq033_style_map", "fbq033_style_map"), ("global_platt", "global_platt")]:
        sel = oos_pred[key] > (p+fee)
        resB["tests"][f"sel_{nm}"] = {"n": int(sel.sum()),
                                      "roi": float(np.mean(y[sel]-p[sel]-fee[sel])) if sel.sum() >= 20 else None,
                                      "roi_1c": float(np.mean(y[sel]-p[sel]-fee[sel]-0.01)) if sel.sum() >= 20 else None}
    confirmB = []
    for nm in ["noCD_gt60_roi_fee", "noCD_m10_60_roi_fee", "noCD_lt10_roi_fee", "brier_tte_global", "brier_tte_fbq033", "brier_tte_raw"]:
        t = resB["tests"].get(nm)
        if t and np.isfinite(t["est"]): confirmB.append({"test": nm, **t})
    if confirmB:
        for t, q, h in zip(confirmB, bh([t["p"] for t in confirmB]), holm([t["p"] for t in confirmB])):
            t["bh_q"], t["holm_p"] = float(q), float(h)
    resB["confirmatory_family"] = confirmB
    out["panelB_kalshi_prop_pooled"] = resB

    desc = {}
    for scope, dsub in [("prop", f3[f3.is_prop]), ("moneyline", f3[f3.market_type.eq("moneyline")])]:
        tab = {}
        for (b, sd), g in dsub.groupby(["bin", "side"]):
            tab[f"{b}|{sd}"] = {"n": int(len(g)), "dates": int(g.slate_date.nunique()),
                                "mean_ask": float(g.ask.mean()), "hit": float(g.hit.mean()),
                                "dep": float((g.hit-g.ask).mean()), "roi_fee": float((g.hit-g.ask-g.fee).mean())}
        desc[scope] = tab
    out["f3_descriptive"] = desc
    (OUT/"disc016_results_v3.json").write_text(json.dumps(out, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"coverage": out["coverage"],
                      "A_tests_2025_26": panelA["2025-26"]["tests"],
                      "B_brier": resB["brier"], "B_tests": {k: resB["tests"][k] for k in namesB[:3]},
                      "B_noCD": {k: resB["tests"][k] for k in namesB if k.startswith("noCD")}}, indent=2))

if __name__ == "__main__":
    main()
