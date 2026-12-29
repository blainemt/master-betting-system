#!/usr/bin/env python3
"""Independently solve penalized score equations and reconcile held-date scores."""
from pathlib import Path
import gzip, json
import numpy as np
from scipy.optimize import root
from scipy.special import expit, logit
R=Path(__file__).resolve().parents[3]
B=R/'data/paper_trial_2026-11-06_to_2026-12-05/days'
J=json.loads((Path(__file__).parent/'results.json').read_text())
rows=[]
for day in range(6,28):
    date=f'2026-11-{day:02d}'; fs=list((B/date).glob('leg_grades*.json.gz'))
    if not fs: continue
    assert len(fs)==1
    with gzip.open(fs[0],'rt') as f: source=json.load(f)
    for x in source:
        if not str(x.get('market','')).startswith('PROP:') or x.get('grade') not in ('win','loss'): continue
        try: p=float(x['model_p']); a=float(x['ask'])
        except (KeyError,TypeError,ValueError): continue
        if not (np.isfinite(p) and 0<=p<=1 and np.isfinite(a) and 0<a<1): continue
        rows.append((date,p,a,int(x['grade']=='win')))
out=[]
for day in range(19,28):
    dt=f'2026-11-{day:02d}'; train=[x for x in rows if x[0]<dt and x[1]>.9]; test=[x for x in rows if x[0]==dt and x[1]>.9]
    p=np.array([x[1] for x in train]); a=np.array([x[2] for x in train]); y=np.array([x[3] for x in train])
    l=logit(np.clip(a,.001,.999)); d=logit(np.clip(p,.001,.999))-l
    def grad(ab):
        z=expit(l+ab[0]+ab[1]*d)-y
        return np.array([sum(z)+10*ab[0],np.dot(z,d)+10*ab[1]])
    sol=root(grad,[0.,0.],tol=1e-10); assert sol.success and np.linalg.norm(grad(sol.x))<1e-6
    fit=J['fits'][dt]; assert np.allclose(sol.x,[fit['intercept'],fit['slope']],atol=1e-6)
    for _,p,a,y in test:
        q=expit(logit(np.clip(a,.001,.999))+sol.x[0]+sol.x[1]*(logit(np.clip(p,.001,.999))-logit(np.clip(a,.001,.999))))
        out.append((q,a,y))
q,a,y=np.array(out).T
ll=lambda p: np.mean(-(y*np.log(np.clip(p,.001,.999))+(1-y)*np.log1p(-np.clip(p,.001,.999))))
fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
assert len(y)==J['bands']['high']['n'] and int(sum(y))==J['bands']['high']['wins']
assert abs(ll(q)-J['bands']['high']['shrink']['logloss'])<1e-10
assert abs(ll(a)-J['bands']['high']['ask']['logloss'])<1e-10
assert abs(np.mean((q-y)**2)-J['bands']['high']['shrink']['brier'])<1e-10
assert abs(sum(y-a-fee)-J['bands']['high']['paper']['net'])<1e-8
print('Verified nine independently solved fits; high-band n, hits, losses, Brier and hypothetical net match.')
