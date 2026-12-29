#!/usr/bin/env python3
import json
from pathlib import Path
import numpy as np, pandas as pd
from scipy.special import expit,logit
O=Path(__file__).resolve().parent;r=json.loads((O/'results.json').read_text());d=pd.read_csv(O/'training_rows.csv');y=d.y.to_numpy();dates=d.date.to_numpy();out={}
for kind in ('feature','market_plus'):
 x=np.column_stack([np.ones(len(d)),d[['x1','x2','x3']]]) if kind=='feature' else np.column_stack([np.ones(len(d)),logit(d.market),d[['x1','x2','x3']]])
 beta=np.array(r['coefficients'][kind]);p=expit(x@beta);bread=np.linalg.inv(x.T@(x*(p*(1-p))[:,None]));u=np.stack([x[dates==day].T@(y[dates==day]-p[dates==day]) for day in sorted(set(dates))]);n=len(d);c=len(u);k=len(beta);cov=bread@(u.T@u)@bread*(c/(c-1))*((n-1)/(n-k));se=np.sqrt(np.diag(cov));ci=np.column_stack([beta-1.96*se,beta+1.96*se]);out[kind]={'coef':beta.tolist(),'cluster_se':se.tolist(),'ci95_normal_approx':ci.tolist(),'clusters':c}
(O/'coefficient_uncertainty.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
