#!/usr/bin/env python3
import collections, hashlib, json, math
from pathlib import Path
import pandas as pd
D=Path(__file__).resolve().parent;root=D.parents[2];gp=root/'data/cbb/games.parquet';src=D.parent/'round_185/cohort.json';res=json.loads((D/'results.json').read_text());co=json.loads((D/'cohort.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(src)==res['source_sha256']['cohort'] and sha(gp)==res['source_sha256']['games']
g=pd.read_parquet(gp,columns=['game_id','season','start_utc','final','home_id','away_id','home_score','away_score']);g['game_id']=g.game_id.astype(str);g['start_utc']=pd.to_datetime(g.start_utc,utc=True,errors='coerce');g=g[(g.season==2027)&g.start_utc.notna()];g=g[~g.game_id.duplicated(False)];games={r.game_id:r for r in g.itertuples()};hist=collections.defaultdict(list)
for v in games.values():
 if v.final != True or pd.isna(v.home_score) or pd.isna(v.away_score) or v.home_score==v.away_score or pd.isna(v.home_id) or pd.isna(v.away_id) or str(v.home_id)==str(v.away_id):continue
 for a,b,w in [(v.home_id,v.away_id,v.home_score>v.away_score),(v.away_id,v.home_id,v.away_score>v.home_score)]:hist[str(a)].append((v.start_utc.strftime('%Y-%m-%d'),v.game_id,int(w)))
original=json.loads(src.read_text());reasons={}
for group in ('train','test'):
 eligible=[];reasons[group]=collections.Counter()
 for r in original[group]:
  records=[];bad=None
  for date,gid,attendance in r['prior']:
   v=games.get(gid)
   if v is None or v.final!=True or pd.isna(v.home_id) or pd.isna(v.away_id) or str(v.home_id)!=r['home_id'] or str(v.away_id)==r['home_id'] or v.start_utc.strftime('%Y-%m-%d')!=date or date>=r['date']:bad='invalid_prior_game';break
   earlier=sorted(t for t in hist[str(v.away_id)] if t[0]<date)
   if not earlier:bad='no_prior_opponent_results';break
   wins=sum(t[2] for t in earlier);records.append({'game_id':gid,'date':date,'opponent':str(v.away_id),'earlier_games':[list(t) for t in earlier],'wins':wins,'n':len(earlier),'fraction':(wins+1)/(len(earlier)+2)})
  if bad:reasons[group][bad]+=1;continue
  eligible.append((r,records))
 assert dict(reasons[group])==res['exclusions'][group] and len(eligible)==len(co[group])==res[group]['n']
 assert len({r['game_id'] for r in co[group]})==res[group]['games'] and sum(r['y'] for r in co[group])==res[group]['hits'] and sorted({r['date'] for r in co[group]})==res[group]['dates']
 for (base,records),row in zip(eligible,co[group]):
  assert all(row[k]==v for k,v in base.items() if k not in ('candidate','comparator')) and row['opponent_records']==records
  assert abs(row['u']-(sum(x['fraction'] for x in records)/len(records)-.5))<1e-12
  vals=[v for _,_,v in row['prior']];avg=sum(vals)/len(vals);sd=math.sqrt(sum((v-avg)**2 for v in vals)/len(vals));assert abs(sd-row['host_crowd_sd'])<1e-8

def features(r,extra):
 x=r['attendance']/10000;z=r['visitor_attendance']/10000;s=r['host_crowd_sd']/10000;u=r['u'];return [1,x,z,s,u,s*z]+([u*s*z] if extra else [])
def prediction(r,b,extra):
 t=math.log(r['mid']/(1-r['mid']))+sum(x*y for x,y in zip(features(r,extra),b));return 1/(1+math.exp(-t))
if isinstance(res['fit'],dict):
 for name,extra in [('candidate',True),('comparator',False)]:
  b=res['fit'][name];grad=b.copy()
  for r in co['train']:
   p=prediction(r,b,extra)
   for i,x in enumerate(features(r,extra)):grad[i]+=(p-r['y'])*x
  assert math.sqrt(sum(x*x for x in grad))<1e-6
 metrics={}
 for name in ('candidate','comparator','mid','ask'):
  probs=[];briers=[];ll=[]
  for r in co['test']:
   p=prediction(r,res['fit'][name],name=='candidate') if name in ('candidate','comparator') else r[name]
   if name in ('candidate','comparator'):assert abs(p-r[name])<1e-12
   y=r['y'];q=max(.001,min(.999,p));probs.append(p);briers.append((p-y)**2);ll.append(-y*math.log(q)-(1-y)*math.log1p(-q))
  metrics[name]=[sum(probs)/len(probs),sum(briers)/len(briers),sum(ll)/len(ll)]
  for value,key in zip(metrics[name],('mean_p','brier','logloss')):assert abs(value-res['metrics'][name][key])<1e-12
 for name in ('comparator','mid','ask'):
  for j,key in [(1,'brier'),(2,'logloss')]:assert abs(metrics['candidate'][j]-metrics[name][j]-res['candidate_minus'][name][key])<1e-12
 vals=sorted(r['u']+.5 for r in co['test']);median=(vals[(len(vals)-1)//2]+vals[len(vals)//2])/2;assert abs(median-res['median_opponent_fraction'])<1e-12
out={'passed':True,'train_checked':len(co['train']),'test_checked':len(co['test']),'source_sha256':res['source_sha256'],'limits':'Rebuilt opponent record features and exclusions from archived games and source cohort, checked fit gradients and scores; did not independently reconstruct round 185 original selection, authenticate historical receipt times, contract semantics or executable quote.'};(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
