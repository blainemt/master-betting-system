#!/usr/bin/env python3
"""Independent root-based fit and aggregate checks for R1221."""
import gzip, json, math
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
R=Path(__file__).resolve().parents[3]
D=Path(__file__).resolve().parent
out=json.loads((D/'results.json').read_text())
rows=[]
for day in range(6,28):
    date=f'2026-11-{day:02d}'
    files=list((R/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
    if not files: continue
    assert len(files)==1
    with gzip.open(files[0],'rt') as f: records=json.load(f)
    seen=set()
    for r in records:
        key=(r.get('ticker'),r.get('side')); assert key not in seen; seen.add(key)
        if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (KeyError,ValueError,TypeError): continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
        if p>.9: rows.append((date,p,a,int(r['grade']=='win')))
scored=[]
for day in range(19,28):
    date=f'2026-11-{day:02d}'
    tr=[x for x in rows if x[0]<date]; te=[x for x in rows if x[0]==date]
    p=np.array([x[1] for x in tr]); a=np.array([x[2] for x in tr]); y=np.array([x[3] for x in tr]); diff=p-a
    # Use derivative of the clipped likelihood, including its flat boundary.
    def deriv(w):
        q=a+w*diff; z=np.clip(q,.001,.999)
        return float(np.mean(np.where((q>.001)&(q<.999),(z-y)*diff/(z*(1-z)),0.)))
    left,right=deriv(0),deriv(1)
    w=0. if left>=0 else 1. if right<=0 else brentq(deriv,0,1,xtol=1e-13)
    assert abs(w-out['fits'][date]['weight'])<1e-5,(date,w,out['fits'][date]['weight'])
    for _,p,a,y in te: scored.append((a+w*(p-a),a,y))
s=np.array(scored); z=np.clip(s[:,0],.001,.999); a=s[:,1]; y=s[:,2]
ll=np.mean(-y*np.log(z)-(1-y)*np.log1p(-z)); b=np.mean((s[:,0]-y)**2)
cost=np.sum(a+np.ceil(100*.07*a*(1-a)-1e-12)/100)
h=out['bands']['high']; assert len(s)==h['n']==731 and int(y.sum())==h['wins']==608
assert abs(ll-h['shrink']['logloss'])<1e-8 and abs(b-h['shrink']['brier'])<1e-8
assert abs(cost-h['paper']['cost'])<1e-8 and abs(y.sum()-cost-h['paper']['net'])<1e-8
print('PASS: 9 independent derivative-root weights; 731 sides, 608 wins, aggregate log loss, Brier, cost and net')
