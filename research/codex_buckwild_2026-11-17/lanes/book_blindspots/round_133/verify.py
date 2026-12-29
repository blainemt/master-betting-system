#!/usr/bin/env python3
import os
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[name]='1'
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
from scipy.special import expit
D=Path(__file__).resolve().parent
r=json.loads((D/'results.json').read_text())
src=D.parent/'round_126/features.csv.gz'
assert hashlib.sha256(src.read_bytes()).hexdigest()==r['source_sha256']
f=pd.read_csv(src,dtype={'gid':str,'pid':str})
assert set(f.season.unique())<= {'2022-23','2023-24','2024-25','2025-26'}
y=f['appear'].to_numpy()

def predicted(names,means,sds,coeff):
    raw=f[names].to_numpy(float); means=np.array(means); sds=np.array(sds); good=sds>1e-12
    return np.clip(expit(np.column_stack([np.ones(len(raw)),(raw[:,good]-means[good])/sds[good]])@np.array(coeff)),.001,.999)
def loss(p):
    return -np.where(y==1,np.log(p),np.log1p(-p))
basecols=['meanminutes','meanpoints','lastminutes','lastpoints','recent30','recent20','recentappearance']
b=predicted(basecols,r['baseline_means'],r['baseline_sd'],r['baseline_coefficients'])
checks=[]
for c in r['comparisons']:
    p=predicted(basecols+[c['feature']],c['means'],c['sd'],c['coefficients'])
    for season in ['2024-25','2025-26','pooled']:
        m=f.season.isin(['2024-25','2025-26']).to_numpy() if season=='pooled' else f.season.eq(season).to_numpy()
        s=c['periods'][season]
        values={'rows':int(m.sum()),'games':int(f.loc[m,'gid'].nunique()),'dates':int(f.loc[m,'date'].nunique()),
                'observed':float(y[m].mean()),'baseline_ll':float(loss(b)[m].mean()),'challenger_ll':float(loss(p)[m].mean()),
                'gain':float((loss(b)[m]-loss(p)[m]).mean()),'baseline_brier':float(np.mean((y[m]-b[m])**2)),
                'challenger_brier':float(np.mean((y[m]-p[m])**2))}
        diffs={k:abs(v-s[k]) for k,v in values.items()}
        assert max(diffs.values())<1e-12
        checks.append({'feature':c['feature'],'period':season,'max_absolute_difference':max(diffs.values())})
out={'verified':'counts and point estimates reconstructed from stored coefficients and same source','checks':checks,
     'not_verified':['independent data provenance','features and labels against upstream boxes','fit optimization','bootstrap or sign-flip inference','economic execution']}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
