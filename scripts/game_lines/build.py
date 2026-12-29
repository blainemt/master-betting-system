"""Phase 1 ingestion only. Never compares a score to a line; no analysis entrypoint."""
import csv,datetime as dt,hashlib,json,pathlib,re,sqlite3
from zoneinfo import ZoneInfo
from fetch import ROOT
DATA=pathlib.Path('/workspace/master-betting/data');OUT=pathlib.Path('research/edge_lab');OUT.mkdir(exist_ok=True)
DB=DATA/'game_lines.db'
if DB.exists():raise SystemExit('Refusing to overwrite existing game_lines.db')
c=sqlite3.connect(DB)
c.executescript('''
CREATE TABLE game_events(event_key TEXT PRIMARY KEY,sport TEXT,season INTEGER,game_date TEXT,home TEXT,away TEXT,source_event_id TEXT,completed INTEGER);
CREATE TABLE game_lines(sport TEXT,season INTEGER,game_date TEXT,event_key TEXT,home TEXT,away TEXT,book_or_source TEXT,market TEXT,line REAL,home_price REAL,away_price REAL,over_price REAL,under_price REAL,is_open INTEGER,is_close INTEGER,source TEXT,source_url TEXT,fetched_at TEXT,sha256 TEXT,price_assumed INTEGER,closing_status TEXT,notes TEXT,UNIQUE(event_key,book_or_source,market,is_open,is_close,source));
CREATE TABLE game_results(sport TEXT,event_key TEXT PRIMARY KEY,home_score REAL,away_score REAL,h1_home REAL,h1_away REAL,period_scores_json TEXT,ot INTEGER);
CREATE TABLE game_context(event_key TEXT PRIMARY KEY,features_json TEXT);
CREATE TABLE provenance(source TEXT,url TEXT PRIMARY KEY,robots_status TEXT,terms_note TEXT,rows INTEGER,fetched_at TEXT,sha256 TEXT,price_note TEXT);
CREATE TABLE raw_manifest(path TEXT PRIMARY KEY,url TEXT,fetched_at TEXT,sha256 TEXT,status INTEGER);
CREATE INDEX lines_event ON game_lines(event_key); CREATE INDEX lines_coverage ON game_lines(sport,season,market,is_open,is_close,price_assumed);
''')
now=dt.datetime.now(dt.timezone.utc).isoformat();manifest=[];aliases={};events={};contexts={};rejected={}
def num(x):
 try:
  n=float(x);return n if abs(n)<1e7 else None
 except (TypeError,ValueError):return None
def price(x):
 n=num(x);return n if n is not None and abs(n)>=100 else None
NHL_CODES='ANA ARI BOS BUF CGY CAR CHI COL CBJ DAL DET EDM FLA LAK MIN MTL NSH NJD NYI NYR OTT PHI PIT SJS SEA STL TBL TOR VAN VGK WSH WPG ATL UTA'.split()
NHL_FULL=dict(zip('Anaheim Ducks|Arizona Coyotes|Boston Bruins|Buffalo Sabres|Calgary Flames|Carolina Hurricanes|Chicago Blackhawks|Colorado Avalanche|Columbus Blue Jackets|Dallas Stars|Detroit Red Wings|Edmonton Oilers|Florida Panthers|Los Angeles Kings|Minnesota Wild|Montreal Canadiens|Nashville Predators|New Jersey Devils|New York Islanders|New York Rangers|Ottawa Senators|Philadelphia Flyers|Pittsburgh Penguins|San Jose Sharks|Seattle Kraken|St. Louis Blues|Tampa Bay Lightning|Toronto Maple Leafs|Vancouver Canucks|Vegas Golden Knights|Washington Capitals|Winnipeg Jets|Atlanta Thrashers|Utah Hockey Club'.split('|'),NHL_CODES))
NHL_ALIASES={'Arizonas':'ARI','Phoenix':'ARI','SeattleKraken':'SEA','St.Louis':'STL','Tampa':'TBL','Tampa Bay':'TBL','WinnipegJets':'WPG','NY Islanders':'NYI'}
def slug(s):
 s=s.replace('LA Clippers','Los Angeles Clippers');return re.sub('[^a-z0-9]','',s.lower())
def event(sport,season,date,home,away,sid,complete):
 if sport=='NHL':home=NHL_FULL.get(home,NHL_ALIASES.get(home,home));away=NHL_FULL.get(away,NHL_ALIASES.get(away,away))
 date=date[:10];key=f'{sport.lower()}:{date}:{slug(away)}@{slug(home)}';events[key]=(key,sport,int(season),date,home,away,str(sid),int(complete));aliases[sport,str(sid)]=key;return key
def context(key,features):contexts.setdefault(key,{}).update(features)
def meta_local(p,url):
 b=p.read_bytes();m={'url':url,'sha256':hashlib.sha256(b).hexdigest(),'fetched_at':dt.datetime.fromtimestamp(p.stat().st_mtime,dt.timezone.utc).isoformat(),'file':str(p),'status':200};manifest.append(m);return m
metas={}
for p in ROOT.glob('*.meta.json'):
 m=json.loads(p.read_text());metas[m['url']]=m;manifest.append(m)
def prov(source,m,terms,rows=0,prices='',robots=None):
 host=re.sub(r'^https?://','',m['url']).split('/')[0];rp=ROOT/('robots_'+host+'.json')
 status=robots or (f"robots HTTP {json.loads(rp.read_text())['meta']['status']} (see raw cache)" if rp.exists() else 'cache-only; no network requests')
 c.execute('INSERT OR REPLACE INTO provenance VALUES(?,?,?,?,?,?,?,?)',(source,m['url'],status,terms,rows,m['fetched_at'],m.get('sha256'),prices))
def line(key,market,value,hp,ap,op,up,isopen,isclose,source,book,m,status,notes=''):
 if market!='moneyline' and num(value) is None:return
 if market=='moneyline' and price(hp) is None and price(ap) is None:return
 e=events[key];hp,ap,op,up=map(price,[hp,ap,op,up]);assumed=int((op is None or up is None) if market in ('total','h1_total','h2_total','team_total_home','team_total_away') else (hp is None or ap is None))
 c.execute('INSERT OR IGNORE INTO game_lines VALUES('+','.join('?'*22)+')',(e[1],e[2],e[3],key,e[4],e[5],book,market,num(value),hp,ap,op,up,isopen,isclose,source,m['url'],m['fetched_at'],m['sha256'],assumed,status,notes))
def results(key,sport,hs,aws,h1h=None,h1a=None,periods=None,ot=None):
 if num(hs) is not None and num(aws) is not None:c.execute('INSERT OR REPLACE INTO game_results VALUES(?,?,?,?,?,?,?,?)',(sport,key,num(hs),num(aws),h1h,h1a,json.dumps(periods) if periods else None,ot))
# nflverse: dictionary spread_line positive=home favorite; normalize home handicap=-spread_line.
u='https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv';m=metas[u];n=0
for r in csv.DictReader((ROOT/m['file']).read_text().splitlines()):
 complete=num(r['home_score']) is not None and num(r['away_score']) is not None
 key=event('NFL',r['season'],r['gameday'],r['home_team'],r['away_team'],r['game_id'],complete)
 if r.get('espn'):aliases['NFL',r['espn']]=key
 context(key,{k:r.get(k) or None for k in ['away_rest','home_rest','referee','temp','wind','roof','surface','stadium','stadium_id','div_game','week','game_type','location','gametime','away_coach','home_coach']})
 results(key,'NFL',r['home_score'],r['away_score'],ot=num(r['overtime']))
 # nflfastR NEWS explicitly documents spread_line and total_line as closing; ML timing remains unspecified.
 before=c.total_changes
 sl=num(r['spread_line'])
 line(key,'spread',-sl if sl is not None else None,r['home_spread_odds'],r['away_spread_odds'],None,None,0,int(complete),'nflverse','nflverse',m,'documented_close' if complete else 'scheduled_not_closed','Home handicap negates nflverse spread_line; closing definition: nflfastR NEWS; source does not provide quote timestamps')
 line(key,'total',r['total_line'],None,None,r['over_odds'],r['under_odds'],0,int(complete),'nflverse','nflverse',m,'documented_close' if complete else 'scheduled_not_closed','Closing total definition: nflfastR NEWS; price fields stored exactly as posted')
 line(key,'moneyline',None,r['home_moneyline'],r['away_moneyline'],None,None,0,0,'nflverse','nflverse',m,'source_final_unverified_close')
 n+=c.total_changes-before
prov('nflverse',m,'Public research dataset explicitly offered by README/load_schedules; nfldata API reports no license. Attribution retained; redistribution rights not asserted. nflreadr code MIT does not license upstream data.',n,'Actual posted fields where present; no imputation. nflfastR NEWS documents spread/total closing lines; moneyline closing timing unspecified; no opens. Scheduled future rows not marked close.')
# Cache scoreboard identity/period data only. No score-versus-market calculations.
def espn_event(sport,e,season=None,m=None):
 try:
  comp=e['competitions'][0];teams={x['homeAway']:x for x in comp['competitors']};h,a=teams['home'],teams['away'];date=e.get('date',comp.get('date'));sy=season or e.get('season',{}).get('year') or int(date[:4]);sy=int(sy)-(1 if sport in ('NBA','NHL') else 0)
  done=comp.get('status',e.get('status',{})).get('type',{}).get('completed',False)
  if not done:done=comp.get('status',e.get('status',{})).get('type',{}).get('state')=='post'
  key=aliases.get((sport,str(e['id'])))
  if key and sport=='NFL':
   old=events[key];events[key]=(*old[:7],int(done))
  else:key=event(sport,sy,dt.datetime.fromisoformat(date.replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat(),h['team'].get('displayName',h['team'].get('name')),a['team'].get('displayName',a['team'].get('name')),e['id'],done)
  def ps(t):return [num(x.get('value',x.get('displayValue'))) for x in t.get('linescores',[])]
  hp,ap=ps(h),ps(a);h1h=sum(hp[:2]) if len(hp)>=4 and None not in hp[:2] else None;h1a=sum(ap[:2]) if len(ap)>=4 and None not in ap[:2] else None
  if done:results(key,sport,h.get('score'),a.get('score'),h1h,h1a,{'home':hp,'away':ap},int(len(hp)>(3 if sport=='NHL' else 4)) if hp else None)
  context(key,{'venue':comp.get('venue'),'neutral_site':comp.get('neutralSite'),'start_utc':date,'season_type':e.get('season',{}).get('type'),'period_source':m['url'] if m else 'local cache'})
  return key
 except (KeyError,TypeError,ValueError):return None
local_counts={}
for p in sorted((DATA/'raw/games_v2').glob('espn_*.json')):
 try:
  sport=next((s for s in ['NBA','NFL','NHL'] if f'espn_{s.lower()}_' in p.name),None)
  if not sport:continue
  d=json.loads(p.read_text());m=meta_local(p,f'https://site.api.espn.com/apis/site/v2/sports/'+{'NBA':'basketball/nba','NFL':'football/nfl','NHL':'hockey/nhl'}[sport]+'/scoreboard?dates='+p.stem.split('_',2)[2].replace('-',''))
  for e in d.get('events',[]):espn_event(sport,e,m=m)
  local_counts[sport]=local_counts.get(sport,0)+1
 except (ValueError,KeyError):pass
for p in sorted((DATA/'raw/nba_v2/box').glob('*.json')):
 d=json.loads(p.read_text());h=d.get('header',{});m=meta_local(p,'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+p.stem)
 key=espn_event('NBA',h,season=h.get('season',{}).get('year'),m=m)
 if key:context(key,{'box_cache':str(p)})
# NHL cached boxscores: starter flags are retrospective and not proof of pregame announcement.
for p in sorted((DATA/'raw/nhl_v2/box').glob('*.json')):
 d=json.loads(p.read_text());h,a=d['homeTeam'],d['awayTeam'];key=event('NHL',int(str(d['season'])[:4]),d['gameDate'],h['abbrev'],a['abbrev'],d['id'],d.get('gameState') in ['OFF','FINAL']);m=meta_local(p,f'https://api-web.nhle.com/v1/gamecenter/{d["id"]}/boxscore')
 results(key,'NHL',h.get('score'),a.get('score'),ot=int(d.get('periodDescriptor',{}).get('periodType') in ('OT','SO')))
 features={'start_utc':d.get('startTimeUTC'),'venue':d.get('venue'),'venue_utc_offset':d.get('venueUTCOffset'),'season_type':d.get('gameType'),'goalie_announcement_pregame':'UNKNOWN','source_url':m['url']}
 for side in ['homeTeam','awayTeam']:
  features[side+'_starting_goalies']=[{'id':g['playerId'],'name':g.get('name')} for g in d.get('playerByGameStats',{}).get(side,{}).get('goalies',[]) if g.get('starter')]
 context(key,features)
# ESPN existing cached odds: explicit open/close objects only; completed games required for close.
espn_imports=0
for p in sorted((DATA/'outside_models/espn_cache').glob('*.json')):
 try:d=json.loads(p.read_text())
 except ValueError:continue
 u=d.get('url','');sport=next((s for s in ['NFL','NBA','NHL'] if '/leagues/'+s.lower()+'/' in u or '/'+s.lower()+'/scoreboard' in u),None)
 if not sport:continue
 m=meta_local(p,u);r=d.get('response',{})
 if '/scoreboard' in u:
  for e in r.get('events',[]):espn_event(sport,e,m=m)
 if '/odds' not in u:continue
 match=re.search(r'/events/(\d+)',u);key=aliases.get((sport,match.group(1))) if match else None
 if not key:rejected['espn_unmatched_event']=rejected.get('espn_unmatched_event',0)+1;continue
 before=c.total_changes
 for o in r.get('items',[r]):
  book=o.get('provider',{}).get('name','ESPN unknown provider')
  for phase in ['open','close']:
   if phase=='close' and not events[key][7]:continue
   ho=o.get('homeTeamOdds',{}).get(phase,{});ao=o.get('awayTeamOdds',{}).get(phase,{});to=o.get(phase,{})
   def v(z,k):return z.get(k,{}).get('american') if isinstance(z.get(k),dict) else None
   line(key,'spread',v(ho,'pointSpread'),v(ho,'spread'),v(ao,'spread'),None,None,int(phase=='open'),int(phase=='close'),'espn_cached',book,m,'explicit_'+phase,'Cached only; provider name retained; no provider or ESPN odds network fetch')
   line(key,'total',v(to,'total'),None,None,v(to,'over'),v(to,'under'),int(phase=='open'),int(phase=='close'),'espn_cached',book,m,'explicit_'+phase)
   line(key,'moneyline',None,v(ho,'moneyLine'),v(ao,'moneyLine'),None,None,int(phase=='open'),int(phase=='close'),'espn_cached',book,m,'explicit_'+phase)
 rows=c.total_changes-before;espn_imports+=rows
 prov('espn_cached',m,'Existing local response only. robots 403 blocks new core API requests. Provider can be DraftKings: cache reuse only, never fetched.',rows,'Actual explicit American prices only; no top-level current odds promoted to close.',robots='cache-only; core robots HTTP 403; no new odds requests')
# Additional mirrors ingested by extension below.
# Public mirror: source explicitly labels open/close; raw archive plus MIT notice retained.
NBA_NAMES='Atlanta Hawks|Boston Celtics|Brooklyn Nets|Charlotte Hornets|Chicago Bulls|Cleveland Cavaliers|Dallas Mavericks|Denver Nuggets|Detroit Pistons|Golden State Warriors|Houston Rockets|Indiana Pacers|Los Angeles Clippers|Los Angeles Lakers|Memphis Grizzlies|Miami Heat|Milwaukee Bucks|Minnesota Timberwolves|New Orleans Pelicans|New York Knicks|Oklahoma City Thunder|Orlando Magic|Philadelphia 76ers|Phoenix Suns|Portland Trail Blazers|Sacramento Kings|San Antonio Spurs|Toronto Raptors|Utah Jazz|Washington Wizards'.split('|')
nba={slug(x.split()[-1]):x for x in NBA_NAMES};nba.update({'goldenstate':'Golden State Warriors','newjersey':'New Jersey Nets','seventysixers':'Philadelphia 76ers','trailblazers':'Portland Trail Blazers','supersonics':'Seattle SuperSonics','bobcats':'Charlotte Bobcats','hornets':'Charlotte Hornets','nets':'Brooklyn Nets'})
nhl=dict(x.split(':') for x in 'Ducks:ANA|Coyotes:ARI|Bruins:BOS|Sabres:BUF|Flames:CGY|Hurricanes:CAR|Blackhawks:CHI|Avalanche:COL|BlueJackets:CBJ|Stars:DAL|RedWings:DET|Oilers:EDM|Panthers:FLA|Kings:LAK|Wild:MIN|Canadiens:MTL|Predators:NSH|Devils:NJD|Islanders:NYI|Rangers:NYR|Senators:OTT|Flyers:PHI|Penguins:PIT|Sharks:SJS|Kraken:SEA|Blues:STL|Lightning:TBL|MapleLeafs:TOR|Canucks:VAN|GoldenKnights:VGK|Capitals:WSH|Jets:WPG|Thrashers:ATL'.split('|'));nhl={slug(k):v for k,v in nhl.items()}
nfl=dict(x.split(':') for x in 'Cardinals:ARI|Falcons:ATL|Ravens:BAL|Bills:BUF|Panthers:CAR|Bears:CHI|Bengals:CIN|Browns:CLE|Cowboys:DAL|Broncos:DEN|Lions:DET|Packers:GB|Texans:HOU|Colts:IND|Jaguars:JAX|Chiefs:KC|Raiders:LV|Chargers:LAC|Rams:LA|Dolphins:MIA|Vikings:MIN|Patriots:NE|Saints:NO|Giants:NYG|Jets:NYJ|Eagles:PHI|Steelers:PIT|49ers:SF|Seahawks:SEA|Buccaneers:TB|Titans:TEN|Redskins:WAS|Washington:WAS|Commanders:WAS|FootballTeam:WAS'.split('|'));nfl={slug(k):v for k,v in nfl.items()}
franchise={'OAK':'LV','SD':'LAC','STL':'LA','LAR':'LA','WSH':'WAS'}
nfl_lookup={(e[3],franchise.get(e[4],e[4]),franchise.get(e[5],e[5])):k for k,e in events.items() if e[1]=='NFL'}
mirror_counts={};unknown=[]
# SBR-derived mirror dropped 2026-10-21 (SBR terms forbid reuse without consent); never re-ingest.
for sport in []:
 u=f'https://raw.githubusercontent.com/flancast90/sportsbookreview-scraper/main/data/{sport.lower()}_archive_10Y.json';m=metas.get(u)
 if not m or m['status']!=200:continue
 before=c.total_changes
 for r in json.loads((ROOT/m['file']).read_text()):
  h,a=r.get('home_team'),r.get('away_team')
  if not isinstance(h,str) or not isinstance(a,str):
   rejected[sport+'_invalid_team']=rejected.get(sport+'_invalid_team',0)+1;continue
  try:date=dt.datetime.strptime(str(int(r['date'])),'%Y%m%d').date().isoformat();sy=int(r['season'])
  except (ValueError,TypeError):
   rejected[sport+'_invalid_date']=rejected.get(sport+'_invalid_date',0)+1;continue
  if sport=='NBA':
   h=nba.get(slug(h),h);a=nba.get(slug(a),a)
   if sy==2011:h=h.replace('Brooklyn Nets','New Jersey Nets');a=a.replace('Brooklyn Nets','New Jersey Nets')
  if sport=='NHL':h=nhl.get(slug(h),NHL_ALIASES.get(h,h));a=nhl.get(slug(a),NHL_ALIASES.get(a,a))
  if sport=='NFL':
   h=nfl.get(slug(h),h);a=nfl.get(slug(a),a);key=nfl_lookup.get((date,h,a))
   if key:h,a=events[key][4:6]
  else:key=None
  key=key or event(sport,sy,date,h,a,f'mirror:{date}:{a}@{h}',True)
  # Keep malformed 2H values in raw only, not normalized lines.
  for phase in ['open','close']:
   sl=num(r.get('home_'+phase+'_spread'));hp=r.get('home_'+phase+'_spread_odds');ap=r.get('away_'+phase+'_spread_odds')
   if sport=='NHL' and (sl not in [-1.5,1.5] or not price(hp) or not price(ap)):sl=None
   if sport in ('NBA','NFL') and sl is not None and abs(sl)>(40 if sport=='NBA' else 30):
    rejected[sport+'_implausible_spread']=rejected.get(sport+'_implausible_spread',0)+1;sl=None
   line(key,'spread',sl,hp,ap,None,None,int(phase=='open'),int(phase=='close'),'finned_mirror','SBR archive via flancast90',m,'source_labeled_'+phase,'NBA/NFL spread sign inferred by upstream converter from closing ML; crossing moves cannot be verified from mirror alone')
   tv=num(r.get(phase+'_over_under'))
   if tv is not None and not ((sport=='NBA' and 100<=tv<=350) or (sport=='NFL' and 20<=tv<=100) or (sport=='NHL' and 3<=tv<=10)):tv=None
   line(key,'total',tv,None,None,None,None,int(phase=='open'),int(phase=='close'),'finned_mirror','SBR archive via flancast90',m,'source_labeled_'+phase,'No spread/total juice for NBA/NFL; NHL single totals juice side ambiguous, retained raw only')
   line(key,'moneyline',None,r.get('home_'+phase+'_ml'),r.get('away_'+phase+'_ml'),None,None,int(phase=='open'),int(phase=='close'),'finned_mirror','SBR archive via flancast90',m,'source_labeled_'+phase,'NBA/NFL spread sign inferred by upstream converter from closing ML; crossing moves cannot be verified from mirror alone')
  periods={}
  for side in ['home','away']:
   periods[side]=[num(r.get(side+'_'+period)) for period in (['1stPeriod','2ndPeriod','3rdPeriod'] if sport=='NHL' else ['1stQtr','2ndQtr','3rdQtr','4thQtr'])]
  hp,ap=periods['home'],periods['away'];h1h=sum(hp[:2]) if sport!='NHL' and None not in hp[:2] else None;h1a=sum(ap[:2]) if sport!='NHL' and None not in ap[:2] else None
  # Do not infer OT from scoring comparisons in Phase 1.
  results(key,sport,r.get('home_final'),r.get('away_final'),h1h,h1a,periods)
  context(key,{'mirror_url':u,'mirror_season':sy,'season_type_from_mirror':'UNKNOWN','half_market_quality':'2H parsing unverified; quarantined in raw'})
 mirror_counts[sport]=c.total_changes-before
 prov('finned_mirror',m,'MIT notice in README/LICENSE.md retained; pre-scraped data explicitly offered. README calls origin sportsbookreview.com; format resembles older SBR Online. Upstream rights/precise book/time not independently verified. No upstream SBR scraping performed.',c.execute('SELECT count(*) FROM game_lines WHERE source_url=?',(u,)).fetchone()[0],'Moneyline and valid NHL puck-line prices actual; NBA/NFL spread/total prices absent. NHL total juice side ambiguous; no price assigned.')
# Restore aliases overwritten by repeated cached event metadata where NFL schedule provides canonical identity.
# Rest from cached schedule only; no fitted outcomes or result comparisons.
scheduled={}
for k,e in sorted(events.items(),key=lambda x:(x[1][3],x[0])):
 for side,team in [('home',e[4]),('away',e[5])]:
  t=(e[1],team);previous=scheduled.get(t)
  if previous and previous[0]<e[3]:
   days=(dt.date.fromisoformat(e[3])-dt.date.fromisoformat(previous[0])).days
   context(k,{side+'_days_since_cached_game':days,side+'_b2b_cached':days==1,side+'_previous_cached_event':previous[1],'rest_schedule_completeness':'unverified; offseason breaks and missing games must be checked before use'})
  scheduled[t]=(e[3],k)
c.executemany('INSERT OR REPLACE INTO game_events VALUES(?,?,?,?,?,?,?,?)',events.values())
c.executemany('INSERT OR REPLACE INTO game_context VALUES(?,?)',[(k,json.dumps(v,sort_keys=True)) for k,v in contexts.items()])
# Every fetched response and every reused local input receives a hash; metadata-only network responses count zero rows.
for u,m in metas.items():
 if not c.execute('SELECT 1 FROM provenance WHERE url=?',(u,)).fetchone():
  note='Discovery/docs/robots/terms only; no normalized lines.'
  if 'sportsbookreviewsonline' in u:note+=' Terms prohibit use/reproduction without express consent; spreadsheets skipped.'
  if 'OddsData.sqlite' in u:note+=' Raw mirror quarantined: no license found and close timing/sign not documented; not ingested.'
  prov('source_check',m,note)
for name,count in local_counts.items():
 prov('espn_scoreboard_cache',{'url':'local-cache:raw/games_v2/'+name.lower(),'fetched_at':now},'Existing local cache only; no fetch; per-file input hashes in raw_manifest.',count,'No odds imported')
prov('nba_box_cache',{'url':'local-cache:raw/nba_v2/box','fetched_at':now},'Existing local cache; half/period scores only; per-file hashes in raw_manifest.',len(list((DATA/'raw/nba_v2/box').glob('*.json'))))
prov('nhl_box_cache',{'url':'local-cache:raw/nhl_v2/box','fetched_at':now},'Existing local cache; robots API host checked (200 allowed). Retrospective starters, not pregame confirmations.',len(list((DATA/'raw/nhl_v2/box').glob('*.json'))))
for m in manifest:c.execute('INSERT OR REPLACE INTO raw_manifest VALUES(?,?,?,?,?)',(m['file'],m['url'],m['fetched_at'],m['sha256'],m['status']))
(ROOT/'reused_inputs_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
c.commit()
assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
assert c.execute('SELECT count(*) FROM game_lines WHERE event_key NOT IN (SELECT event_key FROM game_events)').fetchone()[0]==0
assert c.execute('SELECT count(*) FROM game_lines WHERE is_open=1 AND is_close=1').fetchone()[0]==0
# Coverage is metadata only; no query combines results with lines.
coverage=[dict(zip(['sport','season','market','phase','prices','rows','games'],r)) for r in c.execute("SELECT sport,season,market,CASE WHEN is_open THEN 'open' WHEN is_close THEN 'close (source label)' ELSE 'final, close unverified' END,CASE WHEN price_assumed THEN 'absent/partial' ELSE 'actual both sides' END,count(*),count(DISTINCT event_key) FROM game_lines GROUP BY 1,2,3,4,5 ORDER BY 1,2,3,4,5")]
(OUT/'game_lines_coverage.json').write_text(json.dumps(coverage,indent=2)+'\n')
with (OUT/'game_lines_coverage.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(coverage[0]));w.writeheader();w.writerows(coverage)
summary={'database':str(DB),'lines':c.execute('SELECT count(*) FROM game_lines').fetchone()[0],'events':len(events),'results':c.execute('SELECT count(*) FROM game_results').fetchone()[0],'context':len(contexts),'manifest_files':len(manifest),'espn_cached_lines':espn_imports,'rejected':rejected,'phase':'1 data only; no outcome-versus-line calculations','checks':['integrity_check ok','all lines reference events','open and close mutually exclusive']}
(OUT/'game_lines_ingestion.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary))
c.close()
