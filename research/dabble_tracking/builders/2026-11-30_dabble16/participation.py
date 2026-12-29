"""Recent participation check for picked legs + alternates: ESPN athlete gamelog (last games played)."""
import json,urllib.request,re,unicodedata,sys
UA={'User-Agent':'Mozilla/5.0'}
SP={'nba':'basketball/nba'}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
def norm(s): s=''.join(ch for ch in unicodedata.normalize('NFKD',s or '') if not unicodedata.combining(ch)); s=re.sub(r"[.'’]","",s.lower()); s=re.sub(r"-"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv)\b","",s); return ' '.join(s.split())
pk=json.load(open('pick.json')); xs=pk['pick']+pk['alts']
sb={lg:json.load(open(f'sb_{lg}.json')) for lg in SP}
tid={}
for lg in SP:
  for e in sb[lg]['events']:
    for c in e['competitions'][0]['competitors']: tid[(lg,c['team']['abbreviation'])]=c['team']['id']
out={};rc={}
for x in xs:
  if x['league'] not in SP: continue
  lg=x['league']; key=(lg,x['team'])
  if key not in rc:
    r=get(f"https://site.api.espn.com/apis/site/v2/sports/{SP[lg]}/teams/{tid[key]}/roster"); a=r.get('athletes',[])
    if a and 'items' in a[0]: a=[i for g in a for i in g['items']]
    rc[key]={norm(i['displayName']):i['id'] for i in a}
  aid=rc[key].get(norm(x['player']))
  try:
    g=get(f"https://site.web.api.espn.com/apis/common/v3/sports/{SP[lg]}/athletes/{aid}/gamelog")
    evs=g.get('events',{})
    played=sorted([(v.get('gameDate'),v.get('atVs'),v.get('opponent',{}).get('abbreviation')) for v in evs.values()],reverse=True)[:5]
  except Exception as ex: played=str(ex)
  out[x['player']]=dict(team=x['team'],athlete_id=aid,last_games=played)
  print(x['league'],x['player'],x['team'],aid,[p[0][:10] for p in played] if isinstance(played,list) else played)
json.dump(out,open('participation.json','w'),indent=1)
# Nov 29: compare with team's last completed game (ESPN team schedule)
tl={}
for x in xs:
  if x['league']!='nba': continue
  k=x['team']
  if k not in tl:
    s=get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{tid[('nba',k)]}/schedule")
    done=[e['date'] for e in s.get('events',[]) if e['competitions'][0]['status']['type']['completed']]
    tl[k]=max(done)
  o=out[x['player']]; lp=o['last_games'][0][0] if isinstance(o['last_games'],list) and o['last_games'] else None
  # gamelog gameDate is UTC; compare same UTC date
  o['team_last_game_utc']=tl[k]; o['played_team_last']=bool(lp and lp[:10]==tl[k][:10])
  print('LASTCHK',x['player'],k,'team_last',tl[k],'player_last',lp,o['played_team_last'])
json.dump(out,open('participation.json','w'),indent=1)
