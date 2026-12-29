#!/usr/bin/env python3
"""Exposed paper score; reads only 2026-11-06 through 2026-11-24."""
import gzip
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from engine.alt_ladder import cal_prob, load_params

OUT = Path(__file__).resolve().parent
BASE = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days'
DATES = [f'2026-11-{i:02}' for i in range(6, 25)]
params = load_params()
assert params is not None
rows = []
hashes = {}
excluded = Counter()
for date in DATES:
    files = list((BASE / date).glob('leg_grades*.json.gz'))
    assert len(files) <= 1, (date, files)
    if not files:
        excluded['missing_file_days'] += 1
        continue
    path = files[0]
    hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path, 'rt') as f:
        source = json.load(f)
    seen = set()
    for r in source:
        key = (r.get('ticker'), r.get('side'))
        if key in seen:
            raise ValueError(f'duplicate {date} {key}')
        seen.add(key)
        if not str(r.get('market', '')).startswith('PROP:'):
            excluded['non_prop'] += 1
            continue
        if r.get('grade') not in ('win', 'loss'):
            excluded['non_binary'] += 1
            continue
        try:
            p, ask = float(r['model_p']), float(r['ask'])
        except (TypeError, ValueError, KeyError):
            excluded['missing_probability'] += 1
            continue
        if not (math.isfinite(p) and 0 <= p <= 1 and math.isfinite(ask) and 0 < ask < 1):
            excluded['invalid_probability'] += 1
            continue
        event = str(r['ticker']).split('-')
        if len(event) < 3:
            raise ValueError(f'bad ticker {r["ticker"]}')
        incumbent = cal_prob(p, ask, r['league'], r['market'], params)
        rows.append(dict(date=date, game=date + ':' + event[1], sport=r['league'], market=r['market'],
                         p=p, ask=ask, y=int(r['grade'] == 'win'), incumbent=incumbent))

def loss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1-y) * np.log1p(-p))

train = [r for r in rows if r['date'] <= '2026-11-18' and r['p'] > .9]
assert train
trainp = np.array([r['p'] for r in train])
trainy = np.array([r['y'] for r in train])
grid = np.arange(500, 951) / 1000
values = np.array([loss(np.minimum(trainp, c), trainy).mean() for c in grid])
cap = float(grid[np.where(values <= values.min() + 1e-14)[0][-1]])
test = [r for r in rows if r['date'] >= '2026-11-19']
rng = np.random.default_rng(164)

def bootstrap(diffs, ids):
    unique, inverse = np.unique(np.array(ids), return_inverse=True)
    sums = np.bincount(inverse, weights=diffs)
    counts = np.bincount(inverse)
    draws = rng.integers(0, len(unique), size=(5000, len(unique)))
    result = sums[draws].sum(axis=1) / counts[draws].sum(axis=1)
    return [float(x) for x in np.quantile(result, [.025, .975])]

def summarize(rs, intervals=False):
    if not rs:
        return {'n': 0}
    p = np.array([r['p'] for r in rs]); a = np.array([r['ask'] for r in rs]); y = np.array([r['y'] for r in rs])
    cp = np.where(p > .9, np.minimum(p, cap), p)
    out = {'n':len(rs), 'games':len({r['game'] for r in rs}), 'dates':len({r['date'] for r in rs}),
           'wins':int(y.sum()), 'hit':float(y.mean()), 'mean_raw':float(p.mean()), 'mean_candidate':float(cp.mean()),
           'mean_ask':float(a.mean()), 'hit_minus_candidate':float((y-cp).mean())}
    for label, pred in [('raw',p), ('candidate',cp), ('ask',a)]:
        out[label+'_brier'] = float(np.mean((pred-y)**2))
        out[label+'_logloss'] = float(loss(pred,y).mean())
    inc = [r for r in rs if r['incumbent'] is not None and math.isfinite(r['incumbent'])]
    out['incumbent_n'] = len(inc)
    if inc:
        ii = np.array([r['incumbent'] for r in inc]); yy = np.array([r['y'] for r in inc]); aa=np.array([r['ask'] for r in inc]); pp=np.array([min(r['p'],cap) if r['p']>.9 else r['p'] for r in inc])
        out['incumbent_logloss'] = float(loss(ii,yy).mean())
        out['incumbent_brier'] = float(np.mean((ii-yy)**2))
        out['incumbent_paired_candidate_logloss'] = float(loss(pp,yy).mean())
        out['incumbent_paired_ask_logloss'] = float(loss(aa,yy).mean())
    fees = np.ceil(100 * .07 * a * (1-a) - 1e-12) / 100
    out['hypothetical_net_dollars'] = float((y-a-fees).sum())
    out['hypothetical_cost_dollars'] = float((a+fees).sum())
    out['hypothetical_roi'] = out['hypothetical_net_dollars'] / out['hypothetical_cost_dollars']
    stressed = np.minimum(a + .01, .99)
    stressfees = np.ceil(100 * .07 * stressed * (1-stressed) - 1e-12) / 100
    out['stress_cost_dollars'] = float((stressed + stressfees).sum())
    out['stress_net_dollars'] = float((y-stressed-stressfees).sum())
    out['stress_roi'] = out['stress_net_dollars']/out['stress_cost_dollars']
    if intervals:
        _, group = np.unique([r['game'] for r in rs], return_inverse=True)
        nets = np.bincount(group, weights=y-a-fees)
        costs = np.bincount(group, weights=a+fees)
        dd = rng.integers(0,len(nets),size=(5000,len(nets)))
        out['hypothetical_roi_game_ci'] = [float(v) for v in np.quantile(nets[dd].sum(axis=1)/costs[dd].sum(axis=1),[.025,.975])]
        for baseline, pred in [('raw',p), ('ask',a)]:
            dif = loss(cp,y) - loss(pred,y)
            out['candidate_minus_'+baseline+'_ll'] = float(dif.mean())
            for name in ['game', 'date']:
                out['candidate_minus_'+baseline+'_ll_'+name+'_ci'] = bootstrap(dif,[r[name] for r in rs])
        for name in ['game','date']:
            out['hit_minus_candidate_'+name+'_ci'] = bootstrap(y-cp,[r[name] for r in rs])
        if len(inc) == len(rs):
            diff = loss(cp,y)-loss(np.array([r['incumbent'] for r in rs]),y)
            out['candidate_minus_incumbent_ll'] = float(diff.mean())
            out['candidate_minus_incumbent_ll_game_ci'] = bootstrap(diff,[r['game'] for r in rs])
        dif = loss(cp,y)-loss(a,y)
        _, inv = np.unique([r['game'] for r in rs],return_inverse=True)
        sums=np.bincount(inv,weights=dif); counts=np.bincount(inv)
        draws=rng.integers(0,len(sums),size=(5000,len(sums)))
        boot=sums[draws].sum(axis=1)/counts[draws].sum(axis=1)
        pval=float(np.mean(np.abs(boot - dif.mean()) >= abs(dif.mean())))
        out['candidate_minus_ask_two_sided_bootstrap_p'] = pval
        out['q_bh_m1']=pval; out['q_by_m1']=pval
    return out

high = [r for r in test if r['p'] > .9]
bands = {'70_to_80': [r for r in test if .7 <= r['p'] < .8],
         '80_to_90_inclusive': [r for r in test if .8 <= r['p'] <= .9], 'above_90':high}
result = {'cap':cap, 'train_dates': sorted({r['date'] for r in train}), 'test_dates':sorted({r['date'] for r in test}), 'train':summarize(train), 'test_bands':{k:summarize(v,True) for k,v in bands.items()},
          'high_by_sport_market':{}, 'excluded':dict(excluded), 'sources_sha256':hashes,
          'params_sha256':hashlib.sha256((ROOT/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest()}
for label in ('70_to_80', '80_to_90_inclusive'):
    for key in ('candidate_minus_ask_two_sided_bootstrap_p', 'q_bh_m1', 'q_by_m1'):
        result['test_bands'][label].pop(key, None)
result['high_by_sport'] = {s:summarize([r for r in high if r['sport']==s]) for s in sorted({r['sport'] for r in high})}
for k in sorted({(r['sport'],r['market']) for r in high}):
    result['high_by_sport_market'][' / '.join(k)] = summarize([r for r in high if (r['sport'],r['market'])==k])
(OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))
