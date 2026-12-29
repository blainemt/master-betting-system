#!/usr/bin/env python3
"""Expanding-date score on already exposed paper player props, Nov 6-27 only."""
import sys, json, gzip, hashlib, math
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path('/workspace/master-betting')
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob, load_params
OUT=Path(__file__).resolve().parent
BASE=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
params=load_params()
assert params is not None
rows=[]; hashes={}; missing=[]; excluded=Counter()
for day in range(6,28):
    date=f'2026-11-{day:02d}'
    files=list((BASE/date).glob('leg_grades*.json.gz'))
    if not files:
        missing.append(date)
        if day>=19: raise RuntimeError(f'missing test date {date}')
        continue
    assert len(files)==1, (date,files)
    path=files[0]; hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path,'rt') as f: source=json.load(f)
    seen=set()
    for r in source:
        key=(r.get('ticker'),r.get('side'))
        if key in seen: raise ValueError((date,key))
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:'):
            excluded['non_prop']+=1; continue
        if r.get('grade') not in ('win','loss'):
            excluded['non_binary']+=1; continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (KeyError,ValueError,TypeError): excluded['missing_probability']+=1; continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):
            excluded['invalid_probability']+=1; continue
        ticker=str(r['ticker']).split('-')
        if len(ticker)<3: raise ValueError(r['ticker'])
        inc=cal_prob(p,a,r['league'],r['market'],params)
        if inc is None or not math.isfinite(inc): raise ValueError('incumbent missing')
        if p>=.999 or p<=.001:
            globals().setdefault('_SAT',[0])[0]+=1; continue
        rows.append(dict(date=date, game=date+':'+ticker[1],sport=r['league'], market=r['market'],p=p,ask=a,y=int(r['grade']=='win'),inc=float(inc)))

def loss(p,y):
    p=np.clip(np.asarray(p,dtype=float),1e-6,1-1e-6)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))
def arr(rs,k): return np.array([r[k] for r in rs])
caps={}; test=[]; grid=np.arange(500,951)/1000
for day in range(19,28):
    date=f'2026-11-{day:02d}'
    tr=[r for r in rows if r['date']<date and r['p']>.9]
    current=[r.copy() for r in rows if r['date']==date]
    assert tr and current and len(set(arr(tr,'y')))==2
    p=arr(tr,'p'); y=arr(tr,'y'); games=arr(tr,'game')
    _, inverse, counts=np.unique(games,return_inverse=True,return_counts=True)
    weight=1/counts[inverse]
    values=np.array([loss(np.minimum(p,c),y) for c in grid])
    def best(w):
        scores=np.average(values,axis=1,weights=w)
        return float(grid[np.flatnonzero(scores <= scores.min()+1e-14)[-1]])
    side=best(np.ones(len(tr))); game=best(weight)
    caps[date]=dict(train_sides=len(tr),train_wins=int(y.sum()),train_games=len(counts),test_sides=len(current),side_cap=side,game_cap=game)
    for r in current:
        r['side_cap']=min(r['p'],side) if r['p']>.9 else r['p']
        r['game_cap']=min(r['p'],game) if r['p']>.9 else r['p']
    test.extend(current)
rng=np.random.default_rng(1219)
def boot(values,keys):
    _, inv=np.unique(keys,return_inverse=True)
    sums=np.bincount(inv,weights=values); n=np.bincount(inv); k=len(n)
    take=rng.integers(0,k,size=(5000,k))
    z=sums[take].sum(axis=1)/n[take].sum(axis=1)
    return list(map(float,np.quantile(z,[.025,.975])))
def summarize(rs, ci=False):
    if not rs: return {'n':0}
    y=arr(rs,'y'); a=arr(rs,'ask')
    ret=dict(n=len(rs),games=len(set(arr(rs,'game'))),dates=len(set(arr(rs,'date'))),wins=int(y.sum()),hit=float(y.mean()))
    for name,key in [('raw','p'),('side_cap','side_cap'),('game_cap','game_cap'),('ask','ask'),('incumbent','inc')]:
        p=arr(rs,key);ret[name]=dict(mean_p=float(p.mean()),hit_minus_p=float(np.mean(y-p)),brier=float(np.mean((p-y)**2)),logloss=float(np.mean(loss(p,y))))
    def economics(prices):
        fee=np.ceil(100*.07*prices*(1-prices)-1e-12)/100
        cost=float(np.sum(prices+fee)); net=float(np.sum(y-prices-fee))
        return dict(cost=cost,net=net,roi=net/cost)
    ret['paper']=economics(a);ret['paper_plus_1c']=economics(np.minimum(a+.01,.99))
    if ci:
        for label,key in [('ask','ask'),('side_cap','side_cap'),('incumbent','inc')]:
            delta=loss(arr(rs,'game_cap'),y)-loss(arr(rs,key),y)
            ret['game_cap_minus_'+label]=dict(mean=float(delta.mean()),game_ci=boot(delta,arr(rs,'game')),date_ci=boot(delta,arr(rs,'date')))
        ret['calibration_game_ci']=boot(y-arr(rs,'game_cap'),arr(rs,'game'))
    return ret
high=[r for r in test if r['p']>.9]
groups={'high':high,'70_to_80':[r for r in test if .7<=r['p']<.8], '80_to_90':[r for r in test if .8<=r['p']<=.9], '70_to_90':[r for r in test if .7<=r['p']<=.9]}
result=dict(caps=caps,bands={k:summarize(v,True) for k,v in groups.items()},by_sport={},by_market={},by_date={},missing=missing,excluded=dict(excluded),hashes=hashes,params_sha256=hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest())
for key,field in [('by_sport','sport'),('by_market','market'),('by_date','date')]:
    for val in sorted(set(arr(high,field))): result[key][str(val)]=summarize([r for r in high if r[field]==val])
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))

import json as _j; _j.dump({'saturated_rows_dropped':globals().get('_SAT',[0])[0]},open(str(__import__('pathlib').Path(__file__).resolve().parent/'sat_dropped.json'),'w'))