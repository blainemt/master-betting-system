#!/usr/bin/env python3
import sys,json,gzip,hashlib,math
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.optimize import minimize_scalar
ROOT=Path('/workspace/master-betting')
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params
OUT=Path(__file__).resolve().parent
BASE=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
params=load_params(); assert params is not None
rows=[]; hashes={}; missing=[]; excluded=Counter()
for day in range(6,28):
    date=f'2026-11-{day:02d}'; files=list((BASE/date).glob('leg_grades*.json.gz'))
    if not files:
        missing.append(date)
        if day>=19: raise RuntimeError(f'missing test date {date}')
        continue
    assert len(files)==1
    path=files[0]; hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path,'rt') as f: source=json.load(f)
    seen=set()
    for r in source:
        key=(r.get('ticker'),r.get('side'))
        if key in seen: raise ValueError((date,key))
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:'): excluded['non_prop']+=1; continue
        if r.get('grade') not in ('win','loss'): excluded['non_binary']+=1; continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (KeyError,ValueError,TypeError): excluded['missing_probability']+=1; continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): excluded['invalid_probability']+=1; continue
        ticker=str(r['ticker']).split('-')
        if len(ticker)<3: raise ValueError(r['ticker'])
        inc=cal_prob(p,a,r['league'],r['market'],params)
        if inc is None or not math.isfinite(inc): raise ValueError('incumbent missing')
        if p>=.999 or p<=.001:
            globals().setdefault('_SAT',[0])[0]+=1; continue
        rows.append(dict(date=date,game=date+':'+ticker[1],sport=r['league'],market=r['market'],p=p,ask=a,y=int(r['grade']=='win'),inc=float(inc)))
def arr(rs,k): return np.asarray([r[k] for r in rs])
def loss(p,y):
    p=np.clip(np.asarray(p,dtype=float),.001,.999)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))
def taper(p,a,w):
    return np.clip(p+w*np.clip((p-.9)/.05,0,1)*(a-p),.001,.999)
fits={}; test=[]
for day in range(19,28):
    date=f'2026-11-{day:02d}'
    tr=[r for r in rows if r['date']<date and r['p']>.9]
    te=[r.copy() for r in rows if r['date']==date]
    assert tr and te and len(set(arr(tr,'y')))==2
    p,a,y=arr(tr,'p'),arr(tr,'ask'),arr(tr,'y')
    obj=lambda w: float(loss(taper(p,a,w),y).sum())
    opt=minimize_scalar(obj,bounds=(-1,2),method='bounded',options={'xatol':1e-12,'maxiter':2000})
    assert opt.success
    choices=[(obj(w),w) for w in (opt.x,-1.,2.)]
    val,w=min(choices)
    for r in te: r['candidate']=float(taper(r['p'],r['ask'],w)) if r['p']>.9 else r['p']
    fits[date]={'weight':float(w),'objective':val,'train_n':len(tr),'train_wins':int(y.sum()),'train_games':len(set(arr(tr,'game'))),'train_dates':len(set(arr(tr,'date'))),'test_n':len(te)}
    test.extend(te)
rng=np.random.default_rng(165)
def bootstrap(v,keys,pval=False):
    _,inv=np.unique(keys,return_inverse=True); sums=np.bincount(inv,weights=v); n=np.bincount(inv); k=len(n)
    idx=rng.integers(0,k,size=(5000,k)); vals=sums[idx].sum(axis=1)/n[idx].sum(axis=1)
    result={'ci':list(map(float,np.quantile(vals,[.025,.975])))}
    if pval: result['p']=min(1.,2*min((1+int((vals<=0).sum()))/5001,(1+int((vals>=0).sum()))/5001))
    return result
def money(a,y):
    fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
    costs=a+fee; cost=float(costs.sum()); net=float((y-costs).sum())
    return {'n':len(y),'wins':int(y.sum()),'cost':cost,'net':net,'roi':net/cost if cost else None}
def summarize(rs,ci=False):
    if not rs:return {'n':0}
    y=arr(rs,'y'); a=arr(rs,'ask')
    d={'n':len(rs),'wins':int(y.sum()),'games':len(set(arr(rs,'game'))),'dates':len(set(arr(rs,'date'))),'hit':float(y.mean())}
    for name,key in [('raw','p'),('candidate','candidate'),('ask','ask'),('incumbent','inc')]:
        p=arr(rs,key);d[name]={'mean_p':float(p.mean()),'hit_minus_p':float(np.mean(y-p)),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(loss(p,y)))}
    d['paper']=money(a,y);d['paper_plus_1c']=money(np.minimum(a+.01,.99),y)
    if ci:
        for name,key in [('ask','ask'),('incumbent','inc'),('raw','p')]:
            diff=loss(arr(rs,'candidate'),y)-loss(arr(rs,key),y)
            d['candidate_minus_'+name]={'mean':float(diff.mean()),'game':bootstrap(diff,arr(rs,'game'),True),'date':bootstrap(diff,arr(rs,'date'))}
        d['calibration_game_ci']=bootstrap(y-arr(rs,'candidate'),arr(rs,'game'))['ci']
    return d
bands={'high':[r for r in test if r['p']>.9],'70_to_80':[r for r in test if .7<=r['p']<.8],'80_to_90':[r for r in test if .8<=r['p']<=.9],'70_to_90':[r for r in test if .7<=r['p']<=.9]}
high=bands['high']; selected=[r for r in high if r['candidate']>r['ask']+math.ceil(100*.07*r['ask']*(1-r['ask'])-1e-12)/100]
result={'fits':fits,'bands':{k:summarize(v,k=='high') for k,v in bands.items()},'by_sport':{},'by_market':{},'hashes':hashes,'missing':missing,'excluded':dict(excluded),'params_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest(),'protocol_sha256':hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest()}
for label,field in [('by_sport','sport'),('by_market','market')]:
    for val in sorted(set(arr(high,field))): result[label][str(val)]=summarize([r for r in high if r[field]==val])
if selected:
    a,y=arr(selected,'ask'),arr(selected,'y'); fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
    result['selected']={'games':len(set(arr(selected,'game'))),'paper':money(a,y),'paper_plus_1c':money(np.minimum(a+.01,.99),y),'profit_per_contract_game_ci':bootstrap(y-a-fee,arr(selected,'game'))['ci']}
else: result['selected']={'paper':{'n':0},'games':0}
pvals=[result['bands']['high']['candidate_minus_'+x]['game']['p'] for x in ('ask','incumbent')]
order=np.argsort(pvals); q=np.ones(2); q[order[1]]=pvals[order[1]];q[order[0]]=min(pvals[order[0]]*2,q[order[1]])
result['primary_bh']={'ask':{'p':pvals[0],'q':float(q[0])},'incumbent':{'p':pvals[1],'q':float(q[1])},'m':2}
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps({'fits':fits,'bands':result['bands'],'selected':result['selected'],'by_sport':result['by_sport'],'bh':result['primary_bh']},indent=2))

import json as _j; _j.dump({'saturated_rows_dropped':globals().get('_SAT',[0])[0]},open(str(__import__('pathlib').Path(__file__).resolve().parent/'sat_dropped.json'),'w'))