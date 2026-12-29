
import sys,json,glob
sys.path.insert(0,'/workspace/master-betting/research/agent37_fleet/jobs')
from afl14_fetch_nfl import *

N=schedule()
idx={(r.gameday,r.h,r.a):r.game_id for r in N.itertuples()}
parts=[]
files=sorted(glob.glob(str(R/'data/odds_api_historical/game_snapshots/sport=nfl/*.parquet')))
files+=sorted(glob.glob(str(R/'data/odds_api_historical/event_odds/sport=nfl/*/*.parquet')))
for p in files:
 d=pd.read_parquet(p,columns=['snapshot_ts','commence_time','home_team','away_team','bookmaker','market','outcome','point','price'])
 d=d[d.market.isin(['totals','spreads'])]
 d=d[(d.commence_time.str[:10]<=MAX)&(d.snapshot_ts.str[:10]<=MAX)]
 if len(d):parts.append(d.drop_duplicates())
D=pd.concat(parts,ignore_index=True)
D=D[D.price.abs()>=100]
first=np.where(D.market=='totals',D.outcome=='Over',D.outcome==D.home_team)
second=np.where(D.market=='totals',D.outcome=='Under',D.outcome==D.away_team)
D['line']=np.where(D.market=='totals',D.point,np.where(first,D.point,-D.point))
keys=['snapshot_ts','commence_time','home_team','away_team','bookmaker','market','line']
A=D[first].drop_duplicates(keys);B=D[second].drop_duplicates(keys)
P=A.merge(B[keys],on=keys,how='inner')
P['lead']=(pd.to_datetime(P.commence_time,utc=True)-pd.to_datetime(P.snapshot_ts,utc=True)).dt.total_seconds()/3600
P=P[P.lead>0]
cov={}
for r in P[['commence_time','home_team','away_team','market','lead']].drop_duplicates().itertuples():
 ct=pd.Timestamp(r.commence_time)
 g=None
 for tz in ['America/New_York','America/Los_Angeles']:
  g=idx.get((ct.tz_convert(tz).strftime('%Y-%m-%d'),code(r.home_team),code(r.away_team)))
  if g:break
 if not g:continue
 c=cov.setdefault(g,{'open':set(),'close':set()})
 if r.lead>=48:c['open'].add(r.market)
 if r.lead<=6:c['close'].add(r.market)

req={}
def add(t,phase,gid):
 t=pd.Timestamp(t)
 if t.strftime('%Y-%m-%d')>MAX:return
 req.setdefault((iso(t),phase),[]).append(gid)

for (season,week),g in N.groupby(['season','week']):
 g=g.sort_values('start')
 med=pd.Timestamp(sorted(g.gameday)[len(g)//2],tz='UTC')
 tue=med-pd.Timedelta(days=(med.weekday()-1)%7)
 opening=tue+pd.Timedelta(hours=15)
 for r in g.itertuples():
  c=cov.get(r.game_id,{'open':set(),'close':set()})
  if len(c['open'])<2:
   t=opening if opening<r.start-pd.Timedelta(hours=24) else r.start-pd.Timedelta(days=4)
   add(t,'open',r.game_id)
  if len(c['close'])<2:
   add(r.start-pd.Timedelta(minutes=5),'close',r.game_id)
rows=[dict(date=k[0],phase=k[1],games=v) for k,v in req.items()]
rows.sort(key=lambda x:(x['phase']!='open',x['date']))
summary={}
for season,g in N.groupby('season'):
 summary[str(season)]=dict(games=len(g),
  existing_open=sum(len(cov.get(x,{}).get('open',set()))==2 for x in g.game_id),
  existing_close=sum(len(cov.get(x,{}).get('close',set()))==2 for x in g.game_id))
print(json.dumps(summary))
print('requests',len(rows),pd.Series([r['phase'] for r in rows]).value_counts().to_dict(),'max credits',len(rows)*40)
F.joinpath('jobs/afl14_stage').mkdir(exist_ok=True)
json.dump(dict(requests=rows,coverage=summary),open(F/'jobs/afl14_stage/fetch_plan.json','w'),indent=1)
