#!/usr/bin/env python3
import os
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[v]='1'
from pathlib import Path
import json,hashlib
import pandas as pd
import numpy as np
from scipy.special import expit
D=Path(__file__).resolve().parent
r=json.loads((D/'results.json').read_text());p=D.parent/'round_126/features.csv.gz'
assert hashlib.sha256(p.read_bytes()).hexdigest()==r['source_sha256']
f=pd.read_csv(p,dtype={'gid':str,'pid':str})
cols=['meanminutes','meanpoints','lastminutes','lastpoints','recent30','recent20','recentappearance','concentration','shock']
a=f[cols].to_numpy();z=np.column_stack([np.ones(len(a)),a]);v=a[:,-1]*a[:,0]-z@np.array(r['residualization_coefficients']);a=np.column_stack([a,v]);mu=np.array(r['training_means']);sd=np.array(r['training_sd']);mask=sd>1e-12
x=np.column_stack([np.ones(len(a)),(a[:,mask]-mu[mask])/sd[mask]])
app=f.appear.to_numpy()==1;train=f.season.isin(['2022-23','2023-24']).to_numpy()&app
orth=float(np.max(np.abs(z[train].T@v[train]))/train.sum());assert orth<1e-10
checks=[]
for c in r['comparisons']:
 y=f[c['target']].to_numpy();bb=np.array(c['baseline_coefficients']);bc=np.array(c['challenger_coefficients'])
 for mat,b in ((x[:,:-1],bb),(x,bc)):
  grad=mat[train].T@(expit(mat[train]@b)-y[train])/train.sum();grad[1:]+=.0002*b[1:];assert abs(grad).max()<1e-6
 for name,m in [(s,(f.season.to_numpy()==s)&app) for s in ('2024-25','2025-26')]+[('pooled',f.season.isin(['2024-25','2025-26']).to_numpy()&app)]:
  pb=np.clip(expit(x[:,:-1][m]@bb),.001,.999);pc=np.clip(expit(x[m]@bc),.001,.999);yy=y[m]
  loss=lambda q: -(yy*np.log(q)+(1-yy)*np.log1p(-q))
  g=float(np.mean(loss(pb)-loss(pc)));assert abs(g-c['periods'][name]['gain'])<1e-12
  checks.append({'target':c['target'],'period':name,'n':int(m.sum()),'gain':g})
(D/'verification.json').write_text(json.dumps({'source_hash_verified':True,'max_residual_orthogonality':orth,'gradients_verified':True,'point_gains_verified':checks,'scope':'Does not independently refit models or verify bootstrap intervals, source provenance or contract prices.'},indent=2)+'\n')
