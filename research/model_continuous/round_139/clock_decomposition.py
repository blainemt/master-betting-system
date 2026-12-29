#!/usr/bin/env python3
"""Outcome-conditioned decomposition of previously scored replay, no refitting."""
import collections,csv,gzip,json,math
from pathlib import Path
import numpy as np
root=Path('research/model_continuous')
source=root/'round_125/live_clock_rows.csv.gz'
games=collections.defaultdict(lambda:np.zeros((2,5)))
dates=set()
with gzip.open(source,'rt',newline='') as f:
 for r in csv.DictReader(f):
  y=int(r['y']); assert y in (0,1)
  pc=float(r['p_clock']); pi=float(r['p_ignore'])
  cc=max(.001,min(.999,pc)); ci=max(.001,min(.999,pi))
  dl=-math.log(cc if y else 1-cc)+math.log(ci if y else 1-ci)
  games[r['gid']][y]+=np.array([1,pc,pi,(pc-y)**2-(pi-y)**2,dl])
  dates.add(r['date'])
a=np.stack(list(games.values())); total=a.sum(axis=0)
rng=np.random.default_rng(139); draws=np.empty((2000,2,2))
for i in range(2000):
 b=a[rng.integers(0,len(a),len(a))].sum(axis=0)
 draws[i]=b[:,3:5]/b[:,0,None]
out={'source':str(source),'games':len(games),'dates':len(dates),'n':int(total[:,0].sum()),'n_ask':0,'bootstrap':'2000 game-cluster resamples, seed 139; observations weighted within outcome','outcomes':{}}
for y in (0,1):
 t=total[y]; q=np.quantile(draws[:,y,:],[.025,.975],axis=0)
 out['outcomes'][str(y)]={'n':int(t[0]),'games':int(np.count_nonzero(a[:,y,0])),'mean_clock':float(t[1]/t[0]),'mean_ignore':float(t[2]/t[0]),'clock_minus_ignore_brier':float(t[3]/t[0]),'brier_ci':q[:,0].tolist(),'clock_minus_ignore_log_loss':float(t[4]/t[0]),'log_loss_ci':q[:,1].tolist()}
out['pooled_clock_minus_ignore_brier']=float(total[:,3].sum()/total[:,0].sum())
out['pooled_clock_minus_ignore_log_loss']=float(total[:,4].sum()/total[:,0].sum())
(root/'round_139/clock_decomposition.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
