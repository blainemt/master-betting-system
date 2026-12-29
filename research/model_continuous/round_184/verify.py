#!/usr/bin/env python3
import hashlib,json,math
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import expit,logit
D=Path(__file__).resolve().parent;R=D.parents[2]; c=json.loads((D/'cohort.json').read_text());res=json.loads((D/'results.json').read_text());src=R/'research/model_continuous/round_183/cohort.json';gp=R/'data/cbb/games.parquet';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(src)==res['source_sha256']['round_183_cohort'] and sha(gp)==res['source_sha256']['games']
original=json.loads(src.read_text());g=pd.read_parquet(gp,columns=['game_id','season','start_utc','final','home_id','away_id']);g.game_id=g.game_id.astype(str);g.start_utc=pd.to_datetime(g.start_utc,utc=True,errors='coerce');g=g[(g.season==2027)&g.start_utc.notna()];g=g[~g.game_id.duplicated(False)].set_index('game_id')
for group in ['train','test']:
 assert len(c[group])==res[group+'_n'];assert len({r['game_id'] for r in c[group]})==len(c[group]); old={r['game_id']:r for r in original[group]}
 for r in c[group]:
  for k,v in old[r['game_id']].items():
   if k!='candidate':assert r[k]==v
  t=g.loc[r['game_id']];assert str(t.home_id)==r['home_id'] and str(t.away_id)==r['away_id'] and t.start_utc==pd.Timestamp(r['start'])
  vals=[]
  for stamp,gid,value in r['visitor_prior']:
   h=g.loc[gid];assert h.final==True and pd.Timestamp(stamp)==h.start_utc and stamp[:10]<r['date'];assert r['away_id'] in (str(h.home_id),str(h.away_id))
   p=R/'data/cbb/summaries'/f'{gid}.json';assert sha(p)==res['summary_sha256'][gid];assert float(json.loads(p.read_bytes())['gameInfo']['attendance'])==value;vals.append(value)
  assert 1<=len(vals)<=3 and abs(np.mean(vals)-r['visitor_attendance'])<1e-9
  assert r['visitor_prior']==sorted(r['visitor_prior'],reverse=True)
 assert sum(r['y'] for r in c[group])==res[group+'_hits'];assert len({r['date'] for r in c[group]})==len(res[group+'_dates'])
for name in ['interaction','additive']:
 b=np.array(res['fit'][name]);rows=c['train'];x=np.array([r['attendance']/10000 for r in rows]);z=np.array([r['visitor_attendance']/10000 for r in rows]);X=np.column_stack([np.ones(len(rows)),x,z]+([x*z] if name=='interaction' else []));y=np.array([r['y'] for r in rows]);off=logit([r['mid'] for r in rows]);assert np.linalg.norm(X.T@(expit(off+X@b)-y)+b)<1e-6
rows=c['test']; y=np.array([r['y'] for r in rows]);x=np.array([r['attendance']/10000 for r in rows]);z=np.array([r['visitor_attendance']/10000 for r in rows]);off=logit([r['mid'] for r in rows]);ps={'candidate':expit(off+np.column_stack([np.ones(len(rows)),x,z,x*z])@res['fit']['interaction']),'additive':expit(off+np.column_stack([np.ones(len(rows)),x,z])@res['fit']['additive']),'ask':np.array([r['ask'] for r in rows]),'mid':np.array([r['mid'] for r in rows])}; scores={}
for name,p in ps.items():
 q=np.clip(p,.001,.999);scores[name]=((p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q));assert abs(p.mean()-res['metrics'][name]['mean'])<1e-12
 for label,v in zip(['brier','logloss'],scores[name]):assert abs(v.mean()-res['metrics'][name][label])<1e-12
for name in ('additive','ask','mid'):
 for i,label in enumerate(['brier','logloss']):assert abs((scores['candidate'][i]-scores[name][i]).mean()-res['candidate_minus'][name][label])<1e-12
for r,p,q in zip(rows,ps['candidate'],ps['additive']):assert abs(r['candidate']-p)<1e-12 and abs(r['additive']-q)<1e-12
result={'passed':True,'train_games_checked':len(c['train']),'test_games_checked':len(rows),'summary_files_checked':len(res['summary_sha256']),'note':'Checks saved prior values and source joins but does not independently enumerate all eligible prior games or reconstruct original round-183 cohort selection, nor authenticate historical receipts, rules or execution.'};(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
