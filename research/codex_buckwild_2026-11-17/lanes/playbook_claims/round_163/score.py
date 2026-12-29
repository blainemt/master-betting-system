#!/usr/bin/env python3
"""Score fixed, previously exposed 21–27 November paper player props."""
import gzip, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from engine.alt_ladder import cal_prob, load_params
OUT = Path(__file__).resolve().parent
BASE = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days'
params = load_params()
assert params is not None
rows, hashes, excluded = [], {}, Counter()
for day in range(21,28):
    date = f'2026-11-{day:02}'
    paths = list((BASE/date).glob('leg_grades*.json.gz'))
    assert len(paths)==1, (date,paths)
    path=paths[0]; hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path,'rt') as f: source=json.load(f)
    seen=set()
    for r in source:
        key=(r.get('ticker'),r.get('side'))
        if key in seen: raise ValueError(f'duplicate {date} {key}')
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:'):
            excluded['non_prop']+=1; continue
        if r.get('grade') not in ('win','loss'):
            excluded['non_binary']+=1; continue
        try: p,ask=float(r['model_p']),float(r['ask'])
        except (ValueError,TypeError,KeyError): excluded['missing']+=1; continue
        if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(ask) and 0<ask<1):
            excluded['invalid']+=1; continue
        ticker=str(r['ticker']).split('-')
        if len(ticker)<3: raise ValueError(r['ticker'])
        rows.append(dict(date=date,game=date+':'+ticker[1],p=p,ask=ask,y=int(r['grade']=='win'),sport=r['league'],market=r['market'],incumbent=cal_prob(p,ask,r['league'],r['market'],params)))

def loss(p,y):
    p=np.clip(np.asarray(p,dtype=float),1e-6,1-1e-6)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))
train=[r for r in rows if r['date']<='2026-11-24' and r['p']>.9]
p=np.array([r['p'] for r in train]); y=np.array([r['y'] for r in train]); assert len(p)
grid=np.arange(1001)/1000
scores=np.array([loss(.9+a*(p-.9),y).mean() for a in grid])
slope=float(grid[np.where(scores<=scores.min()+1e-14)[0][-1]])
rng=np.random.default_rng(163)
def bootstrap(d,ids):
    _,idx=np.unique(ids,return_inverse=True)
    sums=np.bincount(idx,weights=d); ns=np.bincount(idx)
    ix=rng.integers(0,len(ns),size=(2000,len(ns)))
    return list(map(float,np.quantile(sums[ix].sum(1)/ns[ix].sum(1),[.025,.975])))
def summary(rs,intervals=False):
    if not rs:return {'n':0}
    p=np.array([r['p'] for r in rs]); a=np.array([r['ask'] for r in rs]); y=np.array([r['y'] for r in rs]); c=np.where(p>.9,.9+slope*(p-.9),p)
    d={'n':len(rs),'games':len({r['game'] for r in rs}),'dates':len({r['date'] for r in rs}),'wins':int(y.sum())}
    for name,v in [('raw',p),('candidate',c),('ask',a)]:
        d[name]={'mean':float(v.mean()),'hit_minus_p':float((y-v).mean()),'brier':float(np.mean((v-y)**2)),'logloss':float(loss(v,y).mean())}
    inc=np.array([float(r['incumbent']) if r['incumbent'] is not None else np.nan for r in rs]); ok=np.isfinite(inc)
    d['incumbent_n']=int(ok.sum())
    if ok.any():d['incumbent']={'mean':float(inc[ok].mean()),'brier':float(np.mean((inc[ok]-y[ok])**2)),'logloss':float(loss(inc[ok],y[ok]).mean()),'candidate_paired_ll':float(loss(c[ok],y[ok]).mean())}
    for stress in (0,.01):
        price=np.minimum(a+stress,.99); fee=np.ceil(100*.07*price*(1-price)-1e-12)/100
        cost=float((price+fee).sum()); net=float((y-price-fee).sum())
        d['paper_'+str(stress)]={'cost':cost,'net':net,'roi':net/cost}
    if intervals:
        for name,v in [('ask',a),('raw',p)]:
            delta=loss(c,y)-loss(v,y)
            d['candidate_minus_'+name+'_ll']=float(delta.mean())
            for k in ['game','date']:d['candidate_minus_'+name+'_'+k+'_ci']=bootstrap(delta,[r[k] for r in rs])
        d['hit_minus_candidate_game_ci']=bootstrap(y-c,[r['game'] for r in rs])
    return d
later=[r for r in rows if r['date']>='2026-11-25']
bands={'above_90':[r for r in later if r['p']>.9], '70_to_80':[r for r in later if .7<=r['p']<.8], '80_to_90':[r for r in later if .8<=r['p']<=.9]}
high=bands['above_90']; y=np.array([r['y'] for r in high]); p=np.array([r['p'] for r in high]); ask=np.array([r['ask'] for r in high]); c=.9+slope*(p-.9)
delta=loss(c,y)-loss(ask,y); _,idx=np.unique([r['game'] for r in high],return_inverse=True); group=np.bincount(idx,weights=delta); rr=np.random.default_rng(164)
signs=rr.choice(np.array([-1,1]),size=(20000,len(group))); stat=(signs@group)/len(delta)
pvalue=float((1+np.count_nonzero(np.abs(stat)>=abs(delta.mean())-1e-15))/20001)
result={'slope':slope,'train_n':len(train),'train_games':len({r['game'] for r in train}),'train_dates':len({r['date'] for r in train}),'bands':{k:summary(v,True) for k,v in bands.items()},'sport':{},'market':{},'primary_signflip_p':pvalue,'BY_m':1,'excluded':dict(excluded),'hashes':hashes,'engine_parameters_hash':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest()}
for k in sorted({r['sport'] for r in high}):result['sport'][k]=summary([r for r in high if r['sport']==k])
for k in sorted({r['sport']+'/'+r['market'] for r in high}):result['market'][k]=summary([r for r in high if r['sport']+'/'+r['market']==k])
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))
