#!/usr/bin/env python3
"""Expanding-date score on already exposed paper player props, Nov 6-27 only."""
import sys, json, gzip, hashlib, math
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob, load_params
OUT=Path(__file__).resolve().parent
BASE=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
params=load_params()
assert params is not None
rows=[]; hashes={}; missing=[]; excluded=Counter()
for day in range(6,28):
    date=f'2026-11-{day:02d}'
    files=list((BASE/date).glob('leg_grades*.json.gz'))
    if not files:
        missing.append(date)
        if day>=19: raise RuntimeError(f'missing test date {date}')
        continue
    assert len(files)==1, (date,files)
    path=files[0]; hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path,'rt') as f: source=json.load(f)
    seen=set()
    for r in source:
        key=(r.get('ticker'),r.get('side'))
        if key in seen: raise ValueError((date,key))
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:'):
            excluded['non_prop']+=1; continue
        if r.get('grade') not in ('win','loss'):
            excluded['non_binary']+=1; continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (KeyError,ValueError,TypeError): excluded['missing_probability']+=1; continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):
            excluded['invalid_probability']+=1; continue
        ticker=str(r['ticker']).split('-')
        if len(ticker)<3: raise ValueError(r['ticker'])
        inc=cal_prob(p,a,r['league'],r['market'],params)
        if inc is None or not math.isfinite(inc): raise ValueError('incumbent missing')
        rows.append(dict(date=date, game=date+':'+ticker[1],sport=r['league'], market=r['market'],p=p,ask=a,y=int(r['grade']=='win'),inc=float(inc)))

from scipy.optimize import isotonic_regression
R=json.loads((OUT/'results.json').read_text()); pred=[]
for day in range(19,28):
    date=f'2026-11-{day:02d}'
    tr=[r for r in rows if r['date']<date and r['p']>=.7]
    te=[r for r in rows if r['date']==date and r['p']>.9]
    x=np.array([r['p'] for r in tr]); y=np.array([r['y'] for r in tr]); uniq,inv=np.unique(x,return_inverse=True)
    counts=np.bincount(inv); totals=np.bincount(inv,weights=y)
    vals=np.clip(isotonic_regression(totals/counts,weights=counts).x,.001,.999)
    p=np.array([r['p'] for r in te]); iso=np.interp(p,uniq,vals)
    for r,v in zip(te,iso): pred.append((r,float(v)))
    assert abs(float(np.interp(.95,uniq,vals))-R['fits'][date]['map_95'])<1e-10
rs=[r for r,_ in pred]; ys=np.array([r['y'] for r in rs]); x=np.array([v for _,v in pred]); a=np.array([r['ask'] for r in rs]); inc=np.array([r['inc'] for r in rs]); raw=np.array([r['p'] for r in rs]); d=R['bands']['high']
assert len(rs)==d['n'] and int(ys.sum())==d['wins'] and len(set(r['game'] for r in rs))==d['games']
def ll(p):
 p=np.clip(p,.001,.999);return float(np.mean(-ys*np.log(p)-(1-ys)*np.log1p(-p)))
for name,p in [('isotonic',x),('raw',raw),('ask',a),('incumbent',inc)]:
 assert abs(ll(p)-d[name]['logloss'])<1e-12
 assert abs(float(np.mean((p-ys)**2))-d[name]['brier'])<1e-12
fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
assert abs(float(np.sum(ys-a-fee))-d['paper']['net'])<1e-10
assert abs(float(np.sum(a+fee))-d['paper']['cost'])<1e-10
print('PASS: scipy weighted isotonic, daily fits, 731 tail forecasts, scores, game proxy counts, and paper dollars')
