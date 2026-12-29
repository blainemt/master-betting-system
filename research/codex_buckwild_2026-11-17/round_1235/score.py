#!/usr/bin/env python3
"""Previously exposed player-prop data; one high-tail side per event-day."""
import hashlib, gzip, json, math, sys
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params
params=load_params()
assert params is not None
BASE=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
rows=[]; hashes={}; missing=[]; excluded=Counter()
for day in range(6,28):
    date=f'2026-11-{day:02d}'
    files=list((BASE/date).glob('leg_grades*.json.gz'))
    if not files:
        missing.append(date)
        if day>=19: raise ValueError(date)
        continue
    assert len(files)==1
    path=files[0]; hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path,'rt') as f: source=json.load(f)
    seen=set()
    for r in source:
        key=(r.get('ticker'),r.get('side'))
        assert key not in seen
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:'):
            excluded['non_prop']+=1; continue
        if r.get('grade') not in ('win','loss'):
            excluded['non_binary']+=1; continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (KeyError,ValueError,TypeError): excluded['missing_probability']+=1; continue
        if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):
            excluded['invalid_probability']+=1; continue
        ticker=str(r['ticker']); parts=ticker.split('-')
        assert len(parts)>=3 and r['side'] in ('yes','no')
        inc=cal_prob(p,a,r['league'],r['market'],params)
        assert inc is not None and math.isfinite(inc)
        rank=hashlib.sha256(f"1235|{date}|{ticker}|{r['side']}".encode()).hexdigest()
        rows.append(dict(date=date,event=date+':'+parts[1],sport=r['league'],market=r['market'],ticker=ticker,side=r['side'],p=p,ask=a,y=int(r['grade']=='win'),inc=float(inc),rank=rank))
selected={}
for r in rows:
    if r['p']>.9 and (r['event'] not in selected or r['rank']<selected[r['event']]['rank']): selected[r['event']]=r
selected=list(selected.values())
assert len({r['event'] for r in selected})==len(selected)
def arr(rs,k): return np.asarray([r[k] for r in rs])
def loss(p,y):
    p=np.clip(np.asarray(p),.001,.999)
    return -y*np.log(p)-(1-y)*np.log1p(-p)
def features(rs):
    a=np.clip(arr(rs,'ask'),.001,.999); p=np.clip(arr(rs,'p'),.001,.999)
    return logit(a), np.column_stack((np.ones(len(rs)),logit(p)-logit(a)))
def fit(rs):
    if not rs: return np.zeros(2),0.
    off,x=features(rs); y=arr(rs,'y')
    def objective(b):
        z=off+x@b
        return float(np.logaddexp(0,z).sum()-y@z+5*b@b), x.T@(expit(z)-y)+10*b
    sol=minimize(objective,np.zeros(2),jac=True,method='BFGS',options={'gtol':1e-9})
    grad=float(np.max(np.abs(objective(sol.x)[1])))
    assert grad<1e-6, (sol.message,grad)
    return sol.x,grad
fits={}; test=[]
for day in range(19,28):
    d=f'2026-11-{day:02d}'; train=[r for r in selected if r['date']<d]; current=[r.copy() for r in selected if r['date']==d]
    assert current
    coef,grad=fit(train); off,x=features(current); pred=expit(off+x@coef)
    for r,q in zip(current,pred): r['candidate']=float(q)
    fits[d]={'train_n':len(train),'train_wins':sum(r['y'] for r in train),'a':float(coef[0]),'b':float(coef[1]),'max_gradient':grad,'test_n':len(current)}
    test.extend(current)
def interval(v,groups):
    _,idx=np.unique(groups,return_inverse=True); sums=np.bincount(idx,weights=v); ns=np.bincount(idx)
    if len(ns)<2:return None
    gen=np.random.default_rng(1235); draw=gen.integers(0,len(ns),(5000,len(ns)))
    return np.quantile(sums[draw].sum(axis=1)/ns[draw].sum(axis=1),[.025,.975]).tolist()
def stats(rs, candidate=True, ci=False):
    if not rs:return {'n':0}
    y=arr(rs,'y'); ask=arr(rs,'ask'); n=len(rs)
    out={'n':n,'events':len(set(arr(rs,'event'))),'dates':len(set(arr(rs,'date'))),'wins':int(y.sum()),'models':{}}
    keys=[('raw','p'),('ask','ask'),('incumbent','inc')]+([('candidate','candidate')] if candidate else [])
    for name,k in keys:
        p=arr(rs,k); out['models'][name]={'mean_p':float(np.mean(p)),'hit_minus_p':float(np.mean(y-p)),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(loss(p,y)))}
    for shift in [0,.01]:
        price=np.minimum(.99,ask+shift); fees=np.ceil(100*.07*price*(1-price)-1e-12)/100
        cost=float((price+fees).sum()); net=float(y.sum()-cost)
        out['paper_'+str(shift)]={'cost':cost,'net':net,'roi':net/cost}
    if ci:
        for k in ['ask','inc']:
            diff=loss(arr(rs,'candidate'),y)-loss(arr(rs,k),y)
            out['candidate_minus_'+k]={'logloss':float(diff.mean()),'date_ci95':interval(diff,arr(rs,'date')),'event_proxy_ci95':interval(diff,arr(rs,'event'))}
    return out
result={'engine_sha256':hashlib.sha256((ROOT/'engine/alt_ladder.py').read_bytes()).hexdigest(),'parameters_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest(),'protocol_sha256':hashlib.sha256((HERE/'PREREG.md').read_bytes()).hexdigest(),'source_hashes':hashes,'missing_dates':missing,'exclusions':dict(excluded),'fit_by_date':fits,'high_tail':stats(test,True,True),'sports':{},'markets':{},'control_bands':{}}
for s in sorted(set(arr(test,'sport'))): result['sports'][s]=stats([r for r in test if r['sport']==s])
for m in sorted(set(arr(test,'market'))): result['markets'][m]=stats([r for r in test if r['market']==m])
controls=[r for r in rows if '2026-11-19'<=r['date']<='2026-11-27']
for name,lo,hi in [('70_to_80',.7,.8),('80_to_90',.8,.9000000001),('70_to_90',.7,.9000000001)]:result['control_bands'][name]=stats([r for r in controls if lo<=r['p']<hi],False)
result['selected_keys']=[{k:r[k] for k in ['date','event','ticker','side','rank']} for r in test]
(HERE/'results.json').write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
print(json.dumps({'high_tail':result['high_tail'],'sports':result['sports'],'control_bands':result['control_bands'],'fit_by_date':fits},indent=2))
