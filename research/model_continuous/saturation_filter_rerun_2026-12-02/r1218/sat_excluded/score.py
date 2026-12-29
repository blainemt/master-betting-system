#!/usr/bin/env python3
"""R1218: score the preregistered, already-exposed chronological tail shrink."""
import gzip, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path('/workspace/master-betting')
sys.path.insert(0, str(ROOT))
from engine.alt_ladder import cal_prob, load_params
OUT = Path(__file__).resolve().parent
BASE = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days'
params = load_params()
assert params is not None
hashes, rows, excluded = {}, [], Counter()
for day in range(21, 28):
    date = f'2026-11-{day:02}'
    files = list((BASE / date).glob('leg_grades*.json.gz'))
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
        ticker = str(r['ticker']).split('-')
        if len(ticker) < 3: raise ValueError('bad ticker')
        inc = cal_prob(p, ask, r['league'], r['market'], params)
        if p>=.999 or p<=.001:
            globals().setdefault('_SAT',[0])[0]+=1; continue
        rows.append(dict(date=date, game=date+':'+ticker[1], sport=r['league'], market=r['market'], p=p, ask=ask, y=int(r['grade']=='win'), incumbent=inc))
def loss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1-1e-6)
    return -(y*np.log(p)+(1-y)*np.log1p(-p))
train = [r for r in rows if r['date'] <= '2026-11-24' and r['p'] > .9]
assert train
p = np.array([r['p'] for r in train]); a = np.array([r['ask'] for r in train]); y = np.array([r['y'] for r in train])
grid = np.arange(1001)/1000
losses = np.array([loss(a+w*(p-a),y).mean() for w in grid])
w = float(grid[np.where(losses <= losses.min()+1e-14)[0][0]])
caps = np.arange(500,951)/1000
cl = np.array([loss(np.minimum(p,c),y).mean() for c in caps])
cap = float(caps[np.where(cl <= cl.min()+1e-14)[0][-1]])
test = [r for r in rows if r['date'] >= '2026-11-25']
rng = np.random.default_rng(1218)
def boot(d, ids):
    _, inv = np.unique(ids, return_inverse=True)
    sums = np.bincount(inv, weights=d); counts = np.bincount(inv)
    draw = rng.integers(0, len(sums), size=(2000,len(sums)))
    return [float(x) for x in np.quantile(sums[draw].sum(axis=1)/counts[draw].sum(axis=1), [.025,.975])]
def summary(rs, ci=False):
    if not rs: return {'n':0}
    p=np.array([r['p'] for r in rs]); a=np.array([r['ask'] for r in rs]); y=np.array([r['y'] for r in rs])
    cand = np.where(p>.9, a+w*(p-a), p)
    cp = np.where(p>.9, np.minimum(p,cap), p)
    inc = np.array([r['incumbent'] if r['incumbent'] is not None else np.nan for r in rs],dtype=float)
    out={'n':len(rs),'wins':int(y.sum()),'dates':len({r['date'] for r in rs}),'games':len({r['game'] for r in rs}), 'hit':float(y.mean())}
    for name,v in [('raw',p),('candidate',cand),('cap',cp),('ask',a),('incumbent',inc)]:
        ok=np.isfinite(v)
        out[name]={'n':int(ok.sum())}
        if ok.any(): out[name].update(mean_p=float(v[ok].mean()), brier=float(((v[ok]-y[ok])**2).mean()), logloss=float(loss(v[ok],y[ok]).mean()), hit_minus_p=float((y[ok]-v[ok]).mean()))
    fees=np.ceil(100*.07*a*(1-a)-1e-12)/100
    cost=float((a+fees).sum()); net=float((y-a-fees).sum())
    out['paper']={'cost':cost,'net':net,'roi':net/cost}
    if ci:
        out['paired']={}
        for name,v in [('ask',a),('incumbent',inc),('cap',cp),('raw',p)]:
            ok=np.isfinite(v); d=loss(cand[ok],y[ok])-loss(v[ok],y[ok]); sub=[r for r,k in zip(rs,ok) if k]
            if len(d): out['paired'][name]={'n':len(d),'mean_ll_diff':float(d.mean()),'game_ci':boot(d,[r['game'] for r in sub]),'date_ci':boot(d,[r['date'] for r in sub])}
    return out
high=[r for r in test if r['p']>.9]
result={'w':w,'cap':cap,'train':summary(train),'test':summary(high,True), 'bands':{},'sport_market':{}, 'excluded':dict(excluded), 'sources_sha256':hashes,'params_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest(), 'prereg_sha256':hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest()}
for name, fn in [('70_to_80', lambda p:.7<=p<.8),('80_to_90',lambda p:.8<=p<=.9),('90_to_95',lambda p:.9<p<.95),('95_plus',lambda p:p>=.95)]:
    result['bands'][name]=summary([r for r in test if fn(r['p'])], True)
for sport,market in sorted({(r['sport'],r['market']) for r in high}):
    result['sport_market'][sport+' / '+market]=summary([r for r in high if r['sport']==sport and r['market']==market])
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))

import json as _j; _j.dump({'saturated_rows_dropped':globals().get('_SAT',[0])[0]},open(str(__import__('pathlib').Path(__file__).resolve().parent/'sat_dropped.json'),'w'))