"""Frozen 300-game source sample; official public GETs only, no current season."""
import collections,concurrent.futures,csv,datetime,gzip,json,time,urllib.request
from pathlib import Path
P=Path(__file__).resolve().parent
src=P.parent/'round_30'/'nhl_team_games.csv'
games={y:set() for y in range(2021,2026)}
with src.open(newline='') as f:
 for r in csv.DictReader(f):
  y=int(r['season']);g=r['gid']
  if y in games and len(g)==10 and g.startswith(str(y)+'02'):games[y].add(g)
ids=[]
for y,ss in games.items():
 seq=sorted(ss)
 if len(seq)<60: raise RuntimeError('not enough source games '+str(y))
 ids.extend(seq[i*(len(seq)-1)//59] for i in range(60))
def fetch(g,k):
 req=urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{g}/{k}',headers={'User-Agent':'offfeed-paper-research/1.0'})
 for n in range(2):
  try:
   with urllib.request.urlopen(req,timeout=12) as r:return json.load(r)
  except Exception:
   if n==1:raise
   time.sleep(.5)
def one(g):
 try:
  y=int(g[:4]);b=fetch(g,'boxscore');p=fetch(g,'play-by-play')
  for d in (b,p):
   if str(d['id'])!=g or d['season']!=int(f'{y}{y+1}') or d['gameType']!=2 or d['gameState'] not in ('FINAL','OFF'):raise ValueError('game identity/state')
  if b['gameDate']!=p['gameDate']:raise ValueError('date')
  teams={x:p[x] for x in ('homeTeam','awayTeam')};sog=collections.Counter();owner={}
  for play in p['plays']:
   if play.get('periodDescriptor',{}).get('periodType')=='SO' or play.get('typeDescKey') not in ('shot-on-goal','goal'):continue
   d=play.get('details') or {}; shooter=d.get('scoringPlayerId') if play['typeDescKey']=='goal' else d.get('shootingPlayerId');t=d.get('eventOwnerTeamId')
   if shooter is None or t not in [v['id'] for v in teams.values()] or (shooter in owner and owner[shooter]!=t):raise ValueError('shot identity')
   sog[shooter]+=1;owner[shooter]=t
  rows=[]; identities=set()
  for side in ('homeTeam','awayTeam'):
   team=teams[side];opp=teams['awayTeam' if side=='homeTeam' else 'homeTeam']
   if b[side]['id']!=team['id']:raise ValueError('team identity')
   count=0
   for role in ('forwards','defense','goalies'):
    for player in b['playerByGameStats'][side][role]:
     pid=player['playerId'];value=sog[pid] if role=='goalies' else player.get('sog')
     if pid in identities or not isinstance(value,int) or value<0 or value!=sog[pid] or (value and owner[pid]!=team['id']):raise ValueError('player identity/shot mismatch')
     identities.add(pid);count+=value
     rows.append(dict(game_id=g,season=y,date=p['gameDate'],venue=p.get('venue',{}).get('default',''),rink=teams['homeTeam']['id'],team=team['id'],opponent=opp['id'],home=int(side=='homeTeam'),player=pid,role=role,toi=player.get('toi'),shots=value))
   if count!=team.get('sog'):raise ValueError('team total mismatch')
  if set(sog)-identities:raise ValueError('unmapped shooter')
  return {'id':g,'rows':rows}
 except Exception as e:return {'id':g,'error':f'{type(e).__name__}: {str(e)[:160]}'}
results=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
 for i,item in enumerate(ex.map(one,ids),1):
  results.append(item)
  if i%25==0:print('processed',i,'of',len(ids),'errors',sum('error' in x for x in results),flush=True)
rows=[r for x in results for r in x.get('rows',[])]
if rows:
 with gzip.open(P/'players.csv.gz','xt',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
out={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'selected_ids':ids,'requested':len(ids),'valid_games':sum('rows' in x for x in results),'rows':len(rows),'errors':[x for x in results if 'error' in x],'by_season':{str(y):sum('rows' in x and x['id'].startswith(str(y)) for x in results) for y in games}}
(P/'source_audit.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='selected_ids'},indent=2))
