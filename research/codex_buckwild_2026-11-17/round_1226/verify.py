#!/usr/bin/env python3
"""Independent reconstruction via score-equation root solves."""
import gzip,json,math
from pathlib import Path
import numpy as np
from scipy.optimize import root
from scipy.special import expit,logit
rootdir=Path(__file__).resolve().parents[3]
out=Path(__file__).resolve().parent
base=rootdir/'data/paper_trial_2026-11-06_to_2026-12-05/days'
expected=json.loads((out/'results.json').read_text())
rows=[]
for d in range(6,28):
    date=f'2026-11-{d:02d}'
    files=list((base/date).glob('leg_grades*.json.gz'))
    if not files:
        assert d<19
        continue
    assert len(files)==1
    with gzip.open(files[0],'rt') as f: data=json.load(f)
    seen=set()
    for r in data:
        key=r.get('ticker'),r.get('side')
        assert key not in seen
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'):continue
        try:p,a=float(r['model_p']),float(r['ask'])
        except (KeyError,ValueError,TypeError):continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):continue
        rows.append((date,str(r['league']).upper(),p,a,int(r['grade']=='win'),str(r['ticker']).split('-')[1]))
sports=['NBA','NFL','NHL']; test=[]; maxerr=0.
for d in range(19,28):
    date=f'2026-11-{d:02d}'
    tr=[r for r in rows if r[0]<date and r[2]>.9]
    a=np.array([r[3] for r in tr]); p=np.array([r[2] for r in tr]); y=np.array([r[4] for r in tr])
    la=logit(np.clip(a,.001,.999)); x=logit(np.clip(p,.001,.999))-la
    X=np.array([[1,x[i]]+[int(r[1]==s) for s in sports] for i,r in enumerate(tr)])
    _, group, counts=np.unique([r[0]+':'+r[5] for r in tr],return_inverse=True,return_counts=True)
    weights=len(tr)/(len(counts)*counts[group])
    pen=np.array([5,5,20,20,20])
    def fun(b):return X.T@(weights*(expit(la+X@b)-y))+2*pen*b
    def jac(b):
        z=expit(la+X@b)
        return X.T@((weights*z*(1-z))[:,None]*X)+np.diag(2*pen)
    sol=root(fun,np.zeros(5),jac=jac,tol=1e-11)
    assert np.linalg.norm(fun(sol.x))<1e-6
    maxerr=max(maxerr,float(np.max(abs(sol.x-np.array(expected['fits'][date]['candidate_coefficients'])))))
    for r in rows:
        if r[0]!=date or r[2]<=.9:continue
        l=logit(np.clip(r[3],.001,.999)); xx=logit(np.clip(r[2],.001,.999))-l
        q=float(expit(l+sol.x[0]+sol.x[1]*xx+sol.x[2+sports.index(r[1])]))
        test.append((r,q))
y=np.array([r[4] for r,q in test]); q=np.array([q for r,q in test]); a=np.array([r[3] for r,q in test])
loss=lambda p:np.mean(-y*np.log(np.clip(p,.001,.999))-(1-y)*np.log1p(-np.clip(p,.001,.999)))
fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
v={'n':len(test),'wins':int(sum(y)),'event_day_proxies':len(set(r[0]+':'+r[5] for r,q in test)),'candidate_brier':float(np.mean((q-y)**2)),'candidate_logloss':float(loss(q)),'ask_logloss':float(loss(a)),'paper_net':float(sum(y-a-fee)),'max_coefficient_error':maxerr}
e=expected['bands']['high']
assert v['n']==e['n'] and v['wins']==e['wins'] and v['event_day_proxies']==e['games']
assert abs(v['candidate_brier']-e['shrink']['brier'])<1e-10
assert abs(v['candidate_logloss']-e['shrink']['logloss'])<1e-10
assert abs(v['ask_logloss']-e['ask']['logloss'])<1e-10
assert abs(v['paper_net']-e['paper']['net'])<1e-9 and maxerr<1e-6
(out/'verification.json').write_text(json.dumps(v,indent=2)+'\n')
print(json.dumps(v,indent=2))
