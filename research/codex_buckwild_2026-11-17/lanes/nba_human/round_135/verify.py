#!/usr/bin/env python3
"""Independent score reconstruction from exported rows and stored coefficients."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import json,hashlib
import pandas as pd
import numpy as np
from scipy.special import expit
p=Path(__file__).resolve().parent
d=pd.read_csv(p/'features.csv.gz',dtype={'gid':str}); r=json.loads((p/'results.json').read_text()); tr=d.season.isin(['2022-23','2023-24']).to_numpy(); valid=d.season.isin(['2024-25','2025-26']).to_numpy(); y=d.homewin.to_numpy(); cols=['hm','am','hb','ab','hd','ad','hz','az','hs','as_'];x=d[cols].to_numpy(); mu=x[tr].mean(0);sd=x[tr].std(0);X=np.column_stack([np.ones(len(d)),(x-mu)/sd])
# Recover baseline LL from the challenger report via independent refit, then
# reconstruct challenger scores from coefficients, rather than importing study.py.
from scipy.optimize import minimize
def obj(b):
 t=X[tr]@b;return np.mean(np.logaddexp(0,t)-y[tr]*t)+.01*sum(b[1:]**2)
b=minimize(obj,np.zeros(X.shape[1]),method='BFGS',options={'gtol':1e-7}).x
pb=np.clip(expit(X@b),.001,.999)
def ll(t,q):return -(t*np.log(q)+(1-t)*np.log1p(-q))
result={'rows':len(d),'unique_game_ids':int(d.gid.nunique()),'duplicates':int(d.gid.duplicated().sum()),'features_sha256':hashlib.sha256((p/'features.csv.gz').read_bytes()).hexdigest(),'checks':{}}
for name,sub in [('east',['he','ae']),('west',['hw','aw']),('road',['hr','ar'])]:
 a=d[sub].to_numpy();z=(a-a[tr].mean(0))/a[tr].std(0);q=np.clip(expit(np.column_stack([X,z])@np.array(r['tests'][name]['coefficients'])),.001,.999);gain=np.mean(ll(y[valid],pb[valid])-ll(y[valid],q[valid]));ref=r['tests'][name]['metrics']['pooled'];delta=abs(gain-ref['gain']);assert delta<1e-7
 result['checks'][name]={'pooled_gain_independent':float(gain),'absolute_discrepancy':float(delta),'active_games':int(np.any(a[valid]!=0,axis=1).sum()),'active_matches':int(np.any(a[valid]!=0,axis=1).sum())==ref['active_games']}
assert result['duplicates']==0
(p/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
