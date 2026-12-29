#!/usr/bin/env python3
"""Descriptive date-clustered sandwich intervals for the fitted interaction."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit, logit
out=Path(__file__).resolve().parent
r=json.loads((out/'results.json').read_text())
d=pd.read_csv(out/'training_rows.csv'); z=d[['x1','x2','x3']].to_numpy(); y=d.y.to_numpy(); n=len(d); dates=d.date.to_numpy(); groups=np.unique(dates); result={}
for name in ('feature','market_plus'):
 x=np.column_stack((np.ones(n), z)) if name=='feature' else np.column_stack((np.ones(n), logit(d.market), z))
 beta=np.array(r['coefficients'][name]);p=expit(x@beta); h=x.T@((p*(1-p))[:,None]*x); bread=np.linalg.inv(h);meat=np.zeros_like(h)
 for date in groups:
  take=dates==date; score=x[take].T@(y[take]-p[take]);meat+=np.outer(score,score)
 cov=(len(groups)/(len(groups)-1))*((n-1)/(n-x.shape[1]))*bread@meat@bread
 se=float(np.sqrt(cov[-1,-1])); effect=float(beta[-1]); result[name]={'interaction':effect,'se':se,'ci95':[effect-1.959963984540054*se,effect+1.959963984540054*se], 'clusters':len(groups)}
(out/'coefficient_uncertainty.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
