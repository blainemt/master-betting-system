"""Compare saved current holdout predictions on exactly matching fixed lines."""
import gzip,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from models.sport_priors.data import ROOT
from models.sport_priors.validation import metrics,paired_loss
OUT=Path(__file__).resolve().parent
FIXED={'player_receptions':3.5,'player_reception_yds':49.5,'player_pass_yds':224.5,'player_rush_yds':49.5}
results=[]
for sport in ('nhl','nfl'):
 selected=json.loads((ROOT/f'models/v2/{sport}/results.json').read_text())['markets']
 idx={}
 with gzip.open(OUT/f'{sport}_oos.jsonl.gz','rt') as f:
  for r in map(json.loads,f):
   if r['season']==2025:idx[(r['gid']+':'+r['pid'],float(r['line']),r['market'])]=r
 for market,sel in selected.items():
  chosen=sel['chosen']
  path=ROOT/f'models/v2/{sport}/artifacts'/('v3' if sport=='nhl' else 'p0')/(market+'_holdout.npz' if sport=='nhl' else market+'_'+chosen+'_holdout.npz')
  if not path.exists() or sport=='nfl' and market not in FIXED:continue
  z=np.load(path,allow_pickle=True);prefix=chosen+'_' if sport=='nhl' else ''
  ids=z[prefix+'id'];p=z[prefix+'p'];ys=z[prefix+'truth']
  lines=([1.5,2.5,3.5] if market=='player_shots_on_goal' else [.5,1.5]) if sport=='nhl' else [FIXED[market]]
  before=[];after=[];truth=[];groups=[];mismatch=0
  for i,id in enumerate(ids):
   for j,line in enumerate(lines,start=1):
    r=idx.get((str(id),line,market))
    if r is None:continue
    if r['y']!=int(ys[i,j]):mismatch+=1;continue
    before.append(float(p[i,j]));after.append(r['p']);truth.append(r['y']);groups.append(r['gid'])
  if before:
   y=np.asarray(truth)
   results.append(dict(sport=sport,market=market,current_family=chosen,lines=lines,
     current=metrics(before,y,groups),candidate=metrics(after,y,groups),paired=paired_loss(before,after,y,groups),truth_mismatches=mismatch))
   print(sport,market,len(y),results[-1]['current']['logloss'],results[-1]['candidate']['logloss'],flush=True)
(OUT/'current_comparison.json').write_text(json.dumps(results,indent=2))
