#!/usr/bin/env python3
import hashlib,json,math
from pathlib import Path
D=Path(__file__).resolve().parent;srcraw=(D.parent/'round_184/cohort.json').read_bytes();src=json.loads(srcraw);co=json.loads((D/'cohort.json').read_text());res=json.loads((D/'results.json').read_text());assert hashlib.sha256(srcraw).hexdigest()==res['source_sha256']
for group in ('train','test'):
 eligible=[r for r in src[group] if len(r['prior'])>=2 and r.get('visitor_attendance') is not None];rows=co[group];assert len(src[group])-len(rows)==res['exclusions'][group] and len(eligible)==len(rows)
 assert len(rows)==res[group]['n']==res[group]['games']==len({r['game_id'] for r in rows});assert sorted({r['date'] for r in rows})==res[group]['dates'];assert sum(r['y'] for r in rows)==res[group]['hits']
 for base,row in zip(eligible,rows):
  assert all(row[k]==v for k,v in base.items() if k not in ('candidate','additive'))
  vals=[v for _,_,v in row['prior']];assert all(date<row['date'] for date,_,_ in row['prior']);mu=sum(vals)/len(vals);sd=math.sqrt(sum((v-mu)**2 for v in vals)/len(vals));assert abs(sd-row['host_crowd_sd'])<1e-9 and abs(mu-row['attendance'])<1e-9
  visitor=[v for _,_,v in row['visitor_prior']];assert all(stamp[:10]<row['date'] for stamp,_,_ in row['visitor_prior']);assert abs(sum(visitor)/len(visitor)-row['visitor_attendance'])<1e-9
for name in ('candidate','additive'):
 b=res['fit'][name];grad=b.copy()
 for r in co['train']:
  x=r['attendance']/10000;z=r['visitor_attendance']/10000;s=r['host_crowd_sd']/10000;features=[1,x,z,s]+([s*z] if name=='candidate' else []);mid=r['mid'];t=math.log(mid/(1-mid))+sum(c*f for c,f in zip(b,features));p=1/(1+math.exp(-t))
  for i,f in enumerate(features):grad[i]+=(p-r['y'])*f
 assert math.sqrt(sum(g*g for g in grad))<1e-6
losses={k:[[],[]] for k in ('candidate','additive','mid','ask')};preds={k:[] for k in losses}
for r in co['test']:
 for name in losses:
  if name in ('candidate','additive'):
   b=res['fit'][name];x=r['attendance']/10000;z=r['visitor_attendance']/10000;s=r['host_crowd_sd']/10000;features=[1,x,z,s]+([s*z] if name=='candidate' else []);t=math.log(r['mid']/(1-r['mid']))+sum(c*f for c,f in zip(b,features));p=1/(1+math.exp(-t));assert abs(r[name]-p)<1e-12
  else:p=r[name]
  y=r['y'];q=max(.001,min(.999,p));preds[name].append(p);losses[name][0].append((p-y)**2);losses[name][1].append(-y*math.log(q)-(1-y)*math.log1p(-q))
for name in losses:
 assert abs(sum(preds[name])/len(preds[name])-res['metrics'][name]['mean_p'])<1e-12
 for j,k in enumerate(('brier','logloss')):
  avg=sum(losses[name][j])/len(losses[name][j]);assert abs(avg-res['metrics'][name][k])<1e-12
  if name!='candidate':assert abs(sum(a-b for a,b in zip(losses['candidate'][j],losses[name][j]))/len(losses[name][j])-res['candidate_minus'][name][k])<1e-12
for key in ('attendance','visitor_attendance','host_crowd_sd'):
 v=sorted(r[key] for r in co['test']);median=(v[(len(v)-1)//2]+v[len(v)//2])/2;assert abs(median-res['test_feature_medians'][key])<1e-9
result={'passed':True,'train_checked':len(co['train']),'test_checked':len(co['test']),'source_sha256':res['source_sha256'],'note':'Checked all selected and excluded source rows, prior dates, saved crowd arithmetic, fit gradients and all scores; not independent reconstruction of the earlier source cohort, historical data custody, quote time, contract rules or execution.'};(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
