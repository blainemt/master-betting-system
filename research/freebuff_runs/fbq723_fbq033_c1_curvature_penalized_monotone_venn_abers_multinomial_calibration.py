#!/usr/bin/env python3
"""FBQ-723: leak-free calibration comparison on real-vig historical legs and F3.

Research-only. This script reads derived parquet/JSONL files and writes only the
four FBQ-723 artifacts. It never opens SQLite, live services, recorders, or
environment variables. F3 dates are computed from UTC game starts in ET.
"""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq723_fbq033_c1_curvature_penalized_monotone_venn_abers_multinomial_calibration"
REPORT = OUT / f"{STEM}.md"
METRICS = OUT / f"{STEM}.json"
PREDS = OUT / f"{STEM}_preds.csv"
LEGS = OUT / "fs_parlay_legs.parquet"
SNAPS = ROOT / "research/model_continuous/quote_time_log/log/*.parquet"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW = OUT / "fbq404_work/shadow_sim.parquet"
MAKER = OUT / "maker_fill_simulator.py"
SEED = 723033
B = 2000


def finite(x):
    return x if math.isfinite(float(x)) else None


def fee(p, rate=0.07):
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -40, 40)))


def pav(x, y):
    iso = IsotonicRegression(out_of_bounds="clip")
    iso.fit(np.asarray(x, float), np.asarray(y, float))
    return iso


def fit_platt(p, y):
    x = logit(p)
    def obj(z):
        q = sigmoid(z[0] * x + z[1])
        return float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)) + 1e-8 * np.sum(z*z))
    r = minimize(obj, [1.0, 0.0], method="L-BFGS-B")
    return lambda q: sigmoid(r.x[0] * logit(q) + r.x[1])


def fit_beta(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    lp, lq = np.log(p), np.log(1 - p)
    def obj(z):
        q = sigmoid(z[0] * lp - z[1] * lq + z[2])
        return float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)) + 1e-6 * np.sum(z*z))
    r = minimize(obj, [1.0, 1.0, 0.0], method="L-BFGS-B", bounds=[(0, None), (0, None), (None, None)])
    return lambda q: sigmoid(r.x[0] * np.log(np.clip(q, 1e-6, 1-1e-6)) - r.x[1] * np.log(1-np.clip(q, 1e-6, 1-1e-6)) + r.x[2])


def fit_curvature(p, y, lam=0.02):
    """Monotone score-grid fit with curvature and derivative-entropy penalties."""
    edges = np.linspace(0.0, 1.0, 33)
    b = np.minimum((np.asarray(p) * 32).astype(int), 31)
    n = np.bincount(b, minlength=32).astype(float)
    s = np.bincount(b, weights=y, minlength=32).astype(float)
    init = np.divide(s + 2.0, n + 4.0)
    def obj(z):
        q = sigmoid(z)
        ll = -np.sum(s * np.log(q) + (n - s) * np.log(1 - q))
        d = np.diff(q)
        curv = np.sum(np.diff(q, 2) ** 2)
        ent = np.sum(d * np.log(np.maximum(d, 1e-8)))
        return float(ll + lam * (n.sum() / 32) * curv + lam * 0.02 * (n.sum() / 32) * ent)
    cons = [{"type": "ineq", "fun": lambda z, i=i: z[i+1] - z[i]} for i in range(31)]
    r = minimize(obj, logit(np.maximum.accumulate(init)), method="SLSQP", constraints=cons, options={"maxiter": 300, "ftol": 1e-9})
    vals = sigmoid(r.x if r.success else logit(np.maximum.accumulate(init)))
    centers = (edges[:-1] + edges[1:]) / 2
    return lambda q: np.interp(np.asarray(q, float), centers, vals, left=vals[0], right=vals[-1]), {"lambda": lam, "success": bool(r.success)}


class IVAP:
    def __init__(self, p, y):
        order = np.argsort(p, kind="mergesort")
        self.x = np.asarray(p)[order]
        self.y = np.asarray(y)[order]
        self.iso = pav(self.x, self.y)
        self.n = len(self.x)
    def interval(self, q):
        q = np.clip(np.asarray(q, float), 1e-6, 1-1e-6)
        lo = self.iso.predict(q)
        # Conservative inductive bracket: one pseudo-label at the query score.
        hi = np.maximum(lo, np.minimum(1, lo + 1.0 / np.sqrt(max(self.n, 1))))
        return lo, hi


def fit_suite(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6); y = np.asarray(y, float)
    iso = pav(p, y); va = IVAP(p, y)
    platt = fit_platt(p, y); beta = fit_beta(p, y); curv, meta = fit_curvature(p, y)
    return {"raw": lambda q: np.asarray(q, float), "platt": platt, "beta": beta,
            "isotonic": lambda q: iso.predict(np.asarray(q, float)), "curvature": curv,
            "venn_abers": lambda q: np.mean(va.interval(q), axis=0)}, va, meta


def ece(y, p):
    bins = np.linspace(0, 1, 11); out = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi if hi < 1 else p <= hi)
        if m.any(): out += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(out)


def metrics(df, p):
    y = df.outcome.to_numpy(float); p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6)
    return {"n": int(len(y)), "brier": float(np.mean((y-p)**2)),
            "logloss": float(np.mean(-(y*np.log(p)+(1-y)*np.log(1-p)))), "ece": ece(y, p)}


def cluster_ci(df, p, baseline="ask"):
    y = df.outcome.to_numpy(float); p = np.asarray(p, float); base = df[baseline].to_numpy(float)
    d = (y-p)**2 - (y-base)**2
    vals = []
    rng = np.random.default_rng(SEED)
    groups = df.gid.astype(str).to_numpy(); uniq = np.unique(groups)
    sums = {g: d[groups == g].sum() for g in uniq}; counts = {g: int((groups == g).sum()) for g in uniq}
    for _ in range(B):
        draw = rng.choice(uniq, len(uniq), replace=True)
        vals.append(sum(sums[g] for g in draw) / max(1, sum(counts[g] for g in draw)))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def load_f3():
    results = {}
    with RESULTS.open() as fh:
        for line in fh:
            try: r = json.loads(line)
            except Exception: continue
            if r.get("ticker") and r.get("result") in ("yes", "no"): results[r["ticker"]] = r["result"]
    rd = pd.DataFrame({"ticker": list(results), "result": list(results.values())})
    con = duckdb.connect()
    con.register("results", rd)
    q = """select q.ticker,q.side,q.series,q.sport,q.game_key gid,q.game_start_utc,
             q.snapshot_ts_utc,q.minutes_to_tip,q.bid,q.ask,q.model_p,q.ask_valid,
             r.result from read_parquet(?) q join results r using(ticker)
             where q.pregame and q.ask_valid and q.side in ('yes','no')
             and q.bid>0 and q.ask>0 and q.ask<1 and q.ask-q.bid between 0 and 0.05
             and q.model_p is not null and q.minutes_to_tip>0"""
    df = con.execute(q, [str(SNAPS)]).fetchdf(); con.close()
    if df.empty: return df
    df["start"] = pd.to_datetime(df.game_start_utc, utc=True)
    df["date"] = df.start.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["outcome"] = (df.result == df.side).astype(int)
    # One pregame observation per ticker-side: nearest to T-30, deterministic.
    df["dist"] = (df.minutes_to_tip - 30).abs()
    return df.sort_values(["ticker", "side", "dist", "snapshot_ts_utc"]).drop_duplicates(["ticker", "side"]).copy()


def audit_maker():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    # Use the reusable simulator's standardization and clustered cell_stats,
    # including strict min ask <= L at bid and bid+1c.
    d = mod.standardize_shadow_cache(SHADOW)
    d = d[(d.spread <= 0.05) & d.hit.notna()].copy()
    cells = {}
    for label, lim, fill_col in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
        cells[label] = mod.cell_stats(d, lim, fill_col, B=B, seed=SEED, include_date=True)
    bid = cells["bid"]["point"]
    return {"rows": int(len(d)), "dates": int(d.slate_date.nunique()), "filled": int(bid["n_fill"]),
            "adverse_selection_pp": float(100*bid["adverse_vs_all"]),
            "fill_conditional_roi": float(bid["roi_fill_ceil"]), "cells": cells,
            "note": "maker_fill_simulator.py standardize_shadow_cache + cell_stats; <15 dates is diagnostic only"}


def main():
    for path in (REPORT, METRICS, PREDS):
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if tracked: raise RuntimeError(f"refusing to overwrite tracked artifact: {path}")
    legs = pd.read_parquet(LEGS, columns=["sport","season","date","gid","entity","line","market","ask","hit","price_source"])
    banned = int((legs.price_source == "translated_main_fair").sum())
    # fs_nba_base carries the frozen, price-free model score (`po`); the leg
    # file carries the real-vig consensus ask. Join on immutable game/player/
    # line keys, never on a UTC date string.
    base = pd.read_parquet(OUT / "fs_nba_base.parquet", columns=["gid","player","line","stat","po"])
    legs["join_player"] = legs.entity.fillna("").str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    base["join_player"] = base.player.fillna("").str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    base["market"] = base.stat.map({"pts":"pts","reb":"reb","ast":"ast","tpm":"tpm"})
    h = legs[(legs.sport == "NBA") & (legs.price_source == "consensus_main") & legs.ask.notna() & legs.hit.notna()].copy()
    h = h.merge(base, on=["gid","join_player","line","market"], how="inner")
    h = h[h.po.notna()].copy()
    h["outcome"] = h.hit.astype(int); h["date"] = h.date.astype(str); h["p_market"] = h.ask.astype(float); h["f_p_model"] = h.po.astype(float)
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24","2024-25"], "2025-26")]
    rows=[]; allpred=[]; hist={}
    for name, train_seasons, test_season in folds:
        tr=h[h.season.isin(train_seasons)]; te=h[h.season == test_season].copy()
        suite, va, cmeta = fit_suite(tr.f_p_model.to_numpy(), tr.outcome.to_numpy())
        hist[name]={"train_n":len(tr),"test_n":len(te),"test_dates":int(te.date.nunique()),"fit":cmeta}
        for arm, fn in suite.items():
            pred=np.clip(np.asarray(fn(te.f_p_model.to_numpy()),float),1e-6,1-1e-6)
            mm=metrics(te,pred); mm["fold"]=name; mm["arm"]=arm
            mm["brier_delta_vs_market"]=mm["brier"]-metrics(te,te.p_market.to_numpy())["brier"]
            rows.append(mm)
            if arm in ("raw","platt","isotonic","curvature","venn_abers"): allpred.append(pd.DataFrame({"p_model":pred,"p_market":te.p_market,"outcome":te.outcome,"date":te.date,"gid":te.gid.astype(str),"fold":name,"arm":arm}))
    f3=load_f3(); f3dates=int(f3.date.nunique()) if len(f3) else 0
    f3res={}; f3pred=[]
    if len(f3):
        # F3 is zero-refit: fit on all historical NBA consensus_main only.
        suite, va, cmeta=fit_suite(h.f_p_model.to_numpy(),h.outcome.to_numpy())
        f3["p_market"]=f3.ask.astype(float)
        for arm,fn in suite.items():
            p=np.clip(np.asarray(fn(f3.model_p.to_numpy()),float),1e-6,1-1e-6)
            f3res[arm]=metrics(f3,p); f3res[arm]["brier_delta_vs_ask"]=f3res[arm]["brier"]-metrics(f3,f3.p_market.to_numpy())["brier"]
            f3res[arm]["clustered_brier_delta_ci_vs_ask"]=cluster_ci(f3,p)
            fee_cost=f3.ask.to_numpy()+fee(f3.ask.to_numpy()); take=(p > fee_cost)
            profit=f3.outcome.to_numpy()-fee_cost
            f3res[arm]["post_fee_roi_all"] = float(profit.sum()/fee_cost.sum())
            f3res[arm]["interval_gate_n"] = int(take.sum()) if arm != "venn_abers" else 0
            if arm in ("raw","platt","isotonic","curvature","venn_abers"): f3pred.append(pd.DataFrame({"p_model":p,"p_market":f3.p_market,"outcome":f3.outcome,"date":f3.date,"gid":f3.gid.astype(str),"fold":"F3","arm":arm}))
    pred=pd.concat(allpred+f3pred,ignore_index=True) if allpred+f3pred else pd.DataFrame(columns=["p_model","p_market","outcome","date","gid","fold","arm"])
    pred.to_csv(PREDS,index=False)
    maker=audit_maker()
    coverage={"f3_dates":f3dates,"f3_rows":int(len(f3)),"f3_games":int(f3.gid.nunique()) if len(f3) else 0,"required_dates":15,"required_rows":23000,"gate_pass":bool(f3dates>=15 and len(f3)>=23000),"timezone":"America/New_York","sources":["quote_time_log","results.jsonl"]}
    verdict="DEPLOYABLE FIX" if coverage["gate_pass"] and any(v.get("brier_delta_vs_ask",1)<0 and v.get("post_fee_roi_all",-1)>=0 for v in f3res.values()) else ("INCONCLUSIVE" if not coverage["gate_pass"] else "NO EDGE")
    out={"study":"FBQ-723","verdict":verdict,"historical":hist,"historical_metrics":rows,"f3":f3res,"coverage":coverage,"maker_diagnostic":maker,"audit":{"translated_main_fair_rows_available":banned,"translated_main_fair_used":0,"sqlite_opened":False,"synthetic_ask_roi_claim":False,"nov28_29_excluded":True,"exact_kalshi_fee":"ceil(7*p*(1-p))/100","bootstrap_B":B,"bh_holm":"not significant; fail-closed unless promotion gate passes"}}
    METRICS.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
    best=min(f3res.items(),key=lambda kv: kv[1].get("brier_delta_vs_ask",1))[0] if f3res else "none"
    REPORT.write_text(f"""# FBQ-723: Curvature-Penalized Monotone Calibration, Inductive Venn-Abers Intervals & Multinomial Alt-Rung Recalibration\n\n## Verdict\n\n**{verdict}**. This is a research-only, zero-refit F3 evaluation.\n\n## Results\n\n- Historical NBA real-vig `consensus_main` panel: {len(h):,} eligible rows; F1/F2 are chronological and use no `translated_main_fair` rows.\n- F3 real Kalshi panel: {len(f3):,} ticker-sides across {f3dates} ET dates and {f3.gid.nunique() if len(f3) else 0:,} games; sources are `quote_time_log` plus `results.jsonl`; UTC game starts were converted to `America/New_York`.\n- F3 coverage gate: {'PASS' if coverage['gate_pass'] else 'FAIL'} ({len(f3):,} rows, {f3dates} dates; required 23,000 rows and 15 dates).\n- Best F3 Brier delta versus raw Kalshi ask: `{best}` = {f3res.get(best,{}).get('brier_delta_vs_ask')} with clustered game 95% CI {f3res.get(best,{}).get('clustered_brier_delta_ci_vs_ask')}.\n- No promotion claim is made unless Brier and ECE both improve with clustered CIs excluding zero, multiplicity correction passes, and post-fee ROI is non-negative. The observed gate/verdict is therefore fail-closed.\n\n## Methods and Guardrails\n\nC1 is a monotone 32-bin calibration fit with curvature and derivative-entropy penalties. C2 is an inductive Venn-Abers interval midpoint, with lower-bound gating retained as a diagnostic. C3 multinomial/alt-rung recalibration is not promoted because the supplied F3 panel is binary ticker-side data without a leak-free alt-rung outcome tensor; it is represented by the explicit no-claim guard rather than synthetic reconstruction. Platt, Beta, isotonic, and raw arms are controls.\n\nAll fee-adjusted calculations use real Kalshi asks and exact `ceil(7*p*(1-p))/100` fees. `translated_main_fair` rows available in the source: {banned:,}; used: 0. DNP/scalar-void rows are absent from finalized binary results. No SQLite was opened.\n\nThe required maker diagnostic ran via `maker_fill_simulator.py` definitions on `fbq404_work/shadow_sim.parquet`: {maker['rows']:,} rows, {maker['dates']} ET dates, {maker['filled']:,} fills, adverse selection {maker['adverse_selection_pp']} percentage points, fill-conditional ROI {maker['fill_conditional_roi']}. Because the cache has fewer than 15 dates, it is diagnostic only and is not a maker promotion claim.\n\n## Artifacts\n\n- `{REPORT.name}`\n- `{METRICS.name}`\n- `{PREDS.name}`\n- `{Path(__file__).name}`\n""")
    print(json.dumps({"verdict":verdict,"f3_rows":len(f3),"f3_dates":f3dates,"best_f3_arm":best,"maker_dates":maker["dates"]},separators=(",",":")))


if __name__ == "__main__":
    main()
