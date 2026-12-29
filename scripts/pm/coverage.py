#!/usr/bin/env python3
"""Read-only reference inspection; only PM DB mappings and coverage document written."""
import sys,json,re,sqlite3,datetime,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import collect as c

def ro(n):return sqlite3.connect(f'file:{c.DATA}/{n}.db?mode=ro',uri=True)
def norm(x):return re.sub('[^a-z0-9]','',str(x).lower())
def sport(x):return {'basketball_nba':'NBA','americanfootball_nfl':'NFL','icehockey_nhl':'NHL'}.get(x,str(x).upper())
def aliases(team,abbr=''):
 parts=team.split();return {norm(team),norm(abbr),norm(parts[-1]),norm(' '.join(parts[:-1]))}-{''}
refs=[]; evidence=[]
for dbname in ['master','snapshots','game_lines','odds_hist']:
 db=ro(dbname)
 if dbname=='master':
  events=db.execute("select league,event_id,start_utc,home,away,home_abbr,away_abbr from events where start_utc>='2026-10-14'").fetchall()
  have={x[0] for x in db.execute("select distinct event_id from quotes where book='Pinnacle' and fetched_at>='2026-10-14'")}
  reference='master:Pinnacle'
 elif dbname=='snapshots':
  events=db.execute("select distinct league,event_id,start_utc,home,away,home_abbr,away_abbr from event_snapshot where start_utc>='2026-10-14'").fetchall()
  have={x[0] for x in db.execute("select distinct event_id from line_snapshot where source='Pinnacle'")};reference='snapshots:Pinnacle'
 elif dbname=='game_lines':
  events=[(*r,'','') for r in db.execute("select sport,event_key,game_date,home,away from game_events where season>=2024")]
  have={x[0] for x in db.execute("select distinct event_key from game_lines where source='nflverse' and is_close=1")};reference='game_lines:nflverse_close'
 else:
  events=[(*r,'','') for r in db.execute('select sport,event_id,commence_time,home,away from events')]
  have={x[0] for x in db.execute("select distinct event_id from prop_lines where book not like '%draftkings%'")};reference='odds_hist:props_non_DK'
 evidence.append(f'{reference}: {len(have)} event IDs with reference rows (not necessarily matching market kind/line or decision time).')
 for sp,eid,ts,home,away,ha,aa in events:
  if eid not in have or not ts:continue
  refs.append((sport(sp),eid,ts,aliases(home,ha),aliases(away,aa),reference))
 db.close()
index=collections.defaultdict(list)
for r in refs:index[(r[0],r[2][:10])].append(r)
count=0; match_cache={}
for v,id,event,sp,kind,ts,meta in c.DB.execute('select venue,market_id,event_id,sport,kind,game_start,metadata from pm_markets').fetchall():
 m=json.loads(meta)
 if not ts:
  ts=m.get('gameStartTime') or m.get('occurrence_datetime')
  if not ts:
   match=re.search(r'-(\d{2}[A-Z]{3}\d{2})',event or '')
   if match:
    try:ts=datetime.datetime.strptime(match.group(1),'%y%b%d').date().isoformat()
    except ValueError:continue
   else:continue
 text=norm(' '.join(str(m.get(k,'')) for k in ['title','event','question','description','rules_primary']))
 cachekey=(v,event,sp,ts[:10],kind=='prop')
 candidates=collections.defaultdict(list)
 for daydelta in (() if cachekey in match_cache else (-1,0,1)):
  try:day=(datetime.date.fromisoformat(ts[:10])+datetime.timedelta(days=daydelta)).isoformat()
  except:continue
  for r in index.get((sp,day),[]):
   if kind!='prop' and r[5].startswith('odds_hist'):continue
   both=any(len(a)>=4 and a in text for a in r[3]) and any(len(a)>=4 and a in text for a in r[4])
   tickerpair=any(a+b in norm(event) or b+a in norm(event) for a in r[3] for b in r[4] if 2<=len(a)<=3 and 2<=len(b)<=3)
   if both or tickerpair:candidates[r[5]].append(r)
 if cachekey in match_cache:candidates=match_cache[cachekey]
 else:match_cache[cachekey]=candidates
 for reference,rs in candidates.items():
  unique={r[1]:r for r in rs}
  if len(unique)!=1:continue
  r=next(iter(unique.values()));dated=reference.startswith('game_lines')
  confidence=.9 if dated else .95
  c.DB.execute('insert or replace into map_events values(?,?,?,?,?,?,?)',(v,id,sp,r[1],'unique-team-pair/date; candidate needs rule/line/time validation',confidence,reference));count+=1
  if count%100==0:c.DB.commit()
c.DB.commit()
lines=['# PM data coverage','',f'Coverage snapshot {c.now()}; acquisition may still be running. Counts only; no outcomes joined to prices.','',
'All mappings are candidate event links, not proof of a sharp quote at a decision time. Confidence <0.99 is excluded from confirmatory scoring pending rule/line/team/time validation. No fuzzy result-based matching.','',
'|Venue|Sport|Kind|Season (beginning year)|Markets/tokens|With bid+ask|With trades|Sharp event candidates (reference counts)|Verified starts|Pregame rows / markets with rows|',
'|---|---|---|---|---:|---:|---:|---|---:|---|']
for v,sp,kind,season,n in c.DB.execute('select venue,sport,kind,season,count(*) from pm_markets group by 1,2,3,4 order by 1,2,3,4'):
 args=(v,sp,kind,season)
 prefix='from pm_markets m where venue=? and sport=? and kind=? and season=?'
 ba=c.DB.execute('select count(*) '+prefix+' and exists(select 1 from pm_prices p where p.venue=m.venue and p.market_id=m.market_id and yes_bid is not null and yes_ask is not null)',args).fetchone()[0]
 tr=c.DB.execute('select count(*) '+prefix+' and exists(select 1 from pm_trades t where t.venue=m.venue and t.market_id=m.market_id)',args).fetchone()[0]
 mappings=list(c.DB.execute('select reference,count(distinct e.market_id) from map_events e join pm_markets m on e.venue=m.venue and e.market_id=m.market_id where m.venue=? and m.sport=? and m.kind=? and m.season=? group by reference',args))
 pre=c.DB.execute("select count(*),count(distinct p.market_id) from pm_prices p join pm_markets m on m.venue=p.venue and m.market_id=p.market_id where m.venue=? and m.sport=? and m.kind=? and m.season=? and m.game_start is not null and p.ts between unixepoch(m.game_start)-21600 and unixepoch(m.game_start)",args).fetchone()
 lines.append(f'|{v}|{sp}|{kind}|{season or "unknown"}|{n}|{ba}|{tr}|'+('; '.join(f'{k}={n}' for k,n in mappings) or '0')+f'|0 (source starts unverified)|{pre[0]} / {pre[1]} source-start-window only|')
lines+=['','## References inspected read-only','',*evidence,'',
'NFL game_lines sources verified: nflverse and espn_cached only. nflverse close is date-only: no contemporaneous strategy inference. Recorder overlap is recent (2026-10-21 at inspection), likely underpowered. odds_hist mappings are event-only and require exact player/stat/line matching before use. No Odds API or DraftKings network requests.',
'', '## Acquisition bounds and limitations','',
'Kalshi cap 30,000 total HTTP attempts; Polymarket cap 10,000 (persistent ledger counts attempts and retries). Discovery retains original broad-series probe data as extra coverage, but subsequent discovery prioritizes GAME/SPREAD/TOTAL and two prop series per sport. Kalshi max 50 pages/series/tier; Polymarket pagination limits and errors retained in cache. Caps imply partial, non-exhaustive coverage. Histories prioritized for outcomes; up to 45 days hourly plus final 24h minute candles relative to market close, which is NOT kickoff. Trades include both historical and live API tiers; pagination truncation is not full history. Gamma tokens count separately, not unique games.',
'', 'Polymarket history has only time/price; bid/ask NULL. Current /book or metadata bestAsk is never backfilled into history. Some sports minimum order sizes exceed one share, independently making size-1 tests ineligible. Historical depth/size and dated fees remain unverified. Kalshi occurrence_datetime is a source kickoff candidate, not yet independently verified. Polymarket result is set only with resolved status and exact 0/1 outcome price; other settlements remain unknown. Source metadata and rules are retained for validation.',
'', '## Requests made (direct HTTP, includes failures/retries)','', '|Venue/category|Status|Attempts|','|---|---:|---:|']
for v,status,n in c.DB.execute('select venue,status,count(*) from requests group by 1,2'):lines.append(f'|{v}|{status}|{n}|')
lines+=['','External documentation discovery: one successful Firecrawl search; six successful scrapes (price-history, limits, fees, terms x2, Kalshi limits); one schema-rejected scrape call and one schema-rejected search made no retrieval. These are separate from direct HTTP totals.','', 'Two initial connectivity probes were not cached or included in the ledger: add 2 to direct totals (see access document). Refresh: `MB_DATA_DIR=/workspace/master-betting/data python3 scripts/pm/coverage.py`. No strategy-analysis command exists.']
(c.ROOT/'research/edge_lab/PM_DATA.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({'candidate_links':count,'requests':list(c.DB.execute('select venue,count(*) from requests group by venue'))}))
