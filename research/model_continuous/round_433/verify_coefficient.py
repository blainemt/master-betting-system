#!/usr/bin/env python3
"""Independent numerical-Hessian and cluster-score check."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.optimize._numdiff import approx_derivative
p=Path(__file__).resolve().parent
d=pd.read_csv(p/'training_rows.csv'); res=json.loads((p/'results.json').read_text()); ref=json.loads((p/'coefficient_uncertainty.json').read_text()); n=len(d); dates=d.date.to_numpy();X=d[['x1','x2','x3']].to_numpy(); y=d.y.to_numpy()
for name in ('feature','market_plus'):
 x=np.column_stack([np.ones(n),X]) if name=='feature' else np.column_stack([np.ones(n),np.log(d.market/(1-d.market)),X])
 b=np.array(res['coefficients'][name]); gradient=lambda v:x.T@(expit(x@v)-y)
 H=approx_derivative(gradient,b,method='3-point'); inv=np.linalg.inv(H)
 s=np.array([np.sum(x[dates==day]*(y[dates==day]-expit(x[dates==day]@b))[:,None],axis=0) for day in np.unique(dates)])
 cov=inv@(s.T@s)@inv*len(s)/(len(s)-1)*(n-1)/(n-x.shape[1]); se=float(np.sqrt(cov[-1,-1])); assert np.isclose(se,ref[name]['se'],rtol=1e-8)
 print(name,'verified SE',se)
