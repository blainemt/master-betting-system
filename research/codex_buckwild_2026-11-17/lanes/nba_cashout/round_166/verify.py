#!/usr/bin/env python3
import sys, gzip, json, math
from pathlib import Path
from scipy.optimize import minimize_scalar
sys.path.insert(0, '/workspace/master-betting')
from engine.alt_ladder import cal_prob,load_params
base=Path('/workspace/master-betting/data/paper_trial_2026-11-06_to_2026-12-05/days')
out=Path(__file__).resolve().parent
result=json.loads((out/'results.json').read_text())
rows=[]; prm=load_params()
for day in range(6,28):
    date=f'2026-11-{day:02}'
    files=list((base/date).glob('leg_grades*.json.gz'))
    if not files: continue
    assert len(files)==1
    with gzip.open(files[0],'rt') as f: data=json.load(f)
    for r in data:
        if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
        try: p=float(r['model_p']); ask=float(r['ask'])
        except (KeyError,ValueError,TypeError): continue
        if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(ask) and 0<ask<1): continue
        rows.append((date,r['league'],p,ask,float(cal_prob(p,ask,r['league'],r['market'],prm)),int(r['grade']=='win')))
def ll(p,y):
    p=min(.999,max(.001,p)); return -(y*math.log(p)+(1-y)*math.log1p(-p))
sc=[]; maxweight=0.
for day in range(19,28):
    date=f'2026-11-{day:02}'
    for sport, fit in result['fits'][date].items():
        tr=[r for r in rows if r[0]<date and r[1]!=sport and r[2]>.90]
        def obj(w):return sum(ll(r[3]+w*(r[4]-r[3]),r[5]) for r in tr)
        opt=minimize_scalar(obj,bounds=(0,1),method='bounded',options={'xatol':1e-12})
        w=min((0.,1.,float(opt.x)),key=obj) if tr and obj(0)!=obj(1) else 0.
        assert abs(obj(w)-obj(fit['weight']))<1e-8
        maxweight=max(maxweight,abs(w-fit['weight']))
        for r in rows:
            if r[0]==date and r[1]==sport and r[2]>.90:
                q=r[3]+fit['weight']*(r[4]-r[3]); sc.append((r,q))
assert len(sc)==result['high']['n']==731
assert sum(r[5] for r,q in sc)==result['high']['wins']==608
for name,fn in [('candidate',lambda r,q:q),('incumbent',lambda r,q:r[4]),('ask',lambda r,q:r[3]),('raw',lambda r,q:r[2])]:
    score=sum(ll(fn(r,q),r[5]) for r,q in sc)/len(sc)
    brier=sum((fn(r,q)-r[5])**2 for r,q in sc)/len(sc)
    assert abs(score-result['high'][name]['logloss'])<1e-12
    assert abs(brier-result['high'][name]['brier'])<1e-12
for shift in (0,.01):
    cost=sum((a:=min(.99,r[3]+shift))+math.ceil(100*.07*a*(1-a)-1e-12)/100 for r,q in sc)
    assert abs(cost-result['high'][f'paper_{shift}']['cost'])<1e-8
print(json.dumps({'verified_rows':len(sc),'wins':608,'objective_and_scores':'matched','maximum_weight_difference':maxweight}))
