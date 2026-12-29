#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import hashlib,itertools,json,math
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
P=Path(__file__).resolve().parent
result=json.loads((P/'results.json').read_text()); src=P.parent/'round_96'/'selected_legs.parquet'
assert hashlib.sha256(src.read_bytes()).hexdigest()==result['source_sha256']
d=pq.read_table(src,columns=['day','league','side','family','y','ask','model_p','game','player'],filters=[('day','>=','2026-11-10'),('day','<=','2026-11-23')]).to_pandas()
d=d[d.league.isin(['nhl','nba'])&d.side.eq('no')&d.family.eq('player_points')&d.y.isin([0,1])&d.ask.ge(.65)&d.ask.lt(.90)&d.model_p.gt(0)&d.model_p.lt(1)&d.game.notna()&d.game.ne('')&d.player.notna()&d.player.ne('')]
checks=0
for sport in ('nba','nhl'):
 v=d[d.league.eq(sport)]; groups=[]; allpairs=[]
 for _,g in v.groupby('game'):
  r=(g.y-g.ask).to_numpy(float); pairs=list(itertools.combinations(r,2))
  if pairs: groups.append(pairs); allpairs.extend(pairs)
 center=np.mean([x for pair in allpairs for x in pair]); individual=[np.mean([(x-center)*(y-center) for x,y in group]) for group in groups]
 pm=np.mean([(x-center)*(y-center) for x,y in allpairs]); gm=np.mean(individual); z=result['sports'][sport]
 for actual,expect in [(len(v),z['legs']),(len(groups),z['pair_games']),(len(allpairs),z['pairs']),(center,z['center']),(pm,z['pair_moment']),(gm,z['game_moment']),(pm-gm,z['difference'])]:
  assert np.isclose(actual,expect,atol=1e-12);checks+=1
 sizes=sorted([len(g) for g in groups],reverse=True);assert np.isclose(sum(sizes[:math.ceil(len(groups)*.1)])/sum(sizes),z['top_pair_share']);checks+=1
for method,factor in [('BH',1),('BY',1.5)]:
 ps=[x['p'] for x in result['tests']]; order=sorted(range(2),key=lambda i:ps[i]); q=[0.,0.];q[order[1]]=min(1,ps[order[1]]*factor);q[order[0]]=min(q[order[1]],ps[order[0]]*2*factor)
 assert np.allclose(q,result['multiplicity'][method]);checks+=1
(P/'verification.json').write_text(json.dumps({'checks':checks,'scope':'Explicit enumeration of pairs, point moments, top-pair share, and BH/BY; does not independently reproduce bootstrap, authenticate source or executable prices.'},indent=2)+'\n')
print('Verification checks passed:',checks)
