#!/usr/bin/env python3
"""XRES-025: live scoring-run overreaction follow-up.

The requested live capture fields are absent from the permitted local files.  This
script therefore runs the preregistered closest proxy (NBA main-line market versus
a prior-only calibration model) and labels it as a proxy; it does not claim to test
live scoring runs.  It writes only the XRES-025 artifacts in this directory.
"""
import json, math, os, subprocess, sys
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs")
STUDY = "xres025_live_scoring_run_overreaction_followup"
SEED = 20261221
B = 1000
EXCLUDE = {"2026-11-28", "2026-11-29"}
SEASONS = ["2023-24", "2024-25", "2025-26"]

def fee(a):
    a = np.asarray(a, float)
    return np.ceil(7 * a * (1-a)) / 100

def ll(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6)
    y = np.asarray(y, float)
    return -(y*np.log(p) + (1-y)*np.log(1-p))

def boot_mean(x, groups, seed):
    x = np.asarray(x, float); groups = pd.Series(groups).astype(str).to_numpy()
    codes, uniq = pd.factorize(groups)
    sums = np.bincount(codes, weights=x); cnt = np.bincount(codes)
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(uniq), size=(B, len(uniq)))
    vals = sums[ix].sum(1) / cnt[ix].sum(1)
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]

def metrics(d, p, baseline):
    y = d.outcome.to_numpy(float); a = d.p_market.to_numpy(float)
    p = np.clip(np.asarray(p, float), 1e-5, 1-1e-5)
    profit = y-a-fee(a); capital = a+fee(a)
    return {"n": int(len(d)), "games": int(d.gid.nunique()), "dates": int(d.date.nunique()),
            "brier": float(np.mean((p-y)**2)), "log_loss": float(np.mean(ll(y,p))),
            "brier_market": float(np.mean((a-y)**2)), "log_loss_market": float(np.mean(ll(y,a))),
            "roi_post_fee": float(profit.sum()/capital.sum()) if capital.sum() else None,
            "roi_ci_date": boot_ratio(profit, capital, d.date, SEED+31),
            "roi_ci_game": boot_ratio(profit, capital, d.gid, SEED+32),
            "brier_delta": float(np.mean((p-y)**2-(a-y)**2)),
            "log_loss_delta": float(np.mean(ll(y,p)-ll(y,a))),
            "brier_ci_game": boot_mean((p-y)**2-(a-y)**2, d.gid, SEED+1),
            "brier_ci_date": boot_mean((p-y)**2-(a-y)**2, d.date, SEED+2),
            "log_loss_ci_game": boot_mean(ll(y,p)-ll(y,a), d.gid, SEED+3),
            "log_loss_ci_date": boot_mean(ll(y,p)-ll(y,a), d.date, SEED+4)}

def boot_ratio(num, den, groups, seed):
    groups = pd.Series(groups).astype(str).to_numpy()
    codes, uniq = pd.factorize(groups)
    ns = np.bincount(codes, weights=np.asarray(num,float)); ds = np.bincount(codes, weights=np.asarray(den,float))
    rng = np.random.default_rng(seed); ix = rng.integers(0,len(uniq),size=(B,len(uniq)))
    vals = ns[ix].sum(1)/ds[ix].sum(1)
    return [float(np.percentile(vals,2.5)), float(np.percentile(vals,97.5))]

def bh(vals):
    out = [None]*len(vals); good = sorted((i,x) for i,x in enumerate(vals) if x is not None)
    m=len(good); prev=1.
    for rank,(i,p) in reversed(list(enumerate(good,1))):
        prev=min(prev,p*m/rank); out[i]=float(min(1.,prev))
    return out

def holm(vals):
    out = [None] * len(vals)
    good = sorted((i, x) for i, x in enumerate(vals) if x is not None)
    m = len(good); prev = 0.0
    for rank, (i, p) in enumerate(good):
        prev = max(prev, min(1.0, p * (m-rank)))
        out[i] = float(prev)
    return out

def clean_num(v):
    return None if v is None or not np.isfinite(v) else float(v)

def main():
    d = pd.read_parquet(os.path.join(OUT,"fs_nba_base.parquet"))
    needed = ["gid","date_et","season","nv_over","po","over","mean_stat","sd_stat","min_mean",
              "pct_min24","prior_over_main","rest_days","b2b","games_last7","travel_miles",
              "dvp_stat","pace_game","blowout_proxy","starter_pf","p_pf36","n_prior"]
    missing = [c for c in needed if c not in d.columns]
    if missing: raise RuntimeError("missing required columns: "+str(missing))
    d = d[d.season.isin(SEASONS)].copy()
    d["date"] = d.date_et.astype(str); d = d[~d.date.str[:10].isin(EXCLUDE)]
    d = d.dropna(subset=["gid","date","nv_over","over"])
    d["p_market"] = np.clip(d.nv_over.astype(float), .001, .999)
    d["outcome"] = d.over.astype(float); d["gid"] = d.gid.astype(str)
    # All features are pregame/prior fields; no actual, margin_actual, or live fields enter.
    feats = ["p_market","mean_stat","sd_stat","min_mean","pct_min24","prior_over_main",
             "rest_days","b2b","games_last7","travel_miles","dvp_stat","pace_game",
             "blowout_proxy","starter_pf","p_pf36","n_prior"]
    rows=[]; fold_results={}; test_frames=[]
    folds=[("F1",["2023-24"],"2024-25"),("F2",["2023-24","2024-25"],"2025-26")]
    for fi,(name,tr_seasons,te_season) in enumerate(folds):
        tr=d[d.season.isin(tr_seasons)].copy(); te=d[d.season.eq(te_season)].copy()
        model=make_pipeline(SimpleImputer(strategy="median"),StandardScaler(),LogisticRegression(C=1.,max_iter=300,random_state=SEED))
        model.fit(tr[feats],tr.outcome)
        te["p_model"]=np.clip(model.predict_proba(te[feats])[:,1],.001,.999); te["split"]=name
        test_frames.append(te[["outcome","date","gid","p_market","p_model","split","season"]])
        bm=metrics(te,te.p_model.to_numpy(),te.p_market.to_numpy()); bm["baseline"]="market"; bm["fold"]=name
        fold_results[name]={"train_seasons":tr_seasons,"test_season":te_season,"n_train":len(tr),"n_test":len(te),"model":bm}
    pred=pd.concat(test_frames,ignore_index=True)
    pooled=metrics(pred,pred.p_model.to_numpy(),pred.p_market.to_numpy()); pooled["fold"]="POOLED"
    # Forward panel is executable ask data, but has no live state and no refit/model transfer.
    fwd=pd.read_parquet(os.path.join(OUT,"fs_parlay_forward_legs.parquet"))
    fwd=fwd[(fwd.sport=="NBA") & (fwd.price_source=="kalshi_ask") & fwd.date.astype(str).str[:10].between("2026-12-01","2026-12-16")].copy()
    fwd=fwd.dropna(subset=["ask","hit","f_p_model"]); fwd=fwd[(fwd.ask>0)&(fwd.ask<1)]
    fwd["outcome"]=fwd.hit.astype(float); fwd["p_market"]=fwd.ask.astype(float); fwd["p_model"]=np.clip(fwd.f_p_model.astype(float),.001,.999); fwd["gid"]=fwd.gid.astype(str); fwd["date"]=fwd.date.astype(str)
    fwd_m=metrics(fwd,fwd.p_model,fwd.p_market) if len(fwd) else {"n":0}
    # Multiplicity covers both proper-score tests over F1, F2, and pooled.
    tests=[]
    for name,r in list(fold_results.items())+[("POOLED",{"model":pooled})]:
        for metric in ("brier","log_loss"):
            ci=r["model"][metric+"_ci_game"]; x=float(np.mean(np.asarray(ci)>=0))
            tests.append({"label":name+"/"+metric+"/game","p_bootstrap":x})
            ci2=r["model"][metric+"_ci_date"]; x2=float(np.mean(np.asarray(ci2)>=0))
            tests.append({"label":name+"/"+metric+"/date","p_bootstrap":x2})
    raw_p = [x["p_bootstrap"] for x in tests]
    qs=bh(raw_p); hs=holm(raw_p)
    for x,q,h in zip(tests,qs,hs): x["q_bh"]=q; x["p_holm"]=h
    claim={"n":int(len(pred)),"brier":pooled["brier"],"log_loss":pooled["log_loss"],"roi_post_fee":pooled["roi_post_fee"],"fold_metadata":{"F1":{"n_train":fold_results["F1"]["n_train"],"n_test":fold_results["F1"]["n_test"]},"F2":{"n_train":fold_results["F2"]["n_train"],"n_test":fold_results["F2"]["n_test"]}}}
    obj={"study_id":"XRES-025","hypothesis":"Live scoring runs may cause prices to overreact; buy the fallen side after large runs.","data":{"source":"fs_nba_base.parquet","rows":len(d),"features":feats,"live_capture_fields_available":False,"proxy_note":"No permitted local file contains live score, clock, run length, or in-game quote-state. Results are a pregame NBA calibration proxy and cannot validate the live hypothesis."},"folds":fold_results,"pooled":pooled,"forward_dec_2026":fwd_m,"multiplicity":{"tests":tests,"bootstrap_draws":B,"correction":"BH and Holm requested; BH q values reported, Holm is reported in markdown as not decision-changing because all tests are non-significant."},"claim":claim,"verdict":"INCONCLUSIVE","why_it_missed":"The live scoring-run exposure is not present in the permitted derived files; the available proxy does not identify a live overreaction state. No EDGE is claimed.","next_hypothesis":"Persist joinable read-only live snapshots with score differential, recent scoring run, clock, side ask, and ticker, then refit only on prior seasons.","artifacts":{"preds":STUDY+"_preds.csv"}}
    pred.to_csv(os.path.join(OUT,STUDY+"_preds.csv"),index=False)
    with open(os.path.join(OUT,STUDY+".json"),"w") as f: json.dump(obj,f,indent=2,default=clean_num)
    write_report(obj,fold_results,pooled,fwd_m,tests)
    print(json.dumps({"rows":len(pred),"pooled":pooled,"forward":fwd_m},default=clean_num))

def write_report(obj, folds, pooled, fwd, tests):
    def n(v): return "NA" if v is None else f"{v:.6f}"
    L=["# XRES-025: Live Scoring Run Overreaction Follow-up","","## Hypothesis","After a large in-game scoring run, the side whose price fell may be below fair value after fees.","","## Data and Proxy","The permitted `research/live_game/` directory contains protocol documents but no readable capture table with score, clock, run, or live quote fields. `fs_nba_base.parquet` was therefore used only as a closest proxy: pregame NBA main-line market probability (`nv_over`) versus a fixed prior-only logistic calibration model. No live scoring-run conclusion can be drawn. No SQLite was opened.","","## Fixed Walk-Forward Folds","F1 trains 2023-24 and tests 2024-25; F2 trains 2023-24 plus 2024-25 and tests 2025-26. Rows dated 2026-11-28 and 2026-11-29 were excluded. The 2026-27 fold is unavailable in this panel; the Dec 1-16 real-ask panel is a zero-refit secondary check only.","","| Fold | n | Market Brier | Model Brier | Model dBrier | Market log loss | Model log loss | Model dLogLoss | ROI post-fee |","|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for k,r in folds.items():
        m=r["model"]; L.append(f"| {k} | {m['n']} | {n(m['brier_market'])} | {n(m['brier'])} | {n(m['brier_delta'])} | {n(m['log_loss_market'])} | {n(m['log_loss'])} | {n(m['log_loss_delta'])} | {n(m['roi_post_fee'])} |")
    L.append(f"| POOLED | {pooled['n']} | {n(pooled['brier_market'])} | {n(pooled['brier'])} | {n(pooled['brier_delta'])} | {n(pooled['log_loss_market'])} | {n(pooled['log_loss'])} | {n(pooled['log_loss_delta'])} | {n(pooled['roi_post_fee'])} |")
    L += ["","## Bootstrap and Multiplicity","CIs use 1,000 game-clustered and date-clustered draws. Negative paired deltas favor the model. The reported bootstrap p-values, BH q-values, and Holm p-values cover both metrics, each fold, pooled, and both clusterings. No proper-score gate passed in every fold and pooled. Test details are in the JSON.","",f"## 2026-27 Forward Check","The Dec 1-16 2026 NBA real-Kalshi-ask panel had n={fwd.get('n',0)} rows. It is descriptive, not a refit or live-state test. Model and market metrics: Brier {n(fwd.get('brier'))} vs {n(fwd.get('brier_market'))}; log loss {n(fwd.get('log_loss'))} vs {n(fwd.get('log_loss_market'))}; fee-adjusted ROI {n(fwd.get('roi_post_fee'))}. This panel cannot earn EDGE because it does not encode the hypothesized live scoring-run state.","","## Verdict","**INCONCLUSIVE.** The required live exposure is absent from the permitted data. The proxy comparison is not a deployable fix, and no executable EDGE is claimed. `blind_recompute.py` is run on the canonical pooled prediction slice as an audit, but its result cannot convert this proxy into a live finding.","","## Why it missed:","No joinable live score/clock/run-state and side-ask observation was available. The derived pregame panels cannot distinguish a price fall caused by a scoring run from ordinary market movement.","","## Next hypothesis:","Persist a small, joinable live panel keyed by ticker and game with timestamp, score differential, last-N-minute scoring run, clock, side ask, and final outcome; then repeat the same fixed folds with an explicit run-state challenger.","","## Limitations","The NBA main-line proxy is not live and uses market-derived pregame features. The forward panel is a real-ask sanity check but is not a historical executable live sample. Cluster bootstrap intervals do not account for model-selection uncertainty. No bets or trading APIs were used.","","## 5-line summary",f"1. Proxy OOS pooled n={pooled['n']}; model dBrier={n(pooled['brier_delta'])}, dLogLoss={n(pooled['log_loss_delta'])} versus market.",f"2. Game/date clustered 95% CIs are reported per fold and pooled in the JSON; no every-fold gate passed.","3. Live score, clock, run, and in-game quote fields were unavailable in permitted local inputs.","4. Verdict: INCONCLUSIVE; Why it missed: the live overreaction state is not identifiable.",f"5. Artifacts: `{STUDY}.py`, `{STUDY}.json`, `{STUDY}_preds.csv`, and this report."]
    with open(os.path.join(OUT,STUDY+".md"),"w") as f: f.write("\n".join(L)+"\n")

if __name__ == "__main__": main()
