#!/usr/bin/env python3
"""Independent standard-library check of train caps, scores, and paper economics."""
import gzip,json,math
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[5]; out=Path(__file__).resolve().parent
r=json.loads((out/'results.json').read_text()); tr=[]; te=[]
for d in range(21,28):
    with gzip.open(next((root/f'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-{d:02}').glob('leg_grades*.json.gz')),'rt') as f: data=json.load(f)
    for x in data:
        if not str(x.get('market','')).startswith('PROP:') or x.get('grade') not in ('win','loss'):continue
        try:p=float(x['model_p']); a=float(x['ask'])
        except (ValueError,TypeError,KeyError):continue
        if not (math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):continue
        row=(p,a,int(x['grade']=='win'),x['league'])
        (tr if d<=24 else te).append(row)
train=[x for x in tr if x[0]>.9]; mu=sum(x[2] for x in train)/len(train)
caps={s:(sum(x[2] for x in train if x[3]==s)+40*mu)/(sum(x[3]==s for x in train)+40) for s in set(x[3] for x in train)}
for s,c in caps.items(): assert abs(c-r['training']['sports'][s]['cap'])<1e-12
high=[x for x in te if x[0]>.9]; assert len(high)==r['bands']['high']['n'] and sum(x[2] for x in high)==r['bands']['high']['wins']
for k in ('p','candidate','ask'):
    vs=[x[0] if k=='p' else min(x[0],caps.get(x[3],mu)) if k=='candidate' else x[1] for x in high]
    brier=sum((v-x[2])**2 for v,x in zip(vs,high))/len(high)
    ll=sum(-x[2]*math.log(max(1e-6,min(1-1e-6,v)))-(1-x[2])*math.log1p(-max(1e-6,min(1-1e-6,v))) for v,x in zip(vs,high))/len(high)
    assert abs(brier-r['bands']['high'][k]['brier'])<1e-12 and abs(ll-r['bands']['high'][k]['logloss'])<1e-12
sel=[x for x in high if min(x[0],caps.get(x[3],mu))>x[1]+math.ceil(100*.07*x[1]*(1-x[1])-1e-12)/100]
for stress,key in [(0,'selected'),(.01,'selected_stress')]:
    cost=sum(min(a+stress,.99)+math.ceil(100*.07*min(a+stress,.99)*(1-min(a+stress,.99))-1e-12)/100 for p,a,y,s in sel)
    assert len(sel)==r[key]['n'] and sum(x[2] for x in sel)==r[key]['wins'] and abs(cost-r[key]['cost'])<1e-10
assert sum(x[2] for x in te if .7<=x[0]<=.9)==r['bands']['70_90']['wins']
print('PASS: training caps, high-band counts, Brier, log loss, selection, fees, and middle-band wins')
