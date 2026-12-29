#!/usr/bin/env python3
"""Independently recalculate the registered cluster-bootstrap endpoint."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
c=pd.read_csv(D/'cohort.csv'); saved=json.loads((D/'results.json').read_text())
rng=np.random.default_rng(1302026); result={}
for key in ('2023','2024','2025','validation'):
 z=c[c.season.isin([2024,2025])] if key=='validation' else c[c.season==int(key)]
 grouped=z.groupby('game',sort=True).apply(lambda g: pd.Series({'n1':sum(g.short),'n0':sum(1-g.short),'y1':sum(g.short*g.missing),'y0':sum((1-g.short)*g.missing)}),include_groups=False).to_numpy()
 v=[]
 for _ in range(10000):
  a=grouped[rng.integers(0,len(grouped),size=len(grouped))].sum(axis=0)
  if a[0] and a[1]: v.append(a[2]/a[0]-a[3]/a[1])
 v=np.array(v); point=z.loc[z.short==1,'missing'].mean()-z.loc[z.short==0,'missing'].mean(); ci=np.quantile(v,[.025,.975]); p=(1+np.sum(np.abs(v-point)>=abs(point)))/(len(v)+1)
 old=saved['results'][key]; assert abs(point-old['difference'])<1e-14 and np.max(np.abs(ci-old['ci95']))<1e-14 and abs(p-old['p_two_sided'])<1e-14
 result[key]={'valid_draws':len(v),'difference':float(point),'ci95':ci.tolist(),'p':float(p)}
(D/'bootstrap_verification.json').write_text(json.dumps(result,indent=2)+'\n'); print('Verified four periods and 40,000 clustered draws')
