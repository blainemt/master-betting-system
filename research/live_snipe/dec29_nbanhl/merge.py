import json,sys
from pathlib import Path
D=Path('/workspace/master-betting/research/live_snipe/dec29_nbanhl/')
T=D/'tomorrow'
c=json.loads((D/'candidates.json').read_text())
t=json.loads((T/'candidates.json').read_text())
existing={(l['ticker'],l['side']) for l in c['legs']}
for l in t['legs']:
 if (l['ticker'],l['side']) not in existing:c['legs'].append(l)
(D/'candidates.json').write_text(json.dumps(c,indent=1))
p=json.loads((D/'pool_markets.json').read_text())
for s,ms in json.loads((T/'pool_markets.json').read_text()).items():
 ids={m['ticker'] for m in p.setdefault(s,[])}
 p[s]+= [m for m in ms if m['ticker'] not in ids]
(D/'pool_markets.json').write_text(json.dumps(p))

p=D/'execpm.py';s=p.read_text()
a=s.index('def fresh_games():');b=s.index('def refresh(')
new='''def fresh_games():
 out={}
 paths={'NBA':'basketball/nba','NHL':'hockey/nhl'}
 from concurrent.futures import ThreadPoolExecutor
 def one(kv):
  (sp,p),day=kv
  url=f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates={day}&limit=1000'
  r=requests.get(url,timeout=20);r.raise_for_status()
  return sp,r.json()['events']
 jobs=[(kv,day) for kv in paths.items() for day in ['20261229','20261230']]
 with ThreadPoolExecutor(4) as ex:
  for sp,es in ex.map(one,jobs):
   for e in es:out[(sp,e['id'])]=e
 return out

'''
s=s[:a]+new+s[b:]

# Avoid triple implications among game totals and the two team totals.
needle=" return True"+chr(10)+chr(10)+"PM=set()"
assert needle in s, 'needle missing'
rep=''' group=[total_info(x) for x in same]+[total_info(l)]
 group=[x for x in group if x and x['kind'] in ('team','game')]
 alllegs=same+[l]
 full=[(x,total_info(x)) for x in alllegs if period(x)=='full' and total_info(x)]
 unders=[(x,z) for x,z in full if z['dir']==-1]
 teams=[z for x,z in unders if z['kind']=='team']
 games=[z for x,z in unders if z['kind']=='game']
 if len(teams)==2 and games:
  # Each team score is integer; team <= floor(team line).
  import math
  cap=sum(math.floor(z['line']) for z in teams)
  if cap<=games[0]['line'] or games[0]['line']<=cap:
   return False
 return True

PM=set()'''
s=s.replace(needle,rep,1)
p.write_text(s)
print('merged',len(c['legs']))
