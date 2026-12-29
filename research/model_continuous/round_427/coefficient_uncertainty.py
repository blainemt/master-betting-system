#!/usr/bin/env python3
"""Descriptive date-clustered sandwich uncertainty for frozen interaction."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit, logit
p=Path(__file__).resolve().parent
f=pd.read_csv(p/'training_rows.csv');r=json.loads((p/'results.json').read_text());y=f.y.to_numpy();features=f[['x1','x2','x3']].to_numpy();out={}
for k in ('feature','market_plus'):
    x=np.column_stack([np.ones(len(f)),features]) if k=='feature' else np.column_stack([np.ones(len(f)),logit(f.market),features])
    beta=np.array(r['coefficients'][k]);prob=expit(x@beta);bread=np.linalg.inv(x.T@((prob*(1-prob))[:,None]*x));meat=np.zeros((len(beta),len(beta)))
    for _,grp in f.groupby('date').indices.items():
        score=x[grp].T@(y[grp]-prob[grp]);meat+=np.outer(score,score)
    n=len(y);g=f.date.nunique();cov=bread@meat@bread*(g/(g-1))*((n-1)/(n-len(beta)));se=float(np.sqrt(cov[-1,-1]));out[k]={'coefficient':float(beta[-1]),'cluster_se':se,'ci95':[float(beta[-1]-1.95996398454*se),float(beta[-1]+1.95996398454*se)],'dates':int(g)}
(p/'coefficient_uncertainty.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
