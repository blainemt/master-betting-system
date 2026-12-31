#!/usr/bin/env python3
"""FBQ-1001: generate OOS preds CSV and run frozen evaluator on primary variants."""
import pandas as pd, numpy as np, json, subprocess, sys
from pathlib import Path
from scipy.optimize import minimize
from scipy.special import expit
ROOT=Path("/workspace/master-betting"); W=ROOT/"research/freebuff_runs/fbq1001_work"
P=pd.read_parquet(W/"panel_features.parquet")
P["et_date"]=P["et_date"].astype(str); P["game_cluster"]=P["event_ticker"].astype(str)
P["fresh_state"]=np.where((P.max_age_min<=60)&(P.n_books>=5),"SYNC",np.where(P.max_age_min>120,"STALE","INTERMEDIATE"))
elig=P[(P.ask>=0.50)&(P.ask<=0.99)].copy()
train=elig[elig.et_date<="2026-12-10"]; test=elig[elig.et_date>="2026-12-11"].copy()
def logit(p):
    p=np.clip(np.asarray(p,float),1e-4,1-1e-4); return np.log(p/(1-p))
def design(d):
    cont=np.column_stack([logit(d.fair_sel),logit(d.entry_mid),d["div"],np.log1p(d.n_books),
                          np.log1p(np.clip(d.k_age_min,0,None)),np.log1p(np.clip(d.book_age_min,0,None)),d.spread_ks])
    dm=np.column_stack([(d.market=="spread").astype(float),(d.market=="total").astype(float)])
    ds=np.column_stack([(d.sport==sp).astype(float) for sp in ["NHL","NFL","NCAAB"]])
    return cont, np.column_stack([dm,ds])
Ctr,Dtr=design(train); Cte,Dte=design(test)
mu=Ctr.mean(0); sd=Ctr.std(0); sd[sd==0]=1.0
Xtr=np.column_stack([np.ones(len(train)),(Ctr-mu)/sd,Dtr])
Xte=np.column_stack([np.ones(len(test)),(Cte-mu)/sd,Dte])
ytr=train.hit.to_numpy(float)
def fn(w):
    z=Xtr@w; p=expit(np.clip(z,-30,30)); eps=1e-9
    loss=-np.mean(ytr*np.log(p+eps)+(1-ytr)*np.log(1-p+eps))+1e-4*np.sum(w[1:]**2)
    grad=(Xtr.T@(p-ytr))/len(ytr)+2e-4*w*(np.arange(len(w))>0)
    return loss,grad
w=minimize(fn,np.zeros(Xtr.shape[1]),jac=True,method="L-BFGS-B",options={"maxiter":500}).x
test["p_model"]=expit(np.clip(Xte@w,-30,30))
test["p_market"]=test.ask.astype(float)
test["outcome"]=test.hit.astype(int)
test["game_id"]=test.event_ticker.astype(str)
test["fold"]="test_2026-27_dec11-26"
out_cols=["et_date","game_id","ticker","side","sport","market","fold","p_model","p_market","ask","outcome",
          "entry_mid","close_mid","fresh_state","div","n_books","k_age_min","book_age_min","spread_ks"]
preds=test[out_cols].copy()
main=ROOT/"research/freebuff_runs/fbq1001_env_quote_freshness_thin_liquid_divergence_preds.csv"
preds.to_csv(main,index=False)
print("wrote preds",main,len(preds),"test dates",preds.et_date.nunique())
# frozen evaluator on test all and primary subsets
FE=ROOT/"research/freebuff_runs/frozen_evaluator.py"
def run_fe(df, variant, status="discard"):
    tmp=W/f"_tmp_{variant}.csv"; df.to_csv(tmp,index=False)
    out=W/f"frozen_{variant}.json"
    cmd=[sys.executable,str(FE),"eval","--preds",str(tmp),"--study-id","FBQ-1001","--variant-id",variant,
         "--family","quote_freshness_divergence","--status",status,"--col","date=et_date","--col","p_market=ask",
         "--col","group=game_id","--out",str(out)]
    r=subprocess.run(cmd,capture_output=True,text=True)
    print(variant,"rc",r.returncode, (r.stdout[-300:] if r.stdout else ""), (r.stderr[-300:] if r.stderr else ""))
    tmp.unlink(missing_ok=True)
    return json.load(open(out)) if out.exists() else None
res={}
res["TEST_ALL"]=run_fe(preds,"FBQ-1001_TEST_ALL")
res["P1_SYNC_DIVPOS"]=run_fe(preds[(preds.fresh_state=="SYNC")&(preds["div"]>0)],"FBQ-1001_P1_SYNC_DIVPOS")
res["P2_STALE_DIVPOS"]=run_fe(preds[(preds.fresh_state=="STALE")&(preds["div"]>0)],"FBQ-1001_P2_STALE_DIVPOS")
json.dump(res,open(W/"frozen_evals.json","w"),indent=2,default=str)
for k,v in res.items():
    if v:
        print("\n",k, {kk:v.get(kk) for kk in ["n","brier","brier_skill_vs_market","log_loss","roi_pre_fee","roi_post_fee","hit_rate","avg_clv"] if kk in v})
