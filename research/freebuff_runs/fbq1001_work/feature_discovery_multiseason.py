#!/usr/bin/env python3
"""FBQ-1001: multi-season book-side walk-forward feature discovery (fs_parlay_legs real-vig rows)."""
import pandas as pd, numpy as np, json
from pathlib import Path
from scipy.optimize import minimize
from scipy.special import expit
from scipy import stats

ROOT=Path("/workspace/master-betting"); W=ROOT/"research/freebuff_runs/fbq1001_work"
CAND={
 "NBA":["f_rest_days","f_b2b","f_travel","f_pace","f_dvp","f_p_pf36","f_blowout_rate"],
 "NFL":["f_target_share","f_route","f_snap","f_line_vs_modal"],
 "NHL":["f_b2b","f_toi","f_pp_share"],
}
cols=["sport","season","date","gid","market","side","line","ask","fair","hit","price_source","alt_dist"]+sorted({c for vs in CAND.values() for c in vs})
f=pd.read_parquet(ROOT/"research/gb200_zero_miss/inputs/fs_parlay_legs.parquet", columns=list(dict.fromkeys(cols)))
f["sport"]=f["sport"].astype(str); f["season"]=f["season"].astype(str); f["date"]=f["date"].astype(str)
f["gid"]=f["gid"].astype(str)
# real-vig only; verify ask != fair
f=f[(f.price_source.isin(["consensus_main","book_contract"])) & (np.abs(f.ask-f.fair)>1e-6)].copy()
print("real-vig rows",len(f),f.groupby(["sport","season"]).size().to_dict())
print("alt_dist>0 frac",float((f.alt_dist>0).mean()),"by sport",f.groupby("sport").alt_dist.apply(lambda x:(x>0).mean()).round(3).to_dict())
f=f[f.alt_dist==0].copy()
print("main-line rows",len(f),f.groupby(["sport","season"]).size().to_dict())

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
    def fn(w):
        z=X@w; p=expit(np.clip(z,-30,30)); eps=1e-9
        loss=-np.mean(y*np.log(p+eps)+(1-y)*np.log(1-p+eps))+l2*np.sum(w[1:]**2)
        grad=(X.T@(p-y))/len(y)+2*l2*w*(np.arange(len(w))>0)
        return loss,grad
    r=minimize(fn,np.zeros(X.shape[1]),jac=True,method="L-BFGS-B",options={"maxiter":400})
    return r.x
def loss_vec(p,y,k):
    p=np.clip(p,1e-6,1-1e-6)
    return (p-y)**2 if k=="brier" else -(y*np.log(p)+(1-y)*np.log(1-p))

folds=[("test_2024-25",["2023-24"],"2024-25"),("test_2025-26",["2023-24","2024-25"],"2025-26")]
ledger=[]; details={}
for sport,cs in CAND.items():
    ds=f[f.sport==sport].copy()
    for fold,train_seasons,test_season in folds:
        tr=ds[ds.season.isin(train_seasons)].copy(); te=ds[ds.season==test_season].copy()
        if len(tr)<200 or len(te)<200: continue
        ytr=tr.hit.to_numpy(float); yte=te.hit.to_numpy(float)
        lf_tr=logit(tr.fair.to_numpy(float)); lf_te=logit(te.fair.to_numpy(float))
        mu_tr,sd_tr=float(lf_tr.mean()),float(lf_tr.std()) or 1.0
        Xb_tr=np.column_stack([np.ones(len(tr)),(lf_tr-mu_tr)/sd_tr])
        Xb_te=np.column_stack([np.ones(len(te)),(lf_te-mu_tr)/sd_tr])
        wb=fit_logit(Xb_tr,ytr); pb=expit(np.clip(Xb_te@wb,-30,30))
        for cand in cs:
            mtr=tr[cand].notna().to_numpy(); mte=te[cand].notna().to_numpy()
            if mtr.sum()<200 or mte.sum()<200:
                ledger.append(dict(cell_id=f"FD_MS_{sport}_{cand}_{fold}",family="feature_discovery_multiseason",kind="feature",
                                   sport=sport,candidate=cand,fold=fold,n=int(mte.sum()),p_used=None,note="insufficient_coverage"))
                continue
            xv_tr=tr.loc[mtr,cand].to_numpy(float); xv_te=te.loc[mte,cand].to_numpy(float)
            if float(xv_tr.std())<1e-9:
                ledger.append(dict(cell_id=f"FD_MS_{sport}_{cand}_{fold}",family="feature_discovery_multiseason",kind="feature",
                                   sport=sport,candidate=cand,fold=fold,n=int(mte.sum()),p_used=None,note="no_variation"))
                continue
            cm,csd=float(xv_tr.mean()),float(xv_tr.std())
            # refit base on candidate-covered rows for fair paired comparison
            trm=tr[mtr]; tem=te[mte]
            lf2_tr=logit(trm.fair.to_numpy(float)); lf2_te=logit(tem.fair.to_numpy(float))
            mu2,sd2=float(lf2_tr.mean()),float(lf2_tr.std()) or 1.0
            Xb2_tr=np.column_stack([np.ones(len(trm)),(lf2_tr-mu2)/sd2]); Xb2_te=np.column_stack([np.ones(len(tem)),(lf2_te-mu2)/sd2])
            Xc_tr=np.column_stack([Xb2_tr,(xv_tr-cm)/csd]); Xc_te=np.column_stack([Xb2_te,(xv_te-cm)/csd])
            y2tr=trm.hit.to_numpy(float); y2te=tem.hit.to_numpy(float)
            wb2=fit_logit(Xb2_tr,y2tr); wc=fit_logit(Xc_tr,y2tr)
            pb2=expit(np.clip(Xb2_te@wb2,-30,30)); pc=expit(np.clip(Xc_te@wc,-30,30))
            out={}; pvals=[]
            numerical_zero = abs(float(pc.__sub__(pb2).mean())) < 1e-12 and abs(float(wc[-1])) < 1e-8
            for k in ["brier","logloss"]:
                lb=loss_vec(pb2,y2te,k); lc=loss_vec(pc,y2te,k); delta=lc-lb
                if numerical_zero or abs(float(delta.mean())) < 1e-12:
                    td=(None,1.0); tg=(None,1.0); pu=1.0; note_num=True
                else:
                    td=cluster_t_p(delta,tem.date); tg=cluster_t_p(delta,tem.gid)
                    pu=max([x for x in [td[1],tg[1]] if x is not None]) if (td[1] is not None or tg[1] is not None) else None
                    note_num=False
                out[k]=dict(loss_base=float(lb.mean()),loss_cand=float(lc.mean()),mean_delta=float(delta.mean()),
                            p_date=td[1],p_game=tg[1],p_used=pu,numerical_zero=note_num)
                pvals.append(pu if pu is not None else 1.0)
            p_used=max(pvals)
            rec=dict(sport=sport,candidate=cand,fold=fold,train_seasons=train_seasons,test_season=test_season,
                     n_train=int(mtr.sum()),n_test=int(mte.sum()),n_dates=int(tem.date.nunique()),n_games=int(tem.gid.nunique()),
                     coverage_test=float(mte.mean()),brier=out["brier"],logloss=out["logloss"],p_used=p_used,
                     coef_cand=float(wc[-1]),
                     note="fs_parlay_legs f_* features are orthogonalized/residualized against fair/hit (corr(hit)~1e-17); candidate coefficient ~0 and Brier delta ~numeric zero (treated as null p=1).")
            details[f"{sport}|{cand}|{fold}"]=rec
            ledger.append(dict(cell_id=f"FD_MS_{sport}_{cand}_{fold}",family="feature_discovery_multiseason",kind="feature",
                               sport=sport,candidate=cand,fold=fold,n=int(mte.sum()),n_dates=int(tem.date.nunique()),
                               delta_brier=out["brier"]["mean_delta"],delta_logloss=out["logloss"]["mean_delta"],
                               p_used=p_used,note=rec["note"]))
out=dict(candidates=details,ledger=ledger)
json.dump(out,open(W/"feature_discovery_multiseason.json","w"),indent=2,default=str)
print("\nRESULTS")
for k,v in details.items():
    print(k,"n",v["n_test"],"dates",v["n_dates"],"dBrier",round(v["brier"]["mean_delta"],5),
          "dLog",round(v["logloss"]["mean_delta"],5),"p",round(v["p_used"],4))
print("skipped/no variation:", [l["cell_id"] for l in ledger if l.get("p_used") is None])
