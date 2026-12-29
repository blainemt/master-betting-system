#!/usr/bin/env python3
"""Independent arithmetic reconciliation; reads only the registered grade dates."""
import gzip, json, math
from pathlib import Path
P=Path(__file__).resolve().parent
R=json.loads((P/'results.json').read_text())
base=Path('data/paper_trial_2026-11-06_to_2026-12-05/days')
train=[]; test=[]
for d in range(6,25):
    date=f'2026-11-{d:02}'
    paths=list((base/date).glob('leg_grades*.json.gz'))
    if not paths: continue
    assert len(paths)==1
    with gzip.open(paths[0], 'rt') as f: data=json.load(f)
    seen=set()
    for row in data:
        key=(row.get('ticker'),row.get('side')); assert key not in seen; seen.add(key)
        if not str(row.get('market','')).startswith('PROP:') or row.get('grade') not in ('win','loss'): continue
        try: p=float(row['model_p']); a=float(row['ask'])
        except (KeyError,TypeError,ValueError): continue
        if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
        if p>.9: (train if d<=18 else test).append((p,a,int(row['grade']=='win')))
assert len(train)==R['train']['n'] and len(test)==R['test_bands']['above_90']['n']
assert sum(y for p,a,y in train)==R['train']['wins']
# Because every training p exceeds .90, the optimal .001 grid cap below .90 is the grid point nearest the training Bernoulli mean in log loss; compare the entire registered grid independently.
def ll(p,y):
    p=max(1e-6,min(1-1e-6,p))
    return -math.log(p if y else 1-p)
def fit(c): return sum(ll(min(p,c),y) for p,a,y in train)/len(train)
vals=[(fit(k/1000),k/1000) for k in range(500,951)]
minval=min(x[0] for x in vals)
cap=max(c for x,c in vals if x<=minval+1e-14)
assert cap==R['cap']
t=R['test_bands']['above_90']; n=len(test)
assert sum(y for p,a,y in test)==t['wins']
for name,fn in [('raw',lambda p,a:p),('candidate',lambda p,a:min(p,cap)),('ask',lambda p,a:a)]:
    b=sum((fn(p,a)-y)**2 for p,a,y in test)/n
    l=sum(ll(fn(p,a),y) for p,a,y in test)/n
    assert abs(b-t[name+'_brier'])<1e-12 and abs(l-t[name+'_logloss'])<1e-12
for prefix,stress in [('hypothetical',False),('stress',True)]:
    cost=sum((q:=min(a+.01,.99) if stress else a)+math.ceil(100*.07*q*(1-q)-1e-12)/100 for p,a,y in test)
    assert abs(cost-t[prefix+'_cost_dollars'])<1e-9
    assert abs(sum(y for p,a,y in test)-cost-t[prefix+'_net_dollars'])<1e-9
print('PASS: cap grid, sample counts, Brier, log loss, cost and stress independently reconciled')
