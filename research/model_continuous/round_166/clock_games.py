#!/usr/bin/env python3
"""Game concentration of previously scored, unpriced clock replay."""
import csv, gzip, hashlib, json, math
from collections import defaultdict
from pathlib import Path
p=Path('research/model_continuous/round_158/corrected_rows.csv.gz')
groups=defaultdict(list); keys=set()
with gzip.open(p,'rt',newline='') as f:
 r=csv.DictReader(f); assert 'ask' not in r.fieldnames
 for x in r:
  key=(x['gid'],x['pid'],x['market'],x['bucket']); assert key not in keys; keys.add(key)
  y=int(x['y']); a=float(x['p_clock']); b=float(x['p_ignore']); assert y in (0,1) and 0<=a<=1 and 0<=b<=1
  clip=lambda z:max(.001,min(.999,z))
  ca,cb=clip(a),clip(b)
  db=(a-y)**2-(b-y)**2
  dl=-math.log(ca if y else 1-ca)+math.log(cb if y else 1-cb)
  groups[x['gid']].append((db,dl))
games=[]
for gid,rows in sorted(groups.items()):
 games.append({'gid':gid,'n':len(rows),'brier':math.fsum(x[0] for x in rows)/len(rows),'ll':math.fsum(x[1] for x in rows)/len(rows)})
n=sum(x['n'] for x in games)
metrics={}
for metric in ('brier','ll'):
 total=math.fsum(x['n']*x[metric] for x in games)
 loo=[(total-x['n']*x[metric])/(n-x['n']) for x in games]
 metrics[metric]={'snapshot_weighted':total/n,'equal_game_weighted':math.fsum(x[metric] for x in games)/len(games),'game_favors_clock':sum(x[metric]<0 for x in games),'game_favors_ignore':sum(x[metric]>0 for x in games),'game_ties':sum(x[metric]==0 for x in games),'leave_one_game_out_range':[min(loo),max(loo)]}
out={'source':str(p),'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'n':n,'n_games':len(games),'n_ask':0,'rows_per_game_range':[min(x['n'] for x in games),max(x['n'] for x in games)],'metrics':metrics,'games':games}
Path('research/model_continuous/round_166/clock_games.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='games'},indent=2))
