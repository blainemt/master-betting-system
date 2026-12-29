
import os,sys,json,glob,time,threading,datetime as dt
import urllib.request,urllib.parse,urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import pandas as pd,numpy as np

R=Path('/workspace/master-betting')
F=R/'research/agent37_fleet'
OUT=R/'data/odds_api_historical/nfl_open_afl14'
MAX='2026-12-26'
CAP=150000
TEAMS={
'Arizona Cardinals':'ARI','Atlanta Falcons':'ATL','Baltimore Ravens':'BAL','Buffalo Bills':'BUF',
'Carolina Panthers':'CAR','Chicago Bears':'CHI','Cincinnati Bengals':'CIN','Cleveland Browns':'CLE',
'Dallas Cowboys':'DAL','Denver Broncos':'DEN','Detroit Lions':'DET','Green Bay Packers':'GB',
'Houston Texans':'HOU','Indianapolis Colts':'IND','Jacksonville Jaguars':'JAX','Kansas City Chiefs':'KC',
'Las Vegas Raiders':'LV','Oakland Raiders':'LV','Los Angeles Chargers':'LAC','Los Angeles Rams':'LAR',
'Miami Dolphins':'MIA','Minnesota Vikings':'MIN','New England Patriots':'NE','New Orleans Saints':'NO',
'New York Giants':'NYG','New York Jets':'NYJ','Philadelphia Eagles':'PHI','Pittsburgh Steelers':'PIT',
'San Francisco 49ers':'SF','Seattle Seahawks':'SEA','Tampa Bay Buccaneers':'TB','Tennessee Titans':'TEN',
'Washington Football Team':'WAS','Washington Commanders':'WAS','Washington Redskins':'WAS'}
AL={'LA':'LAR','JAC':'JAX','WSH':'WAS','LVR':'LV','OAK':'LV','SD':'LAC','STL':'LAR'}
def code(x):
 x=str(x);x=TEAMS.get(x,x);return AL.get(x,x)
BOOKS=['pinnacle','betonlineag','lowvig','bovada','draftkings','fanduel','betmgm','williamhill_us','betrivers','mybookieag']

def iso(t):return pd.Timestamp(t).tz_convert('UTC').strftime('%Y-%m-%dT%H:%M:%SZ')

def schedule():
 N=pd.read_csv(F/'jobs/afl13_stage/market/nfl_games.csv')
 N=N[(N.gameday.astype(str)<=MAX)&(N.season>=2020)].copy()
 N['start']=pd.to_datetime(N.gameday+' '+N.gametime.fillna('13:00')).dt.tz_localize('America/New_York').dt.tz_convert('UTC')
 N['h']=N.home_team.map(code);N['a']=N.away_team.map(code)
 return N

def plan():
 N=schedule()
 idx={(r.gameday,r.h,r.a):r.game_id for r in N.itertuples()}
 cov={}
 files=sorted(glob.glob(str(R/'data/odds_api_historical/game_snapshots/sport=nfl/*.parquet')))
 files+=sorted(glob.glob(str(R/'data/odds_api_historical/event_odds/sport=nfl/*/*.parquet')))
 for p in files:
  d=pd.read_parquet(p,columns=['snapshot_ts','commence_time','home_team','away_team','bookmaker','market','outcome','point','price'])
  d=d[d.market.isin(['totals','spreads'])].copy()
  if d.empty:continue
  d=d[(d.commence_time.str[:10]<=MAX)&(d.snapshot_ts.str[:10]<=MAX)]
  if d.empty:continue
  e=d.drop_duplicates(['commence_time','home_team','away_team'])
  for r in e.itertuples():
   ct=pd.Timestamp(r.commence_time);st=pd.Timestamp(r.snapshot_ts)
   lead=(ct-st).total_seconds()/3600
   if lead<=0:continue
   g=None
   for tz in ['America/New_York','America/Los_Angeles']:
    g=idx.get((ct.tz_convert(tz).strftime('%Y-%m-%d'),code(r.home_team),code(r.away_team)))
    if g:break
   if not g:continue
   sub=d[(d.commence_time==r.commence_time)&(d.home_team==r.home_team)&(d.away_team==r.away_team)]
   c=cov.setdefault(g,{'open':set(),'close':set()})
   for mk,z in sub.groupby('market'):
    # Require both sides at the same book and compatible line.
    good=False
    for bk,b in z.groupby('bookmaker'):
     names=['Over','Under'] if mk=='totals' else [r.home_team,r.away_team]
     x=b[b.outcome==names[0]];y=b[b.outcome==names[1]]
     if len(x) and len(y):
      a=x.iloc[0];bb=y.iloc[0]
      if pd.notna(a.price) and pd.notna(bb.price) and abs(a.price)>=100 and abs(bb.price)>=100:
       if (mk=='totals' and a.point==bb.point) or (mk=='spreads' and a.point==-bb.point):
        good=True;break
    if good:
     if lead>=48:c['open'].add(mk)
     if lead<=6:c['close'].add(mk)

 req={}
 def add(t,phase,gid):
  t=pd.Timestamp(t)
  assert t<=pd.Timestamp('2026-12-27T07:59:59Z')
  # Keep requested UTC date itself within cutoff.
  if t.strftime('%Y-%m-%d')>MAX:return
  k=(iso(t),phase)
  req.setdefault(k,[]).append(gid)

 for (season,week),g in N.groupby(['season','week']):
  g=g.sort_values('start')
  missing=[r for r in g.itertuples() if len(cov.get(r.game_id,{}).get('open',set()))<2]
  # Tuesday 15:00 UTC of the NFL week. Thursday games are the first games of most weeks.
  if missing:
   first=pd.Timestamp(g.gameday.min(),tz='UTC')
   # Determine Sunday of this week from the median date.
   med=pd.Timestamp(sorted(g.gameday)[len(g)//2],tz='UTC')
   # NFL week runs Tuesday through Monday.
   days_since_tue=(med.weekday()-1)%7
   tue=med-pd.Timedelta(days=days_since_tue)
   opening=tue+pd.Timedelta(hours=15)
   wed=opening+pd.Timedelta(days=1)
   for r in missing:
    t=opening if opening<r.start-pd.Timedelta(hours=24) else r.start-pd.Timedelta(days=4)
    add(t,'open',r.game_id)
  for r in g.itertuples():
   if len(cov.get(r.game_id,{}).get('close',set()))<2:
    add(r.start-pd.Timedelta(minutes=5),'close',r.game_id)

 rows=[dict(date=k[0],phase=k[1],games=v) for k,v in req.items()]
 rows.sort(key=lambda x:(x['phase']!='open',x['date']))
 summary={}
 for season,g in N.groupby('season'):
  summary[str(season)]=dict(games=len(g),
   existing_open=sum(len(cov.get(x,{}).get('open',set()))==2 for x in g.game_id),
   existing_close=sum(len(cov.get(x,{}).get('close',set()))==2 for x in g.game_id))
 print(json.dumps(summary,indent=1))
 print('requests',len(rows),pd.Series([r['phase'] for r in rows]).value_counts().to_dict(),'max credits',len(rows)*40)
 return rows,summary

lock=threading.Lock()
state=dict(used=0,reserved=0,remaining=None,requests=0,stop=False)

def flatten(data,requested,phase):
 rows=[]
 snap=data.get('timestamp')
 if not snap:return rows
 st=pd.Timestamp(snap)
 if st.tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')>MAX:return rows
 for e in data.get('data') or []:
  ct=pd.Timestamp(e['commence_time'])
  if ct.tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')>MAX:continue
  if st>=ct:continue
  for b in e.get('bookmakers',[]):
   for m in b.get('markets',[]):
    if m.get('key') not in ['spreads','totals','h2h']:continue
    for o in m.get('outcomes',[]):
     rows.append(dict(sport='nfl',phase=phase,kind=phase,snapshot_ts=snap,requested_date=requested,
       event_id=e['id'],commence_time=e['commence_time'],home_team=e['home_team'],away_team=e['away_team'],
       bookmaker=b['key'],book_last_update=b.get('last_update'),market=m['key'],
       market_last_update=m.get('last_update'),outcome=o.get('name'),
       point=float(o['point']) if o.get('point') is not None else np.nan,
       price=float(o['price']) if o.get('price') is not None else np.nan))
 return rows

def fetch(r):
 OUT.mkdir(parents=True,exist_ok=True)
 name=r['phase']+'_'+r['date'].replace('-','').replace(':','')
 dest=OUT/(name+'.json')
 if dest.exists():return 0
 key=os.environ.get('ODDS_API_KEY')
 if not key:raise RuntimeError('ODDS_API_KEY unavailable')
 params=dict(apiKey=key,bookmakers=','.join(BOOKS),markets='spreads,totals',date=r['date'],oddsFormat='american',dateFormat='iso')
 url='https://api.the-odds-api.com/v4/historical/sports/americanfootball_nfl/odds/?'+urllib.parse.urlencode(params)
 for attempt in range(4):
  with lock:
   if state['stop']:return 0
   if state['used']+state['reserved']+40>CAP:
    state['stop']=True;return 0
   state['reserved']+=40
  status=None;data=None;hdr={}
  try:
   req=urllib.request.Request(url,headers={'User-Agent':'mb-afl14-research/1.0'})
   with urllib.request.urlopen(req,timeout=90) as resp:
    status=resp.status;hdr=resp.headers;data=json.loads(resp.read())
  except urllib.error.HTTPError as e:
   status=e.code;hdr=e.headers
  except Exception as e:
   status=-1
  def iv(k):
   try:return int(float(hdr.get(k)))
   except:return None
  cost=iv('x-requests-last');rem=iv('x-requests-remaining')
  # Unknown cost is conservatively charged at the maximum.
  charged=cost if cost is not None else (40 if status in [200,-1] else 0)
  rows=flatten(data,r['date'],r['phase']) if isinstance(data,dict) else []
  rec=dict(requested_date=r['date'],phase=r['phase'],status=status,credits=charged,
    reported_credits=cost,remaining=rem,used_total_api=iv('x-requests-used'),
    snapshot_ts=data.get('timestamp') if isinstance(data,dict) else None,rows=len(rows))
  with lock:
   state['reserved']-=40;state['used']+=charged;state['requests']+=1
   if rem is not None:state['remaining']=rem
   with open(OUT/'credits_log.jsonl','a') as f:f.write(json.dumps(rec)+'\n')
   if status in [401,403]:state['stop']=True
  if status==200:
   # Store only filtered pregame rows through the cutoff.
   clean=[]
   for x in rows:
    y=dict(x)
    if isinstance(y['point'],float) and not np.isfinite(y['point']):y['point']=None
    clean.append(y)
   tmp=dest.with_suffix('.tmp')
   tmp.write_text(json.dumps(dict(timestamp=rec['snapshot_ts'],requested_date=r['date'],phase=r['phase'],rows=clean),separators=(',',':')))
   tmp.replace(dest)
   return len(rows)
  if status in [429,500,502,503,504,-1]:
   time.sleep(2*(attempt+1));continue
  return 0
 return 0

if __name__=='__main__':
 mode=sys.argv[1]
 if mode=='plan':
  rows,summary=plan()
  F.joinpath('jobs/afl14_stage').mkdir(exist_ok=True)
  json.dump(dict(requests=rows,coverage=summary),open(F/'jobs/afl14_stage/fetch_plan.json','w'),indent=1)
 else:
  rows=json.load(open(F/'jobs/afl14_stage/fetch_plan.json'))['requests']
  if mode=='probe':rows=rows[:1]
  elif mode=='extra':rows=json.load(open(F/'jobs/afl14_stage/fetch_extra.json'))
  log=OUT/'credits_log.jsonl'
  if log.exists():
   for l in open(log):
    x=json.loads(l);state['used']+=x['credits'];state['requests']+=1
    if x.get('remaining') is not None:state['remaining']=x['remaining']
  with ThreadPoolExecutor(max_workers=5) as ex:
   fs=[ex.submit(fetch,r) for r in rows]
   for i,f in enumerate(as_completed(fs)):
    f.result()
    if (i+1)%50==0:print('done',i+1,'/',len(rows),state,flush=True)
  print('final',state,flush=True)
