#!/usr/bin/env python3
import hashlib,json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,logit

D=Path(__file__).resolve().parent
source=D.parent/'round_188/cohort.json'
blob=source.read_bytes(); src=json.loads(blob)
cohort={}
for split, rows in src.items():
    cohort[split]=[]
    for row in rows:
        r=dict(row)
        if r['h']:
            d=r['box_features']; H=float(d['home']['share']); A=float(d['away']['share'])
            assert 0<=H<=1 and 0<=A<=1 and abs(r['q']-(H-A))<1e-12
            r['z']=H*A
        else:
            assert r['q']==0 and r['box_features'] is None
            r['z']=0.
        cohort[split].append(r)

def X(rows,candidate):
    return np.array([[1.,r['h'],r['q']]+([r['z']] if candidate else []) for r in rows])
def fit(rows,candidate):
    x=X(rows,candidate); y=np.array([r['y'] for r in rows]); offset=logit([r['mid'] for r in rows])
    def f(b):return float(np.logaddexp(0,offset+x@b).sum()-y@(offset+x@b)+0.5*b@b)
    def jac(b):return x.T@(expit(offset+x@b)-y)+b
    opt=minimize(f,np.zeros(x.shape[1]),jac=jac,method='BFGS',tol=1e-10)
    g=float(np.linalg.norm(jac(opt.x)))
    if g>=1e-6:raise RuntimeError(f'gradient {g}')
    return opt.x,g

def loss(p,y):
    pp=np.clip(p,.001,.999)
    return (p-y)**2, -y*np.log(pp)-(1-y)*np.log1p(-pp)

result={'source_sha256':hashlib.sha256(blob).hexdigest(),'splits':{}}
for split,rows in cohort.items():
    vals=[r['z'] for r in rows if r['h']]
    result['splits'][split]={'n':len(rows),'games':len(set(r['game_id'] for r in rows)),'dates':sorted(set(r['date'] for r in rows)),'hits':sum(r['y'] for r in rows),'meeting':len(vals),'median_z_meeting':float(np.median(vals)) if vals else None}
train,test=cohort['train'],cohort['test']; zv=[r['z'] for r in train if r['h']]
if len(train)>=30 and len(test)>=20 and 0<sum(r['y'] for r in train)<len(train) and 0<sum(r['h'] for r in train)<len(train) and len(set(zv))>1:
    b0,g0=fit(train,False);b1,g1=fit(train,True)
    result['fit']={'comparator':b0.tolist(),'candidate':b1.tolist(),'comparator_gradient_norm':g0,'candidate_gradient_norm':g1}
    y=np.array([r['y'] for r in test]);off=logit([r['mid'] for r in test])
    ps={'comparator':expit(off+X(test,False)@b0),'candidate':expit(off+X(test,True)@b1),'mid':np.array([r['mid'] for r in test]),'ask':np.array([r['ask'] for r in test])}
    scores={name:loss(p,y) for name,p in ps.items()}
    result['metrics']={name:{'mean_p':float(p.mean()),'brier':float(scores[name][0].mean()),'logloss':float(scores[name][1].mean())} for name,p in ps.items()}
    for r,p0,p1 in zip(test,ps['comparator'],ps['candidate']):r['comparator_189']=float(p0);r['candidate_189']=float(p1)
    result['candidate_minus']={}
    for name in ('comparator','ask'):
        db=scores['candidate'][0]-scores[name][0];dl=scores['candidate'][1]-scores[name][1]
        diff={'brier':float(db.mean()),'logloss':float(dl.mean())};dates=result['splits']['test']['dates']
        if len(dates)>=10:
            groups=[np.array([i for i,r in enumerate(test) if r['date']==d]) for d in dates]; rng=np.random.default_rng(189);draw=[]
            for _ in range(10000):
                ix=np.concatenate([groups[i] for i in rng.integers(0,len(groups),len(groups))]);draw.append([db[ix].mean(),dl[ix].mean()])
            q=np.quantile(draw,[.025,.975],axis=0);diff.update(brier_ci95=q[:,0].tolist(),logloss_ci95=q[:,1].tolist())
        result['candidate_minus'][name]=diff
else:result['fit']='insufficient eligible data'
(D/'cohort.json').write_text(json.dumps(cohort,separators=(',',':'))+'\n')
(D/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2))
