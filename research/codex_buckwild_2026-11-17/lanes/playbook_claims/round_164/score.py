#!/usr/bin/env python3
"""Fixed retrospective paper scoring; reads only Nov 21–27, no protected cohorts."""
import gzip, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob, load_params
OUT=Path(__file__).resolve().parent
BASE=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
params=load_params(); rows=[]; hashes={}; excluded=Counter()
for day in range(21,28):
    date=f'2026-11-{day:02}'; paths=list((BASE/date).glob('leg_grades*.json.gz')); assert len(paths)==1
    path=paths[0]; hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path,'rt') as f: source=json.load(f)
    seen=set()
    for r in source:
        key=(r.get('ticker'),r.get('side'))
        if key in seen: raise ValueError(f'duplicate {date} {key}')
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:'): excluded['non_prop']+=1; continue
        if r.get('grade') not in ('win','loss'): excluded['non_binary']+=1; continue
        try: p,ask=float(r['model_p']),float(r['ask'])
        except (TypeError,ValueError,KeyError): excluded['missing']+=1; continue
        if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(ask) and 0<ask<1): excluded['invalid']+=1; continue
        ticker=str(r['ticker']).split('-'); assert len(ticker)>=3
        rows.append({'date':date,'game':date+':'+ticker[1],'p':p,'ask':ask,'y':int(r['grade']=='win'),'sport':r['league'],'market':r['market'],'engine':cal_prob(p,ask,r['league'],r['market'],params)})
train=[r for r in rows if r['date']<='2026-11-24' and r['p']>.9]
mu=sum(r['y'] for r in train)/len(train)
caps={s:(sum(r['y'] for r in train if r['sport']==s)+40*mu)/(sum(r['sport']==s for r in train)+40) for s in sorted({r['sport'] for r in train})}
for r in rows:r['candidate']=min(r['p'],caps.get(r['sport'],mu)) if r['p']>.9 else r['p']
rng=np.random.default_rng(164)
def loss(p,y):
    p=np.clip(np.asarray(p,dtype=float),1e-6,1-1e-6)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))
def ci(values,ids):
    _,ix=np.unique(ids,return_inverse=True); sums=np.bincount(ix,weights=values); counts=np.bincount(ix)
    sample=rng.integers(0,len(counts),size=(5000,len(counts)))
    return np.quantile(sums[sample].sum(axis=1)/counts[sample].sum(axis=1),[.025,.975]).tolist()
def paper(rs,stress=0):
    if not rs:return {'n':0}
    a=np.minimum(np.array([r['ask'] for r in rs])+stress,.99); y=np.array([r['y'] for r in rs]); fee=np.ceil(100*.07*a*(1-a)-1e-12)/100; profits=y-a-fee; cost=float(np.sum(a+fee));
    return {'n':len(rs),'wins':int(y.sum()),'games':len({r['game'] for r in rs}),'cost':cost,'net':float(profits.sum()),'roi':float(profits.sum()/cost),'net_per_contract_game_ci':ci(profits,[r['game'] for r in rs])}
def summary(rs,intervals=False):
    if not rs:return {'n':0}
    y=np.array([r['y'] for r in rs]); out={'n':len(rs),'wins':int(y.sum()),'games':len({r['game'] for r in rs}),'dates':len({r['date'] for r in rs})}
    for k in ('p','candidate','ask','engine'):
        vals=np.array([r[k] if r[k] is not None else np.nan for r in rs],float); mask=np.isfinite(vals)
        if mask.any(): out[k]={'n':int(mask.sum()),'mean':float(vals[mask].mean()),'hit_minus_p':float((y[mask]-vals[mask]).mean()),'brier':float(np.mean((vals[mask]-y[mask])**2)),'logloss':float(loss(vals[mask],y[mask]).mean())}
    if intervals:
        c=np.array([r['candidate'] for r in rs]); a=np.array([r['ask'] for r in rs]); d=loss(c,y)-loss(a,y)
        out['candidate_minus_ask_ll']=float(d.mean())
        out['game_ci']=ci(d,[r['game'] for r in rs]); out['date_ci']=ci(d,[r['date'] for r in rs]);out['calibration_game_ci']=ci(y-c,[r['game'] for r in rs])
    out['paper']=paper(rs);out['paper_stress']=paper(rs,.01)
    return out
later=[r for r in rows if r['date']>='2026-11-25']; high=[r for r in later if r['p']>.9]
bands={'high':high,'70_80':[r for r in later if .7<=r['p']<.8],'80_90':[r for r in later if .8<=r['p']<=.9],'70_90':[r for r in later if .7<=r['p']<=.9]}
selected=[r for r in high if r['candidate']>r['ask']+math.ceil(100*.07*r['ask']*(1-r['ask'])-1e-12)/100]
y=np.array([r['y'] for r in high]); delta=loss([r['candidate'] for r in high],y)-loss([r['ask'] for r in high],y)
_,idx=np.unique([r['game'] for r in high],return_inverse=True); group=np.bincount(idx,weights=delta); rr=np.random.default_rng(165)
signs=rr.choice([-1,1],size=(20000,len(group))); flips=(signs@group)/len(high); pval=float((1+np.count_nonzero(abs(flips)>=abs(delta.mean())-1e-15))/20001)
res={'training':{'n':len(train),'wins':sum(r['y'] for r in train),'games':len({r['game'] for r in train}),'dates':len({r['date'] for r in train}),'pooled_rate':mu,'sports':{s:{'n':sum(r['sport']==s for r in train),'wins':sum(r['y'] for r in train if r['sport']==s),'cap':cap} for s,cap in caps.items()}},'bands':{k:summary(v,k=='high') for k,v in bands.items()},'sport':{s:summary([r for r in high if r['sport']==s]) for s in sorted({r['sport'] for r in high})},'market':{s+'/'+m:summary([r for r in high if r['sport']==s and r['market']==m]) for s,m in sorted({(r['sport'],r['market']) for r in high})},'selected':paper(selected),'selected_stress':paper(selected,.01),'primary_signflip_p':pval,'BY_q_m1':pval,'excluded':dict(excluded),'hashes':hashes,'engine_parameters_hash':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest()}
(OUT/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps(res,indent=2,sort_keys=True))
