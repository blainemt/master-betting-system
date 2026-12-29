#!/usr/bin/env python3
import gzip, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[5]
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params
P=load_params(); assert P is not None
base=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
rows=[]; excluded=Counter(); hashes={}
for day in range(21,28):
 date=f'2026-11-{day:02d}'
 paths=list((base/date).glob('leg_grades*.json.gz')); assert len(paths)==1
 path=paths[0]; hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
 with gzip.open(path,'rt') as f: data=json.load(f)
 seen=set()
 for r in data:
  key=(r.get('ticker'),r.get('side'))
  if key in seen: raise ValueError((date,key))
  seen.add(key)
  if not str(r.get('market','')).startswith('PROP:'): excluded['non_prop']+=1; continue
  if r.get('grade') not in ('win','loss'): excluded['non_binary']+=1; continue
  try: p,a=float(r['model_p']),float(r['ask'])
  except (ValueError,TypeError,KeyError): excluded['missing_probability']+=1; continue
  if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): excluded['invalid_probability']+=1; continue
  parts=str(r['ticker']).split('-'); assert len(parts)>=3
  inc=cal_prob(p,a,r['league'],r['market'],P)
  rows.append(dict(date=date,game=date+':'+parts[1],sport=r['league'],market=r['market'],p=p,a=a,y=int(r['grade']=='win'),inc=inc))
def ll(p,y):
 p=np.clip(p,1e-6,1-1e-6)
 return -(y*np.log(p)+(1-y)*np.log1p(-p))
train=[r for r in rows if r['date']<='2026-11-24' and r['p']>.9]
test=[r for r in rows if r['date']>='2026-11-25']
def arr(rs,key): return np.array([r[key] for r in rs])
tp,ta,ty=(arr(train,k) for k in ('p','a','y'))
weights=np.arange(-1000,1001)/1000
losses=np.array([ll(np.clip(ta+w*(tp-ta),.01,.99),ty).mean() for w in weights])
indices=np.flatnonzero(losses<=losses.min()+1e-14); w=float(weights[indices[np.argmin(abs(weights[indices]))]])
rng=np.random.default_rng(164)
def boot(d,ids):
 _,inv=np.unique(ids,return_inverse=True); sums=np.bincount(inv,weights=d); ns=np.bincount(inv)
 draw=rng.integers(0,len(ns),size=(5000,len(ns)))
 x=sums[draw].sum(axis=1)/ns[draw].sum(axis=1)
 return {'ci95':[float(v) for v in np.quantile(x,[.025,.975])], 'p_two_sided':float(min(1,2*min(np.mean(x<=0),np.mean(x>=0))))}
def fees(a): return np.ceil(100*.07*a*(1-a)-1e-12)/100
def summary(rs,interval=False):
 if not rs: return {'n':0}
 p,a,y=(arr(rs,k) for k in ('p','a','y'))
 c=np.where(p>.9,np.clip(a+w*(p-a),.01,.99),p)
 out={'n':len(rs),'games':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date'))),'wins':int(y.sum()),'hit':float(y.mean())}
 for name,x in [('raw',p),('ask',a),('candidate',c)]:
  out[name]={'mean_p':float(x.mean()),'hit_minus_p':float((y-x).mean()),'brier':float(np.mean((y-x)**2)),'logloss':float(ll(x,y).mean())}
 valid=np.array([r['inc'] is not None and math.isfinite(r['inc']) for r in rs]); out['incumbent_n']=int(valid.sum())
 if valid.any():
  inc=arr([r for r,v in zip(rs,valid) if v],'inc'); out['incumbent']={'mean_p':float(inc.mean()),'brier':float(np.mean((y[valid]-inc)**2)),'logloss':float(ll(inc,y[valid]).mean())}
  out['candidate_incumbent_paired_logloss']=float(ll(c[valid],y[valid]).mean())
 for stress in (0,1):
  price=np.minimum(a+stress*.01,.99); costs=price+fees(price); net=float((y-costs).sum()); cost=float(costs.sum())
  out['all_ask_plus_'+str(stress)+'c']={'net':net,'cost':cost,'roi':net/cost}
 if interval:
  for name,x,mask in [('ask',a,np.ones(len(rs),dtype=bool)),('raw',p,np.ones(len(rs),dtype=bool)),('incumbent',arr([r for r,v in zip(rs,valid) if v],'inc'),valid)]:
   dif=ll(c[mask],y[mask])-ll(x,y[mask]); bdiff=(c[mask]-y[mask])**2-(x-y[mask])**2
   out['candidate_minus_'+name]={'ll':float(dif.mean()),'brier':float(bdiff.mean()),'game':boot(dif,arr(rs,'game')[mask]),'date':boot(dif,arr(rs,'date')[mask]),'brier_game':boot(bdiff,arr(rs,'game')[mask])}
  out['calibration_game']=boot(y-c,arr(rs,'game'))
 return out
high=[r for r in test if r['p']>.9]; bands={'70_to_80':[r for r in test if .7<=r['p']<.8], '80_to_90':[r for r in test if .8<=r['p']<=.9], '70_to_90':[r for r in test if .7<=r['p']<=.9], 'above_90':high}
selected=[]
for r in high:
 c=float(np.clip(r['a']+w*(r['p']-r['a']),.01,.99))
 if c>r['a']+fees(np.array([r['a']]))[0]: selected.append(r)
policy=summary(selected)
if selected:
 a,y=arr(selected,'a'),arr(selected,'y')
 for s in (0,1):
  price=np.minimum(a+s*.01,.99); d=y-price-fees(price)
  policy['all_ask_plus_'+str(s)+'c']['profit_per_contract_game']=boot(d,arr(selected,'game'))
result={'weight':w,'train':summary(train),'bands':{k:summary(v,True) for k,v in bands.items()},'selected_policy':policy,'by_sport_market':{},'excluded':dict(excluded),'sources_sha256':hashes,'params_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest()}
for key in sorted({(r['sport'],r['market']) for r in high}): result['by_sport_market'][' / '.join(key)]=summary([r for r in high if (r['sport'],r['market'])==key])
primary=result['bands']['above_90']; ps=[primary['candidate_minus_'+b]['game']['p_two_sided'] for b in ('ask','incumbent')]; order=np.argsort(ps); q=[0.,0.]; running=1.
for rank in (1,0):
 idx=int(order[rank]); running=min(running,ps[idx]*2/(rank+1)); q[idx]=running
result['primary_bh']={'comparisons':['ask','incumbent'],'p':ps,'q':q,'tests':2}
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'weight':w,'train':result['train'],'bands':result['bands'],'selected_policy':policy,'primary_bh':result['primary_bh']},indent=2))
