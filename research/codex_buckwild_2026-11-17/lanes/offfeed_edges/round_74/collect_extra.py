"""Fixed season-wide NHL player sample; only 2021–25 season IDs."""
import collections, concurrent.futures, csv, datetime, gzip, json, time, urllib.request
from pathlib import Path
P=Path(__file__).resolve().parent
src=P.parent/'round_4'/'nhl_2021_2025_slice.csv.gz'
games={y:{} for y in range(2021,2026)}
with gzip.open(src,'rt',newline='') as f:
 for r in csv.DictReader(f):
  year=int(r['season']); gid=r['gid']
  if year in games and len(gid)==10 and gid.startswith(str(year)+'02'):
   games[year][gid]=r['game_date']
ids=[]
for y,gg in games.items():
 seq=sorted(gg,key=lambda x:(gg[x],x));n=len(seq)
 old=seq if n<120 else [seq[i*(n-1)//119] for i in range(120)]
 remaining=[g for g in seq if g not in set(old)]
 pick=[remaining[i*(len(remaining)-1)//59] for i in range(60)]
 assert len(pick)==len(set(pick))==60 and not set(pick)&set(old)
 ids.extend(pick)
def fetch(gid,kind):
 req=urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/{kind}',headers={'User-Agent':'offfeed-paper-research/1.0'})
 with urllib.request.urlopen(req,timeout=12) as r:return json.load(r)
def one(gid):
 try:
  year=int(gid[:4]); b=fetch(gid,'boxscore'); p=fetch(gid,'play-by-play')
  for d in (b,p):
   if str(d['id'])!=gid or d['gameType']!=2 or d['gameState'] not in ('FINAL','OFF') or d['season']!=int(f'{year}{year+1}'): raise ValueError('identity/state')
  h=p['homeTeam'];a=p['awayTeam']; venue=p['venue']['default']; day=p['gameDate']
  if b['gameDate']!=day or day!=games[year][gid]:raise ValueError('date mismatch')
  shots=collections.Counter();owner={}
  for play in p['plays']:
   if play.get('periodDescriptor',{}).get('periodType')=='SO' or play.get('typeDescKey') not in ('shot-on-goal','goal'):continue
   det=play.get('details') or {}; sh=det.get('scoringPlayerId') if play['typeDescKey']=='goal' else det.get('shootingPlayerId'); tm=det.get('eventOwnerTeamId')
   if sh is None or tm not in (h['id'],a['id']) or (sh in owner and owner[sh]!=tm):raise ValueError('play identity')
   shots[sh]+=1;owner[sh]=tm
  rows=[]
  for side,team,opp in [('homeTeam',h,a),('awayTeam',a,h)]:
   if b[side]['id']!=team['id']:raise ValueError('team identity')
   for role in ('forwards','defense','goalies'):
    for player in b['playerByGameStats'][side][role]:
     pid=player['playerId']; sog=shots[pid] if role=='goalies' else player.get('sog')
     if not isinstance(sog,int) or sog<0 or sog!=shots[pid] or (sog and owner[pid]!=team['id']):raise ValueError('skater shots mismatch')
     rows.append(dict(game_id=gid,season=year,date=day,venue=venue,team_id=team['id'],opponent_id=opp['id'],home=int(side=='homeTeam'),player_id=pid,role=role,toi=player.get('toi'),sog=sog))
   if sum(r['sog'] for r in rows if r['team_id']==team['id'])!=team.get('sog'):raise ValueError('team shots mismatch')
  if len({r['player_id'] for r in rows})!=len(rows) or set(shots)-{r['player_id'] for r in rows}:raise ValueError('roster mismatch')
  return gid,rows,None
 except Exception as e:return gid,[],f'{type(e).__name__}: {str(e)[:160]}'
started=datetime.datetime.now(datetime.timezone.utc).isoformat(); allrows=[]; errors=[];valid=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
 for i,(gid,rows,err) in enumerate(ex.map(one,ids),1):
  if err:errors.append({'game':gid,'error':err})
  else:valid.append(gid);allrows.extend(rows)
  if i%50==0:print(f'completed {i}/{len(ids)}, valid {len(valid)}, errors {len(errors)}',flush=True)
if allrows:
 with gzip.open(P/'extra_players.csv.gz','wt',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(allrows[0]));w.writeheader();w.writerows(allrows)
out={'started_utc':started,'finished_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'requested':len(ids),'valid':len(valid),'rows':len(allrows),'by_season':{str(y):{'requested':sum(g.startswith(str(y)) for g in ids),'valid':sum(g.startswith(str(y)) for g in valid)} for y in games},'errors':errors,'note':'Sampled complete final games, conditional on appearance, no current-season reads.'}
(P/'extra_collection.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2),flush=True)
