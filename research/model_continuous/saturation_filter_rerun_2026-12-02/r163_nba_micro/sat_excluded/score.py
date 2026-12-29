#!/usr/bin/env python3
"""Score preregistered exposed NFL totals using bounded local sources."""
import collections
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

ROOT=Path('/workspace/master-betting')
OUT = Path(__file__).resolve().parent
BASE = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days'
GAMES = ROOT / 'data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
kal = lambda x: {'LA': 'LAR', 'JAX': 'JAC'}.get(x, x)
with GAMES.open() as f:
    games = [r for r in csv.DictReader(f) if r['season'] == '2026'
             and r['game_type'] == 'REG' and r['gameday'] <= '2026-11-27']
index = collections.defaultdict(list)
for g in games:
    index[(g['gameday'], kal(g['away_team']) + kal(g['home_team']))].append(g)

def features(g):
    histories = []
    for team in (g['away_team'], g['home_team']):
        prior = sorted((h for h in games if h['gameday'] < g['gameday']
                        and team in (h['away_team'], h['home_team'])),
                       key=lambda h: h['gameday'])[-3:]
        if len(prior) != 3:
            return None
        for h in prior:
            try:
                own = float(h['away_score'] if h['away_team'] == team else h['home_score'])
                opp = float(h['home_score'] if h['away_team'] == team else h['away_score'])
            except ValueError:
                return None
            histories.append(float(own > opp) + .5 * float(own == opp))
    try:
        rest = (float(g['home_rest']) + float(g['away_rest']) - 14) / 7
    except ValueError:
        return None
    return rest, sum(histories) / 6 - .5

rows, hashes = [], {str(GAMES.relative_to(ROOT)): sha(GAMES)}
counts = collections.Counter()
for day in range(21, 28):
    date = f'2026-11-{day:02d}'
    files = list((BASE / date).glob('leg_grades*.json.gz'))
    assert len(files) == 1, (date, files)
    path = files[0]
    hashes[str(path.relative_to(ROOT))] = sha(path)
    with gzip.open(path, 'rt') as f:
        source = json.load(f)
    seen = set()
    for r in source:
        if r.get('league') != 'nfl' or r.get('market') != 'TOTAL':
            continue
        key = (r.get('ticker'), r.get('side'))
        if key in seen:
            raise ValueError(f'duplicate {date} {key}')
        seen.add(key)
        if r.get('side') not in ('yes', 'no') or r.get('grade') not in ('win', 'loss'):
            counts['nonbinary'] += 1
            continue
        try:
            p, ask = float(r['model_p']), float(r['ask'])
            assert math.isfinite(p) and 0 <= p <= 1 and math.isfinite(ask) and 0 < ask < 1
        except (ValueError, TypeError, KeyError, AssertionError):
            counts['invalid_probability'] += 1
            continue
        match = re.fullmatch(r'KXNFLTOTAL-(\d{2}[A-Z]{3}\d{2})([A-Z]+)-.+', str(r['ticker']))
        if not match:
            counts['bad_ticker'] += 1
            continue
        event_date = dt.datetime.strptime(match[1], '%y%b%d').date().isoformat()
        found = index.get((event_date, match[2]), [])
        if event_date != date or len(found) != 1:
            counts['date_or_identity'] += 1
            continue
        g = found[0]
        x = features(g)
        if x is None:
            counts['missing_features'] += 1
            continue
        if p>=.999 or p<=.001:
            globals().setdefault('_SAT',[0])[0]+=1; continue
        rows.append({'date': date, 'game': g['game_id'], 'p': p, 'ask': ask,
                     'y': int(r['grade'] == 'win'), 'sign': 1 if r['side'] == 'yes' else -1,
                     'rest': x[0], 'form': x[1]})

train = [r for r in rows if r['date'] <= '2026-11-24']
test = [r for r in rows if r['date'] >= '2026-11-25']
assert train and test and max(r['date'] for r in train) < min(r['date'] for r in test)
assert len({r['y'] for r in train}) == 2
group_n = collections.Counter(r['game'] for r in train)

def fit(name):
    if name != 'intercept' and len({r[name] for r in train}) < 2:
        return None
    X = np.array([[r['sign']] + ([] if name == 'intercept' else [r['sign'] * r[name]]) for r in train])
    weights = np.array([1 / group_n[r['game']] for r in train])
    y = np.array([r['y'] for r in train])
    offset = logit(np.clip([r['p'] for r in train], .001, .999))
    def objective(b):
        z = offset + X @ b
        return float(np.sum(weights * (np.logaddexp(0, z) - y * z)) + .05 * (b @ b)), X.T @ (weights * (expit(z)-y)) + .1*b
    result = minimize(objective, np.zeros(X.shape[1]), jac=True, method='BFGS', options={'gtol':1e-9})
    assert np.max(np.abs(objective(result.x)[1])) < 1e-6
    return result.x

fits = {name: fit(name) for name in ('intercept', 'rest', 'form')}
for r in test:
    for name, b in fits.items():
        if b is not None:
            r[name] = float(expit(logit(np.clip(r['p'], .001, .999)) + r['sign'] * (b[0] + (b[1] * r[name] if name != 'intercept' else 0))))

def ll(p, y):
    p = np.clip(np.asarray(p), .001, .999)
    return -y*np.log(p)-(1-y)*np.log1p(-p)

def boot(values, rs):
    ids, inv = np.unique([r['game'] for r in rs], return_inverse=True)
    if len(ids) < 2:
        return None
    sums, ns = np.bincount(inv, weights=values), np.bincount(inv)
    rng = np.random.default_rng(163)
    ix = rng.integers(0, len(ids), size=(5000, len(ids)))
    draws = sums[ix].sum(axis=1) / ns[ix].sum(axis=1)
    return {'ci95': np.quantile(draws, [.025,.975]).tolist(),
            'p_two_sided_sign': float(min(1, 2*min(np.mean(draws<=0), np.mean(draws>=0))))}

def score(rs, comparisons=False):
    if not rs: return {'n':0}
    y = np.array([r['y'] for r in rs]); a = np.array([r['ask'] for r in rs])
    out = {'n':len(rs), 'games':len({r['game'] for r in rs}), 'dates':len({r['date'] for r in rs}),
           'wins':int(y.sum()), 'hit':float(y.mean()), 'models':{}}
    names = {'raw':'p', 'ask':'ask', **{n:n for n,b in fits.items() if b is not None}}
    for name, key in names.items():
        p = np.clip(np.array([r[key] for r in rs]),.001,.999)
        out['models'][name] = {'mean_p':float(p.mean()), 'hit_minus_p':float(np.mean(y-p)),
                                'brier':float(np.mean((p-y)**2)), 'logloss':float(np.mean(ll(p,y)))}
        if comparisons and name in ('rest','form'):
            out['models'][name]['paired'] = {}
            for bn in ('intercept','ask'):
                delta=ll(p,y)-ll(np.array([r[names[bn]] for r in rs]),y)
                out['models'][name]['paired'][bn] = {'mean_ll_difference':float(delta.mean()), **(boot(delta,rs) or {})}
    def pnl(a,y):
        fees=np.ceil(100*.07*a*(1-a)-1e-12)/100
        cost=a+fees
        return {'n':len(a),'cost':float(cost.sum()),'net':float((y-cost).sum()),'roi':float((y-cost).sum()/cost.sum()) if len(a) else None}
    out['paper'] = pnl(a,y)
    eligible = a+.01 < 1
    out['paper_plus_cent'] = pnl(a[eligible]+.01,y[eligible])
    return out

overall = score(test, True)
pvals = sorted((overall['models'][n]['paired']['intercept']['p_two_sided_sign'], n)
               for n in ('rest','form') if n in overall['models'])
q = 1.
for i in range(len(pvals)-1,-1,-1):
    p, n = pvals[i]; q = min(q, p*len(pvals)/(i+1)); overall['models'][n]['paired']['intercept']['bh_q'] = q
out = {'source_sha256':hashes, 'prereg_sha256':sha(OUT/'PREREG.md'), 'excluded':dict(counts),
       'train':{'n':len(train),'games':len(group_n),'dates':sorted({r['date'] for r in train}),
                'wins':sum(r['y'] for r in train),'feature_ranges':{n:[min(r[n] for r in train),max(r[n] for r in train)] for n in ('rest','form')}},
       'coefficients':{n:None if b is None else b.tolist() for n,b in fits.items()}, 'test':overall,
       'buckets':{name:score([r for r in test if lo <= r['p'] < hi]) for name,lo,hi in [('70_to_80',.7,.8),('80_to_90',.8,.9),('70_to_90',.7,.9)]}}
(OUT/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False))

import json as _j; _j.dump({'saturated_rows_dropped':globals().get('_SAT',[0])[0]},open(str(__import__('pathlib').Path(__file__).resolve().parent/'sat_dropped.json'),'w'))