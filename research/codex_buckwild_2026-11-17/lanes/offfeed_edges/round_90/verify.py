"""Independently reconstruct all 2025–26 point estimates from the same source."""
from pathlib import Path
from collections import defaultdict
import json, math
import pyarrow.dataset as ds
P=Path(__file__).resolve().parent
src='research/offfeed_edges/data/nba_teamgame_credit.parquet'
cols=['gameId','teamTricode','season','arena','side','ast','fgm','blk','opp_fga','preb','g_fg_miss']
rows=ds.dataset(src).to_table(columns=cols,filter=ds.field('season').isin([2022,2023,2024,2025])).to_pylist()
results=json.loads((P/'results.json').read_text()); checks=[]
for label,num,den in [('assists','ast','fgm'),('blocks','blk','opp_fga'),('rebounds','preb','g_fg_miss')]:
 groups=defaultdict(list)
 for r in rows:
  if all(r[k] is not None for k in cols if k not in {'ast','fgm','blk','opp_fga','preb','g_fg_miss'}|{num,den}) and r[num] is not None and r[den] is not None and 0<=r[num]<=r[den] and r[den]>0: groups[(r['season'],r['gameId'])].append(r)
 games=[]
 for (season,gid),g in groups.items():
  if len(g)==2 and {x['side'] for x in g}=={'home','vis'} and len({x['arena'] for x in g})==1 and len({x['teamTricode'] for x in g})==2:games.append((season,g))
 sums=defaultdict(lambda:[0,0])
 for season,g in games:
  if season<2025:
   for r in g:
    a=sums[(r['teamTricode'],r['side'])];a[0]+=r[num];a[1]+=r[den]
 base={k:a/b for k,(a,b) in sums.items()}
 def diff(g):
  h=next(r for r in g if r['side']=='home');a=next(r for r in g if r['side']=='vis')
  if (h['teamTricode'],'home') not in base or (a['teamTricode'],'vis') not in base:return None
  return h[num]/h[den]-base[(h['teamTricode'],'home')]-(a[num]/a[den]-base[(a['teamTricode'],'vis')])
 arena=defaultdict(list)
 for season,g in games:
  if season<2025:
   v=diff(g)
   if v is not None:arena[g[0]['arena']].append(v)
 signal={k:sum(v)/(len(v)+30) for k,v in arena.items() if len(v)>=20}
 values=[]
 for season,g in games:
  if season==2025 and g[0]['arena'] in signal:
   v=diff(g)
   if v is not None: values.append((v,signal[g[0]['arena']]))
 for direction,name in [(1,'same'),(-1,'reverse')]:
  gain=sum(v*v-(v-direction*p)**2 for v,p in values)/len(values)
  expected=results['tests'][f'{label}_{name}']['years']['2025']
  checks.append({'test':f'{label}_{name}','n':len(values),'gain':gain,'agrees':len(values)==expected['games'] and math.isclose(gain,expected['gain'],rel_tol=0,abs_tol=1e-12)})
out={'checks':checks,'all_pass':all(c['agrees'] for c in checks),'scope':'same source, 2025-26 counts and point estimates only; not independent source, bootstrap, validity, or economics'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out))
assert out['all_pass']
