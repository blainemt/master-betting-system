#!/usr/bin/env python3
"""Expanding-date signed log-odds shrink on exposed player props, Nov 6-27 only."""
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
    def objective(ab):
        z=la+ab[0]+ab[1]*x
        return float(np.sum(np.logaddexp(0,z)-y*z)+5*np.dot(ab,ab))
    def gradient(ab):
        z=la+ab[0]+ab[1]*x; e=expit(z)-y
        return np.array([e.sum(),np.dot(e,x)])+10*ab
    opt=minimize(objective,np.zeros(2),jac=gradient,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
    grad=float(np.linalg.norm(gradient(opt.x)))
    if grad>1e-6:
        fix=root(gradient,opt.x,method='hybr',tol=1e-10)
        if not fix.success or np.linalg.norm(gradient(fix.x))>1e-6: raise RuntimeError((date,opt.message,grad,fix.message))
        opt.x=fix.x; opt.fun=objective(fix.x); grad=float(np.linalg.norm(gradient(fix.x)))
    for r in te:
        r['iso']=float(expit(logit(np.clip(r['ask'],.001,.999))+opt.x[0]+opt.x[1]*(logit(np.clip(r['p'],.001,.999))-logit(np.clip(r['ask'],.001,.999))))) if r['p']>.9 else r['p']
    fits[date]={'train_n':len(tr),'train_wins':int(y.sum()),'train_games':len(set(arr(tr,'game'))),'train_dates':len(set(arr(tr,'date'))),'test_n':len(te),'intercept':float(opt.x[0]),'slope':float(opt.x[1]),'gradient_norm':grad,'optimizer_success':bool(opt.success),'optimizer_message':str(opt.message),'objective':float(opt.fun)}
    test.extend(te)
rng=np.random.default_rng(1224)
def boot(values,keys):
    _,inv=np.unique(keys,return_inverse=True); sums=np.bincount(inv,weights=values); n=np.bincount(inv); k=len(n)
    idx=rng.integers(0,k,size=(5000,k)); vals=sums[idx].sum(axis=1)/n[idx].sum(axis=1)
    return list(map(float,np.quantile(vals,[.025,.975])))
def summarize(rs,ci=False):
    if not rs:return {'n':0}
    y=arr(rs,'y'); a=arr(rs,'ask')
    d={'n':len(rs),'wins':int(y.sum()),'games':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date'))),'hit':float(y.mean())}
    for name,key in [('raw','p'),('shrink','iso'),('ask','ask'),('incumbent','inc')]:
        p=arr(rs,key);d[name]={'mean_p':float(p.mean()),'hit_minus_p':float(np.mean(y-p)),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(loss(p,y)))}
    def money(prices):
        fees=np.ceil(100*.07*prices*(1-prices)-1e-12)/100
        cost=float(np.sum(prices+fees)); net=float(np.sum(y-prices-fees))
        return {'cost':cost,'net':net,'roi':net/cost}
    d['paper']=money(a);d['paper_plus_1c']=money(np.minimum(a+.01,.99))
    if ci:
        for name,key in [('ask','ask'),('incumbent','inc'),('raw','p')]:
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