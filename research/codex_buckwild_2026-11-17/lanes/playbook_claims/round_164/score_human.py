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

ROOT = Path(__file__).resolve().parents[5]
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
        rows.append({'date': date, 'game': g['game_id'], 'p': p, 'ask': ask,
                     'y': int(r['grade'] == 'win'), 'sign': 1 if r['side'] == 'yes' else -1,
                     'rest': x[0], 'form': x[1]})

train = [r for r in rows if r['date'] <= '2026-11-24']
test = [r for r in rows if r['date'] >= '2026-11-25']
assert train and test and max(r['date'] for r in train) < min(r['date'] for r in test)
assert len({r['y'] for r in train}) == 2
group_n = collections.Counter(r['game'] for r in train)

assert all(len({r[k] for r in train})>1 for k in ('rest','form'))
def fit(joint):
    X=np.array([[r['sign']]+([r['sign']*r['rest'],r['sign']*r['form']] if joint else []) for r in train]); y=np.array([r['y'] for r in train]); w=np.array([1/group_n[r['game']] for r in train]); offset=logit(np.clip([r['p'] for r in train],.001,.999))
    def obj(b):
        z=offset+X@b
        return float(np.sum(w*(np.logaddexp(0,z)-y*z))+.05*(b@b)), X.T@(w*(expit(z)-y))+.1*b
    sol=minimize(obj,np.zeros(X.shape[1]),jac=True,method='BFGS',options={'gtol':1e-9}); grad=float(np.max(np.abs(obj(sol.x)[1]))); assert grad<1e-6
    return sol.x,grad
control,g0=fit(False); coeff,g1=fit(True)
for r in test:
    offset=logit(np.clip(r['p'],.001,.999)); r['control']=float(expit(offset+r['sign']*control[0])); r['joint']=float(expit(offset+r['sign']*(coeff[0]+coeff[1]*r['rest']+coeff[2]*r['form'])))
def ll(p,y):
    p=np.clip(np.asarray(p),.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
def boot(delta,rs):
    _,idx=np.unique([r['game'] for r in rs],return_inverse=True); sums=np.bincount(idx,weights=delta); ns=np.bincount(idx); rng=np.random.default_rng(164); ix=rng.integers(0,len(ns),(5000,len(ns))); z=sums[ix].sum(1)/ns[ix].sum(1)
    return {'ci95':np.quantile(z,[.025,.975]).tolist(),'p_two_sided_sign':float(min(1,2*min(np.mean(z<=0),np.mean(z>=0))))}
def score(rs):
    if not rs:return {'n':0}
    y=np.array([r['y'] for r in rs]); a=np.array([r['ask'] for r in rs]); out={'n':len(rs),'wins':int(y.sum()),'games':len({r['game'] for r in rs}),'dates':len({r['date'] for r in rs}),'models':{}}
    for n in ('p','ask','control','joint'):
        p=np.clip(np.array([r[n] for r in rs]),.001,.999); out['models'][n]={'mean':float(p.mean()),'hit_minus_p':float((y-p).mean()),'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(ll(p,y)))}
    for n in ('control','ask'):
        d=ll([r['joint'] for r in rs],y)-ll([r[n] for r in rs],y);out['joint_minus_'+n]={'mean':float(d.mean()),**boot(d,rs)}
    def paper(prices,yy):
        fee=np.ceil(100*.07*prices*(1-prices)-1e-12)/100; cost=float((prices+fee).sum()); net=float((yy-prices-fee).sum());return {'n':len(prices),'cost':cost,'net':net,'roi':net/cost if cost else None}
    out['paper']=paper(a,y);mask=a+.01<1;out['paper_plus_cent']=paper(a[mask]+.01,y[mask]);return out
res={'source_sha256':hashes,'prereg_sha256':sha(OUT/'PREREG_HUMAN.md'),'excluded':dict(counts),'train':{'n':len(train),'wins':sum(r['y'] for r in train),'games':len(group_n),'dates':len({r['date'] for r in train})},'coefficients':{'control':control.tolist(),'joint':coeff.tolist()},'gradient_max':{'control':g0,'joint':g1},'overall':score(test),'buckets':{n:score([r for r in test if lo<=r['p']<hi]) for n,lo,hi in [('70_80',.7,.8),('80_90',.8,.9),('70_90',.7,.9)]}}
res['primary_m']=1;res['primary_BY_q']=res['overall']['joint_minus_control']['p_two_sided_sign']
(OUT/'human_results.json').write_text(json.dumps(res,indent=2,sort_keys=True,allow_nan=False)+'\n');print(json.dumps(res,indent=2,sort_keys=True,allow_nan=False))
