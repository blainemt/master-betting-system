#!/usr/bin/env python3
"""SLQ-037 helper: reproduce FBQ-399 YES_VA95 leg pools (read-only, cached compact parquet)."""
import importlib.util, os, sys, time
import numpy as np, pandas as pd

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
FBQ = os.path.join(RUN, "fbq399_cos065_empirical_99pct_structural_leg_filter.py")
spec = importlib.util.spec_from_file_location("fbq399", FBQ)
fb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fb)

t0=time.time()
def log(m): print(f"[{time.time()-t0:6.1f}s] {m}", flush=True)

log("outcomes...")
outcomes = fb.build_outcome_panel()
ncaab_panel = fb.build_ncaab_league_panel()
team_games = fb.build_team_hazard_panel()
log("hist...")
hist, ha = fb.load_historical(outcomes, ncaab_panel, team_games)
log(f"hist={len(hist)}")
# assign fold role and OOS p_cal/p_low
hist["p_cal"]=np.nan; hist["p_low"]=np.nan; hist["fold_oos"]=""
for spec_fold in fb.FOLDS:
    fn=spec_fold["name"]; tr=hist[hist["season"].isin(spec_fold["train"])].copy().reset_index(drop=True)
    te_idx=hist.index[hist["season"].isin(spec_fold["test"])].to_numpy()
    te=hist.loc[te_idx].reset_index(drop=True)
    log(f"fit {fn} tr={len(tr)} te={len(te)}")
    (pred,), sc, info = fb.fit_predict_va(tr, [te], fn)
    hist.loc[te_idx,"p_cal"]=pred["p_cal"]
    hist.loc[te_idx,"p_low"]=pred["p_low"]
    hist.loc[te_idx,"fold_oos"]=fn
log("f3...")
f3, fa = fb.load_f3(outcomes, ncaab_panel, team_games)
log(f"f3={len(f3)} dates={fa['settled_binary_dates']}")
(pred_f3,), sc_full, info_full = fb.fit_predict_va(hist, [f3], "FULL")
f3["p_cal"]=pred_f3["p_cal"]; f3["p_low"]=pred_f3["p_low"]; f3["fold_oos"]="F3"
f3["season"]="2026-27-Dec"
# family masks for hist and f3
for d in [hist, f3]:
    masks = fb.family_masks(d)
    d["yes_va95"] = masks["YES_VA95"]
keep = ["sport","season","date","gid","entity","player_key","market","side",
        "line","alt_dist","ask","fair","hit","price_source","side_yes","p_cal","p_low",
        "fold_oos","yes_va95","z_line","var_mean","prior_n","prior_zero","hazard_low"]
h = hist[keep].copy()
for c in keep:
    if c not in f3.columns:
        f3[c]=np.nan
f = f3[[c for c in keep if c in f3.columns]].copy()
for c in keep:
    if c not in f.columns: f[c]=np.nan
f["fold_oos"]="F3"
f["price_source"]=f["price_source"].fillna("kalshi_ask")
out = pd.concat([h, f[keep]], ignore_index=True)
out.to_parquet(os.path.join(RUN,"slq037_pools.parquet"), index=False)
log(f"saved pools {out.shape}")
# audit counts
for fn in ["F1","F2","F3"]:
    z=out[out["fold_oos"]==fn]
    ask=z["ask"].astype(float)
    band90=(ask>=0.90)&(ask<0.99)&(z["side_yes"]==1)
    am=(ask>=0.96)&(ask<0.985)&(z["side_yes"]==1)
    va=z["yes_va95"] & band90
    log(f"{fn}: rows={len(z)} dates={z['date'].nunique()} band90_yes={band90.sum()} va={va.sum()} askmatched={am.sum()} va_dates={z.loc[va,'date'].nunique()} am_dates={z.loc[am,'date'].nunique()}")
    for lab,m in [("va",va),("b90",band90),("am",am)]:
        sub=z[m]
        gd=sub.groupby("date")["gid"].nunique()
        log(f"   {lab}: max_gids/day={gd.max()} days_ge16={int((gd>=16).sum())} days_ge8={int((gd>=8).sum())} ask={sub['ask'].mean():.4f} hit={sub['hit'].mean():.4f} bust={1-sub['hit'].mean():.4f}")
