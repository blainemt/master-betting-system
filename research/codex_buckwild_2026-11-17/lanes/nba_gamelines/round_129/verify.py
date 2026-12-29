#!/usr/bin/env python3
"""Recompute saved scores and sampled history from source files, never current season."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[key]='1'
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.special import expit
P=Path(__file__).resolve().parent; ROOT=P.parents[4]
r=json.loads((P/'results.json').read_text())
if not r['quality_gate']:
 (P/'verification.json').write_text(json.dumps({'quality_gate':False,'predictive_verification':'not run'},indent=2)+'\n');raise SystemExit
D=pd.read_csv(P/'feature_audit.csv.gz',dtype={'gid':str}); train=D.season.isin(['2022-23','2023-24']).to_numpy(); val=~train
cols=['hs','hc','as_','ac','hb','ab','hl','al']; x=D[cols].to_numpy(); z=(x-x[train].mean(0))/x[train].std(0)
X=np.column_stack((np.ones(len(D)),z)); projection=np.linalg.lstsq(X[train], D.joint.to_numpy()[train],rcond=None)[0]; assert np.max(abs(projection-r['residual_projection']))<1e-10
res=D.joint.to_numpy()-X@projection; Z=np.column_stack((X,(res-res[train].mean())/res[train].std())); assert np.max(abs(X[train].T@Z[train,-1]))<1e-8
checks={}
for threshold in (210.5,240.5):
 name=f'total_over_{threshold}';v=r['cells'][name]; y=(D.total.to_numpy()>threshold).astype(float);probs=[];gradients=[]
 for label,M in (('baseline',X),('challenger',Z)):
  coef=np.array(v[label+'_coef']);p=np.clip(expit(M@coef),.001,.999)
  assert np.max(np.abs(p-D[name+'_'+label].to_numpy()))<1e-12
  grad=M[train].T@(expit(M[train]@coef)-y[train])/train.sum()+2*np.r_[0.,np.full(M.shape[1]-1,.001)]*coef
  assert np.max(abs(grad))<1e-6
  gradients.append(float(np.max(abs(grad))));probs.append(p)
 ll=lambda p:-y*np.log(p)-(1-y)*np.log1p(-p)
 assert abs(np.mean((ll(probs[0])-ll(probs[1]))[val])-v['periods']['pooled']['gain'])<1e-12
 checks[name]={'max_gradient':max(gradients),'score_arithmetic':'pass'}
period=pd.read_parquet(ROOT/'research/quirky_edges/data/nba_games_pbp.parquet',columns=['game_id','season','date','home','away'],filters=[('season','in',[2022,2023,2024,2025])])
period['gid']=period.game_id.map(lambda x:str(int(x)).zfill(10));period=period[period.gid.str.match(r'^002\d{7}$')];period['date']=pd.to_datetime(period.date).dt.normalize();period['home']=period.home.replace({'SAN':'SAS'});period['away']=period.away.replace({'SAN':'SAS'})
checked=0; coverage={}
for year in (2022,2023,2024,2025):
 season=f'{year}-{str(year+1)[-2:]}'
 path=ROOT/f'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50/game_logs_{season}.parquet'
 box=pd.read_parquet(path,columns=['game_id','game_date','team','pts']);box['game_date']=pd.to_datetime(box.game_date).dt.normalize();box['team']=box.team.replace({'SAN':'SAS'});box['game_id']=box.game_id.astype(str)
 per=period[period.season.eq(year)]; ids=set(box.game_id);pi=set(per.gid)
 coverage[season]={'period_only':len(pi-ids),'box_only':len(ids-pi)}
 assert coverage[season]['period_only']==r['seasons'][season]['period_only'];assert coverage[season]['box_only']==r['seasons'][season]['box_only']
 totals=box.groupby('game_id').pts.sum(); dates=box.groupby('game_id').game_date.first();teamgames=box[['game_id','team']].drop_duplicates()
 candidates=D[D.season.eq(season)]; candidates=candidates.iloc[np.linspace(0,len(candidates)-1,min(25,len(candidates)),dtype=int)]
 for _,row in candidates.iterrows():
  target=per[per.gid.eq(row.gid)]
  assert len(target)==1
  target=target.iloc[0]; date=pd.Timestamp(row.date)
  shock=0.0
  for side,feature in [('home','hl'),('away','al')]:
   team=target[side]
   # Build the union in an independent dataframe representation.
   b=teamgames[teamgames.team.eq(team)].copy();b['date']=b.game_id.map(dates); b=b.rename(columns={'game_id':'gid'})[['gid','date']]
   q=per[(per.home.eq(team))|(per.away.eq(team))][['gid','date']]
   hist=pd.concat([b,q]).drop_duplicates().query('date < @date').sort_values(['date','gid']).tail(10)
   assert len(hist)==10 and hist.gid.isin(ids&pi).all()
   assert int(((date-hist.date.tail(3)).dt.days<=3).sum()>=2)==row[feature]
   game_totals=hist.gid.map(totals).to_numpy()
   assert np.isfinite(game_totals).all()
   shock+=(game_totals[-3:].mean()-game_totals.mean())/120
   checked+=1
  assert abs(row.joint-shock)<1e-12
out={'prediction_arithmetic':checks,'independent_source_history_sides':checked,'union_id_coverage':coverage,'limitations':'Samples do not establish official completeness, source publication time, native quote authenticity or independence.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
