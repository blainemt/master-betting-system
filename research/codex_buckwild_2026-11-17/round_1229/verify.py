#!/usr/bin/env python3
"""Independent reconciliation of the zero-weight result on the allowed archive."""
import gzip, json, math, sys, hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root))
from engine.alt_ladder import cal_prob, load_params, PARAMS
p=load_params(); rows=[]
for day in range(6,28):
    date=f'2026-11-{day:02d}'
    fs=list((root/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
    if not fs: continue
    assert len(fs)==1
    with gzip.open(fs[0],'rt') as f: rs=json.load(f)
    for r in rs:
        if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
        try: raw=float(r['model_p']); ask=float(r['ask'])
        except (KeyError,ValueError,TypeError): continue
        if not(math.isfinite(raw) and 0<=raw<=1 and math.isfinite(ask) and 0<ask<1): continue
        inc=float(cal_prob(raw,ask,r['league'],r['market'],p)); y=int(r['grade']=='win')
        rows.append((date,raw,ask,inc,y))
x=json.loads((Path(__file__).parent/'results.json').read_text())
derivatives={}
for day in range(19,28):
    date=f'2026-11-{day:02d}'
    tr=[r for r in rows if r[0]<date and r[1]>.9]
    # Right derivative at w=0: nonnegative proves the convex loss is minimized there.
    derivatives[date]=sum((i-a)*(a-y)/(a*(1-a)) for _,_,a,i,y in tr)
    assert derivatives[date]>=-1e-8 and x['fits'][date]['weight']==0
te=[r for r in rows if '2026-11-19'<=r[0]<='2026-11-27' and r[1]>.9]
assert len(te)==731 and sum(r[4] for r in te)==608
def ll(p,y):
    p=max(.001,min(.999,p)); return -y*math.log(p)-(1-y)*math.log1p(-p)
for name,col in [('raw',1),('ask',2),('incumbent',3)]:
    L=sum(ll(r[col],r[4]) for r in te)/len(te)
    B=sum((r[col]-r[4])**2 for r in te)/len(te)
    assert abs(L-x['high'][name]['logloss'])<1e-12 and abs(B-x['high'][name]['brier'])<1e-12
cost=sum(a+math.ceil(100*.07*a*(1-a)-1e-12)/100 for _,_,a,_,_ in te)
assert abs(cost-x['high']['paper_0']['cost'])<1e-8
assert x['high']['candidate']==x['high']['ask']
result={'n':len(te),'wins':sum(r[4] for r in te),'zero_weight_derivatives':derivatives,'engine_sha256':hashlib.sha256((root/'engine/alt_ladder.py').read_bytes()).hexdigest(),'params_sha256':hashlib.sha256(PARAMS.read_bytes()).hexdigest(),'independently_reconciled':['boundary optimality','high-band logloss','high-band Brier','hypothetical cost','candidate equals ask'],'limitations':'Does not verify quote custody, game identity, settlement or executable fills.'}
(Path(__file__).parent/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
