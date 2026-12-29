#!/usr/bin/env python3
"""Independent point-estimate and convex-training score reconstruction."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.special import expit
D=Path(__file__).resolve().parent
r=json.loads((D/'results.json').read_text())
o=json.loads((D.parent/'round_133/results.json').read_text())
f=pd.read_csv(D.parent/'round_126/features.csv.gz',dtype={'gid':str,'pid':str})
m=next(x for x in o['comparisons'] if x['feature']=='concentration')
A=f[m['features']].to_numpy(float)
base_logit=(A-np.asarray(m['means']))/np.asarray(m['sd']) @ np.asarray(m['coefficients'][1:])+m['coefficients'][0]
y=f.appear.to_numpy(); season=f.season.to_numpy(); training=np.isin(season,['2022-23','2023-24'])
rows=[]
for k in range(2):
 t=r['tests'][k]; feature=((f.lastminutes-f.meanminutes) if k==0 else (f.lastpoints-f.meanpoints))*(1-f.recentappearance)
 v=(feature.to_numpy()-t['mean'])/t['sd']; b=t['coefficients']; pred=expit(base_logit+b[0]+b[1]*v); bp=np.clip(expit(base_logit),.001,.999); cp=np.clip(pred,.001,.999)
 score=pred[training]-y[training]
 grad=np.array([score.mean(),(score*v[training]).mean()+.0002*b[1]])
 for period in ('2024-25','2025-26','pooled'):
  mask=np.isin(season,['2024-25','2025-26']) if period=='pooled' else season==period
  a=bp[mask];c=cp[mask];yy=y[mask]
  base=np.mean(-yy*np.log(a)-(1-yy)*np.log1p(-a));chall=np.mean(-yy*np.log(c)-(1-yy)*np.log1p(-c));data=t['periods'][period]
  rows.append({'id':t['id'],'period':period,'n_match':int(mask.sum())==data['rows'],'ll_difference':float(abs((base-chall)-data['gain'])),'gradient_max':float(np.max(np.abs(grad)))})
assert all(x['n_match'] and x['ll_difference']<1e-12 and x['gradient_max']<1e-6 for x in rows)
output={'pass':True,'checks':rows,'scope':'Verifies six counts and point gains and training gradients; not source provenance, bootstrap or p-values.'}
(D/'verification.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps(output,indent=2))
