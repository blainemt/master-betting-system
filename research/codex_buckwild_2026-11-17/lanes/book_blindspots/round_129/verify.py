#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'; os.environ['MKL_NUM_THREADS']='1'
from pathlib import Path
import json,hashlib
import numpy as np
import pandas as pd
from scipy.special import expit
D=Path(__file__).resolve().parent; r=json.loads((D/'results.json').read_text()); src=D.parent/'round_126/features.csv.gz'; assert hashlib.sha256(src.read_bytes()).hexdigest()==r['source_sha256']
f=pd.read_csv(src,dtype={'gid':str,'pid':str}); features=r['features']; tr=f.season.isin(['2022-23','2023-24']).to_numpy(); a=f.appear.to_numpy(); raw=f[features].to_numpy(); X=np.column_stack((np.ones(len(f)),(raw-raw[tr].mean(axis=0))/raw[tr].std(axis=0))); maxerr=0.; maxgrad=0.; count=0
for c in r['comparisons']:
 lam=c['lambda']; y=f[c['target']].to_numpy(); b=c['coefficients']; ba=np.array(b['appearance']); bd=np.array(b['direct']); bc=np.array(b['conditional'])
 for coef,mask,label in [(ba,tr,a),(bd,tr,y),(bc,tr&(a==1),y)]:
  grad=X[mask].T@(expit(X[mask]@coef)-label[mask])/mask.sum(); grad[1:]+=2*lam*coef[1:]; maxgrad=max(maxgrad,float(np.max(np.abs(grad))))
 pdirect=np.clip(expit(X@bd),.001,.999); pproduct=np.clip(expit(X@ba)*expit(X@bc),.001,.999)
 for period in ['2024-25','2025-26','pooled']:
  mask=f.season.isin(['2024-25','2025-26']).to_numpy() if period=='pooled' else f.season.eq(period).to_numpy(); z=y[mask]; rec=c['periods'][period]
  for label,p in [('direct',pdirect[mask]),('product',pproduct[mask])]:
   vals={'mean':p.mean(),'ll':np.mean(-z*np.log(p)-(1-z)*np.log1p(-p)),'brier':np.mean((p-z)**2)}
   for key,val in vals.items(): maxerr=max(maxerr,abs(float(val)-rec[label+'_'+key])); count+=1
  assert abs(rec['gain']-(rec['direct_ll']-rec['product_ll']))<1e-12
assert maxerr<1e-12 and maxgrad<1e-6
out={'source_sha256':r['source_sha256'],'stored_point_metrics_checked':count,'max_absolute_error':maxerr,'max_training_gradient':maxgrad,'scope':'reconstructs point estimates and gradient from saved coefficients; does not independently refit, check inference, validate provenance, settlement or execution'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
