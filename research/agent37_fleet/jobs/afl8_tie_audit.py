#!/usr/bin/env python3
"""Supplemental local diagnostic: sensitivity of highest-ask tickets to ties."""
import sys,json,os
from pathlib import Path
import numpy as np,pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl8_fullboard_3leg_rollover'
sys.path.insert(0,str(F/'jobs'))
os.environ['AGENT37_INPUT_DIR']=str(F/'jobs/afl8_inputs')
import afl8_worker as w
import afl7_worker as a
w.IN=F/'jobs/afl8_inputs'
a.IN=F/'jobs/afl7_inputs'

def evaluate(D,dates):
 R=w.priced(w.build(D,3,.80))
 R=R[R.date.isin(dates)]
 return R

def original_order_build(D):
 # Emulate AFL-7: preserve original order among equal asks.
 # Assign sortable keys that preserve original order.
 D=D.copy()
 D['_original']=D.leg_key
 D['leg_key']=[f'{i:09d}' for i in range(len(D))]
 return D

out={}
rng=np.random.default_rng(808)
C=w.curves()
for name in ['selected_afl7_reproduction','selected','fullboard']:
 D=w.pool(name).copy()
 D=D[D.ask>=.80].copy()
 start=w.forward_start(name)
 # Only retain the top candidates per date after sorting is unnecessary:
 # optimize by grouping once.
 groups=[]
 for date,S in D.groupby('game_date',sort=True):
  if date<start or date not in C:continue
  S=S.reset_index(drop=True)
  groups.append((date,S))
 def run(mode,seed=None):
  pays=[];wins=[]
  for date,S in groups:
   ask=S.ask.to_numpy(float)
   if mode=='original':order=np.argsort(-ask,kind='stable')
   else:
    # Random tie break, descending ask.
    rr=rng.random(len(S))
    order=np.lexsort((rr,-ask))
   games=S.game_key.to_numpy();players=S.player_key.tolist()
   gs=set();ps=set();idx=[]
   for i in order:
    g=games[i];p=players[i] if isinstance(players[i],str) else None
    if g in gs or (p is not None and p in ps):continue
    gs.add(g)
    if p is not None:ps.add(p)
    idx.append(i)
    if len(idx)==3:break
   if len(idx)<3:continue
   P=S.iloc[idx];m=1/float(np.prod(P.ask.to_numpy(float)))
   won=bool(P.hit.sum()==3)
   pays.append(float(won)*m*float(C[date](np.array([m]))[0])-1);wins.append(won)
  return dict(tickets=len(pays),roi=float(np.mean(pays)),hit_rate=float(np.mean(wins)))
 original=run('original')
 sims=[run('random') for _ in range(200 if name!='fullboard' else 50)]
 rois=np.array([x['roi'] for x in sims])
 out[name]=dict(original_order=original,random_tie_draws=len(sims),random_mean_roi=float(rois.mean()),
   random_median_roi=float(np.median(rois)),random_p05=float(np.quantile(rois,.05)),
   random_p95=float(np.quantile(rois,.95)),random_min=float(rois.min()),random_max=float(rois.max()),
   share_positive=float((rois>0).mean()))
 print(name,out[name],flush=True)
json.dump(out,open(O/'tie_break_audit.json','w'),indent=2)
