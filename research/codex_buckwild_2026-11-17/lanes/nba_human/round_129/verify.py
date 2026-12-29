#!/usr/bin/env python3
"""Independent Newton-score refit of all six pooled effects; no bootstrap."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.special import expit
P=Path(__file__).resolve().parent
d=pd.read_csv(P.parent/'round_127/features.csv.gz',dtype={'gid':str})
assert set(d.season)=={'2022-23','2023-24','2024-25','2025-26'}
t=d.season.isin(['2022-23','2023-24']).to_numpy(); v=~t
Z=d[['prior_pts','prior_minutes','days','home','margin','concentration']].to_numpy(float)
Z=(Z-Z[t].mean(0))/Z[t].std(0);Z=np.column_stack((np.ones(len(d)),Z))
def predict(X,y,a):
 B=X[t]; target=y[t]; b=np.zeros(B.shape[1]); pen=np.diag([0]+[a]*(B.shape[1]-1))
 for j in range(60):
  p=expit(B@b); score=B.T@(p-target)/len(target)+pen@b
  h=(B.T*(p*(1-p)))@B/len(target)+pen
  delta=np.linalg.solve(h,score);b-=delta
  if np.max(np.abs(delta))<1e-11: break
 assert np.max(np.abs(score))<1e-8
 return np.clip(expit(X@b),.001,.999)
def ll(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
record=json.loads((P/'predictive.json').read_text());errors={}
for threshold in [10,20]:
 y=(d.pts.to_numpy()>=threshold).astype(int); base01=predict(Z,y,.01)
 for name in ['volatility','max_win','max_loss']:
  x=d[name].to_numpy(float);beta=np.linalg.lstsq(Z[t],x[t],rcond=None)[0];r=x-Z@beta
  Xr=np.column_stack([Z,(r-r[t].mean())/r[t].std()]);X=np.column_stack([Z,(x-x[t].mean())/x[t].std()])
  for suffix,base,other in [('matched_orthogonal',base01,predict(Xr,y,.01))]:
   key=f'{name}_{threshold}_{suffix}'; gain=float(np.mean(ll(y[v],base[v])-ll(y[v],other[v])))
   errors[key]=abs(gain-record['tests'][key]['pooled']['gain'])
assert max(errors.values())<1e-8
out={'method':'independent Newton score equations; all six point estimates; no bootstrap verification','max_abs_gain_difference':max(errors.values()),'differences':errors,'verified':True}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
