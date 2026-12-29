#!/usr/bin/env python3
import collections,hashlib,json,math
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent
res=json.loads((D/'results.json').read_text());co=json.loads((D/'cohort.json').read_text());raw=(D.parent/'round_187/cohort.json').read_bytes();src=json.loads(raw)
for name,data in [('source',raw),('games',(D/'games_snapshot.parquet').read_bytes()),('participation',(D/'participation_snapshot.parquet').read_bytes())]:assert hashlib.sha256(data).hexdigest()==res['sha256'][name]
g=pd.read_parquet(D/'games_snapshot.parquet',columns=['game_id','start_utc','final','home_id','away_id'])
def k(x):return None if pd.isna(x) else str(int(x))
games={};teamgames=collections.defaultdict(list);duplicated=set(g[g.game_id.duplicated(False)].game_id.map(k))
for r in g.itertuples(index=False):
 gid=k(r.game_id);home=k(r.home_id);away=k(r.away_id);t=pd.to_datetime(r.start_utc,utc=True,errors='coerce')
 if gid is None or gid in duplicated or r.final != True or pd.isna(t) or home is None or away is None or home==away:continue
 date=t.strftime('%Y-%m-%d');games[gid]=(date,home,away)
 teamgames[home].append((date,gid));teamgames[away].append((date,gid))
p=pd.read_parquet(D/'participation_snapshot.parquet',columns=['game_id','team_id','athlete_id','minutes']);box=collections.defaultdict(list)
for r in p.itertuples(index=False):
 if any(pd.isna(x) for x in (r.game_id,r.team_id,r.athlete_id,r.minutes)):continue
 minute=float(r.minutes)
 if math.isfinite(minute) and minute>0:box[(k(r.game_id),k(r.team_id))].append((k(r.athlete_id),minute))
def validbox(gid,tid):
 v=box[(gid,tid)];return len(v)>=5 and len({x[0] for x in v})==len(v)
for split in ('train','test'):
 actual={r['game_id']:r for r in co[split]}; assert len(actual)==len(co[split]); eligible=[];missing=collections.Counter()
 for r in src[split]:
  if not r['h']: eligible.append(r);assert actual[r['game_id']]['q']==0;continue
  mt=max(r['meetings'],key=lambda x:(x[0],int(x[1])));mid=str(mt[1]);gid=r['game_id'];home=r['home_id'];away=r['away_id'];meet=games.get(mid);target=games.get(gid)
  if meet is None or target is None or meet[0]!=mt[0] or meet[0]>=r['date'] or set(meet[1:])!={home,away} or target!=(r['date'],home,away):missing['invalid_identity']+=1;continue
  details=[];failed=False
  for tid in (home,away):
   preceding=[x for x in teamgames[tid] if x[0]<r['date']]
   if not preceding:missing['missing_prior_game']+=1;failed=True;break
   date,latest=max(preceding)
   if not validbox(mid,tid) or not validbox(latest,tid):missing['missing_or_invalid_box']+=1;failed=True;break
   seen={x[0] for x in box[(mid,tid)]}; lst=box[(latest,tid)];share=math.fsum(v for aid,v in lst if aid in seen)/math.fsum(v for _,v in lst);details.append((latest,date,share))
  if failed:continue
  eligible.append(r);saved=actual[gid]
  for name,(latest,date,share) in zip(('home','away'),details):
   f=saved['box_features'][name];assert f['latest_game_id']==latest and f['latest_date']==date and f['meeting_id']==mid and abs(f['share']-share)<1e-12
  assert abs(saved['q']-(details[0][2]-details[1][2]))<1e-12
 assert dict(missing)==res['exclusions'][split]
 assert [x['game_id'] for x in eligible]==[x['game_id'] for x in co[split]]
 for base in eligible:
  saved=actual[base['game_id']]; assert all(saved.get(c)==v for c,v in base.items() if c not in ('candidate','comparator'))
 rows=co[split];stats=res[split];assert stats['n']==len(rows)==len(actual)==stats['games'];assert stats['hits']==sum(r['y'] for r in rows);assert stats['dates']==sorted({r['date'] for r in rows}); assert stats['meeting']==sum(r['h'] for r in rows);assert stats['no_meeting']==sum(1-r['h'] for r in rows)
 q=sorted(r['q'] for r in rows if r['h']); median=(q[(len(q)-1)//2]+q[len(q)//2])/2 if q else None;assert median==stats['median_q_meeting']
for model in ('candidate','comparator'):
 b=res['fit'][model];grad=b.copy()
 for r in co['train']:
  X=[1.,r['h']]+([r['q']] if model=='candidate' else []);t=math.log(r['mid']/(1-r['mid']))+sum(v*w for v,w in zip(X,b));p=1/(1+math.exp(-t))
  for j,x in enumerate(X):grad[j]+=(p-r['y'])*x
 assert math.sqrt(sum(x*x for x in grad))<1e-6
pred={x:[] for x in ('candidate','comparator','mid','ask')};ls={x:[] for x in pred}
for r in co['test']:
 for model in pred:
  if model in ('mid','ask'):v=r[model]
  else:
   X=[1.,r['h']]+([r['q']] if model=='candidate' else []);t=math.log(r['mid']/(1-r['mid']))+sum(x*b for x,b in zip(X,res['fit'][model]));v=1/(1+math.exp(-t));assert abs(v-r[model])<1e-12
  y=r['y'];clamp=max(.001,min(.999,v));pred[model].append(v);ls[model].append(((v-y)**2,-y*math.log(clamp)-(1-y)*math.log1p(-clamp)))
for model in pred:
 assert abs(sum(pred[model])/len(pred[model])-res['metrics'][model]['mean_p'])<1e-12
 for j,metric in enumerate(('brier','logloss')):
  assert abs(sum(v[j] for v in ls[model])/len(ls[model])-res['metrics'][model][metric])<1e-12
  if model in ('ask','comparator'):assert abs(sum(a[j]-b[j] for a,b in zip(ls['candidate'],ls[model]))/len(ls[model])-res['candidate_minus'][model][metric])<1e-12
out={'status':'passed','train_rows':len(co['train']),'test_rows':len(co['test']),'limitations':'Original cohort selection, completeness and contemporaneous availability of archive, exact contract rules, and execution not independently established.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
