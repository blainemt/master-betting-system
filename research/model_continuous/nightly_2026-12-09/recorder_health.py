import json
from pathlib import Path
import numpy as np,pandas as pd
O=Path(__file__).resolve().parent
x=pd.read_parquet(O/'joined.parquet');x=x[(x.horizon==60)&x.y.isin([0,1])&(x.date<='2026-12-08')&x.market.isin(['SPREAD','TOTAL'])].copy()
def ll(y,p):
 p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
x['bd']=(x.p-x.y)**2-(x.ask-x.y)**2;x['ld']=ll(x.y,x.p)-ll(x.y,x.ask)
def summ(d):
 if d.empty:return None
 z={'n':len(d),'games':int(d.gid.nunique()),'dates':sorted(d.date.unique().tolist()),'brier_model':float(((d.p-d.y)**2).mean()),'brier_ask':float(((d.ask-d.y)**2).mean()),'ll_model':float(ll(d.y,d.p).mean()),'ll_ask':float(ll(d.y,d.ask).mean()),'production_minus_ask':0.0}
 for k in ('bd','ld'):
  a=d.groupby('date')[k].agg(['sum','count']).to_numpy();rng=np.random.default_rng(20261209);i=rng.integers(0,len(a),(10000,len(a)));b=a[i].sum(1);v=b[:,0]/b[:,1];z[k]={'mean':float(a[:,0].sum()/a[:,1].sum()),'ci95':np.quantile(v,[.025,.975]).tolist() if len(a)>1 else None,'p':min(1.,(2*min((v<=0).sum(),(v>=0).sum())+1)/10001) if len(a)>1 else None}
 return z
def change(d,e,k):
 a=d.groupby('date')[k].agg(['sum','count']).to_numpy();b=e.groupby('date')[k].agg(['sum','count']).to_numpy()
 if len(a)<2 or len(b)<2:return None
 rng=np.random.default_rng(20261209);i=rng.integers(0,len(a),(10000,len(a)));j=rng.integers(0,len(b),(10000,len(b)));aa=a[i].sum(1);bb=b[j].sum(1);v=aa[:,0]/aa[:,1]-bb[:,0]/bb[:,1];return {'mean':float(a[:,0].sum()/a[:,1].sum()-b[:,0].sum()/b[:,1].sum()),'ci95':np.quantile(v,[.025,.975]).tolist(),'p':min(1.,(2*min((v<=0).sum(),(v>=0).sum())+1)/10001)}
out={'segments':{}};tests=[]
for (s,m),d in x.groupby(['sport','market']):
 ds=sorted(d.date.unique());a=d[d.date.isin(ds[-7:])];b=d[d.date.isin(ds[-14:-7])];v={'latest':summ(a),'prior':summ(b),'latest_minus_prior':{k:change(a,b,k) for k in ('bd','ld')}};key=s+'|'+m;out['segments'][key]=v
 for k in ('bd','ld'):
  tests.extend([(key+'|latest|'+k,v['latest'][k]['p'] or 1),(key+'|change|'+k,v['latest_minus_prior'][k]['p'] if v['latest_minus_prior'][k] else 1)])
order=sorted(range(len(tests)),key=lambda i:tests[i][1]);run=0;adj={}
for j,i in enumerate(order):run=max(run,(len(tests)-j)*tests[i][1]);adj[tests[i][0]]=min(1.,run)
out['holm_p']=adj;out['holm_family_size']=len(tests);out['notes']='Reconstructed earlier-date-only predictions; outcomes from final scores, not independently issued pregame p or native settlement; asks recorded T−60. Production q=ask. Some event schedule and snapshot coverage is missing.'
(O/'recorder_health.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
