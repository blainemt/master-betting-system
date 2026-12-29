#!/usr/bin/env python3
"""Expanding-date score on already exposed paper player props, Nov 6-27 only."""
import sys, json, gzip, hashlib, math
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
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
        rows.append(dict(date=date, game=date+':'+ticker[1],sport=r['league'], market=r['market'],p=p,ask=a,y=int(r['grade']=='win'),inc=float(inc)))

from sklearn.isotonic import IsotonicRegression

def arr(rs,k): return np.asarray([r[k] for r in rs])
def loss(p,y):
    p=np.clip(np.asarray(p,dtype=float),.001,.999)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))
fits={}; test=[]
for day in range(19,28):
    date=f'2026-11-{day:02d}'
    tr=[r for r in rows if r['date']<date and r['p']>=.7]
    te=[r.copy() for r in rows if r['date']==date]
    assert tr and te and len(set(arr(tr,'y')))==2
    mod=IsotonicRegression(y_min=.001,y_max=.999,out_of_bounds='clip').fit(arr(tr,'p'),arr(tr,'y'))
    eligible=[r for r in te if r['p']>=.7]
    for r,v in zip(eligible,mod.predict(arr(eligible,'p'))): r['iso']=float(v)
    for r in te:
        if r['p']<.7: r['iso']=r['p']
    fits[date]={'train_n':len(tr),'train_wins':int(sum(arr(tr,'y'))),'train_games':len(set(arr(tr,'game'))),'train_dates':len(set(arr(tr,'date'))),'test_n':len(te),'x_min':float(mod.X_min_),'x_max':float(mod.X_max_),'map_70':float(mod.predict([.7])[0]),'map_90':float(mod.predict([.9])[0]),'map_95':float(mod.predict([.95])[0]),'map_100':float(mod.predict([1.])[0])}
    test.extend(te)
rng=np.random.default_rng(1220)
def boot(values,keys):
    _,inv=np.unique(keys,return_inverse=True); sums=np.bincount(inv,weights=values); n=np.bincount(inv); k=len(n)
    idx=rng.integers(0,k,size=(5000,k)); vals=sums[idx].sum(axis=1)/n[idx].sum(axis=1)
    return list(map(float,np.quantile(vals,[.025,.975])))
def summarize(rs,ci=False):
    if not rs:return {'n':0}
    y=arr(rs,'y'); a=arr(rs,'ask')
    d={'n':len(rs),'wins':int(y.sum()),'games':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date'))),'hit':float(y.mean())}
    for name,key in [('raw','p'),('isotonic','iso'),('ask','ask'),('incumbent','inc')]:
        p=arr(rs,key);d[name]={'mean_p':float(p.mean()),'hit_minus_p':float(np.mean(y-p)),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(loss(p,y)))}
    def money(prices):
        fees=np.ceil(100*.07*prices*(1-prices)-1e-12)/100
        cost=float(np.sum(prices+fees)); net=float(np.sum(y-prices-fees))
        return {'cost':cost,'net':net,'roi':net/cost}
    d['paper']=money(a);d['paper_plus_1c']=money(np.minimum(a+.01,.99))
    if ci:
        for name,key in [('ask','ask'),('incumbent','inc'),('raw','p')]:
            diff=loss(arr(rs,'iso'),y)-loss(arr(rs,key),y)
            d['iso_minus_'+name]={'mean':float(diff.mean()),'game_ci':boot(diff,arr(rs,'game')),'date_ci':boot(diff,arr(rs,'date'))}
        d['calibration_game_ci']=boot(y-arr(rs,'iso'),arr(rs,'game'))
    return d
bands={'high':[r for r in test if r['p']>.9], '70_to_80':[r for r in test if .7<=r['p']<.8], '80_to_90':[r for r in test if .8<=r['p']<=.9], '70_to_90':[r for r in test if .7<=r['p']<=.9]}
high=bands['high']
result={'fits':fits,'bands':{k:summarize(v,True) for k,v in bands.items()},'by_sport':{},'by_market':{},'by_date':{},'hashes':hashes,'missing':missing,'excluded':dict(excluded),'params_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest()}
for label,field in [('by_sport','sport'),('by_market','market'),('by_date','date')]:
    for val in sorted(set(arr(high,field))): result[label][str(val)]=summarize([r for r in high if r[field]==val])
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'fits':fits,'bands':result['bands'],'by_sport':result['by_sport']},indent=2))
