#!/usr/bin/env python3
import gzip, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.special import expit, logit
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from engine.alt_ladder import cal_prob, load_params
OUT = Path(__file__).resolve().parent
BASE = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days'
params = load_params()
assert params is not None
rows, hashes, excluded = [], {}, Counter()
for i in range(21, 28):
    date = f'2026-11-{i:02}'
    files = list((BASE/date).glob('leg_grades*.json.gz'))
    assert len(files) == 1, (date, files)
    path = files[0]
    hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path, 'rt') as f: source = json.load(f)
    seen = set()
    for r in source:
        key = (r.get('ticker'), r.get('side'))
        if key in seen: raise ValueError(f'duplicate {date} {key}')
        seen.add(key)
        if not str(r.get('market', '')).startswith('PROP:'):
            excluded['non_prop'] += 1; continue
        if r.get('grade') not in ('win', 'loss'):
            excluded['non_binary'] += 1; continue
        try: p, ask = float(r['model_p']), float(r['ask'])
        except (TypeError, ValueError, KeyError):
            excluded['missing_probability'] += 1; continue
        if not (math.isfinite(p) and 0 <= p <= 1 and math.isfinite(ask) and 0 < ask < 1):
            excluded['invalid_probability'] += 1; continue
        event = str(r['ticker']).split('-')
        assert len(event) >= 3
        rows.append(dict(date=date,game=date+':'+event[1],sport=r['league'],market=r['market'],
                         p=p,ask=ask,y=int(r['grade']=='win'),
                         incumbent=cal_prob(p,ask,r['league'],r['market'],params)))
train = [r for r in rows if r['date'] <= '2026-11-24' and r['p'] > .9]
test = [r for r in rows if r['date'] >= '2026-11-25' and r['p'] >= .7]
tp=np.array([r['p'] for r in train]); ta=np.array([r['ask'] for r in train]); ty=np.array([r['y'] for r in train])
x=logit(np.clip(tp,.001,.999))-logit(np.clip(ta,.001,.999))
offset=logit(np.clip(ta,.001,.999))
def objective(ab):
    z=offset+ab[0]+ab[1]*x
    return float(np.sum(np.logaddexp(0,z)-ty*z)+5*np.dot(ab,ab))
def gradient(ab):
    error=expit(offset+ab[0]+ab[1]*x)-ty
    return np.array([error.sum(),np.dot(error,x)])+10*ab
fit=minimize(objective,[0.,0.],jac=gradient,method='BFGS',tol=1e-6)
if not fit.success and np.linalg.norm(fit.jac) > 1e-4: raise RuntimeError(str(fit.message))
def predict(p,a):
    p=np.asarray(p); a=np.asarray(a)
    oo=logit(np.clip(a,.001,.999)); xx=logit(np.clip(p,.001,.999))-oo
    return np.where(p>.9,expit(oo+fit.x[0]+fit.x[1]*xx),p)
rng = np.random.default_rng(165)
def ll(p,y):
    p=np.clip(np.asarray(p), .001,.999)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))
def bootstrap(v,ids):
    _, inv = np.unique(np.asarray(ids),return_inverse=True)
    sums = np.bincount(inv,weights=v); counts=np.bincount(inv)
    draws=rng.integers(0,len(sums),size=(5000,len(sums)))
    vals=sums[draws].sum(axis=1)/counts[draws].sum(axis=1)
    return [float(x) for x in np.quantile(vals,[.025,.975])],vals

def summary(rs, intervals=False):
    if not rs: return {'n':0}
    p=np.array([r['p'] for r in rs]); a=np.array([r['ask'] for r in rs]); y=np.array([r['y'] for r in rs]); c=predict(p,a)
    inc=np.array([r['incumbent'] if r['incumbent'] is not None else np.nan for r in rs],dtype=float)
    result={'n':len(rs),'wins':int(y.sum()),'games':len({r['game'] for r in rs}),'dates':len({r['date'] for r in rs}), 'hit':float(y.mean())}
    for name,pred in [('raw',p),('candidate',c),('ask',a),('incumbent',inc)]:
        ok=np.isfinite(pred)
        result[name]={'n':int(ok.sum()),'mean':float(pred[ok].mean()) if ok.any() else None,'brier':float(np.mean((pred[ok]-y[ok])**2)) if ok.any() else None,'logloss':float(ll(pred[ok],y[ok]).mean()) if ok.any() else None,'hit_minus_p':float((y[ok]-pred[ok]).mean()) if ok.any() else None}
    if intervals:
        result['paired']={}
        for name,pred in [('ask',a),('raw',p),('incumbent',inc)]:
            if not np.isfinite(pred).all(): continue
            for metric, d in [('ll',ll(c,y)-ll(pred,y)),('brier',(c-y)**2-(pred-y)**2)]:
                entry={'difference':float(d.mean())}
                for cluster in ['game','date']:
                    ci, vals=bootstrap(d,[r[cluster] for r in rs]); entry[cluster+'_ci']=ci
                    if cluster=='game': entry['centered_two_sided_p']=float(min(1,2*min((1+np.sum(vals-d.mean()<=-abs(d.mean())))/5001,(1+np.sum(vals-d.mean()>=abs(d.mean())))/5001)))
                result['paired'][name+'_'+metric]=entry
        for cluster in ['game','date']:
            result['candidate']['hit_minus_p_'+cluster+'_ci']=bootstrap(y-c,[r[cluster] for r in rs])[0]
    fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
    result['paper']={'cost':float((a+fee).sum()),'net':float((y-a-fee).sum()),'roi':float((y-a-fee).sum()/(a+fee).sum())}
    return result
high=[r for r in test if r['p']>.9]
bands={'70_to_80':[r for r in test if .7<=r['p']<.8], '80_to_90':[r for r in test if .8<=r['p']<=.9], '70_to_90':[r for r in test if .7<=r['p']<=.9], 'above_90':high, 'at_least_70':test}
res={'train':{'n':len(train),'wins':sum(r['y'] for r in train),'dates':len({r['date'] for r in train}),'games':len({r['game'] for r in train})},'fit':{'coefficients':fit.x.tolist(),'success':bool(fit.success),'message':str(fit.message),'objective':float(fit.fun),'gradient_norm':float(np.linalg.norm(fit.jac))}, 'test':{k:summary(v,True) for k,v in bands.items()},'by_sport_market':{},'source_sha256':hashes,'excluded':dict(excluded),'engine_params_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest()}
ps=[res['test']['above_90']['paired'][b+'_ll']['centered_two_sided_p'] for b in ['ask','incumbent']]
order=np.argsort(ps); adjusted=[0.,0.]; q=1.
for rank in [1,0]:
    j=int(order[rank]); q=min(q,ps[j]*2/(rank+1)); adjusted[j]=float(q)
res['tail_ll_bh']={'m':2,'ask':{'p':ps[0],'q':adjusted[0]},'incumbent':{'p':ps[1],'q':adjusted[1]}}
for sport,market in sorted({(r['sport'],r['market']) for r in high}):
    res['by_sport_market'][sport+' / '+market]=summary([r for r in high if r['sport']==sport and r['market']==market])
selected=[r for r in high if predict([r['p']],[r['ask']])[0]>=.75 and predict([r['p']],[r['ask']])[0]-r['ask']>=.07*r['ask']*(1-r['ask'])+.01]
res['selected']=summary(selected,True)
stressed=[dict(r,ask=r['ask']+.01) for r in selected if r['ask']+.01<1]
res['selected_stress']={'excluded_at_or_above_1':len(selected)-len(stressed),'summary':summary(stressed)}
res['selected_by_sport']={s:summary([r for r in selected if r['sport']==s]) for s in sorted({r['sport'] for r in selected})}
res['selected_by_sport_market']={s+' / '+m:summary([r for r in selected if r['sport']==s and r['market']==m]) for s,m in sorted({(r['sport'],r['market']) for r in selected})}
def paper_ci(rs):
    ids=np.array([r['game'] for r in rs]); _,inv=np.unique(ids,return_inverse=True)
    a=np.array([r['ask'] for r in rs]); y=np.array([r['y'] for r in rs]); fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
    costs=np.bincount(inv,weights=a+fee); nets=np.bincount(inv,weights=y-a-fee)
    draws=rng.integers(0,len(costs),size=(5000,len(costs)))
    return [float(x) for x in np.quantile(nets[draws].sum(axis=1)/costs[draws].sum(axis=1),[.025,.975])]
if selected: res['selected']['paper']['game_roi_ci']=paper_ci(selected)
(OUT/'results.json').write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps(res,indent=2,sort_keys=True))
