import pandas as pd, numpy as np, os, sys, json
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); from common import *
X=pd.read_parquet(H+"/m3_loo_legs.parquet"); X=X[X.bidp>=0.01]
res=[]
for thr in (0.0,0.02,0.04):
    for liq in ("taker","maker"):
        s=X[X["edge_"+liq]>thr]
        pr=s.price if liq=="taker" else s.bidp
        for k_as in ((0,) if liq=="taker" else (0,.25,.5)):
            w=np.where(s.hit==1,1-k_as,1.0)
            m,lo,hi,p=cluster_ci(roi_rows(pr,s.hit,0.07 if liq=="taker" else 0.0),s.gid,weights=w,B=1000)
            res.append(dict(thr=thr,liq=liq,adverse=k_as,n=len(s),games=s.gid.nunique(),hit=s.hit.mean(),p_model=s.p_model.mean(),price=pr.mean(),edge_pp=100*(s.hit.mean()-pr.mean()),roi=m,lo=lo,hi=hi,p=p))
        if liq=="maker" and thr==0.04: s.assign(outcome=s.hit,p_market=s.bidp,date=s.date.dt.strftime("%Y-%m-%d"),fee_type="maker")[["outcome","date","gid","p_market","p_model","fee_type"]].to_csv(H+"/preds_m3_loo_maker_thr04_fullfill.csv",index=False)
        if liq=="taker" and thr==0.0: s.assign(outcome=s.hit,p_market=s.price,date=s.date.dt.strftime("%Y-%m-%d"))[["outcome","date","gid","p_market","p_model"]].to_csv(H+"/preds_m3_loo_taker_thr0.csv",index=False)
R=pd.DataFrame(res); R.to_csv(H+"/m3_loo_results.csv",index=False); print(R.round(4).to_string(index=False))
j=json.load(open(H+"/m3_summary.json")); j["loo"]=R.round(5).to_dict("records"); json.dump(j,open(H+"/m3_summary.json","w"),indent=1)
