#!/usr/bin/env python3
"""Replay timestamp coverage, not execution, on the prespecified exposed slice."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, math
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import binomtest
D=Path(__file__).resolve().parent
qp=D.parent/'round_1/discovery_quotes.parquet'; sp=D.parent/'round_14/discovery_slice.csv.gz'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''): h.update(b)
 return h.hexdigest()
lo=datetime(2026,11,17,8,tzinfo=timezone.utc); hi=datetime(2026,11,20,8,tzinfo=timezone.utc)
q=pq.read_table(qp,columns=['id','ticker','game','time','tip','yes_bid','yes_ask','yes_ask_size'],filters=[('tip','>=',lo),('tip','<',hi)]).to_pandas()
q=q.sort_values(['ticker','time','id']).drop_duplicates(['ticker','time'],keep='last')
x=pd.read_csv(sp,dtype={'game':str}); x=x[x.date.isin(['2026-11-17','2026-11-18','2026-11-19']) & x.side.eq('yes')].copy()
assert not x.duplicated(['ticker','side','horizon','rule']).any()
qs={t:g for t,g in q.groupby('ticker',sort=False)}
H={'6h':360,'2h':120,'60m':60,'15m':15}; rules=['mid','mid-1c','mid-2c','bid+1c']; rows=[]; errors={}
def err(s): errors[s]=errors.get(s,0)+1
for v in x.itertuples(index=False):
 g=qs.get(v.ticker)
 if g is None: err('no_quotes'); continue
 if g.game.nunique()!=1 or str(g.game.iloc[0])!=str(v.game) or g.tip.nunique()!=1: err('game_tip'); continue
 tip=g.tip.iloc[0]; target=tip-pd.Timedelta(minutes=H[v.horizon]); expiry=tip-pd.Timedelta(seconds=60)
 t=g.time.astype('int64').to_numpy()/1e6; tar=target.timestamp(); end=expiry.timestamp(); tp=tip.timestamp(); i=np.searchsorted(t,tar,side='right')-1
 if i<0: err('no_initial');continue
 age=tar-t[i]
 if not 0<=age<=1800: err('age');continue
 bid=float(g.yes_bid.iloc[i]); ask=float(g.yes_ask.iloc[i]); mid=(bid+ask)/2
 p=math.floor(({'mid':mid,'mid-1c':mid-.01,'mid-2c':mid-.02,'bid+1c':bid+.01}[v.rule]+1e-9)*100)/100
 if not (np.isclose(mid,v.mid,atol=1e-8) and np.isclose(ask,v.ask,atol=1e-8) and np.isclose(p,v.price,atol=1e-8)):err('price');continue
 times=t[i+1:]; a=g.yes_ask.iloc[i+1:].to_numpy(float); dep=g.yes_ask_size.iloc[i+1:].to_numpy(float)
 before=(times>tar)&(times<end); path=times[before]
 # A gap begins at the last known timestamp. A gap ending exactly 120s is allowed.
 checkpoints=np.r_[tar,path,end]; dif=np.diff(checkpoints); gapix=np.flatnonzero(dif>120); gap=float(checkpoints[gapix[0]]) if len(gapix) else None
 def evaluate(price):
  valid=(times>tar)&np.isfinite(a)&np.isfinite(dep)&(dep>0)&(a<price-1e-9)
  naive=times[valid&(times<tp)]; nb=float(naive[0]) if len(naive) else None
  e=times[valid&(times<end)]; eb=float(e[0]) if len(e) else None
  eligible=age<=120 and .01<=price<=.99 and price<ask-1e-9
  if not eligible: state='ineligible'
  elif eb is not None and (gap is None or eb<=gap): state='strict_cross'
  elif eb is not None: state='postgap_cross'
  elif gap is None: state='complete_noncross'
  else: state='censored_noncross'
  return nb,eb,eligible,state
 n,e,elig,state=evaluate(p); sn,se,selig,sstate=evaluate(p+.01)
 rows.append(dict(game=str(v.game),date=v.date,horizon=v.horizon,rule=v.rule,y=float(v.y),mid=mid,price=p,age=age,naive=n is not None,preexpiry=e is not None,strict_eligible=elig,state=state,latency=(e-tar)/60 if e is not None else None,stress_eligible=selig,stress_state=sstate,stress_naive=sn is not None))
z=pd.DataFrame(rows); rng=np.random.default_rng(129)
def summary(w,stress=False):
 if w.empty:return {'n':0,'games':0}
 p=w.price.to_numpy()+(0.01 if stress else 0); y=w.y.to_numpy(); net=y-p-.07*p*(1-p)
 ag=w.assign(net=net).groupby('game').net.agg(['sum','count']).to_numpy();ci=None
 if len(ag)>=5:
  ix=rng.integers(0,len(ag),size=(10000,len(ag))); boot=ag[ix,0].sum(axis=1)/ag[ix,1].sum(axis=1);ci=np.quantile(boot,[.025,.975]).tolist()
 return {'n':len(w),'games':int(w.game.nunique()),'hit':float(y.mean()),'mid':float(w.mid.mean()),'residual':float((y-w.mid.to_numpy()).mean()),'net_fee_stress':float(net.mean()),'net_zero_fee':float((y-p).mean()),'net_ci95':ci,'median_latency_min':float(w.latency.median()) if w.latency.notna().any() else None}
cells=[]
for side in ('yes','no'):
 for horizon in H:
  for rule in rules:
   r=dict(side=side,horizon=horizon,rule=rule,p=1.,tested=False)
   if side=='no':r['status']='unavailable_no_depth';cells.append(r);continue
   w=z[(z.horizon==horizon)&(z.rule==rule)].copy(); r.update(n=len(w),games=int(w.game.nunique()),naive=int(w.naive.sum()),fresh_eligible=int(w.strict_eligible.sum()),states={k:int(w.state.eq(k).sum()) for k in ('ineligible','strict_cross','postgap_cross','complete_noncross','censored_noncross')})
   r['strict']=summary(w[w.state.eq('strict_cross')]);r['postgap']=summary(w[w.state.eq('postgap_cross')]);r['naive_proxy']=summary(w[w.naive]);r['strict_rate_all']=float(w.state.eq('strict_cross').mean()) if len(w) else None
   r['strict_rate_fresh']=float(w.state.eq('strict_cross').sum()/w.strict_eligible.sum()) if w.strict_eligible.sum() else None
   r['stress']={'eligible':int(w.stress_eligible.sum()),'excluded':int((~w.stress_eligible).sum()),'states':{k:int(w.stress_state.eq(k).sum()) for k in ('ineligible','strict_cross','postgap_cross','complete_noncross','censored_noncross')},'strict':summary(w[w.stress_state.eq('strict_cross')],True)}
   b=w[w.state.isin(['strict_cross','postgap_cross'])].copy();b['res']=b.y-b.mid
   t=b.groupby(['game','state']).res.mean().unstack(); ds=(t['strict_cross']-t['postgap_cross']).dropna().to_numpy() if {'strict_cross','postgap_cross'}<=set(t.columns) else np.array([]);nz=ds[np.abs(ds)>1e-12]
   r['matched_games']=len(ds);r['residual_difference']=float(ds.mean()) if len(ds) else None
   r['difference_ci95']=np.quantile(ds[rng.integers(0,len(ds),size=(10000,len(ds)))].mean(axis=1),[.025,.975]).tolist() if len(ds)>=5 else None
   if r['strict']['n']>=20 and r['postgap']['n']>=20 and len(nz)>=5:r['tested']=True;r['p']=float(binomtest(int((nz>0).sum()),len(nz),.5).pvalue)
   r['status']='tested' if r['tested'] else 'insufficient';cells.append(r)
ps=np.array([r['p'] for r in cells]);m=len(ps);ix=np.argsort(ps,kind='stable')
for method,factor in [('bh',1),('by',sum(1/i for i in range(1,m+1)))]:
 qq=np.empty(m);qq[ix]=np.minimum(1,np.minimum.accumulate((ps[ix]*m*factor/np.arange(1,m+1))[::-1])[::-1])
 for r,v in zip(cells,qq):r[method+'_q']=float(v)
out={'prereg_commit':'9c87c99e8','sha256':{'quotes':sha(qp),'decisions':sha(sp)},'quote_rows':len(q),'source_decisions':len(x),'matched':len(z),'games':int(z.game.nunique()),'errors':errors,'naive':int(z.naive.sum()),'fresh_eligible':int(z.strict_eligible.sum()),'states':z.state.value_counts().to_dict(),'family_slots':m,'tests_run':sum(r['tested'] for r in cells),'bootstrap_draws':10000,'seed':129,'cells':cells}
(D/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='cells'},indent=2))
for r in cells:
 if r['side']=='yes':print(json.dumps(r))
