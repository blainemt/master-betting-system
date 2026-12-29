#!/usr/bin/env python3
import os
for x in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[x]='1'
from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
from scipy.special import expit
D=Path(__file__).resolve().parent;src=D.parent/'round_126/features.csv.gz';out=json.loads((D/'results.json').read_text())
assert hashlib.sha256(src.read_bytes()).hexdigest()==out['source_sha256']
f=pd.read_csv(src,dtype={'gid':str,'pid':str}); assert set(f.season.unique())<= {'2022-23','2023-24','2024-25','2025-26'}
train=f.season.isin(['2022-23','2023-24']).to_numpy(); appear=f.appear.to_numpy(); cols=out['features']
raw=f[cols].to_numpy();X=np.c_[np.ones(len(f)),(raw-raw[train].mean(axis=0))/raw[train].std(axis=0)]
for typ,beta,y,mask in [('appearance',out['appearance_coefficients'],appear,train)]+[(target+'_'+which,out['coefficients'][target][which],f[target].to_numpy(),train if which=='direct' else (train & (appear==1))) for target in ['y30','y20'] for which in ['direct','conditional']]:
 b=np.array(beta);grad=X[mask].T@(expit(X[mask]@b)-y[mask])/mask.sum();grad[1:]+=.0002*b[1:];assert np.max(np.abs(grad))<1e-6,typ
maxerr=0.
for row in out['comparisons']:
 y=f[row['target']].to_numpy();p=expit(X@np.array(out['coefficients'][row['target']]['conditional']));p=np.clip(p,.001,.999)
 if row['baseline']=='direct':b=np.clip(expit(X@np.array(out['coefficients'][row['target']]['direct'])),.001,.999)
 else:b=np.clip(expit(X@np.array(out['appearance_coefficients']))*expit(X@np.array(out['coefficients'][row['target']]['conditional'])),.001,.999)
 for season,record in row['periods'].items():
  mask=(appear==1)&(f.season.isin(['2024-25','2025-26']).to_numpy() if season=='pooled' else f.season.eq(season).to_numpy())
  assert int(mask.sum())==record['rows'] and f.loc[mask,'gid'].nunique()==record['games'] and f.loc[mask,'date'].nunique()==record['dates']
  def ll(z):return np.mean(-y[mask]*np.log(z[mask])-(1-y[mask])*np.log1p(-z[mask]))
  vals={'observed':y[mask].mean(),'baseline_mean':b[mask].mean(),'conditional_mean':p[mask].mean(),'baseline_ll':ll(b),'conditional_ll':ll(p),'gain':ll(b)-ll(p),'baseline_brier':np.mean((b[mask]-y[mask])**2),'conditional_brier':np.mean((p[mask]-y[mask])**2)}
  for k,v in vals.items():maxerr=max(maxerr,abs(float(v)-record[k]))
assert maxerr<1e-12
result={'checks':'pass','max_absolute_point_metric_difference':maxerr,'scope':'Reconstructs point metrics and fit first-order conditions from saved coefficients; does not independently refit, verify data provenance, bootstrap intervals or randomization.'}
(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
