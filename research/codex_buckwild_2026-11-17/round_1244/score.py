#!/usr/bin/env python3
"""Exposed expanding-date sport-specific incumbent shrink, Nov 6-27 only."""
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
        rows.append(dict(date=date, game=date+':'+ticker[1],sport=r['league'], market=r['market'],ticker=r['ticker'],side=r['side'],p=p,ask=a,y=int(r['grade']=='win'),inc=float(inc)))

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
    te=[r.copy() for r in rows if r['date']==date]
    assert tr and te
    assert set(arr(tr,'sport'))<=set(['nba','nfl','nhl'])
    sf={s:fit([r for r in tr if r['sport']==s]) for s in ['nba','nfl','nhl']}
    pf=fit(tr)
    for r in te:
        if r['sport'] not in sf: raise ValueError(r['sport'])
        w=sf[r['sport']]['weight']
        r['candidate']=r['ask']+w*(r['inc']-r['ask']) if r['p']>.90 else r['inc']
        r['pooled']=r['ask']+pf['weight']*(r['inc']-r['ask']) if r['p']>.90 else r['inc']
    fits[date]={'sports':sf,'pooled':pf}
    test.extend(te)
rng=np.random.default_rng(1244)
def boot(values,keys):
    _,inv=np.unique(keys,return_inverse=True); sums=np.bincount(inv,weights=values); n=np.bincount(inv); k=len(n)
    idx=rng.integers(0,k,size=(5000,k)); vals=sums[idx].sum(axis=1)/n[idx].sum(axis=1)
    return list(map(float,np.quantile(vals,[.025,.975])))
def summarize(rs,ci=False):
    if not rs:return {'n':0}
    y=arr(rs,'y'); a=arr(rs,'ask'); d={'n':len(rs),'wins':int(y.sum()),'games_proxy':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date')))}
    for name,key in [('raw','p'),('candidate','candidate'),('ask','ask'),('incumbent','inc'),('pooled','pooled')]:
        p=arr(rs,key); d[name]={'mean_p':float(p.mean()),'hit_minus_p':float(np.mean(y-p)),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(loss(p,y)))}
    for shift in [0,.01]:
        price=np.minimum(.99,a+shift); fee=np.ceil(100*.07*price*(1-price)-1e-12)/100
        cost=float((price+fee).sum()); net=float(y.sum()-cost)
        d['paper_'+str(shift)]={'cost':cost,'net':net,'roi':net/cost}
    if ci:
        for other,key in [('ask','ask'),('incumbent','inc'),('pooled','pooled')]:
            dif=loss(arr(rs,'candidate'),y)-loss(arr(rs,key),y)
            d['delta_'+other]={'mean':float(dif.mean()),'event_proxy_ci':boot(dif,arr(rs,'game')),'date_ci':boot(dif,arr(rs,'date'))}
    return d
high=[r for r in test if r['p']>.90]
result={'input_hashes':hashes,'missing_dates':missing,'excluded':dict(excluded),'fits':fits,'high':summarize(high,True),'bands':{},'sports':{},'markets':{}}
for label,lo,hi in [('70_80',.7,.8),('80_90',.8,.900000000000001),('70_90',.7,.900000000000001)]:
    result['bands'][label]=summarize([r for r in test if lo<=r['p']<hi])
for k in sorted(set(arr(high,'sport'))): result['sports'][k]=summarize([r for r in high if r['sport']==k])
for k in sorted(set(arr(high,'market'))): result['markets'][k]=summarize([r for r in high if r['market']==k])
assert sum(x['n'] for x in result['sports'].values())==result['high']['n']
assert sum(x['wins'] for x in result['markets'].values())==result['high']['wins']

# Fixed predictions from the frozen R1230 fitting procedure; vary only selection and price.
def selected(rs, forecast, shift):
    keep=[]
    for r in rs:
        price=min(.99,r['ask']+shift)
        fee=math.ceil(100*.07*price*(1-price)-1e-12)/100
        if r[forecast] > price+fee:
            keep.append(r)
    return keep

def econ(rs, forecast, shift, intervals=False):
    if not rs: return {'n':0}
    y=arr(rs,'y'); pred=arr(rs,forecast); ask=arr(rs,'ask')
    price=np.minimum(.99,ask+shift); fee=np.ceil(100*.07*price*(1-price)-1e-12)/100
    profit=y-price-fee; cost=price+fee
    out={'n':len(rs),'wins':int(y.sum()),'events_proxy':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date'))),
      'mean_prediction':float(pred.mean()),'mean_ask':float(ask.mean()),'hit_minus_prediction':float(np.mean(y-pred)),
      'brier_prediction':float(np.mean((pred-y)**2)), 'brier_ask':float(np.mean((ask-y)**2)),
      'logloss_prediction':float(np.mean(loss(pred,y))), 'logloss_ask':float(np.mean(loss(ask,y))),
      'cost':float(cost.sum()), 'net':float(profit.sum()), 'roi_on_cost':float(profit.sum()/cost.sum())}
    if intervals:
        out['uncertainty']={}
        for k in ('game','date'):
            if len(set(arr(rs,k)))>=2:
                out['uncertainty'][k]={'paired_ll_delta':boot(loss(pred,y)-loss(ask,y),arr(rs,k)),
                                       'net_per_contract':boot(profit,arr(rs,k))}
    return out

result['fee_selection']={}
for shift in (0.,.01):
    entry={}
    for forecast in ('candidate','inc'):
        sample=selected(high,forecast,shift)
        e={'total':econ(sample,forecast,shift,True),'sports':{},'markets':{}}
        for field in ('sport','market'):
            for key in sorted(set(arr(sample,field))):
                e[field+'s'][key]=econ([r for r in sample if r[field]==key],forecast,shift)
        entry[forecast]=e
    result['fee_selection'][str(shift)]=entry
result['engine_sha256']=hashlib.sha256((ROOT/'engine/alt_ladder.py').read_bytes()).hexdigest()
result['parameter_sha256']=hashlib.sha256(PARAMS.read_bytes()).hexdigest()
for shift in (0.,.01):
    ss=selected(high,'candidate',shift)
    result['fee_selection'][str(shift)]['candidate']['dates']={d:econ([r for r in ss if r['date']==d],'candidate',shift) for d in sorted(set(arr(ss,'date')))}
    result['fee_selection'][str(shift)]['candidate']['equals_incumbent_count']=sum(abs(r['candidate']-r['inc'])<1e-10 for r in ss)
result['protocol_sha256']=hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest()
result['method']='Exposed expanding-date fit, hypothetical fee-aware selection; event keys are proxies.'
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')


# R1244: outcome-blind one-side-per-ticker-derived event after price filter.
def one_per_event(rs):
    out={}
    for r in sorted(rs,key=lambda x:(x['ticker'],x['side'])):
        out.setdefault(r['game'],r)
    return list(out.values())
limited={}
for forecast in ('candidate','inc'):
    fixed=one_per_event(selected(high,forecast,0.))
    assert len(fixed)==len(set(r['game'] for r in fixed))
    shifted=one_per_event(selected(high,forecast,.01))
    limited[forecast]={'at_ask':econ(fixed,forecast,0.,True),
      'same_rows_plus_cent':econ(fixed,forecast,.01,True),
      'reselected_plus_cent':econ(shifted,forecast,.01,True),
      'sports':{},'markets':{},
      'keys':[{k:r[k] for k in ('date','game','ticker','side')} for r in fixed]}
    for field,label in [('sport','sports'),('market','markets')]:
        for key in sorted(set(r[field] for r in fixed)):
            limited[forecast][label][key]=econ([r for r in fixed if r[field]==key],forecast,0.)
result['event_limited']=limited
result['method']='R1238 exposed date fit with deterministic event-limited fee-aware selections; ticker event keys are unverified proxies.'
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps({'limited':limited,'unrestricted':result['fee_selection']['0.0']['candidate']['total'],'bands':result['bands']},indent=2))
