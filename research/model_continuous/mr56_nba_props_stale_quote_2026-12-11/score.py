#!/usr/bin/env python3
"""MR-56: NBA props served p vs last pre-tip Kalshi ask, split by quote staleness (lead = tip - logged_at). Read-only on committed health_rows_last.csv.gz."""
import json, hashlib, numpy as np, pandas as pd
SRC='../nightly_2026-12-11/health_rows_last.csv.gz'
sha=hashlib.sha256(open(SRC,'rb').read()).hexdigest()
H=pd.read_csv(SRC); N=H[H.sport=='nba'].copy()
N['lead_h']=(pd.to_datetime(N.tip,utc=True)-pd.to_datetime(N.logged_at,utc=True)).dt.total_seconds()/3600
N['bd']=(N.p-N.y)**2-(N.ask-N.y)**2
def boot(d,B=2000,seed=20261211):
    t=d.groupby('game')['bd'].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy()
    v=float(s.sum()/n.sum())
    if len(n)<2:return [round(v,5),None,None]
    i=np.random.default_rng(seed).integers(0,len(n),(B,len(n)));b=s[i].sum(1)/n[i].sum(1)
    return [round(v,5),round(float(np.quantile(b,.025)),5),round(float(np.quantile(b,.975)),5)]
def summ(d):
    return dict(n=len(d),games=int(d.game.nunique()),dates=int(d.date.nunique()),date_list=sorted(d.date.unique()),
        hit=round(float(d.y.mean()),4),mean_p=round(float(d.p.mean()),4),mean_ask=round(float(d.ask.mean()),4),
        model_brier=round(float(((d.p-d.y)**2).mean()),5),ask_brier=round(float(((d.ask-d.y)**2).mean()),5),gap_ci=boot(d))
out={'src':SRC,'sha256':sha,'bootstrap':'game-clustered, 2000 draws, seed 20261211, percentile 95%','arms':{},'per_date':{},'by_stat':{},'by_side':{}}
qf={'all':lambda d:d,'le3h':lambda d:d[d.lead_h<=3],'le1h':lambda d:d[d.lead_h<=1],'gt3h_stale':lambda d:d[d.lead_h>3]}
for q,f in qf.items():
    for dx,g in [('incl_dec10',lambda d:d),('excl_dec10',lambda d:d[d.date!='2026-12-10'])]:
        d=g(f(N));k=f'{q}|{dx}'
        out['arms'][k]=summ(d)
        out['per_date'][k]={dt:dict(n=len(z),games=int(z.game.nunique()),gap=round(float(z.bd.mean()),5),hit=round(float(z.y.mean()),4),mean_p=round(float(z.p.mean()),4),mean_ask=round(float(z.ask.mean()),4)) for dt,z in d.groupby('date')}
        out['arms'][k]['dates_gap_neg']=sum(v['gap']<0 for v in out['per_date'][k].values())
        out['by_stat'][k]={m:dict(n=len(z),games=int(z.game.nunique()),dates=int(z.date.nunique()),gap_ci=boot(z)) for m,z in d.groupby('market')}
        out['by_side'][k]={s:dict(n=len(z),games=int(z.game.nunique()),hit=round(float(z.y.mean()),4),mean_p=round(float(z.p.mean()),4),mean_ask=round(float(z.ask.mean()),4),gap_ci=boot(z)) for s,z in d.groupby('side')}
# Dec 10 only arms (the nightly headline population)
out['dec10_only']={}
for q,f in qf.items():
    d=f(N[N.date=='2026-12-10']);out['dec10_only'][q]=summ(d)
    out['dec10_only'][q+'_by_stat']={m:dict(n=len(z),gap_ci=boot(z)) for m,z in d.groupby('market')}
# lead bins
bins=[0,1,3,6,1e9];N['lb']=pd.cut(N.lead_h,bins,right=True)
out['lead_bins']={str(b):dict(incl=summ(z),excl_dec10=summ(z[z.date!='2026-12-10']),dec10_rows=int((z.date=='2026-12-10').sum())) for b,z in N.groupby('lb',observed=True)}
json.dump(out,open('results.json','w'),indent=1)
for k,v in out['arms'].items():print(k,v['n'],v['games'],v['dates'],v['gap_ci'],'hit',v['hit'],'p',v['mean_p'],'ask',v['mean_ask'],'negdates',v['dates_gap_neg'])
for k,v in out['dec10_only'].items():print('dec10',k,v)
print(json.dumps(out['lead_bins'],indent=0))
print(json.dumps(out['per_date'],indent=0))
