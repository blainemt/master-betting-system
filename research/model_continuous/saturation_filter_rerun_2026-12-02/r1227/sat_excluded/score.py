#!/usr/bin/env python3
"""Exposed expanding-date tapered sport-offset tail shrink, Nov 6-27 only."""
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

from scipy.optimize import minimize, root
from scipy.special import expit, logit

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
    tr=[r for r in tr if r['p']>.9]
    assert tr and len(set(arr(tr,'y')))==2
    p,a,y=arr(tr,'p'),arr(tr,'ask'),arr(tr,'y')
    la=logit(np.clip(a,.001,.999)); lp=logit(np.clip(p,.001,.999)); x=lp-la
    sports=['NBA','NFL','NHL']
    sport_arr=np.char.upper(arr(tr,'sport').astype(str))
    if not set(sport_arr).issubset(set(sports)): raise ValueError(set(sport_arr))
    X=np.column_stack([np.ones(len(tr)),x]+[(sport_arr==sport).astype(float) for sport in sports])
    _, groups, counts = np.unique(arr(tr,'game'), return_inverse=True, return_counts=True)
    weights = np.ones(len(tr))
    def fit(X,penalty,weights):
        def objective(beta):
            z=la+X@beta
            return float(np.sum(weights*(np.logaddexp(0,z)-y*z))+np.dot(penalty,beta*beta))
        def gradient(beta):
            return X.T@(weights*(expit(la+X@beta)-y))+2*penalty*beta
        opt=minimize(objective,np.zeros(X.shape[1]),jac=gradient,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
        if np.linalg.norm(gradient(opt.x))>1e-6:
            fix=root(gradient,opt.x,method='hybr',tol=1e-10)
            if np.linalg.norm(gradient(fix.x))>1e-6: raise RuntimeError((date,opt.message,fix.message))
            opt.x=fix.x
        return opt.x, float(np.linalg.norm(gradient(opt.x)))
    beta,grad=fit(X,np.array([5.,5.,20.,20.,20.]),weights)
    pooled,pgrad=fit(X,np.array([5.,5.,20.,20.,20.]),np.ones(len(tr)))
    for r in te:
        sp=r['sport'].upper()
        if sp not in sports: raise ValueError(sp)
        xx=logit(np.clip(r['p'],.001,.999))-logit(np.clip(r['ask'],.001,.999))
        base=logit(np.clip(r['ask'],.001,.999))
        r['iso']=float((1-min(1.,(r['p']-.9)/.05))*r['p'] + min(1.,(r['p']-.9)/.05)*expit(base+beta[0]+beta[1]*xx+beta[2+sports.index(sp)])) if r['p']>.9 else r['p']
        r['pooled']=float(expit(base+pooled[0]+pooled[1]*xx+pooled[2+sports.index(sp)])) if r['p']>.9 else r['p']
    fits[date]={'train_n':len(tr),'train_wins':int(y.sum()),'train_games':len(set(arr(tr,'game'))),'train_dates':len(set(arr(tr,'date'))),'test_n':len(te),'candidate_coefficients':list(map(float,beta)),'pooled_coefficients':list(map(float,pooled)),'candidate_gradient_norm':grad,'pooled_gradient_norm':pgrad}
    test.extend(te)
rng=np.random.default_rng(1227)
def boot(values,keys):
    _,inv=np.unique(keys,return_inverse=True); sums=np.bincount(inv,weights=values); n=np.bincount(inv); k=len(n)
    idx=rng.integers(0,k,size=(5000,k)); vals=sums[idx].sum(axis=1)/n[idx].sum(axis=1)
    return list(map(float,np.quantile(vals,[.025,.975])))
def summarize(rs,ci=False):
    if not rs:return {'n':0}
    y=arr(rs,'y'); a=arr(rs,'ask')
    d={'n':len(rs),'wins':int(y.sum()),'games':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date'))),'hit':float(y.mean())}
    for name,key in [('raw','p'),('shrink','iso'),('pooled','pooled'),('ask','ask'),('incumbent','inc')]:
        p=arr(rs,key);d[name]={'mean_p':float(p.mean()),'hit_minus_p':float(np.mean(y-p)),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(loss(p,y)))}
    def money(prices):
        fees=np.ceil(100*.07*prices*(1-prices)-1e-12)/100
        cost=float(np.sum(prices+fees)); net=float(np.sum(y-prices-fees))
        return {'cost':cost,'net':net,'roi':net/cost}
    d['paper']=money(a);d['paper_plus_1c']=money(np.minimum(a+.01,.99))
    if ci:
        for name,key in [('ask','ask'),('incumbent','inc'),('raw','p'),('pooled','pooled')]:
            diff=loss(arr(rs,'iso'),y)-loss(arr(rs,key),y)
            d['shrink_minus_'+name]={'mean':float(diff.mean()),'game_ci':boot(diff,arr(rs,'game')),'date_ci':boot(diff,arr(rs,'date'))}
        d['calibration_game_ci']=boot(y-arr(rs,'iso'),arr(rs,'game'))
    return d
bands={'high':[r for r in test if r['p']>.9], '70_to_80':[r for r in test if .7<=r['p']<.8], '80_to_90':[r for r in test if .8<=r['p']<=.9], '70_to_90':[r for r in test if .7<=r['p']<=.9]}
high=bands['high']
result={'fits':fits,'bands':{k:summarize(v,True) for k,v in bands.items()},'by_sport':{},'by_market':{},'by_date':{},'hashes':hashes,'missing':missing,'excluded':dict(excluded),'params_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest()}
for label,field in [('by_sport','sport'),('by_market','market'),('by_date','date')]:
    for val in sorted(set(arr(high,field))): result[label][str(val)]=summarize([r for r in high if r[field]==val])
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'fits':fits,'bands':result['bands'],'by_sport':result['by_sport']},indent=2))

import json as _j; _j.dump({'saturated_rows_dropped':globals().get('_SAT',[0])[0]},open(str(__import__('pathlib').Path(__file__).resolve().parent/'sat_dropped.json'),'w'))