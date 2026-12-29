#!/usr/bin/env python3
"""Predeclared exposed comparison; only Nov 21-27 paper-trial files."""
import gzip, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np

ROOT=Path('/workspace/master-betting')
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob, load_params
OUT=Path(__file__).resolve().parent
BASE=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
params=load_params(); assert params is not None
rows=[]; hashes={}; excluded=Counter()
for day in range(21,28):
    date=f'2026-11-{day:02}'
    files=list((BASE/date).glob('leg_grades*.json.gz')); assert len(files)==1
    path=files[0]; hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path,'rt') as f: src=json.load(f)
    seen=set()
    for r in src:
        key=(r.get('ticker'),r.get('side'))
        if key in seen: raise ValueError((date,key))
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:'): excluded['non_prop']+=1; continue
        if r.get('grade') not in ('win','loss'): excluded['non_binary']+=1; continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (TypeError,ValueError,KeyError): excluded['missing']+=1; continue
        if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): excluded['invalid']+=1; continue
        event=str(r['ticker']).split('-'); assert len(event)>=3
        rows.append(dict(date=date, game=date+':'+event[1], league=r['league'], market=r['market'], p=p, ask=a, y=int(r['grade']=='win'), incumbent=cal_prob(p,a,r['league'],r['market'],params)))
def ll(pred,y):
    x=np.clip(np.asarray(pred,dtype=float),.001,.999)
    return -y*np.log(x)-(1-y)*np.log1p(-x)
def arrays(rs): return tuple(np.array([r[k] for r in rs]) for k in ('p','ask','y'))
grid=np.arange(1001)/1000
train=[r for r in rows if r['date']<='2026-11-24' and r['p']>.9]
test=[r for r in rows if r['date']>='2026-11-25']
def fit(rs,prior=None):
    p,a,y=arrays(rs); p=np.clip(p,.001,.999)
    vals=np.array([ll(a+w*(p-a),y).mean()+(0 if prior is None else .05*(w-prior)**2) for w in grid])
    return float(grid[np.where(vals<=vals.min()+1e-14)[0][0]])
pooled=fit(train)
weights={l:fit([r for r in train if r['league']==l],pooled) for l in sorted({r['league'] for r in train})}
for r in rows:
    p,a=r['p'],r['ask']; pc=np.clip(p,.001,.999)
    r['candidate']=a+weights.get(r['league'],pooled)*(pc-a) if p>.9 else p
    r['pooled']=a+pooled*(pc-a) if p>.9 else p
rng=np.random.default_rng(163)
def boot(d,ids):
    unique,inv=np.unique(ids,return_inverse=True); sums=np.bincount(inv,weights=d); counts=np.bincount(inv)
    ix=rng.integers(0,len(unique),(5000,len(unique)))
    dist=sums[ix].sum(axis=1)/counts[ix].sum(axis=1)
    lo,hi=np.quantile(dist,[.025,.975]); centered=dist-np.mean(d)
    pv=min(1.,2*min(float(np.mean(centered<=-np.mean(d))),float(np.mean(centered>=-np.mean(d)))))
    return {'ci95':[float(lo),float(hi)],'centered_p':pv,'clusters':int(len(unique))}
def cost(rs,stress=False):
    if stress: rs=[r for r in rs if r['ask']<.99]
    if not rs: return {'n':0}
    _,a,y=arrays(rs); a=a+(.01 if stress else 0)
    fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
    total=float(np.sum(a+fee)); net=float(np.sum(y-a-fee))
    return {'n':len(rs),'cost':total,'net':net,'roi':net/total}
def summary(rs,intervals=False):
    if not rs:return {'n':0}
    p,a,y=arrays(rs); out={'n':len(rs),'games':len({r['game'] for r in rs}),'dates':len({r['date'] for r in rs}),'wins':int(y.sum()),'hit':float(y.mean()),'cost':cost(rs),'stress':cost(rs,True)}
    for key,v in [('raw',p),('ask',a),('pooled',np.array([r['pooled'] for r in rs])),('candidate',np.array([r['candidate'] for r in rs]))]:
        out[key]={'mean':float(v.mean()),'brier':float(np.mean((v-y)**2)),'logloss':float(ll(v,y).mean()),'hit_minus_p':float(np.mean(y-v))}
    inc=[r for r in rs if r['incumbent'] is not None and math.isfinite(r['incumbent'])]
    out['incumbent_n']=len(inc)
    if inc:
        z=np.array([r['incumbent'] for r in inc]); yy=np.array([r['y'] for r in inc]); cc=np.array([r['candidate'] for r in inc]); aa=np.array([r['ask'] for r in inc])
        out['incumbent']={'mean':float(z.mean()),'brier':float(np.mean((z-yy)**2)),'logloss':float(ll(z,yy).mean()),'hit_minus_p':float(np.mean(yy-z))}
        out['incumbent_paired_candidate_logloss']=float(ll(cc,yy).mean()); out['incumbent_paired_ask_logloss']=float(ll(aa,yy).mean())
    if intervals:
        c=np.array([r['candidate'] for r in rs]); yi=np.array([r['y'] for r in rs]);
        for name in ('ask','pooled','raw'):
            d=ll(c,yi)-ll(np.array([r[name if name!='raw' else 'p'] for r in rs]),yi)
            out['candidate_minus_'+name]={'mean':float(d.mean()),'game':boot(d,[r['game'] for r in rs]),'date':boot(d,[r['date'] for r in rs])}
        if inc:
            cc=np.array([r['candidate'] for r in inc]); zz=np.array([r['incumbent'] for r in inc]); yy=np.array([r['y'] for r in inc]); d=ll(cc,yy)-ll(zz,yy)
            out['candidate_minus_incumbent']={'mean':float(d.mean()),'game':boot(d,[r['game'] for r in inc]),'date':boot(d,[r['date'] for r in inc])}
        out['calibration_ci_game']=boot(yi-c,[r['game'] for r in rs])
    return out
high=[r for r in test if r['p']>.9]
bands={'above_90':high,'70_to_80':[r for r in test if .7<=r['p']<.8],'80_to_90':[r for r in test if .8<=r['p']<=.9]}
screen=[r for r in high if r['candidate']>r['ask']+.07*r['ask']*(1-r['ask'])]
res={'protocol_sha256':hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest(),'sources_sha256':hashes,'params_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest(),'excluded':dict(excluded),'pooled_weight':pooled,'league_weights':weights,'train':{'n':len(train),'games':len({r['game'] for r in train}),'dates':len({r['date'] for r in train})},'bands':{k:summary(v,True) for k,v in bands.items()},'by_league':{l:summary([r for r in high if r['league']==l]) for l in sorted({r['league'] for r in high})},'by_market':{l+' / '+m:summary([r for r in high if r['league']==l and r['market']==m]) for l,m in sorted({(r['league'],r['market']) for r in high})},'screen':summary(screen)}
pv=res['bands']['above_90']['candidate_minus_ask']['game']['centered_p']; res['primary_multiplicity']={'m':1,'p':pv,'q_BH':pv,'q_BY':pv}
(OUT/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps({'pooled_weight':pooled,'league_weights':weights,'train':res['train'],'bands':res['bands'],'by_league':res['by_league'],'screen':res['screen'],'primary_multiplicity':res['primary_multiplicity']},indent=2))
