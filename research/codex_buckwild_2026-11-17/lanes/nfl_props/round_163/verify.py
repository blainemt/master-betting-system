#!/usr/bin/env python3
"""Independent aggregate, train-grid and policy arithmetic checks."""
import gzip
import json
import math
from pathlib import Path

root = Path(__file__).resolve().parents[5]
here = Path(__file__).resolve().parent
result = json.loads((here / 'results.json').read_text())
train, test = [], []
for day in range(21,28):
    date = f'2026-11-{day:02}'
    paths = list((root/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
    assert len(paths)==1
    with gzip.open(paths[0], 'rt') as f:
        src=json.load(f)
    for r in src:
        if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'):
            continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (ValueError,TypeError,KeyError): continue
        if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
        if p<=.9: continue
        (train if day<=24 else test).append((p,a,int(r['grade']=='win')))

def prob(p,a,w): return max(.001,min(.999,a+w*(p-a)))
def loss(q,y): return -math.log(q if y else 1-q)
fits=[]
for k in range(-50,101):
    w=k/100
    fits.append((sum(loss(prob(p,a,w),y) for p,a,y in train),abs(w),w))
w=min(fits)[2]
assert w==result['weight']
assert len(train)==result['train']['n'] and len(test)==result['bands']['above_90']['n']
high=result['bands']['above_90']
assert sum(y for _,_,y in test)==high['hits']
assert abs(sum(loss(prob(p,a,w),y) for p,a,y in test)/len(test)-high['candidate']['logloss'])<1e-12
assert abs(sum((prob(p,a,w)-y)**2 for p,a,y in test)/len(test)-high['candidate']['brier'])<1e-12
selected=[(p,a,y) for p,a,y in test if prob(p,a,w)>=.75 and prob(p,a,w)-a>=.07*a*(1-a)+.01]
assert len(selected)==result['policy']['n'] and sum(x[2] for x in selected)==result['policy']['hits']
for delta,key in [(0,'dollars'),(.01,'dollars_plus_cent')]:
    cost=sum(a+delta+math.ceil(100*.07*(a+delta)*(1-a-delta)-1e-12)/100 for _,a,_ in selected if a+delta<1)
    assert abs(cost-result['policy'][key]['cost'])<1e-9
print('PASS: train grid, high-band counts and scores, policy selection and fee costs')
