#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
from scipy.special import expit
D=Path(__file__).resolve().parent
f=pd.read_csv(D.parent/'round_126/features.csv.gz',dtype={'gid':str,'pid':str});res=json.loads((D/'results.json').read_text())
assert hashlib.sha256((D.parent/'round_126/features.csv.gz').read_bytes()).hexdigest()==res['source_sha256']
cols=res['features'];train=f.season.isin(['2022-23','2023-24']);raw=f[cols].to_numpy();X=np.column_stack((np.ones(len(f)),(raw-raw[train].mean(0))/raw[train].std(0)))
a=f.appear.to_numpy();ba=np.array(res['appearance_coefficients']);pa=expit(X@ba)
def grad(b,mask,y):
 g=X[mask].T@(expit(X[mask]@b)-y[mask])/mask.sum();g[1:]+=.0002*b[1:];return float(np.max(np.abs(g)))
gradients=[grad(ba,train.to_numpy(),a)];checked=0;max_err=0.
for target in ['y30','y20']:
 y=f[target].to_numpy();r=res['endpoints'][target];b=np.array(r['direct_coefficients']);c=np.array(r['conditional_coefficients']);gradients.extend([grad(b,train.to_numpy(),y),grad(c,train.to_numpy()&(a==1),y)])
 p=np.clip(expit(X@b),.001,.999);q=np.clip(pa*expit(X@c),.001,.999)
 for name in ['2024-25','2025-26','pooled']:
  m=f.season.isin(['2024-25','2025-26']).to_numpy() if name=='pooled' else f.season.eq(name).to_numpy();h=r['periods'][name]
  def loss(z):return np.mean(np.log(1/z[m])*y[m]+np.log(1/(1-z[m]))*(1-y[m]))
  vals={'rows':int(m.sum()),'games':int(f.loc[m,'gid'].nunique()),'dates':int(f.loc[m,'date'].nunique()),'appear_rate':a[m].mean(),'observed':y[m].mean(),'direct_mean':p[m].mean(),'product_mean':q[m].mean(),'direct_ll':loss(p),'product_ll':loss(q),'direct_brier':np.mean((y[m]-p[m])**2),'product_brier':np.mean((y[m]-q[m])**2),'gain':loss(p)-loss(q)}
  for k,v in vals.items():
   err=abs(v-h[k]);max_err=max(max_err,err);assert err<1e-12;checked+=1
assert max(gradients)<1e-6
out={'checked_point_estimates':checked,'max_abs_error':max_err,'max_absolute_training_gradient':max(gradients),'scope':'Reconstructs estimates and checks first-order fit conditions on same source and saved coefficients; does not refit or reproduce bootstrap, p values, source provenance, settlement or execution.'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
