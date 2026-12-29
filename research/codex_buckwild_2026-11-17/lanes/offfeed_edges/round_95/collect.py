"""Retrieve historical NHL boxscores for preselected IDs only; paper research."""
import csv, gzip, json, datetime, urllib.request, concurrent.futures
from pathlib import Path
P=Path(__file__).resolve().parent
src=P.parent/'round_73/players.csv.gz'
ref={}
with gzip.open(src,'rt',newline='') as f:
 for r in csv.DictReader(f):
  y=int(r['season']); gid=r['game_id']
  if y not in range(2021,2026) or not gid.startswith(str(y)+'02'): raise ValueError('invalid historical game')
  ref.setdefault(gid,{})[str(r['player_id'])]=r
ids=sorted(ref)
def fetch(gid):
 try:
  req=urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore',headers={'User-Agent':'offfeed-paper-research/1.0'})
  with urllib.request.urlopen(req,timeout=15) as response:b=json.load(response)
  year=int(gid[:4]); rr=ref[gid]; anyrow=next(iter(rr.values()))
  if str(b['id'])!=gid or b['season']!=int(f'{year}{year+1}') or b['gameType']!=2 or b['gameState'] not in ('FINAL','OFF') or b['gameDate']!=anyrow['date']:raise ValueError('game identity')
  rows=[]
  for side,other in [('awayTeam','homeTeam'),('homeTeam','awayTeam')]:
   team=str(b[side]['id']); opp=str(b[other]['id'])
   for role in ('forwards','defense'):
    for p in b['playerByGameStats'][side][role]:
     pid=str(p['playerId']);r=rr.get(pid)
     if r is None or r['team_id']!=team or r['opponent_id']!=opp or int(r['home'])!=int(side=='homeTeam'):raise ValueError('player/team identity')
     hit=p.get('hits');block=p.get('blockedShots')
     if type(hit)!=int or type(block)!=int or hit<0 or block<0:raise ValueError('missing or invalid hit/block field')
     rows.append(dict(game_id=gid,season=year,date=b['gameDate'],venue=r['venue'],team_id=team,opponent_id=opp,home=int(side=='homeTeam'),player_id=pid,role=role,hits=hit,blockedShots=block))
  expected={pid for pid,r in rr.items() if r['role'] in ('forwards','defense')}
  if {r['player_id'] for r in rows}!=expected or len(rows)!=len(expected):raise ValueError('roster mismatch')
  return gid,rows,None
 except Exception as e:return gid,[],f'{type(e).__name__}: {str(e)[:150]}'
start=datetime.datetime.now(datetime.timezone.utc).isoformat(); rows=[];errors=[];valid=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
 for n,(gid,rr,err) in enumerate(ex.map(fetch,ids),1):
  if err:errors.append({'game':gid,'error':err})
  else:rows.extend(rr);valid.append(gid)
  if n%50==0: print(f'Processed {n}/{len(ids)}; valid {len(valid)}; errors {len(errors)}',flush=True)
if rows:
 with gzip.open(P/'players_hits_blocks.csv.gz','wt',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
out={'started_utc':start,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'requested':len(ids),'valid':len(valid),'rows':len(rows),'by_season':{str(y):{'requested':sum(g.startswith(str(y)) for g in ids),'valid':sum(g.startswith(str(y)) for g in valid)} for y in range(2021,2026)},'errors':errors}
(P/'collection.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2),flush=True)
