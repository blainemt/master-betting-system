#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
from itertools import combinations
from collections import defaultdict
import json, math, hashlib
import pyarrow.parquet as pq
H=Path(__file__).resolve().parent
src=H.parent/'round_96/selected_legs.parquet'
r=json.loads((H/'results.json').read_text())
assert hashlib.sha256(src.read_bytes()).hexdigest()==r['source_sha256']
t=pq.read_table(src,columns=['day','side','league','family','ask','model_p','player','game','y'],filters=[('day','<=','2026-11-23')]).to_pylist()
groups=defaultdict(list); seen=set()
for x in t:
 try:
  s=x['league']; a=float(x['ask']); m=float(x['model_p']); y=float(x['y']); day=x['day']; player=x['player']; game=x['game']; family=x['family'] or ''
  ok=(s in ('nhl','nba') and x['side']=='no' and family.startswith('player_') and (s!='nhl' or family=='player_points') and y in (0.,1.) and .75<=a<1 and 0<m<1 and player and game and day)
 except (TypeError,ValueError): continue
 if not ok: continue
 key=(s,game,player); assert key not in seen; seen.add(key)
 groups[(s,day,game)].append((y,a,m))
checks=0
for e in r['endpoints']:
 selected=[v for (s,day,game),v in groups.items() if s==e['sport'] and len(v)>=2]
 pairs=[(x,y) for g in selected for x,y in combinations(g,2)]
 assert len(selected)==e['games'] and len(pairs)==e['pairs']
 assert sum(len(g) for g in selected)==e['legs_in_paired_games']
 j=sum(x[0]*y[0] for x,y in pairs)/len(pairs)
 k=1 if e['benchmark']=='ask' else 2
 b=sum(x[k]*y[k] for x,y in pairs)/len(pairs)
 for x,y in [(j,e['joint_hit_rate']),(b,e['mean_product']),(j-b,e['residual'])]: assert math.isclose(x,y,abs_tol=1e-12);checks+=1
p=[x['p'] for x in r['endpoints']];order=sorted(range(4),key=lambda i:p[i]);
for rank,i in enumerate(order):
 bh=min([1.]+[4*p[order[j]]/(j+1) for j in range(rank,4)])
 by=min([1.]+[(25/12)*4*p[order[j]]/(j+1) for j in range(rank,4)])
 assert abs(bh-r['endpoints'][i]['bh_q'])<1e-12 and abs(by-r['endpoints'][i]['by_q'])<1e-12;checks+=2
out={'passed':True,'scalar_checks':checks,'scope':'Independent pair enumeration, point estimates, multiplicity and input hash; does not reproduce bootstrap or authenticate prices and outcomes.'}
(H/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
