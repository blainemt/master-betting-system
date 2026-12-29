#!/usr/bin/env python3
"""Post-hoc checks: shared-contract null and exposed model-vs-ask scores."""
import json,collections,math
from pathlib import Path
import numpy as np
P=Path('research/model_continuous/round_194'); rows=[json.loads(x) for x in (P/'legs.jsonl').read_text().splitlines()]
assert all(x['hit']==int(x['side']==x['market_result']) for x in rows if x['status']=='graded')
rng=np.random.default_rng(19401); out={'qualification':'post-hoc descriptive; repeated contracts and source selection limit inference','shared_contract_null':{},'scores':{}}
for label in ('all','yes','no'):
 groups=collections.defaultdict(list)
 for x in rows:
  if x['status']!='graded' or (label!='all' and x.get('side')!=label):continue
  if x.get('sport') and x.get('game') and x.get('p') is not None and 0<x['p']<1:groups[(x['ticket'],x['sport'],x['game'])].append(x)
 groups={k:v for k,v in groups.items() if len(v)>=2}; legs=[x for v in groups.values() for x in v]
 if not legs:continue
 miss=np.array([1-x['hit'] for x in legs]); q=np.array([1-x['p'] for x in legs]); lg=np.log(q/(1-q)); lo,hi=-50.,50.
 if miss.mean() in (0,1):continue
 for i in range(100):
  mid=(lo+hi)/2
  if np.mean(1/(1+np.exp(-lg-mid)))<miss.mean():lo=mid
  else:hi=mid
 q=1/(1+np.exp(-lg-(lo+hi)/2));starts=np.r_[0,np.cumsum([len(v) for v in groups.values()])[:-1]]; E=np.add.reduceat(q,starts);den=np.sum(q*(1-q)); obs=float(np.sum((np.add.reduceat(miss,starts)-E)**2)/den)
 keys=sorted({x['ticker'] for x in legs}); ki={t:i for i,t in enumerate(keys)}; idx=np.array([ki[x['ticker']] for x in legs]); yes=np.array([x['side']=='yes' for x in legs]); U=rng.random((2000,len(keys)))[:,idx]; sims=np.where(yes,U<q,U>=1-q); vals=np.sum((np.add.reduceat(sims,starts,axis=1)-E)**2,axis=1)/den
 out['shared_contract_null'][label]={'n':len(legs),'unique_markets':len(keys),'D':obs,'band_5_95':np.quantile(vals,[.05,.95]).tolist(),'p_ge':float(np.mean(vals>=obs))}
for label in ('all','NBA','NHL','NFL'):
 ls=[x for x in rows if x['status']=='graded' and x.get('p') is not None and x.get('ask') is not None and x.get('sport') and x.get('game') and (label=='all' or x['sport']==label)]
 if not ls:continue
 p=np.array([x['p'] for x in ls]);a=np.array([x['ask'] for x in ls]); y=np.array([x['hit'] for x in ls]); b=(p-y)**2-(a-y)**2
 def logloss(v):
  v=np.clip(v,.001,.999);return -y*np.log(v)-(1-y)*np.log(1-v)
 ll=logloss(p)-logloss(a); groups=collections.defaultdict(list)
 for i,x in enumerate(ls):groups[(x['sport'],x['game'])].append(i)
 clusters=list(groups.values()); sims=[]
 for _ in range(2000):
  ids=rng.integers(0,len(clusters),len(clusters));ind=np.concatenate([clusters[i] for i in ids]);sims.append([float(np.mean(b[ind])),float(np.mean(ll[ind]))])
 sims=np.array(sims);out['scores'][label]={'occurrences':len(ls),'unique_sides':len({(x['ticker'],x['side']) for x in ls}),'games':len(clusters),'p_mean':float(np.mean(p)),'ask_mean':float(np.mean(a)),'hits':int(y.sum()),'brier_diff':float(np.mean(b)),'brier_ci':np.quantile(sims[:,0],[.025,.975]).tolist(),'ll_diff':float(np.mean(ll)),'ll_ci':np.quantile(sims[:,1],[.025,.975]).tolist()}
(P/'sensitivity.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,indent=2))
