#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import csv, gzip, hashlib, json, subprocess
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path('/workspace/master-betting')
HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'round_15/discovery_slice.csv.gz'
sha=hashlib.sha256(SRC.read_bytes()).hexdigest()
assert sha=='47e55a39569d2518629a4ffc2d91ca383c2fb5653194bc8503bf866af8f965b3'
rel=str((HERE/'PREREG.md').relative_to(ROOT))
commit=subprocess.check_output(['git','-C',str(ROOT),'log','-1','--format=%H','--',rel],text=True).strip()
assert subprocess.check_output(['git','-C',str(ROOT),'show',f'{commit}:{rel}'])==(HERE/'PREREG.md').read_bytes()
allowed={'2026-11-06','2026-11-10','2026-11-11','2026-11-12','2026-11-13','2026-11-14'}
rows=[]; audit=Counter()
with gzip.open(SRC,'rt',newline='') as f:
 for row in csv.DictReader(f):
  if row['date_pt'] not in allowed:
   audit['outside_dates']+=1; continue
  ticker=row['ticker']; parts=ticker.split('-')
  if parts[0]!='KXNBA3PT' or parts[-1] not in ('1','2'):
   audit['other_ticker_rows']+=1; continue
  rows.append({k:row[k] for k in ('date_pt','ticker','eid','side','ask','y','mid','yes_bid','yes_ask')})
d=pd.DataFrame(rows)
for col in ['ask','y','mid','yes_bid','yes_ask']: d[col]=pd.to_numeric(d[col],errors='coerce')
d['rung']=d.ticker.str.rsplit('-',n=1).str[-1].astype(int)
audit['candidate_rows']=len(d); audit['candidate_tickers']=int(d.ticker.nunique())
kept=[]
for ticker,g in d.groupby('ticker',sort=True):
 valid=(len(g)==2 and set(g.side)=={'yes','no'} and g.eid.nunique()==1 and g.date_pt.nunique()==1 and g.eid.notna().all() and g.eid.ne('').all() and g.y.isin([0,1]).all() and g.y.sum()==1 and g.ask.between(0,1,inclusive='neither').all() and g.mid.nunique()==1 and g.yes_bid.nunique()==1 and g.yes_ask.nunique()==1 and np.isclose(g['mid'].iloc[0],(g.yes_bid.iloc[0]+g.yes_ask.iloc[0])/2))
 if valid: kept.append(g)
 else: audit['invalid_tickers']+=1; audit['invalid_rows']+=len(g)
d=pd.concat(kept,ignore_index=True) if kept else d.iloc[0:0].copy()
assert not d.duplicated(['ticker','side']).any()
assert d.groupby('eid').date_pt.nunique().max()<=1
assert set(d.date_pt)<=allowed

def fee(p): return np.ceil(100*.07*p*(1-p)-1e-12)/100
p=d['ask'].to_numpy(); y=d['y'].to_numpy()
d['fee_calc']=fee(p); d['net']=y-p-d.fee_calc; d['cost']=p+d.fee_calc
d['side_mid']=np.where(d.side.eq('yes'),d.mid,1-d.mid)
d['residual']=d.y-d.side_mid
endpoint_names=['rung1_yes_mid_residual','rung1_no_net','rung2_yes_mid_residual','rung2_no_net']
filters=[(1,'yes','residual'),(1,'no','net'),(2,'yes','residual'),(2,'no','net')]
def make_matrix(cluster):
 keys=sorted(d[cluster].unique()); index={k:i for i,k in enumerate(keys)}
 matrix=np.zeros((len(keys),4,2))
 for j,(rung,side,col) in enumerate(filters):
  z=d[(d.rung==rung)&(d.side==side)].groupby(cluster)[col].agg(['count','sum'])
  for key,row in z.iterrows(): matrix[index[key],j]=[row['count'],row['sum']]
 return keys,matrix

def metric(x):
 with np.errstate(divide='ignore',invalid='ignore'): return x[...,1]/x[...,0]
games, gm=make_matrix('eid'); dates, dm=make_matrix('date_pt')
observed=metric(gm.sum(axis=0))
def bootstrap(mat,seed):
 rng=np.random.default_rng(seed); n=len(mat)
 if not n: return np.full((5000,4),np.nan)
 w=rng.multinomial(n,np.full(n,1/n),size=5000)
 return metric(np.einsum('ij,jkl->ikl',w,mat,optimize=True))
gb=bootstrap(gm,131055); db=bootstrap(dm,131056)
endpoints=[]
for j,(rung,side,col) in enumerate(filters):
 subset=d[(d.rung==rung)&(d.side==side)]
 gfinite=np.isfinite(gb[:,j]); dfinite=np.isfinite(db[:,j]); enough=subset.eid.nunique()>=10 and subset.date_pt.nunique()>=5
 gok=bool(enough and gfinite.mean()>=.99 and np.isfinite(observed[j])); dok=bool(enough and dfinite.mean()>=.99 and np.isfinite(observed[j]))
 value=float(observed[j]) if np.isfinite(observed[j]) else None
 pv=float((1+np.count_nonzero(np.abs(gb[gfinite,j]-value)>=abs(value)))/5001) if gok else 1.0
 endpoints.append(dict(name=endpoint_names[j],n=len(subset),games=int(subset.eid.nunique()),dates=int(subset.date_pt.nunique()),estimate=value,game_ci95=np.quantile(gb[gfinite,j],[.025,.975]).tolist() if gok else None,date_ci95=np.quantile(db[dfinite,j],[.025,.975]).tolist() if dok else None,p=pv,game_finite=int(gfinite.sum()),date_finite=int(dfinite.sum()),eligible=gok))
def adjust(ps,fac):
 ps=np.array(ps); m=len(ps); order=np.argsort(ps); z=np.minimum.accumulate((ps[order]*m*fac/np.arange(1,m+1))[::-1])[::-1]; out=np.empty(m); out[order]=np.minimum(1,z); return out
ps=[x['p'] for x in endpoints]
for entry,bh,by in zip(endpoints,adjust(ps,1),adjust(ps,sum(1/i for i in range(1,5)))): entry.update(bh_q=float(bh),by_q=float(by))
cells=[]
for rung in (1,2):
 for side in ('yes','no'):
  v=d[(d.rung==rung)&(d.side==side)]; p=v['ask'].to_numpy(); y=v.y.to_numpy(); m=v.side_mid.to_numpy(); valid=p+.01<1; t=p[valid]+.01; stressfee=fee(t)
  if not len(v): cells.append({'rung':rung,'side':side,'n':0}); continue
  ll=lambda q:float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q)))
  cells.append(dict(rung=rung,side=side,n=len(v),games=int(v.eid.nunique()),dates=int(v.date_pt.nunique()),hit=float(y.mean()),ask=float(p.mean()),mid=float(m.mean()),hit_minus_ask=float(np.mean(y-p)),hit_minus_mid=float(np.mean(y-m)),ask_ll=ll(p),mid_ll=ll(m),ask_brier=float(np.mean((y-p)**2)),mid_brier=float(np.mean((y-m)**2)),fee_roi=float(v.net.sum()/v.cost.sum()),stress_roi=float(np.sum(y[valid]-t-stressfee)/np.sum(t+stressfee)) if valid.any() else None,stress_excluded=int((~valid).sum())))
out=dict(prereg_commit=commit,source_sha256=sha,dates=sorted(d.date_pt.unique()),audit=dict(audit),family_size=4,endpoints=endpoints,cells=cells)
(HERE/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
