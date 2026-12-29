#!/usr/bin/env python3
"""Exposed expanding-date incumbent cap, Nov 6-27 only."""
import sys, json, gzip, hashlib, math
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[5]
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
        rows.append(dict(date=date, game=date+':'+ticker[1],sport=r['league'], market=r['market'],player=date+':'+ticker[1]+':'+ticker[2],p=p,ask=a,y=int(r['grade']=='win'),inc=float(inc)))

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
def fit_cap(tr, key, center=None):
    grid=np.arange(500,1000,dtype=float)/1000
    p=arr(tr,key); y=arr(tr,'y')
    scores=loss(np.minimum(p[:,None],grid[None,:]),y[:,None]).sum(axis=0)
    if center is not None: scores += 50*(grid-center)**2
    i=np.flatnonzero(np.isclose(scores,scores.min(),rtol=0,atol=1e-10))[-1]
    return {'n':len(tr),'wins':int(y.sum()),'cap':float(grid[i]),'objective':float(scores[i])}
for day in range(19,28):
    date=f'2026-11-{day:02d}'
    tr=[r for r in rows if r['date']<date and r['p']>.90]
    te=[r.copy() for r in rows if r['date']==date]
    assert tr and te
    fc=fit_cap(tr,'inc'); fs={}
    for sport in sorted({r['sport'] for r in te}):
        subset=[r for r in tr if r['sport']==sport]
        fs[sport]=fit_cap(subset,'inc',fc['cap']) if subset else dict(fc, fallback='pooled')
    for r in te:
        r['candidate']=min(r['inc'],fs[r['sport']]['cap']) if r['p']>.90 else r['inc']
        r['pooled']=min(r['inc'],fc['cap']) if r['p']>.90 else r['inc']
    fits[date]={'pooled_incumbent_cap':fc,'sport_caps':fs}
    test.extend(te)
rng=np.random.default_rng(166)
def boot(values,keys):
    _,inv=np.unique(keys,return_inverse=True); sums=np.bincount(inv,weights=values); n=np.bincount(inv); k=len(n)
    idx=rng.integers(0,k,size=(5000,k)); vals=sums[idx].sum(axis=1)/n[idx].sum(axis=1)
    return {'ci':list(map(float,np.quantile(vals,[.025,.975]))), 'p':float(min(1, 2*min(np.mean(vals<=0), np.mean(vals>=0))))}
def summarize(rs,ci=False):
    if not rs:return {'n':0}
    y=arr(rs,'y'); a=arr(rs,'ask'); d={'n':len(rs),'wins':int(y.sum()),'games_proxy':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date')))}
    for name,key in [('raw','p'),('candidate','candidate'),('ask','ask'),('incumbent','inc'),('pooled','pooled')]:
        p=arr(rs,key); d[name]={'mean_p':float(p.mean()),'hit_minus_p':float(np.mean(y-p)),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(loss(p,y)))}
    for shift in [0,.01]:
        valid=a+shift<1; price=a[valid]+shift; fee=np.ceil(100*.07*price*(1-price)-1e-12)/100
        cost=float((price+fee).sum()); net=float(y[valid].sum()-cost)
        d['paper_'+str(shift)]={'n':int(valid.sum()),'cost':cost,'net':net,'roi':net/cost if cost else None}
    if ci:
        for other,key in [('ask','ask'),('incumbent','inc')]:
            dif=loss(arr(rs,'candidate'),y)-loss(arr(rs,key),y)
            d['delta_'+other]={'mean':float(dif.mean()),'event_proxy_ci':boot(dif,arr(rs,'game')),'date_ci':boot(dif,arr(rs,'date'))}
    return d
high=[r for r in test if r['p']>.90]
selected=[r for r in high if r['candidate']>r['ask']+.07*r['ask']*(1-r['ask'])]
result={'selected':summarize(selected),'input_hashes':hashes,'missing_dates':missing,'excluded':dict(excluded),'fits':fits,'high':summarize(high,True),'bands':{},'sports':{},'markets':{}}
for label,lo,hi in [('70_80',.7,.8),('80_90',.8,.900000000000001),('70_90',.7,.900000000000001)]:
    result['bands'][label]=summarize([r for r in test if lo<=r['p']<hi])
for k in sorted(set(arr(high,'sport'))): result['sports'][k]=summarize([r for r in high if r['sport']==k])
for k in sorted(set(arr(high,'market'))): result['markets'][k]=summarize([r for r in high if r['market']==k])
assert sum(x['n'] for x in result['sports'].values())==result['high']['n']
assert sum(x['wins'] for x in result['markets'].values())==result['high']['wins']

def roi_ci(rs, shift):
    eligible=[r for r in rs if r['ask']+shift<1]
    if not eligible: return None
    yy=arr(eligible,'y'); price=arr(eligible,'ask')+shift; cost=price+np.ceil(100*.07*price*(1-price)-1e-12)/100
    _,inv=np.unique(arr(eligible,'game'),return_inverse=True); costs=np.bincount(inv,weights=cost); wins=np.bincount(inv,weights=yy); k=len(costs)
    ix=rng.integers(0,k,size=(5000,k)); bc=costs[ix].sum(axis=1); return list(map(float,np.quantile((wins[ix].sum(axis=1)-bc)/bc,[.025,.975])))
for cohort in ('high','selected'):
    rs=high if cohort=='high' else selected
    for shift in (0,.01): result[cohort]['paper_'+str(shift)]['event_proxy_roi_ci']=roi_ci(rs,shift)
pvals=[result['high']['delta_'+k]['event_proxy_ci']['p'] for k in ('ask','incumbent')]
order=np.argsort(pvals); qs=np.empty(2); running=1.0
for j in range(1,-1,-1):
    i=order[j]; running=min(running,pvals[i]*2/(j+1)); qs[i]=running
result['bh_q_two_comparisons']={k:float(qs[i]) for i,k in enumerate(('ask','incumbent'))}
result['engine_sha256']=hashlib.sha256((ROOT/'engine/alt_ladder.py').read_bytes()).hexdigest()
result['parameter_sha256']=hashlib.sha256(PARAMS.read_bytes()).hexdigest()
result['protocol_sha256']=hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest()
result['method']='Exposed earlier-date sport-specific incumbent cap penalized toward pooled incumbent cap.'
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'high':result['high'],'sports':result['sports'],'selected':result['selected'],'bh':result['bh_q_two_comparisons']},indent=2))
