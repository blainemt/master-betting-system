#!/usr/bin/env python3
"""Read-only forward grade from finalized tracker outcomes; never promotes."""
import json
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
from backtest import summary
ROOT=Path('/workspace/master-betting'); D=Path(__file__).resolve().parent

def time(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def main():
 outcomes={}
 for line in (ROOT/'research/forward_tracker/results.jsonl').open():
  try:
   x=json.loads(line)
   if x.get('status')=='finalized' and x.get('result') in ('yes','no'):outcomes[x['ticker']]=x
  except (ValueError,KeyError):continue
 latest={}; path=D/'shadow_predictions.jsonl'
 if path.exists():
  for line in path.open():
   x=json.loads(line)
   if time(x['created_at'])>=time(x['tip']) or time(x['snapshot_logged_at'])>=time(x['tip']):continue
   key=(x['ticker'],x['side'])
   if key not in latest or time(x['created_at'])>time(latest[key]['created_at']):latest[key]=x
 rows=[]
 for x in latest.values():
  result=outcomes.get(x['ticker'])
  if not result or x.get('cal_p') is None:continue
  try:
   if time(result['settled'])<=time(x['created_at']):continue
  except (ValueError,KeyError,TypeError):continue
  rows.append(dict(x,y=int(result['result']==x['side'])))
 result={'n_matched':len(rows),'games':len({(x['sport'],x['game_id']) for x in rows}),'promotion':'SHADOW: formal sealed market-anchored gate and claim confirmation still required','metrics':{}}
 if rows:
  names=['cal_p','model_p','ask']+list(rows[0]['probabilities'])
  for name in names:
   z=[r for r in rows if (r.get(name) if name in ('cal_p','model_p','ask') else r['probabilities'].get(name)) is not None]
   if z:
    p=[r[name] if name in ('cal_p','model_p','ask') else r['probabilities'][name] for r in z]
    result['metrics'][name]=summary(p,[r['y'] for r in z],[r['sport']+'|'+str(r['game_id']) for r in z],[r['cal_p'] for r in z])
 print(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':main()
