#!/usr/bin/env python3
"""Post-hoc score-jump sensitivity on the fixed round-125 replay rows."""
import collections, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import poisson

out=Path('research/model_continuous/round_155')
r=pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz',dtype={'gid':str,'pid':str})
fields=('pts','reb','ast','tpm'); market_idx={'pts':(0,),'reb':(1,),'ast':(2,),'tpm':(3,),'pra':(0,1,2)}
def secs(v):
 try:
  if ':' in str(v):
   a,b=str(v).split(':'); return 60*int(a)+float(b)
  return float(v)
 except (TypeError,ValueError): return None
snap={}; candidates=0; cg=set()
for gid in sorted(r.gid.unique()):
 plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
 cur=collections.defaultdict(lambda:[0,0,0,0]); added=collections.Counter(); seen=set(); prev_h=prev_a=0
 for e in plays:
  ids=e.get('ath') or []; s=e.get('x') or ''; low=s.lower(); typ=e.get('t') or ''; h=e.get('h'); a=e.get('a')
  valid=all(isinstance(z,(int,float)) for z in (h,a,prev_h,prev_a))
  flag=False
  if ids:
   pid=str(ids[0])
   if ' makes ' in s:
    val=1 if 'free throw' in low else 3 if ('three point' in low or 'three pointer' in low) else 2
    flag=val==2 and valid and sorted((h-prev_h,a-prev_a))==[0,3]
    cur[pid][0]+=val
    if val==3: cur[pid][3]+=1
    if flag: added[pid]+=1; candidates+=1; cg.add(gid)
    if ' assists)' in s and len(ids)>=2:cur[str(ids[1])][2]+=1
   if typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in low:cur[pid][1]+=1
  per=e['p']; bucket=None
  if per in (1,2,3) and typ=='End Period':bucket=f'Q{per}'
  elif per==4 and 0<secs(e['c'])<=360 and 'Q4_last6' not in seen:bucket='Q4_last6'
  if bucket and bucket not in seen:
   seen.add(bucket)
   for pid in set(cur)|set(added): snap[(gid,bucket,pid)]=(tuple(cur[pid]),added[pid])
  prev_h=h; prev_a=a
assert len(r)==len(r.drop_duplicates(['gid','pid','market','bucket']))
original=[]; corrected=[]
for x in r.itertuples(index=False):
 v,k=snap.get((x.gid,x.bucket,x.pid),((0,0,0,0),0)); idx=market_idx[x.market]; c=sum(v[i] for i in idx)
 original.append(c); corrected.append(c+(k if x.market in ('pts','tpm','pra') else 0))
r['reconstructed']=original; r['adjusted']=corrected
assert (r.current==r.reconstructed).all()
mean=r.pregame_mean.to_numpy(); k=r.threshold.to_numpy(); c=r.current.to_numpy(); ca=r.adjusted.to_numpy(); rem=r.remaining.to_numpy(); y=r.y.to_numpy()
def probabilities(c):
 denom=poisson.sf(c-1,mean); numerator=poisson.sf(k-1,mean)
 with np.errstate(divide='ignore',invalid='ignore'):
  ignore=np.where(c>=k,1.,np.minimum(1.,numerator/denom)); clock=np.where(c>=k,1.,poisson.sf(k-c-1,mean*rem/48))
 assert np.isfinite(ignore).all() and np.isfinite(clock).all()
 return ignore,clock
pi,pc=probabilities(c); ai,ac=probabilities(ca)
assert np.max(np.abs(pi-r.p_ignore))<1e-9 and np.max(np.abs(pc-r.p_clock))<1e-9

def ll(p):
 p=np.clip(p,.001,.999); return -y*np.log(p)-(1-y)*np.log(1-p)
r['old_b']=(pc-y)**2-(pi-y)**2; r['new_b']=(ac-y)**2-(ai-y)**2
r['old_l']=ll(pc)-ll(pi); r['new_l']=ll(ac)-ll(ai)
r['change_b']=r.new_b-r.old_b; r['change_l']=r.new_l-r.old_l
r['new_ignore']=ai;r['new_clock']=ac

def summary(g):
 return {'n':len(g),'games':int(g.gid.nunique()),'changed_current':int((g.current!=g.adjusted).sum()),'old_brier_delta':float(g.old_b.mean()),'adjusted_brier_delta':float(g.new_b.mean()),'change_in_brier_delta':float(g.change_b.mean()),'old_logloss_delta':float(g.old_l.mean()),'adjusted_logloss_delta':float(g.new_l.mean()),'change_in_logloss_delta':float(g.change_l.mean())}
groups=r.groupby('gid')[['change_b','change_l']].sum(); sizes=r.groupby('gid').size().to_numpy(); rng=np.random.default_rng(155); draws=[]
for _ in range(2000):
 ix=rng.integers(0,len(sizes),len(sizes)); draws.append(groups.to_numpy()[ix].sum(axis=0)/sizes[ix].sum())
res={'method':'Fixed original round 125 selected rows; score-jump heuristic modifies prefix only, original outcomes and final-box inclusion held fixed. Historical, outcome-exposed, unpriced, not live receipt evidence.','candidate_events':candidates,'games_with_candidates':len(cg),'overall':summary(r),'by_market':{m:summary(g) for m,g in r.groupby('market')},'game_clustered_95_ci_for_change_in_delta':{'brier':np.quantile(np.array(draws)[:,0],[.025,.975]).tolist(),'logloss':np.quantile(np.array(draws)[:,1],[.025,.975]).tolist()},'n_ask':0,'verification':'Original prefix counts and original probabilities match every saved round-125 row.'}
cols=['gid','pid','market','bucket','current','adjusted','y','new_ignore','new_clock','old_b','new_b','old_l','new_l']
r.loc[r.current!=r.adjusted,cols].to_csv(out/'changed_rows.csv.gz',index=False,compression='gzip',float_format='%.12g')
(out/'shot_sensitivity.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n'); print(json.dumps(res,indent=2,sort_keys=True))
