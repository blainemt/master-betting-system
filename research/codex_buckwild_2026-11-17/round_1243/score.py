#!/usr/bin/env python3
"""Exposed seven-day lag sport-specific incumbent shrink, Nov 6-27 only."""
import sys, json, gzip, hashlib, math
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob, load_params, PARAMS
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

from scipy.optimize import minimize_scalar, brentq
from collections import defaultdict

def arr(rs,k): return np.array([r[k] for r in rs])
def loss(p,y):
    p=np.clip(np.asarray(p,dtype=float),.001,.999)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))
def ll(w, a, inc, y): return float(loss(a+w*(inc-a),y).sum())
def deriv(w,a,inc,y):
    d=inc-a; p=np.clip(a+w*d,.001,.999)
    # The archived prices and incumbent lie within clipping range; assert below.
    return float(np.sum(d*(p-y)/(p*(1-p))))
fits={}; test=[]
def fit(tr):
    if not tr: return {'n':0,'wins':0,'weight':0.,'derivative0':None,'derivative1':None}
    a,inc,y=arr(tr,'ask'),arr(tr,'inc'),arr(tr,'y')
    assert np.all((a>=.001)&(a<=.999)&(inc>=.001)&(inc<=.999))
    d0,d1=deriv(0,a,inc,y),deriv(1,a,inc,y)
    w=0. if d0>=-1e-12 else (1. if d1<=0 else brentq(deriv,0,1,args=(a,inc,y),xtol=1e-13))
    return {'n':len(tr),'wins':int(y.sum()),'weight':w,'derivative0':d0,'derivative1':d1}
for day in range(19,28):
    date=f'2026-11-{day:02d}'
    tr=[r for r in rows if r['date']<date and r['p']>.90]
    lag_date=f'2026-11-{day-6:02d}'
    two_day_date=f'2026-11-{day-1:02d}'
    two_day=[r for r in tr if r['date']<two_day_date]
    lag=[r for r in tr if r['date']<lag_date]
    te=[r.copy() for r in rows if r['date']==date]
    assert tr and te
    assert set(arr(tr,'sport'))<=set(['nba','nfl','nhl'])
    sf={s:fit([r for r in two_day if r['sport']==s]) for s in ['nba','nfl','nhl']}
    lag_sf={s:fit([r for r in lag if r['sport']==s]) for s in ['nba','nfl','nhl']}
    pf=fit(tr)
    for r in te:
        if r['sport'] not in sf: raise ValueError(r['sport'])
        w=sf[r['sport']]['weight']
        r['two_day']=r['ask']+w*(r['inc']-r['ask']) if r['p']>.90 else r['inc']
        r['candidate']=r['ask']+lag_sf[r['sport']]['weight']*(r['inc']-r['ask']) if r['p']>.90 else r['inc']
        r['pooled']=r['ask']+pf['weight']*(r['inc']-r['ask']) if r['p']>.90 else r['inc']
    fits[date]={'two_day_sports':sf,'seven_day_sports':lag_sf,'pooled':pf}
    test.extend(te)
rng=np.random.default_rng(1243)
def boot(values,keys):
    _,inv=np.unique(keys,return_inverse=True); sums=np.bincount(inv,weights=values); n=np.bincount(inv); k=len(n)
    idx=rng.integers(0,k,size=(5000,k)); vals=sums[idx].sum(axis=1)/n[idx].sum(axis=1)
    return list(map(float,np.quantile(vals,[.025,.975])))
def summarize(rs,ci=False):
    if not rs:return {'n':0}
    y=arr(rs,'y'); a=arr(rs,'ask'); d={'n':len(rs),'wins':int(y.sum()),'games_proxy':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date')))}
    for name,key in [('raw','p'),('candidate','candidate'),('ask','ask'),('incumbent','inc'),('pooled','pooled'),('two_day','two_day')]:
        p=arr(rs,key); d[name]={'mean_p':float(p.mean()),'hit_minus_p':float(np.mean(y-p)),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(loss(p,y)))}
    for shift in [0,.01]:
        price=np.minimum(.99,a+shift); fee=np.ceil(100*.07*price*(1-price)-1e-12)/100
        cost=float((price+fee).sum()); net=float(y.sum()-cost)
        d['paper_'+str(shift)]={'cost':cost,'net':net,'roi':net/cost}
    if ci:
        for other,key in [('ask','ask'),('incumbent','inc'),('pooled','pooled'),('two_day','two_day')]:
            dif=loss(arr(rs,'candidate'),y)-loss(arr(rs,key),y)
            d['delta_'+other]={'mean':float(dif.mean()),'event_proxy_ci':boot(dif,arr(rs,'game')),'date_ci':boot(dif,arr(rs,'date'))}
    return d
high=[r for r in test if r['p']>.90]
result={'input_hashes':hashes,'missing_dates':missing,'excluded':dict(excluded),'fits':fits,'high':summarize(high,True),'bands':{},'sports':{},'markets':{}}
for label,lo,hi in [('70_80',.7,.8),('80_90',.8,.900000000000001),('70_90',.7,.900000000000001)]:
    result['bands'][label]=summarize([r for r in test if lo<=r['p']<hi])
for k in sorted(set(arr(high,'sport'))): result['sports'][k]=summarize([r for r in high if r['sport']==k])
for k in sorted(set(arr(high,'market'))): result['markets'][k]=summarize([r for r in high if r['market']==k])
result['sport_markets']={}
for sport,market in sorted({(r['sport'],r['market']) for r in high}):
    result['sport_markets'][f'{sport}:{market}']=summarize([r for r in high if r['sport']==sport and r['market']==market])
assert sum(x['n'] for x in result['sports'].values())==result['high']['n']
assert sum(x['wins'] for x in result['markets'].values())==result['high']['wins']
result['engine_sha256']=hashlib.sha256((ROOT/'engine/alt_ladder.py').read_bytes()).hexdigest()
result['parameter_sha256']=hashlib.sha256(PARAMS.read_bytes()).hexdigest()
result['protocol_sha256']=hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest()
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:result[k] for k in ['high','bands','sports','fits']},indent=2))
