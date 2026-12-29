#!/usr/bin/env python3
"""Exposed historical sensitivity, not a live state or Kalshi comparison."""
import collections, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson
R=Path('research/model_continuous/round_156')
old=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',dtype={'gid':str,'pid':str})
sel=pd.read_csv('research/model_continuous/round_151/reconciliation_rows.csv.gz',dtype={'gid':str,'pid':str})
assert not sel.duplicated(['gid','pid','market']).any()
fields=('pts','reb','ast','tpm'); thresholds={'pts':10,'reb':2,'ast':2,'tpm':2,'pra':15}
inds={m:((0,1,2) if m=='pra' else (fields.index(m),)) for m in thresholds}
panel=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','date','min',*fields]].copy()
panel.gid=panel.gid.astype(str);panel.pid=panel.pid.astype(str)
panel=panel.dropna(subset=['date','min',*fields]);panel=panel[panel['min']>0].sort_values(['date','gid','pid'])
universe=set(old.gid); hist=collections.defaultdict(lambda:[0,0.,0.,0.,0.]); rows=[]
def secs(c):
 try:
  if ':' in str(c):
   a,b=str(c).split(':'); return int(a)*60+float(b)
  return float(c)
 except (ValueError,TypeError): return None
for day,g in panel.groupby('date',sort=True):
 for gid,box in g.groupby('gid',sort=True):
  if gid not in universe: continue
  plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
  current=collections.defaultdict(lambda:[0,0,0,0]);snap={}
  for e in plays:
   ids=e.get('ath') or []; txt=e.get('x') or '';typ=e.get('t') or ''; low=txt.lower()
   if ids:
    pid=str(ids[0])
    if ' makes ' in txt:
     val=1 if 'free throw' in low else 3 if ('three point' in low or 'three pointer' in low) else 2
     current[pid][0]+=val;current[pid][3]+=int(val==3)
     if ' assists)' in txt and len(ids)>=2:current[str(ids[1])][2]+=1
    if typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in low:current[pid][1]+=1
   per=e['p'];bucket=None
   if per in (1,2,3) and typ=='End Period':bucket=f'Q{per}'
   elif per==4 and 0<secs(e['c'])<=360 and 'Q4_last6' not in snap:bucket='Q4_last6'
   if bucket and bucket not in snap:snap[bucket]=((4-per)*12+secs(e['c'])/60,{p:tuple(v) for p,v in current.items()})
  assert set(snap)=={'Q1','Q2','Q3','Q4_last6'}
  for b in box.itertuples(index=False):
   h=hist[b.pid]; n=h[0]
   if n<5:continue
   final=[int(getattr(b,f)) for f in fields]; parsed=current[b.pid]
   for market,k in thresholds.items():
    ix=inds[market];mean=sum(h[j+1] for j in ix)/n
    if mean<=0:continue
    y=int(sum(final[j] for j in ix)>=k); exc=int(any(final[j]!=parsed[j] for j in ix))
    for bucket,(rem,state) in snap.items():
     cur=sum(state.get(b.pid,(0,0,0,0))[j] for j in ix);final_count=sum(final[j] for j in ix)
     if cur>=k:pi=pc=1.
     else:
      denom=poisson.sf(cur-1,mean); assert denom>0
      pi=min(1.,poisson.sf(k-1,mean)/denom);pc=poisson.sf(k-cur-1,mean*rem/48.)
     rows.append((gid,b.pid,market,bucket,exc,cur,final_count,k,y,mean,rem,pi,pc))
 for b in g.itertuples(index=False):
  h=hist[b.pid];h[0]+=1
  for j,f in enumerate(fields):h[j+1]+=getattr(b,f)
r=pd.DataFrame(rows,columns=['gid','pid','market','bucket','excluded','current','final','threshold','y','mean','remaining','p_ignore','p_clock'])
assert not r.duplicated(['gid','pid','market','bucket']).any()
q=r[r.bucket=='Q1'].merge(sel,on=['gid','pid','market'],how='outer',suffixes=('','_old'),indicator=True)
assert (q._merge=='both').all() and (q.excluded==q.excluded_old).all() and (q.y==q.y_old).all()
assert np.allclose(poisson.sf(q.threshold-1,q['mean']),q.pregame_p,rtol=0,atol=1e-10)
inc=r[r.excluded==0].merge(old,on=['gid','pid','market','bucket'],how='outer',suffixes=('','_old'),indicator=True)
assert (inc._merge=='both').all() and (inc.current==inc.current_old).all() and (inc.y==inc.y_old).all()
for a,b in [('mean','pregame_mean'),('remaining','remaining_old'),('p_ignore','p_ignore_old'),('p_clock','p_clock_old')]:assert np.allclose(inc[a],inc[b],rtol=0,atol=1e-9),a
r['bd']=(r.p_clock-r.y)**2-(r.p_ignore-r.y)**2
pc=r.p_clock.clip(.001,.999);pi=r.p_ignore.clip(.001,.999)
r['ld']=-r.y*np.log(pc)-(1-r.y)*np.log1p(-pc)+r.y*np.log(pi)+(1-r.y)*np.log1p(-pi)
def met(x):
 return {'n':len(x),'keys':int(len(x)//4),'games':int(x.gid.nunique()),'brier_delta':float(x.bd.mean()),'ll_delta':float(x.ld.mean()),'prefix_gt_final':int((x.current>x.final).sum()),'premature_hit':int(((x.current>=x.threshold)&(x.y==0)).sum())}
def ci(x,seed):
 z=x.groupby('gid')[['bd','ld']].sum().to_numpy();n=x.groupby('gid').size().to_numpy();rng=np.random.default_rng(seed);out=[]
 for _ in range(2000):
  i=rng.integers(len(n),size=len(n));out.append(z[i].sum(axis=0)/n[i].sum())
 a=np.quantile(out,[.025,.975],axis=0);return {'brier':a[:,0].tolist(),'logloss':a[:,1].tolist()}
res={'method':'Exposed historical sensitivity with originally unreconciled prefixes and eventual-positive-minute selection; no synchronized Kalshi asks.','n_ask':0,'q1_keys_verified':len(q),'included_snapshots_verified':len(inc),'overall':{},'by_market':{}}
for name,x in [('included',r[r.excluded==0]),('excluded',r[r.excluded==1]),('combined',r)]:
 res['overall'][name]={**met(x),'game_bootstrap_95ci':ci(x,156)}
 for market,group in x.groupby('market'):res['by_market'].setdefault(market,{})[name]=met(group)
r[r.excluded==1].to_csv(R/'excluded_snapshots.csv.gz',index=False,compression='gzip',float_format='%.12g')
(R/'exclusion_sensitivity.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n');print(json.dumps(res,indent=2,sort_keys=True))
