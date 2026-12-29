#!/usr/bin/env python3
"""Cluster uncertainty for the preregistered fixed hypothetical NHL trade rule."""
import json,math
from pathlib import Path
import numpy as np
O=Path(__file__).resolve().parent;rows=json.loads((O/'nhl_predictions.json').read_text());rng=np.random.default_rng(20261204);out={}
for market in ('spread','total'):
 rr=[r for r in rows if r['market']==market and r['p']>=r['ask']+.04];cost=np.array([r['ask']+math.ceil(100*.07*r['ask']*(1-r['ask']))/100 for r in rr]);net=np.array([r['y'] for r in rr])-cost;v={'n':len(rr),'games':len({r['id'] for r in rr}),'dates':len({r['date'] for r in rr}),'hits':sum(r['y'] for r in rr),'roi_after_fees':float(net.sum()/cost.sum()) if len(rr) else None}
 for cl in ('id','date'):
  z=[]
  for c in sorted({r[cl] for r in rr}):
   ix=np.array([r[cl]==c for r in rr]);z.append([cost[ix].sum(),net[ix].sum()])
  z=np.array(z)
  if len(z)>1:
   b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);v[cl+'_ci95']=np.quantile(b[:,1]/b[:,0],[.025,.975]).tolist()
  else:v[cl+'_ci95']=None
 out[market]=v
(O/'nhl_roi_ci.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
