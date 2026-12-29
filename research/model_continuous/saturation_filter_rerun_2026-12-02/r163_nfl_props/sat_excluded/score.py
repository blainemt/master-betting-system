#!/usr/bin/env python3
"""Exposed chronological tail shrink; access only the seven specified days."""
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT=Path('/workspace/master-betting')
sys.path.insert(0, str(ROOT))
from engine.alt_ladder import cal_prob, load_params

HERE = Path(__file__).resolve().parent
BASE = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days'
params = load_params()
assert params is not None
rows, hashes, excluded = [], {}, Counter()
for i in range(21, 28):
    date = f'2026-11-{i:02}'
    files = list((BASE / date).glob('leg_grades*.json.gz'))
    assert len(files) == 1, (date, files)
    path = files[0]
    hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path, 'rt') as f:
        source = json.load(f)
    seen = set()
    for r in source:
        key = (r.get('ticker'), r.get('side'))
        assert key not in seen, (date, key)
        seen.add(key)
        if not str(r.get('market', '')).startswith('PROP:'):
            excluded['non_prop'] += 1
            continue
        if r.get('grade') not in ('win', 'loss'):
            excluded['non_binary'] += 1
            continue
        try:
            p, a = float(r['model_p']), float(r['ask'])
        except (KeyError, TypeError, ValueError):
            excluded['missing_probability'] += 1
            continue
        if not (math.isfinite(p) and 0 <= p <= 1 and math.isfinite(a) and 0 < a < 1):
            excluded['invalid_probability'] += 1
            continue
        ev = r['ticker'].split('-')
        assert len(ev) >= 3
        inc = cal_prob(p, a, r['league'], r['market'], params)
        if p>=.999 or p<=.001:
            globals().setdefault('_SAT',[0])[0]+=1; continue
        rows.append(dict(date=date, game=date + ':' + ev[1], sport=r['league'],
                         market=r['market'], p=p, ask=a, y=int(r['grade'] == 'win'), inc=inc))

def ll(p, y):
    p = np.clip(np.asarray(p), .001, .999)
    return -(y*np.log(p) + (1-y)*np.log1p(-p))

train = [r for r in rows if r['date'] <= '2026-11-24' and r['p'] > .9]
test = [r for r in rows if r['date'] >= '2026-11-25']
assert train and test
p = np.array([r['p'] for r in train]); a = np.array([r['ask'] for r in train]); y = np.array([r['y'] for r in train])
grid = np.arange(-50, 101) / 100
scores = np.array([ll(np.clip(a+w*(p-a), .001, .999), y).mean() for w in grid])
best = np.flatnonzero(np.isclose(scores, scores.min(), rtol=0, atol=1e-14))
w = float(min((grid[i] for i in best), key=lambda x: (abs(x), x)))
for r in rows:
    r['candidate'] = float(np.clip(r['ask'] + w*(r['p']-r['ask']), .001, .999)) if r['p'] > .9 else r['p']

rng = np.random.default_rng(163)
def ci(values, groups):
    _, inv = np.unique(groups, return_inverse=True)
    sums = np.bincount(inv, weights=values); counts = np.bincount(inv)
    idx = rng.integers(0, len(sums), size=(5000, len(sums)))
    return [float(v) for v in np.quantile(sums[idx].sum(axis=1)/counts[idx].sum(axis=1), [.025, .975])]

def dollars(rs, stress=0):
    use = [r for r in rs if r['ask'] + stress < 1]
    cost = sum(r['ask']+stress+math.ceil(100*.07*(r['ask']+stress)*(1-r['ask']-stress)-1e-12)/100 for r in use)
    profit = sum(r['y'] for r in use)-cost
    return dict(n=len(use), excluded=len(rs)-len(use), hits=sum(r['y'] for r in use),
                cost=cost, profit=profit, roi=profit/cost if cost else None)

def summary(rs, intervals=False):
    if not rs:
        return {'n': 0}
    yy=np.array([r['y'] for r in rs]); out=dict(n=len(rs), games=len({r['game'] for r in rs}), dates=len({r['date'] for r in rs}), hits=int(yy.sum()))
    for label, field in [('raw','p'), ('candidate','candidate'), ('ask','ask')]:
        pp=np.array([r[field] for r in rs]); out[label]=dict(mean=float(pp.mean()), brier=float(((pp-yy)**2).mean()), logloss=float(ll(pp,yy).mean()), hit_minus_p=float((yy-pp).mean()))
    common=[r for r in rs if r['inc'] is not None and math.isfinite(r['inc'])]
    out['incumbent_common_n']=len(common)
    if common:
        cy=np.array([r['y'] for r in common]); out['common']={}
        for label, field in [('candidate','candidate'),('incumbent','inc'),('ask','ask'),('raw','p')]:
            pp=np.array([r[field] for r in common]); out['common'][label]=dict(mean=float(pp.mean()),brier=float(((pp-cy)**2).mean()),logloss=float(ll(pp,cy).mean()),hit_minus_p=float((cy-pp).mean()))
    out['dollars']=dollars(rs)
    out['dollars_plus_cent']=dollars(rs,.01)
    if intervals:
        out['intervals']={}
        for baseline, field in [('ask','ask'),('raw','p'),('incumbent','inc')]:
            subset=common if baseline=='incumbent' else rs
            if not subset: continue
            yy=np.array([r['y'] for r in subset]); cp=np.array([r['candidate'] for r in subset]); bp=np.array([r[field] for r in subset])
            for metric, delta in [('logloss',ll(cp,yy)-ll(bp,yy)),('brier',(cp-yy)**2-(bp-yy)**2)]:
                out['intervals'][baseline+'_'+metric]=dict(difference=float(delta.mean()),game=ci(delta,[r['game'] for r in subset]),date=ci(delta,[r['date'] for r in subset]))
        delta=np.array([r['y']-r['candidate'] for r in rs])
        out['intervals']['hit_minus_candidate']=dict(game=ci(delta,[r['game'] for r in rs]),date=ci(delta,[r['date'] for r in rs]))
    return out

high=[r for r in test if r['p']>.9]
policy=[r for r in high if r['candidate']>=.75 and r['candidate']-r['ask'] >= .07*r['ask']*(1-r['ask'])+.01]
bands={'70_80':[r for r in test if .7<=r['p']<.8], '80_90':[r for r in test if .8<=r['p']<=.9], '70_90':[r for r in test if .7<=r['p']<=.9], 'above_90':high}
groups=sorted({(r['sport'],r['market']) for r in high})
out=dict(weight=w, train=summary(train), bands={k:summary(v,k=='above_90') for k,v in bands.items()},
         high_sport_market={f'{s} / {m}':summary([r for r in high if r['sport']==s and r['market']==m]) for s,m in groups},
         policy=summary(policy), policy_sport_market={f'{s} / {m}':summary([r for r in policy if r['sport']==s and r['market']==m]) for s,m in groups},
         excluded=dict(excluded), source_sha256=hashes,
         params_sha256=hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest(),
         prereg_sha256=hashlib.sha256((HERE/'PREREG.md').read_bytes()).hexdigest())
(HERE/'results.json').write_text(json.dumps(out, indent=2, sort_keys=True)+'\n')
print(json.dumps({'weight':w,'train':out['train'],'bands':out['bands'],'policy':out['policy'],'high_sport_market':out['high_sport_market']},indent=2))

import json as _j; _j.dump({'saturated_rows_dropped':globals().get('_SAT',[0])[0]},open(str(__import__('pathlib').Path(__file__).resolve().parent/'sat_dropped.json'),'w'))