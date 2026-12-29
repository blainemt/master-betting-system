#!/usr/bin/env python3
"""Write 2026–27 retrospective predictions before reading any Kalshi prices.

The season has been exposed in earlier research; this is not a sealed holdout.
Output contains no outcomes, asks, bids, or selections. Never overwrite.
"""
import json,sys
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'research/cbb'))
from model import RatingEngine,gt_probability
from predict_shadow import cbb_panel
from shadow_cbb_v2 import cbb_v2_shadow
from build_cbb_v2 import M,T
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
def main():
 output=HERE/'cbb_2026_27_replay_forecasts.parquet'
 if output.exists():raise SystemExit('replay forecast freeze already exists')
 games,players,events=cbb_panel();target='2026-11-28';engine=RatingEngine(games,players)
 for season in sorted(int(x) for x in games.season.unique() if int(x)<2027):
  before=games[(games.season==season)&games.final&(games.game_day<target)]
  if len(before):engine.previous=engine.fit(season,target,before)
 prior=cbb_v2_shadow(engine,games,games.iloc[0:0],target,return_history=True)
 cur=pd.DataFrame(prior);hist=pd.read_parquet(HERE/'cbb_v2_features.parquet');cur['month']=cur.day.str[:7];out=[]
 for month,test in cur.groupby('month',sort=True):
  train=pd.concat([hist,cur],ignore_index=True);train=train[train.day<month+'-01'];result=test[['game_id','day','features_asof']].copy();result['train_max_date']=train.day.max()
  if len(train)<300:continue
  for label,cols,targetcol,base in [('margin',M,'margin_error','raw_margin_base'),('total',T,'total_error','raw_total_base')]:
   m=make_pipeline(StandardScaler(),Ridge(alpha=100));m.fit(train[cols],train[targetcol]);resid=train[targetcol].to_numpy()-m.predict(train[cols]);pooled=float(np.mean(resid**2));early=train.min_games.to_numpy()<5
   s0=np.sqrt((np.square(resid[early]).sum()+100*pooled)/(early.sum()+100));s1=np.sqrt((np.square(resid[~early]).sum()+100*pooled)/((~early).sum()+100))
   result['mean_'+label]=test[base]+m.predict(test[cols]);result['sd_'+label]=np.where(test.min_games<5,s0,s1)
  result['p_home_win']=gt_probability(result.mean_margin,result.sd_margin,0,no_ties=True);out.append(result)
 result=pd.concat(out,ignore_index=True);assert ((result.features_asof.isna())|(result.features_asof<result.day)).all();assert (result.train_max_date<result.day).all();result.to_parquet(output,index=False)
 print(json.dumps({'forecasts':len(result),'first':result.day.min(),'last':result.day.max(),'no_outcomes_or_prices':True,'note':'already exposed in prior research; not sealed'},indent=2))
if __name__=='__main__':main()
