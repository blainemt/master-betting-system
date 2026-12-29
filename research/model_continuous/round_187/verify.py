#!/usr/bin/env python3
import collections,hashlib,json,math
from pathlib import Path
import numpy as np
import pandas as pd
D=Path(__file__).resolve().parent
res=json.loads((D/'results.json').read_text());cohort=json.loads((D/'cohort.json').read_text());base=json.loads((D.parent/'round_185/cohort.json').read_text())
assert hashlib.sha256((D/'games_snapshot.csv').read_bytes()).hexdigest()==res['source_sha256']['games_snapshot']
assert hashlib.sha256((D.parent/'round_185/cohort.json').read_bytes()).hexdigest()==res['source_sha256']['source']
g=pd.read_csv(D/'games_snapshot.csv',dtype={'game_id':str,'home_id':str,'away_id':str},parse_dates=['start_utc']);g=g[~g.game_id.duplicated(False)]
lookup={r.game_id:r for r in g.itertuples()};by_pair=collections.defaultdict(list)
for r in g.itertuples():
 if r.season in (2025,2026) and r.final==True and pd.notna(r.start_utc) and pd.notna(r.home_id) and pd.notna(r.away_id) and r.home_id!=r.away_id:
  by_pair[frozenset((r.home_id,r.away_id))].append([str(r.start_utc.date()),r.game_id,int(r.season)])
conf={'same':0,'different':0,'missing':0};max_pred=0
for group in ('train','test'):
 rows=cohort[group];assert len(rows)==len(base[group])==res[group]['n'];assert len({r['game_id'] for r in rows})==len(rows)==res[group]['games']
 assert sum(r['y'] for r in rows)==res[group]['hits'];assert sum(r['h'] for r in rows)==res[group]['prior_meeting'];assert sorted({r['date'] for r in rows})==res[group]['dates']
 for row,original in zip(rows,base[group]):
  for k,v in original.items():
   if k != 'candidate':assert row[k]==v
  t=lookup[row['game_id']];assert (t.home_id,t.away_id,str(t.start_utc.date()))==(row['home_id'],row['away_id'],row['date'])
  check=sorted(q for q in by_pair[frozenset((t.home_id,t.away_id))] if q[0]<row['date']);assert row['meetings']==check and row['h']==bool(check)
  assert all(p[0]<row['date'] for p in row['prior']) and all(p[0]<row['date'] for p in row['visitor_prior'])
  if pd.isna(t.home_conference) or pd.isna(t.away_conference):conf['missing']+=1
  elif t.home_conference==t.away_conference:conf['same']+=1
  else:conf['different']+=1
  if group=='test':
   for name in ('candidate','comparator'):
    x=row['attendance']/10000;z=row['visitor_attendance']/10000;s=row['host_crowd_sd']/10000;h=row['h'];a=[1,x,z,s,h]+([s*h] if name=='candidate' else []);linear=math.log(row['mid']/(1-row['mid']))+sum(v*b for v,b in zip(a,res['fit'][name]));pred=1/(1+math.exp(-linear));max_pred=max(max_pred,abs(pred-row[name]));assert abs(pred-row[name])<1e-12
for name in ('candidate','comparator'):
 b=np.array(res['fit'][name]);grad=b.copy()
 for row in cohort['train']:
  s=row['host_crowd_sd']/10000;h=row['h'];a=np.array([1,row['attendance']/10000,row['visitor_attendance']/10000,s,h]+([s*h] if name=='candidate' else []));t=math.log(row['mid']/(1-row['mid']))+a@b;grad+=a*(1/(1+math.exp(-t))-row['y'])
 assert np.linalg.norm(grad)<1e-6
for name in ('candidate','comparator','mid','ask'):
 rows=cohort['test'];y=np.array([r['y'] for r in rows]);p=np.array([r[name] for r in rows]);q=np.clip(p,.001,.999);m={'mean_p':p.mean(),'brier':np.mean((p-y)**2),'logloss':np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))}
 for k,v in m.items():assert abs(v-res['metrics'][name][k])<1e-12
for name in ('comparator','ask'):
 for metric in ('brier','logloss'):assert abs(res['candidate_minus'][name][metric]-(res['metrics']['candidate'][metric]-res['metrics'][name][metric]))<1e-12
assert conf=={'same':0,'different':369,'missing':0}
print(json.dumps({'checked_rows':sum(len(x) for x in cohort.values()),'conference_metadata':conf,'max_prediction_error':max_pred,'status':'passed','limitations':'Source cohort selection, archive completeness, historical custody and execution not independently established.'},indent=2))
