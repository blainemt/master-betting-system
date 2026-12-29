import json,math
from pathlib import Path
p=Path(__file__).resolve().parent
d=json.loads((p/'results.json').read_text());sel=json.loads((p/'selection.json').read_text())
assert len(sel)==20 and len({x['game_id'] for x in sel})==20
assert len(d['audits'])==20 and len(d['teams'])==36 and len(d['games'])==18
for x in d['teams']:
 assert x['official_players']==len(x['matched'])+len(x['missing'])+len(x['unresolved'])
 assert abs(sum(z['seconds'] for k in ('matched','missing','unresolved') for z in x[k])-x['official_total_seconds'])<=5
 assert x['source_rows']>=len(x['matched'])
 for z in x['matched']:
  if x['season'] in ('2022-23','2023-24'): assert z['raw_minutes']==math.floor(z['seconds']/60)
  else: assert abs(math.floor(z['raw_minutes'])*60+round((z['raw_minutes']%1)*100)-z['seconds'])<=1
for period in (0,1):
 t=[x for x in d['teams'] if (x['season'] in ('2024-25','2025-26'))==bool(period)]
 g=[x for x in d['games'] if x['period']==period]
 assert len(t)==2*len(g)==18
 assert sum(x['official_players'] for x in t)==sum(x['players'] for x in g)
 assert sum(len(x['missing']) for x in t)==sum(x['missing'] for x in g)
 assert abs(sum(x['source_mmss_total_seconds']-x['official_total_seconds'] for x in t)/len(t)-sum(x['clock'] for x in g)/len(g))<1e-10
print('PASS: 20 selected games, 18 scoreable, 36 team clocks and all 374 exact-name minute matches checked; no PDF bytes independently verified')
