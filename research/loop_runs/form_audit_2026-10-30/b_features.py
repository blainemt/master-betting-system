"""Wave B research-only, pregame NBA features. No live imports or artifact mutation."""
import sys, json, math, sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from collections import defaultdict, Counter
import numpy as np
from scipy.stats import nbinom
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'research/loop_runs/wave29plus_2026-10-29'))
import w31_injury as injury
from models import nba
from models.harness import norm_name
PT=ZoneInfo('America/Los_Angeles')
MARKETS=dict(nba.STATS,player_points_rebounds_assists='pra');ST=list(MARKETS.values())
DEFAULT_RATES=dict(points=.46,rebounds=.18,assists=.11,threes=.05,pra=.75)
SHAPE_BY_STAT=dict(points=2,rebounds=4,assists=2,threes=4,pra=4)
GROUPS={'form':[0,1,2],'minutes':[3,4,5],'injury':[6],'defense':[7], 'environment':[8,9,10,11,12], 'rest':[13,14,15],'home':[16],'trade':[17,18],'line_history':[19]}
# Approximate arena city coordinates, fixed geographical inputs only.
CITY={'Atlanta Hawks':(33.75,-84.39),'Boston Celtics':(42.36,-71.06),'Brooklyn Nets':(40.68,-73.97),'Charlotte Hornets':(35.23,-80.84),'Chicago Bulls':(41.88,-87.67),'Cleveland Cavaliers':(41.50,-81.69),'Dallas Mavericks':(32.79,-96.81),'Denver Nuggets':(39.75,-105.01),'Detroit Pistons':(42.34,-83.06),'Golden State Warriors':(37.77,-122.39),'Houston Rockets':(29.75,-95.36),'Indiana Pacers':(39.76,-86.16),'LA Clippers':(33.95,-118.34),'Los Angeles Clippers':(33.95,-118.34),'Los Angeles Lakers':(34.04,-118.27),'Memphis Grizzlies':(35.14,-90.05),'Miami Heat':(25.78,-80.19),'Milwaukee Bucks':(43.05,-87.92),'Minnesota Timberwolves':(44.98,-93.28),'New Orleans Pelicans':(29.95,-90.08),'New York Knicks':(40.75,-73.99),'Oklahoma City Thunder':(35.46,-97.52),'Orlando Magic':(28.54,-81.38),'Philadelphia 76ers':(39.90,-75.17),'Phoenix Suns':(33.45,-112.07),'Portland Trail Blazers':(45.53,-122.67),'Sacramento Kings':(38.58,-121.50),'San Antonio Spurs':(29.43,-98.44),'Toronto Raptors':(43.64,-79.38),'Utah Jazz':(40.77,-111.90),'Washington Wizards':(38.90,-77.02)}
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def day(s):return dt(s).astimezone(PT).date().isoformat()
def season(s):return int(s[:4])-(s[5:7]<'08')
def distance(a,b):
 if a not in CITY or b not in CITY:return 0.
 p,q=map(math.radians,CITY[a]);r,s=map(math.radians,CITY[b]);v=math.sin((r-p)/2)**2+math.cos(p)*math.cos(r)*math.sin((s-q)/2)**2
 return 12742*math.asin(min(1,math.sqrt(v)))
def readonly(name):
 c=sqlite3.connect(f'file:{ROOT}/data/{name}?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c

def regular_event(e):
 """Mirror the existing v2 schedule guard, including Cup championship exclusion."""
 try:
  c=e['competitions'][0]
  return e.get('season',{}).get('type')==2 and c.get('type',{}).get('abbreviation')!='CC' and len(c['competitors'])==2 and all(1<=int(x['team']['id'])<=30 for x in c['competitors'])
 except (KeyError,IndexError,TypeError,ValueError):return False

def regular_ids():
 ids=set()
 for folder in ('scoreboard','scoreboard_updates'):
  for p in (ROOT/'data/raw/nba_v2'/folder).glob('*.json'):
   for e in json.loads(p.read_text()).get('events',[]):
    if regular_event(e):ids.add(str(e['id']))
 return ids

def load_boxes():
 rows,teams=injury.boxes(); eligible=regular_ids();rows=[r for r in rows if r['gid'] in eligible]; games={};extra={}
 paths=list((ROOT/'data/raw/nba_v2/box').glob('*.json'))+list((ROOT/'data/raw/nba_box').glob('*.json'))+list((ROOT/'research/postmortems/final_2026-10-29_work/boxes').glob('nba_*.json'))
 for p in sorted(paths):
   d=json.loads(p.read_text()); names=[t['team']['displayName'] for t in d.get('players',[])]
   if len(names)!=2:continue
   if str(d['id']) not in eligible:continue
   games[str(d['id'])]=dict(event=str(d['id']),home=names[1],away=names[0],start=d['date'])
   for t in d.get('players',[]):
    for s in t.get('statistics',[])[:1]:
     for a in s.get('athletes',[]):
      if not a.get('athlete',{}).get('id'):continue
      v=dict(zip(s.get('keys',[]),a.get('stats',[])));pid=str(a['athlete']['id'])
      def num(k):
       try:return float(v.get(k,0) or 0)
       except (ValueError,TypeError):return 0.
      def attempts(k):
       try:return float(str(v.get(k,'0-0')).split('-')[-1])
       except (ValueError,TypeError):return 0.
      extra[(str(d['id']),pid)]=attempts('fieldGoalsMade-fieldGoalsAttempted')+.44*attempts('freeThrowsMade-freeThrowsAttempted')-num('offensiveRebounds')+num('turnovers')
 for r in rows:
  r['date']=day(r['start']);r['venue']=games[r['gid']]['home'];r['possessions']=extra.get((r['gid'],r['pid']),0.);r['pra']=r['points']+r['rebounds']+r['assists']
 return sorted(rows,key=lambda r:(r['date'],r['gid'],r['pid'])),games,teams

class Lines:
 def __init__(self):
  self.rows=defaultdict(list)
  for db,query in [('snapshots.db',"select event_id,market,selection,line,fetched_at,source from line_snapshot where league='nba' and market in ('SPREAD','TOTAL')"),('master.db',"select event_id,market,selection,line,shown_at,venue from pick_log where league='nba' and market in ('SPREAD','TOTAL')")]:
   with readonly(db) as c:
    for r in c.execute(query):
     if any(x in (r[5] or '').lower() for x in ('kalshi','capper')) or r[3] is None:continue
     self.rows[str(r[0])].append((dt(r[4]),r[1],r[2],float(r[3])))
  for k in self.rows:self.rows[k].sort(reverse=True)
 def at(self,g,decision):
  out={}
  for stamp,mk,side,value in self.rows[g['event']]:
   if stamp>decision or stamp>=dt(g['start']):continue
   if mk=='TOTAL' and value>0 and 'total' not in out:out['total']=value
   if mk=='SPREAD' and side in ('home','away') and 'spread' not in out:out['spread']=value*(1 if side=='home' else -1)
   if len(out)==2:break
  return out

class Store:
 def __init__(self,status,lines):
  self.by=defaultdict(list);self.teams=defaultdict(list);self.latest={};self.tot=dict.fromkeys(ST+['minutes'],0.)
  self.allowed=defaultdict(lambda:np.zeros(len(ST)+1));self.status=status;self.lines=lines;self.coverage=Counter()
  self.cache={}
 def league(self):return {s:self.tot[s]/self.tot['minutes'] if self.tot['minutes'] else DEFAULT_RATES[s] for s in ST}
 def features(self,pid,g,cut,decision,line=None):
  h=self.by[pid]
  if len(h)<3:return None
  own=h[-1];team=own['team']
  if team not in (g['home'],g['away']):return None
  league=self.league();base=nba.feats(h,league); sh=[z for z in h if season(z['date'])==season(cut)];current_n=len(sh)
  base['pra']=base['points']+base['rebounds']+base['assists']
  # Before the first current-season game retain an explicitly shrunk prior season.
  sh=sh or [z for z in h if season(z['date'])==season(h[-1]['date'])]
  n=len(sh); season_min=sum(z['minutes'] for z in sh)/n
  tenure=[]
  for z in reversed(h):
   if z['team']!=team:break
   tenure.append(z)
  old_fraction=sum(z['team']!=team for z in h[-25:])/len(h[-25:])
  traded=old_fraction>0;opponent=g['away'] if team==g['home'] else g['home']
  ss,known,_=self.status.at(dt(g['start']).astimezone(injury.ET).date().isoformat(),team,decision)
  rk=('rotation',team,cut)
  if rk not in self.cache:self.cache[rk]=injury.rotation(team,cut,self.teams,self.latest)
  rot=self.cache[rk]
  elig=[p for p in rot if p['pid']!=pid];total=sum(p['usage'] for p in rot)
  outsum=sum(p['usage'] for p in elig if ss.get(p['name'],{}).get('status','').lower()=='out' and 'g league' not in ss.get(p['name'],{}).get('detail','').lower())
  share=outsum/max(.001,total-outsum) if known else None
  old=[z['injury_share'] for z in h[-10:] if z.get('injury_share') is not None]
  inj=(share-np.mean(old)) if share is not None and old else 0.
  lines=self.lines.at(g,decision);home=team==g['home']; spread=lines.get('spread',0)*(1 if home else -1)
  pace=[]
  for tm in (team,opponent):
   pk=('pace',tm,cut)
   if pk not in self.cache:
    gg=defaultdict(lambda:np.zeros(2))
    for z in self.teams[tm]:gg[z['gid']]+=[z['possessions'],z['minutes']]
    self.cache[pk]=np.mean([v[0]*240/max(1,v[1]) for v in list(gg.values())[-5:]]) if gg else 100.
   pace.append(self.cache[pk])
  th=self.teams[team];last=th[-1] if th else own
  days=(datetime.fromisoformat(cut)-datetime.fromisoformat(last['date'])).days
  xs=[]
  for j,s in enumerate(ST):
   cr=(sum(z[s] for z in h)+150*league[s])/(sum(z['minutes'] for z in h)+150)
   sr=(sum(z[s] for z in sh)+450*cr)/(sum(z['minutes'] for z in sh)+450)
   br=base[s]/max(1,base['emin']); form=[]
   for w in (3,5,10):
    recent=h[-w:];rate=(sum(z[s] for z in recent)+150*sr)/(sum(z['minutes'] for z in recent)+150)
    form.append((rate/max(.01,br)-1)*current_n/(current_n+10))
   a=self.allowed[(opponent,own['position'])];dr=(a[j]+2400*league[s])/(a[-1]+2400)
   if traded:
    tr=(sum(z[s] for z in tenure)+450*league[s])/(sum(z['minutes'] for z in tenure)+450)
    tm=np.mean([z['minutes'] for z in tenure]);shrink=len(tenure)/(len(tenure)+10)*old_fraction
    trade=[(tr/max(.01,br)-1)*shrink,(tm-base['emin'])/30*shrink]
   else:trade=[0.,0.]
   threshold=line if line is not None else math.floor(np.mean([z[s] for z in h[-10:]]))+.5
   shape=SHAPE_BY_STAT[s]
   more=float(nbinom.sf(math.floor(threshold),shape,shape/(shape+max(.05,base[s]))))
   histline=(sum(z[s]>threshold for z in h[-10:])+2)/(len(h[-10:])+4)-more
   x=form+[(np.mean([z['minutes'] for z in h[-5:]])-season_min)/30,(np.mean([z['minutes'] for z in h[-3:]])-base['emin'])/30,np.mean([z['starter'] for z in h[-5:]])-np.mean([z['starter'] for z in sh]),inj,dr/max(.01,league[s])-1,(sum(pace)-200)/20,(lines['total']-225)/25 if 'total' in lines else 0.,((lines['total']-spread)/2-112.5)/15 if len(lines)==2 else 0.,abs(spread)/10,abs(spread)/10*own['starter'],(min(days,7)-2)/5,float(days==1),distance(last['venue'],g['home'])/3000,float(home)-.5]+trade+[histline]
   xs.append(np.clip(x,-3,3).tolist())
  return dict(mu=[base[s] for s in ST],x=xs,prior_values=[[z[s] for z in h[-10:]] for s in ST],injury_share=share,known_injury=known,known_lines=len(lines)==2,prior_date=own['date'],team=team,n_history=len(h),trade=traded)
 def update(self,batch,games):
  self.cache.clear()
  for r in batch:
   self.by[r['pid']].append(r);self.teams[r['team']].append(r);self.latest[r['pid']]=r['team']
   for k in self.tot:self.tot[k]+=r[k]
   g=games[r['gid']];opp=g['away'] if r['team']==g['home'] else g['home'];a=self.allowed[(opp,r['position'])]
   for j,s in enumerate(ST):a[j]+=r[s]
   a[-1]+=r['minutes']
