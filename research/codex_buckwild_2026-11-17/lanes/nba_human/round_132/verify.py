#!/usr/bin/env python3
"""Independent Newton fit for the six point-gain calculations; not CI verification."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import json,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit
P=Path(__file__).resolve().parent
source=P.parent/'round_131/features.csv.gz'; result=json.loads((P/'results.json').read_text());assert hashlib.sha256(source.read_bytes()).hexdigest()==result['source_sha256']
d=pd.read_csv(source,dtype={'gid':str}); tr=d.season.isin(['2022-23','2023-24']).to_numpy();te=d.season.isin(['2024-25','2025-26']).to_numpy()
fields=['prior_pts','prior_minutes','days','home','margin','concentration','volatility'];a=d[fields].to_numpy(float); z=(a-a[tr].mean(0))/a[tr].std(0);x=np.column_stack([np.ones(len(a)),z])
def fit(u,y):
 b=np.zeros(u.shape[1]); reg=np.r_[0.,np.full(len(b)-1,.01)]
 for i in range(100):
  p=expit(u@b); grad=u.T@(p-y)/len(y)+reg*b
  h=(u.T*(p*(1-p)))@u/len(y)+np.diag(reg)
  step=np.linalg.solve(h,grad);b-=step
  if np.max(np.abs(grad))<1e-10:break
 assert np.max(np.abs(grad))<1e-8
 return b
def ll(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
checks={}
for t in [10,20]:
 y=(d.pts.to_numpy()>=t).astype(int);p=np.clip(expit(x@fit(x[tr],y[tr])),.001,.999)
 for name in ['prior_minutes','days','margin']:
  v=z[:,-1]*z[:,fields.index(name)];r=v-x@np.linalg.lstsq(x[tr],v[tr],rcond=None)[0];xx=np.column_stack([x,(r-r[tr].mean())/r[tr].std()]);q=np.clip(expit(xx@fit(xx[tr],y[tr])),.001,.999)
  gain=float((ll(y[te],p[te])-ll(y[te],q[te])).mean()); original=result['tests'][f'{t}_{name}']['pooled']['gain'];checks[f'{t}_{name}']={'newton_gain':gain,'absolute_difference':abs(gain-original)}
assert max(v['absolute_difference'] for v in checks.values())<1e-8
(P/'verification.json').write_text(json.dumps({'scope':'Independently fit point gains only; no independent source, CIs or bootstrap check','checks':checks},indent=2)+'\n')
print(json.dumps(checks,indent=2))
