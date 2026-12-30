import sys,json,time,collections,concurrent.futures as cf,requests,re,math
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_pm')
sys.path.insert(0,'/workspace/master-betting')
import mapping as mp

D='/workspace/master-betting/research/live_snipe/dec29_live80/'
PATHS={'NBA':'basketball/nba','NHL':'hockey/nhl','NCAAB':'basketball/mens-college-basketball','NCAAF':'football/college-football'}

def sport(s):
 if s.startswith('KXNCAAMB'):return 'NCAAB'
 if s.startswith('KXNCAAF'):return 'NCAAF'
 if s.startswith('KXNBA'):return 'NBA'
 if s.startswith('KXNHL'):return 'NHL'
 return None

SESSION=requests.Session()
SESSION.mount('https://',requests.adapters.HTTPAdapter(pool_connections=8,pool_maxsize=32,max_retries=0))
def getj(u):
 for attempt in range(3):
  try:
   r=SESSION.get(u,headers={'User-Agent':'Mozilla/5.0'},timeout=20)
   r.raise_for_status()
   return r.json()
  except requests.RequestException:
   if attempt==2:raise
   time.sleep(.3*(attempt+1))

def boards():
 def one(kv):
  sp,p=kv
  u=f'https://site.api.espn.com/apis/site/v2/sports/{p}/scoreboard?dates=20261229&limit=1000'
  if sp=='NCAAB':u+='&groups=50'
  return sp,getj(u)
 with cf.ThreadPoolExecutor(4) as ex:return dict(ex.map(one,PATHS.items()))

def summaries(b):
 jobs=[(sp,e['id']) for sp,d in b.items() for e in d['events'] if e['status']['type']['state'] in ('in','pre')]
 def one(k):
  sp,i=k
  try:return sp+':'+i,getj(f'https://site.api.espn.com/apis/site/v2/sports/{PATHS[sp]}/summary?event={i}')
  except Exception as e:return sp+':'+i,{'_error':str(e)}
 with cf.ThreadPoolExecutor(12) as ex:return dict(ex.map(one,jobs))

def map_games(pool,b):
 mp.sport=sport
 # Mapping handles its own sports via the sport() function.
 try:
  return mp.build_mapping(pool,b)
 except Exception:
  raise

def num(x):
 try:return float(x)
 except:
  try:return float(str(x).split('-')[0])
  except:return 0.

def period_minutes(sp):
 return {'NBA':12,'NHL':20,'NCAAB':20,'NCAAF':15}[sp]

def game_state(sp,e,summary=None):
 st=e['status'];state=st['type']['state']
 p=int(st.get('period') or 0)
 clock=num(st.get('clock'))
 # Prefer fresher summary status if available.
 if summary:
  try:
   ss=summary['header']['competitions'][0]['status']
   if isinstance(ss,dict) and ss.get('type'):
    parsed=None
    if ss.get('clock') is not None:
     parsed=float(ss['clock'])
    elif ss.get('displayClock') is not None:
     dc=str(ss['displayClock']).strip()
     if ':' in dc:
      mm,sec=dc.split(':');parsed=int(mm)*60+float(sec)
     else:parsed=float(dc)
    if parsed is None:
     if int(ss.get('period') or 0)==int(e['status'].get('period') or 0) and e['status'].get('clock') is not None:
      parsed=float(e['status']['clock'])
     else:raise ValueError('clock unavailable')
    st=ss;state=st['type']['state'];p=int(st.get('period') or 0);clock=parsed
  except Exception:
   return dict(sport=sp,state='unknown',period=0,clock=0,remaining=0,detail='clock unavailable',teams={},name=e['name'],start=e['date'])
 nper=2 if sp=='NCAAB' else 4
 plen=period_minutes(sp)
 if state=='pre':rem=nper*plen
 elif state=='post':rem=0
 elif p<=nper and p>=1:rem=(nper-p)*plen+clock/60
 elif p>nper:rem=max(clock/60,.5)
 else:rem=nper*plen
 cs={c['team']['id']:dict(team=c['team'],score=num(c.get('score')),homeAway=c.get('homeAway'),linescores=c.get('linescores') or []) for c in e['competitions'][0]['competitors']}
 if summary:
  try:
   for c in summary['header']['competitions'][0]['competitors']:
    tid=str(c.get('id') or c.get('team',{}).get('id'))
    if tid in cs:
     if c.get('score') is not None:cs[tid]['score']=num(c['score'])
     if c.get('linescores'):cs[tid]['linescores']=c['linescores']
  except Exception:pass
 return dict(sport=sp,state=state,period=p,clock=clock,remaining=rem,detail=st['type'].get('detail') or st['type'].get('shortDetail'),teams=cs,name=e['name'],start=e['date'])

if __name__=='__main__':
 b=boards();ss=summaries(b)
 json.dump(b,open(D+'boards.json','w'));json.dump(ss,open(D+'summaries.json','w'))
 pool=json.load(open(D+'pool_markets.json'))
 m,u=mp_result=map_games(pool,b)
 json.dump(m,open(D+'mapping.json','w'),indent=1)
 print('mapped',len(m),'unmatched',u[:30],len(u))
 k='NBA:401910217';s=ss.get(k,{})
 print('summary keys',list(s))
 bx=s.get('boxscore',{}).get('players',[])
 if bx:
  st=bx[0]['statistics'][0]
  print('stats',st.keys(),st.get('labels'),st.get('names'),st.get('keys'))
  for a in st.get('athletes',[])[:3]:
   print({kk:vv for kk,vv in a.items() if kk!='athlete'},a.get('athlete',{}).get('displayName'))
 print('header',json.dumps(s.get('header',{}).get('competitions',[{}])[0])[:1800])
 plays=s.get('plays') or []
 print('plays',len(plays),json.dumps(plays[-1])[:1600] if plays else '')
