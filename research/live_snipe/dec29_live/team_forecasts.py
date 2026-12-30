import sys,json,concurrent.futures as cf,collections
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting')
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live')
import numpy as np
from data import D,PATHS,getj
from models.sport_priors.team_scores import panel,means

b=json.load(open(D+'boards.json'))
arts=json.load(open('/workspace/master-betting/research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'))
out=json.load(open(D+'game_forecasts.json'))
jobs=[]
events={}
for sp in ['NBA','NHL','NCAAF']:
 events[sp]=[e for e in b[sp]['events'] if e['status']['type']['state'] in ('in','pre')]
 for e in events[sp]:
  for c in e['competitions'][0]['competitors']:
   for season in ([2025,2026] if sp=='NCAAF' else [2026,2027]):
    jobs.append((sp,str(c['team']['id']),season))

def fetch(j):
 sp,tid,season=j
 u=f'https://site.api.espn.com/apis/site/v2/sports/{PATHS[sp]}/teams/{tid}/schedule?season={season}&seasontype=2'
 try:return j,getj(u),None
 except Exception as e:return j,{},str(e)

hist=collections.defaultdict(dict)
with cf.ThreadPoolExecutor(16) as ex:
 for j,d,err in ex.map(fetch,jobs):
  if err:print('error',j,err)
  sp=j[0]
  for e in d.get('events',[]):
   try:
    c=e['competitions'][0]
    status=c.get('status') or e.get('status') or {}
    if not status.get('type',{}).get('completed'):continue
    day=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).date().isoformat()
    if day>='2026-12-29':continue
    cs={r['homeAway']:r for r in c['competitors']}
    def score(r):
     v=r['score']
     return float(v.get('value',v.get('displayValue'))) if isinstance(v,dict) else float(v)
    hist[sp][str(e['id'])]=dict(gid=str(e['id']),date=day,season=j[2] if sp=='NCAAF' else j[2]-1,
      home=str(cs['home']['team']['id']),away=str(cs['away']['team']['id']),
      home_score=score(cs['home']),away_score=score(cs['away']))
   except Exception as exn:
    print('parse',sp,e.get('id'),str(exn))

for sp,es in events.items():
 key={'NBA':'nba','NHL':'nhl','NCAAF':'cfb'}[sp]
 a=arts[key]
 hs=list(hist[sp].values())
 print(sp,'history',len(hs),'latest',max((h['date'] for h in hs),default=None))
 cov=np.cov(np.asarray(a['residual_pairs'],dtype=float).T).tolist()
 for e in es:
  cs={c['homeAway']:c for c in e['competitions'][0]['competitors']}
  target=dict(gid=str(e['id']),date='2026-12-29',season=2026,home=str(cs['home']['team']['id']),
   away=str(cs['away']['team']['id']),home_score=None,away_score=None)
  row=next(r for r in panel(hs+[target],key) if r['date']=='2026-12-29' and r['gid']==str(e['id']))
  counts=[row['x'][3],row['x'][7]]
  if min(counts)<5:
   print('insufficient',sp,e['name'],counts);continue
  mu=means(row,a)
  out[sp+':'+str(e['id'])]=dict(home=cs['home']['team']['abbreviation'],away=cs['away']['team']['abbreviation'],
    home_mean=float(mu[0]),away_mean=float(mu[1]),cov=cov,
    source='models/sport_priors/team_scores.py:'+key+':'+a['version'],features_asof=row['features_asof'],
    research_only=True)
  print(sp,e['shortName'],[round(x,2) for x in mu],counts,row['features_asof'])
json.dump(out,open(D+'game_forecasts.json','w'),indent=1)
json.dump(dict(hist),open(D+'team_history.json','w'))
