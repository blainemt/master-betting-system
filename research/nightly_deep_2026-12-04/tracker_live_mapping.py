#!/usr/bin/env python3
"""Grade the actual tracker-issued mapping after its Nov 28 promotion, without post-hoc market slicing."""
import json,collections
from pathlib import Path
import numpy as np,pandas as pd
O=Path(__file__).resolve().parent;R=O.parents[1];native=json.loads((O/'snapshot_results.json').read_text())['results'];final={}
for line in (R/'research/forward_tracker/log.jsonl').open():
 r=json.loads(line)
 try:
  if r['tip'][:10]!='2026-12-03' or r['sport'] not in ('nba','nhl') or pd.Timestamp(r['logged_at'])>=pd.Timestamp(r['tip']):continue
  k=(r['ticker'],r['side']);prev=final.get(k)
  if prev is None or pd.Timestamp(r['logged_at'])>pd.Timestamp(prev['logged_at']):final[k]=r
 except (KeyError,TypeError,ValueError):continue
out={};rng=np.random.default_rng(20261204)
for sport in ('nba','nhl'):
 rows=[]
 for r in final.values():
  m=native.get(r['ticker'],{});a=r.get('ask');p=r.get('cal_p');modeltime=r.get('model_generated')
  if r['sport']!=sport or m.get('status') not in ('settled','finalized') or m.get('result') not in ('yes','no') or not isinstance(a,(int,float)) or not isinstance(p,(int,float)) or not modeltime:continue
  try:
   if pd.Timestamp(modeltime)>pd.Timestamp(r['logged_at']):continue
  except (ValueError,TypeError):continue
  rows.append((str(r['game_id']),float(a),float(p),int(m['result']==r['side'])))
 z=[]
 for game in sorted({r[0] for r in rows}):
  rr=[r for r in rows if r[0]==game];a=np.clip([r[1] for r in rr],.001,.999);p=np.clip([r[2] for r in rr],.001,.999);y=np.array([r[3] for r in rr]);z.append([len(rr),sum((p-y)**2-(a-y)**2),sum(-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a)))])
 z=np.array(z);v=z.sum(0);boot=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);ci=np.quantile(boot[:,1:]/boot[:,0,None],[.025,.975],axis=0).T.tolist();out[sport+'|prop']={'n':len(rows),'games':len(z),'dates':['2026-12-03'],'brier_minus_ask':float(v[1]/v[0]),'logloss_minus_ask':float(v[2]/v[0]),'game_ci95':ci,'date_ci95':None,'note':'Actual tracker-issued cal_p; last logged pretip side, filtered tracker population; no date replication. Per-leg config/hash custody and full live population not independently authenticated.'}
(O/'tracker_live_mapping.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
