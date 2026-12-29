#!/usr/bin/env python3
import os,sys,json,time,threading,urllib.request,urllib.parse,urllib.error,gzip,hashlib,datetime,fcntl,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
from zoneinfo import ZoneInfo

R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';J=F/'jobs';W=J/'afl18_work'
OUT=R/'data/odds_api_historical/afl18_unseen';OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26';CAP=120000
PREP=J/'afl18_inputs/preregistration.json'
pre=json.loads(PREP.read_text())
assert hashlib.sha256((W/'fetch_plan.json').read_bytes()).hexdigest()==pre['sampling']['fetch_plan_sha256']
plan=json.loads((W/'fetch_plan.json').read_text())
BOOKS=pre['sampling']['bookmakers'];assert len(BOOKS)<=10
SPORT={'NBA':'basketball_nba','NHL':'icehockey_nhl','MLB':'baseball_mlb'}
ET=ZoneInfo('America/New_York')
lockfile=open(W/'fetch.lock','w');fcntl.flock(lockfile,fcntl.LOCK_EX|fcntl.LOCK_NB)
lock=threading.Lock()
state=dict(used=0,reserved=0,remaining=None,requests=0,stop=False,failed=0)
LOG=OUT/'credits_log.jsonl'
if LOG.exists():
 for l in open(LOG):
  x=json.loads(l);state['used']+=x['credits'];state['requests']+=1
  if x.get('remaining') is not None:state['remaining']=x['remaining']

def ts(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def dest(r):return OUT/f"{r['sport']}_{r['game_date']}_{r['phase']}.json.gz"
def mem():
 for l in open('/proc/meminfo'):
  if l.startswith('MemAvailable:'):return int(l.split()[1])/1024/1024
 return 0

def fetch(r):
 d=dest(r)
 if d.exists():return
 assert r['game_date']<=MAX and r['date'][:10]<=MAX and r['sport'] in SPORT
 key=os.environ.get('ODDS_API_KEY')
 if not key:raise RuntimeError('ODDS_API_KEY unavailable')
 params=dict(apiKey=key,bookmakers=','.join(BOOKS),markets='spreads,totals',date=r['date'],oddsFormat='decimal',dateFormat='iso')
 url=f"https://api.the-odds-api.com/v4/historical/sports/{SPORT[r['sport']]}/odds/?"+urllib.parse.urlencode(params)
 for attempt in range(3):
  # Other shared-box processes already leave less than 3 GiB available.
  # This fetcher is lightweight; stop only if memory becomes critically low.
  while mem()<1.0:
   with lock:
    if state['stop']:return
   time.sleep(5)
  with lock:
   if state['stop']:return
   # Reserve 40 to protect against any unexpected pricing.
   reserve=40
   if state['used']+state['reserved']+reserve>CAP:
    state['stop']=True;return
   state['reserved']+=reserve
  status=None;data=None;hdr={}
  try:
   req=urllib.request.Request(url,headers={'User-Agent':'mb-afl18-research/1.0','Accept-Encoding':'gzip'})
   with urllib.request.urlopen(req,timeout=60) as resp:
    status=resp.status;hdr=resp.headers;raw=resp.read()
    if resp.headers.get('Content-Encoding')=='gzip':raw=gzip.decompress(raw)
    data=json.loads(raw)
  except urllib.error.HTTPError as e:
   status=e.code;hdr=e.headers
  except Exception:
   status=-1
  def iv(k):
   try:return int(float(hdr.get(k)))
   except:return None
  cost=iv('x-requests-last');rem=iv('x-requests-remaining')
  charged=cost if cost is not None else (40 if status in [200,-1] else 0)
  events=[];snap=data.get('timestamp') if isinstance(data,dict) else None
  if isinstance(data,dict) and snap and ts(snap).astimezone(ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%d')<=MAX:
   st=ts(snap)
   for e in data.get('data') or []:
    ct=ts(e['commence_time']);day=ct.astimezone(ET).strftime('%Y-%m-%d')
    if day>MAX or st>=ct:continue
    # Keep the selected slate; allow adjacent official dates only for matching later,
    # but restrict to dates within one day of the selected slate.
    delta=abs((datetime.date.fromisoformat(day)-datetime.date.fromisoformat(r['game_date'])).days)
    if delta>1:continue
    bs=[]
    for b in e.get('bookmakers',[]):
     ms=[]
     for m in b.get('markets',[]):
      if m.get('key') in ['spreads','totals']:
       ms.append(dict(key=m['key'],last_update=m.get('last_update'),outcomes=[[o.get('name'),o.get('point'),o.get('price')] for o in m.get('outcomes',[])]))
     if ms:bs.append(dict(key=b['key'],last_update=b.get('last_update'),markets=ms))
    if bs:events.append(dict(id=e['id'],commence_time=e['commence_time'],home_team=e['home_team'],away_team=e['away_team'],bookmakers=bs))
  rec=dict(sport=r['sport'],game_date=r['game_date'],phase=r['phase'],requested_date=r['date'],attempt=attempt+1,
    status=status,credits=charged,reported_credits=cost,remaining=rem,used_total_api=iv('x-requests-used'),
    snapshot_ts=snap,events=len(events),logged_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
  with lock:
   state['reserved']-=reserve;state['used']+=charged;state['requests']+=1
   if rem is not None:state['remaining']=rem
   with open(LOG,'a') as f:f.write(json.dumps(rec)+'\n')
   if status in [401,403] or charged>20 or state['used']>CAP:state['stop']=True
  if status==200:
   tmp=d.with_suffix('.tmp')
   with gzip.open(tmp,'wt',compresslevel=5) as f:
    json.dump(dict(sport=r['sport'],game_date=r['game_date'],phase=r['phase'],timestamp=snap,requested_date=r['date'],events=events),f,separators=(',',':'))
   tmp.replace(d)
   return
  if status in [429,500,502,503,504,-1]:
   time.sleep(2*(attempt+1));continue
  break
 with lock:state['failed']+=1

if __name__=='__main__':
 req=plan['requests']
 if len(sys.argv)>1 and sys.argv[1]=='probe':
  # One probe per sport, from different early seasons, to verify cost and data.
  probes=[]
  for sp in ['NBA','NHL','MLB']:
   probes.append(next(r for r in req if r['sport']==sp and r['phase']=='early'))
  req=probes
 with ThreadPoolExecutor(max_workers=3) as ex:
  fs=[ex.submit(fetch,r) for r in req]
  for i,f in enumerate(as_completed(fs)):
   f.result()
   if (i+1)%200==0:print('done',i+1,'/',len(req),state,'mem',round(mem(),2),flush=True)
 print('final',state,flush=True)
