#!/usr/bin/env python3
import hashlib,itertools,json,math
from pathlib import Path
from collections import defaultdict
P=Path(__file__).resolve().parent
r=json.loads((P/'results.json').read_text())
b=(P.parent/'round_132'/'results.json').read_bytes(); assert hashlib.sha256(b).hexdigest()==r['source_sha256']; src=json.loads(b)
lookup={(t['game_id'],t['team']):t for t in src['teams']}
assert len(r['team_results'])==32 and sum(r['excluded'].values())==4
sums=defaultdict(lambda:[0,0.,0.]); ties=[]
for item in r['team_results']:
 t=lookup[(item['game'],item['team'])]; vals=[int(x['seconds']) for x in t['matched']];n=len(vals)
 assert not t['missing'] and not t['unresolved'] and n==t['official_players']==item['n']
 f=[v//60*60 for v in vals]; offset=(t['official_total_seconds']-sum(f))/n
 assert math.isclose(offset,item['offset'],abs_tol=1e-9)
 mae0=sum(abs(x+29.5-y) for x,y in zip(f,vals)); mae1=sum(abs(x+offset-y) for x,y in zip(f,vals))
 mse0=sum((x+29.5-y)**2 for x,y in zip(f,vals)); mse1=sum((x+offset-y)**2 for x,y in zip(f,vals))
 for key,value in [('mae0',mae0),('mae1',mae1),('mse0',mse0),('mse1',mse1)]:assert math.isclose(item[key],value,abs_tol=1e-8)
 assert math.isclose(sum(x+offset for x in f),t['official_total_seconds'],abs_tol=1e-8)
 if item['fifth_sixth_tie']:
  ordered=sorted(vals,reverse=True);ties.append({'season':t['season'],'game':t['game_id'],'team':t['team'],'official_seconds_5th_6th':ordered[4:6]})
 if t['season'] in ('2024-25','2025-26'):
  g=sums[t['game_id']];g[0]+=n;g[1]+=mae0-mae1;g[2]+=mse0-mse1
n=sum(g[0] for g in sums.values()); assert n==176 and len(sums)==9
exact=[]
for k in (1,2):
 obs=sum(g[k] for g in sums.values()); diff=[g[k] for g in sums.values()]
 p=sum(abs(sum(s*d for s,d in zip(signs,diff)))>=abs(obs)-1e-9 for signs in itertools.product((-1,1),repeat=len(diff)))/2**len(diff)
 assert math.isclose(obs/n,r['tests'][k-1]['gain'],abs_tol=1e-9)
 exact.append(p)
assert all(x['by']>=x['bh']>=x['p'] for x in r['tests'])
print(json.dumps({'verified_teams':len(r['team_results']),'validation_games':len(sums),'validation_players':n,'exhaustive_sign_flip_p':exact,'rank_ties':ties,'verification_limits':'Arithmetic and source hash only; no independent PDF authentication, matching, or bootstrap reproduction.'},indent=2))
