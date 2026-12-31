#!/usr/bin/env python3
"""FBQ-1001: mandatory autonomous feature discovery on Dec-2026 Kalshi panel (WF Dec 3-10 -> Dec 11-26)."""
import pandas as pd, numpy as np, json
from pathlib import Path
from scipy.optimize import minimize
from scipy.special import expit
from scipy import stats

W=Path("/workspace/master-betting/research/freebuff_runs/fbq1001_work")
SEED=100201
P=pd.read_parquet(W/"panel_features.parquet")
P["et_date"]=P["et_date"].astype(str)
P["game_cluster"]=P["event_ticker"].astype(str)
elig=P[(P.ask>=0.50)&(P.ask<=0.99)].copy()
train=elig[elig.et_date<="2026-12-10"]; test=elig[elig.et_date>="2026-12-11"]

def logit(p):
    p=np.clip(np.asarray(p,float),1e-4,1-1e-4); return np.log(p/(1-p))
def cluster_t_p(d,clusters):
    d=np.asarray(d,float); m=np.isfinite(d); d=d[m]; cl=pd.Series(np.asarray(clusters)[m]).astype(str).values
    if len(d)<2: return None,None
    codes,uniq=pd.factorize(cl); C=len(uniq)
    if C<2: return None,None
    mean=d.mean(); sums=np.bincount(codes,weights=d,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    T=sums-cnts*mean; var=float(np.sum(T**2)*(C/(C-1.0))/(len(d)**2))
    if not np.isfinite(var) or var<=0: return 0.0,1.0
    t=mean/np.sqrt(var); return float(t),float(2*stats.t.sf(abs(t),df=max(C-1,1)))
def fit_logit(X,y,l2=1e-4):
    def f(w):
        z=X@w; p=expit(np.clip(z,-30,30)); eps=1e-9
        loss=-np.mean(y*np.log(p+eps)+(1-y)*np.log(1-p+eps))+l2*np.sum(w[1:]**2)
        grad=(X.T@(p-y))/len(y)+2*l2*w*(np.arange(len(w))>0)
        return loss,grad
    r=minimize(f,np.zeros(X.shape[1]),jac=True,method="L-BFGS-B",options={"maxiter":400})
    return r.x
def base_design(d):
    cont=np.column_stack([logit(d.fair_sel),logit(d.entry_mid),d["div"]])
    dm=np.column_stack([(d.market=="spread").astype(float),(d.market=="total").astype(float)])
    ds=np.column_stack([(d.sport==sp).astype(float) for sp in ["NHL","NFL","NCAAB"]])
    return np.column_stack([cont,dm,ds])

CANDIDATES=[
 ("cand_n_books","Dec panel book count (multi-book liquidity)"),
 ("cand_book_overround","Dec panel book consensus real vig (overround)"),
 ("cand_kalshi_oi_log","Dec panel log1p Kalshi open interest"),
 ("cand_kalshi_volume_log","Dec panel log1p Kalshi volume"),
 ("cand_rest_diff_home_minus_away","DuckDB games table home-minus-away rest days"),
 ("cand_prior5_margin_diff","DuckDB games table prior-5 scoring margin diff"),
 ("cand_prior5_total_sum","DuckDB games table prior-5 combined total pace"),
 ("cand_nfl_pbp_dropbacks_diff","feature_mart PBP NFL prior-5 dropbacks diff (NFL rows)"),
 ("cand_nfl_pbp_targets_diff","feature_mart PBP NFL prior-5 targets diff (NFL rows)"),
]
ledger=[]; details={}
for cand,desc in CANDIDATES:
    only_nfl = cand.startswith("cand_nfl_pbp")
    tr=train if not only_nfl else train[train.sport=="NFL"]
    te=test if not only_nfl else test[test.sport=="NFL"]
    tr=tr[tr[cand].notna()].copy(); te=te[te[cand].notna()].copy()
    rec=dict(candidate=cand,description=desc,only_nfl=only_nfl,train_n=len(tr),test_n=len(te),
             train_dates=int(tr.et_date.nunique()),test_dates=int(te.et_date.nunique()),
             train_coverage=float(train[cand].notna().mean()),test_coverage=float(test[cand].notna().mean()))
    if len(tr)<50 or len(te)<50 or tr[cand].std()<1e-9:
        rec["status"]="INSUFFICIENT_DATA_OR_NO_VARIATION"; details[cand]=rec
        ledger.append(dict(cell_id=f"FD_PANEL_{cand}",family="feature_discovery_panel",kind="feature",
                           n=int(len(te)),n_dates=int(te.et_date.nunique()) if len(te) else 0,p_used=None,
                           note=rec["status"]))
        continue
    Ctr=base_design(tr); Cte=base_design(te)
    mu=Ctr.mean(0); sd=Ctr.std(0); sd[sd==0]=1.0
    # standardize candidate using train mean/std
    cm,cs=float(tr[cand].mean()),float(tr[cand].std())
    if cs==0: cs=1.0
    Xtr_base=np.column_stack([np.ones(len(tr)),(Ctr-mu)/sd])
    Xte_base=np.column_stack([np.ones(len(te)),(Cte-mu)/sd])
    Xtr_cand=np.column_stack([Xtr_base,(tr[cand].to_numpy(float)-cm)/cs])
    Xte_cand=np.column_stack([Xte_base,(te[cand].to_numpy(float)-cm)/cs])
    ytr=tr.hit.to_numpy(float); yte=te.hit.to_numpy(float)
    wb=fit_logit(Xtr_base,ytr); wc=fit_logit(Xtr_cand,ytr)
    pb=expit(np.clip(Xte_base@wb,-30,30)); pc=expit(np.clip(Xte_cand@wc,-30,30))
    def loss(p,y,k): p=np.clip(p,1e-6,1-1e-6); return (p-y)**2 if k=="brier" else -(y*np.log(p)+(1-y)*np.log(1-p))
    out={}
    pvals=[]
    for k in ["brier","logloss"]:
        lb=loss(pb,yte,k); lc=loss(pc,yte,k); delta=lc-lb
        td=cluster_t_p(delta,te.et_date); tg=cluster_t_p(delta,te.game_cluster)
        pu=max([x for x in [td[1],tg[1]] if x is not None]) if (td[1] is not None or tg[1] is not None) else None
        out[k]=dict(loss_base=float(lb.mean()),loss_cand=float(lc.mean()),mean_delta=float(delta.mean()),
                    p_date=td[1],p_game=tg[1],p_used=pu)
        pvals.append(pu if pu is not None else 1.0)
    p_used=max(pvals)
    rec.update(dict(status="TESTED",brier=out["brier"],logloss=out["logloss"],p_used=p_used,
                    coef_cand=float(wc[-1])))
    details[cand]=rec
    ledger.append(dict(cell_id=f"FD_PANEL_{cand}",family="feature_discovery_panel",kind="feature",
                       n=int(len(te)),n_dates=int(te.et_date.nunique()),
                       loss_base_brier=out["brier"]["loss_base"],loss_cand_brier=out["brier"]["loss_cand"],
                       delta_brier=out["brier"]["mean_delta"],delta_logloss=out["logloss"]["mean_delta"],
                       p_used=p_used))
out=dict(candidates=details,ledger=ledger)
json.dump(out,open(W/"feature_discovery_panel.json","w"),indent=2,default=str)
for c,v in details.items():
    print(c, v.get("status"), "test_n",v["test_n"],"dates",v["test_dates"],
          "dBrier",round(v.get("brier",{}).get("mean_delta",np.nan),5) if "brier" in v else None,
          "dLogloss",round(v.get("logloss",{}).get("mean_delta",np.nan),5) if "logloss" in v else None,
          "p",round(v["p_used"],4) if v.get("p_used") is not None else None)
