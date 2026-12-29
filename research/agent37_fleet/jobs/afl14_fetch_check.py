
import sys,json,glob,collections
sys.path.insert(0,'/workspace/master-betting/research/agent37_fleet/jobs')
from afl14_fetch_nfl import *
N=schedule()
idx={(r.gameday,r.h,r.a):r.game_id for r in N.itertuples()}
cov=collections.defaultdict(lambda:collections.defaultdict(set))
logs=[json.loads(l) for l in open(OUT/'credits_log.jsonl')]
print('status',collections.Counter(x['status'] for x in logs),'credits',sum(x['credits'] for x in logs))
files=sorted(OUT.glob('*.json'))
parts=[]
for p in files:
 x=json.load(open(p))
 d=pd.DataFrame(x['rows'])
 if len(d):
  d=d[['snapshot_ts','commence_time','home_team','away_team','market','phase']].drop_duplicates()
  parts.append(d)
D=pd.concat(parts,ignore_index=True)
for r in D.itertuples():
 ct=pd.Timestamp(r.commence_time)
 g=idx.get((ct.tz_convert('America/New_York').strftime('%Y-%m-%d'),code(r.home_team),code(r.away_team)))
 if g:cov[g][r.phase].add(r.market)
planj=json.load(open(F/'jobs/afl14_stage/fetch_plan.json'))
extra={}
miss=[]
for q in planj['requests']:
 for g in q['games']:
  if len(cov[g][q['phase']])<2:
   miss.append((g,q['phase'],q['date']))
   if q['phase']=='open':
    r=N[N.game_id==g].iloc[0]
    t=pd.Timestamp(q['date'])+pd.Timedelta(days=1)
    if t<r.start-pd.Timedelta(hours=12):
     extra.setdefault(iso(t),[]).append(g)
print('missing',collections.Counter(x[1] for x in miss))
print(miss[:30])
print('extra wednesday',len(extra))
json.dump([dict(date=k,phase='open',games=v) for k,v in sorted(extra.items())],open(F/'jobs/afl14_stage/fetch_extra.json','w'))
print(N[N.game_id.isin([x[0] for x in miss])].groupby('season').size().to_dict())
