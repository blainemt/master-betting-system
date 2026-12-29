import json,gzip,collections
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
R=Path('/workspace/master-betting');J=R/'research/agent37_fleet/jobs'
def num(v):
 try:
  s=str(v)
  if ':' in s:
   a,b=s.split(':');return float(a)+float(b)/60
  return float(s)
 except:return None
rows={};c=collections.Counter()
for sp,dirs in [('NBA',['data/raw/nba_box','data/raw/nba_v2/box']),('NHL',['data/raw/nhl_box','data/raw/nhl_v2/box'])]:
 for d in dirs:
  for p in sorted((R/d).glob('*.json')):
   x=json.load(open(p))
   if sp=='NBA':
    raw=x.get('date')
    if not raw:continue
    dt=datetime.fromisoformat(raw.replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).strftime('%Y-%m-%d')
   else:dt=str(x.get('gameDate',''))[:10]
   if not dt or dt>'2026-12-26':
    c['future_or_undated_excluded']+=1;continue
   if dt<'2025-08-01':continue
   gid=str(x.get('id',p.stem))
   if sp=='NBA':
    ts=x.get('players',[])
    for t in ts:
     team=t.get('team',{}).get('abbreviation')
     for s in t.get('statistics',[]):
      labs=s.get('labels',[])
      for a in s.get('athletes',[]):
       st=dict(zip(labs,a.get('stats',[])))
       ath=a.get('athlete',{});pid=str(ath.get('id',''))
       mins=num(st.get('MIN'))
       played=not bool(a.get('didNotPlay')) and mins is not None and mins>0
       def made(k):return num(str(st.get(k,'')).split('-')[0])
       def att(k):
        z=str(st.get(k,'')).split('-');return num(z[1]) if len(z)>1 else None
       z=dict(sport=sp,gid=gid,pid=pid,date=dt,team=team,name=ath.get('displayName'),mins=mins if played else 0.,played=played,
        starter=float(bool(a.get('starter'))),pf=num(st.get('PF')),PTS=num(st.get('PTS')),REB=num(st.get('REB')),AST=num(st.get('AST')),
        threes=made('3PT'),STL=num(st.get('STL')),BLK=num(st.get('BLK')),fga=att('FG'),fta=att('FT'),tov=num(st.get('TO')))
       rows[(sp,gid,pid)]=z
   else:
    if x.get('gameState') not in ['OFF','FINAL']:c['nhl_not_final']+=1;continue
    for side in ['awayTeam','homeTeam']:
     team=x.get(side,{}).get('abbrev')
     for group,ps in x.get('playerByGameStats',{}).get(side,{}).items():
      if group=='goalies':continue
      for a in ps:
       pid=str(a.get('playerId'));mins=num(a.get('toi'))
       z=dict(sport=sp,gid=gid,pid=pid,date=dt,team=team,name=(a.get('name') or {}).get('default'),mins=mins,
        played=mins is not None and mins>0,Goals=a.get('goals'),AST=a.get('assists'),NHLPoints=a.get('points'),SOG=a.get('sog'))
       rows[(sp,gid,pid)]=z
out=J/'afl19_raw_boxes.jsonl.gz'
with gzip.open(out,'wt') as f:
 for z in rows.values():f.write(json.dumps(z)+'\n')
for sp in ['NBA','NHL']:
 ds=[z['date'] for z in rows.values() if z['sport']==sp]
 print(sp,len(ds),min(ds) if ds else None,max(ds) if ds else None)
print(dict(c),out.stat().st_size)
