#!/usr/bin/env python3
"""CBB v1 efficiency forecast plus strictly lagged residual-form ridge."""
from collections import defaultdict,deque
from pathlib import Path
import json,sys
import numpy as np,pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'research/cbb'))
from model import fit_calibrator,apply_calibrator
M=['raw_margin_base','form3_diff','form5_diff','home_hfa','rest_diff','neutral'];T=['raw_total_base','totalform3','totalform5','pace','rest_sum','neutral']
def mean(x):return float(np.mean(x)) if x else 0.
def main():
 f=pd.read_parquet(ROOT/'data/cbb/features.parquet');base=apply_calibrator(f[f.season==2024],fit_calibrator(f[f.season==2023]));saved=pd.read_parquet(ROOT/'data/cbb/oos_predictions.parquet');games=pd.concat([base,saved],ignore_index=True)
 games=games[games.final & games.home_score.notna() & games.away_score.notna()].copy();games['day']=pd.to_datetime(games.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');games=games.sort_values(['day','game_id']);hist=defaultdict(list);homehist=defaultdict(list);rows=[];dates=[]
 for day,group in games.groupby('day',sort=True):
  for g in group.itertuples():
   h=hist[g.home_id];a=hist[g.away_id];last=max([x['day'] for x in h+a],default=None)
   if last is not None:assert last<day
   hr=min(30,(pd.Timestamp(day)-pd.Timestamp(h[-1]['day'])).days) if h else 7;ar=min(30,(pd.Timestamp(day)-pd.Timestamp(a[-1]['day'])).days) if a else 7
   row={'game_id':str(g.game_id),'day':day,'season':int(g.season),'features_asof':last,'home_id':int(g.home_id),'away_id':int(g.away_id),'raw_margin_base':float(g.mean_margin),'raw_total_base':float(g.mean_total),'form3_diff':mean([x['margin_resid'] for x in h[-3:]])-mean([x['margin_resid'] for x in a[-3:]]),'form5_diff':mean([x['margin_resid'] for x in h[-5:]])-mean([x['margin_resid'] for x in a[-5:]]),'totalform3':(mean([x['total_resid'] for x in h[-3:]])+mean([x['total_resid'] for x in a[-3:]]))/2,'totalform5':(mean([x['total_resid'] for x in h[-5:]])+mean([x['total_resid'] for x in a[-5:]]))/2,'home_hfa':sum(homehist[g.home_id])/(len(homehist[g.home_id])+10),'rest_diff':hr-ar,'rest_sum':hr+ar,'neutral':int(g.neutral),'pace':float(g.predicted_tempo),'min_games':int(g.min_games),'margin_error':float(g.home_score-g.away_score-g.mean_margin),'total_error':float(g.home_score+g.away_score-g.mean_total)}
   rows.append(row)
  for g in group.itertuples():
   mr=float(g.home_score-g.away_score-g.mean_margin);tr=float(g.home_score+g.away_score-g.mean_total)
   hist[g.home_id].append({'day':day,'margin_resid':mr,'total_resid':tr});hist[g.away_id].append({'day':day,'margin_resid':-mr,'total_resid':tr})
   if not g.neutral:homehist[g.home_id].append(mr)
 d=pd.DataFrame(rows);d['month']=d.day.str[:7];allout=[];sanity=[]
 for month,test in d.groupby('month',sort=True):
  train=d[d.day<month+'-01']
  if len(train)<300:continue
  result=test[['game_id','day','season','features_asof']].copy();result['train_max_date']=train.day.max()
  assert (result.train_max_date<result.day).all();assert ((result.features_asof.isna())|(result.features_asof<result.day)).all()
  for label,cols,ycol,basecol in [('margin',M,'margin_error','raw_margin_base'),('total',T,'total_error','raw_total_base')]:
   obj=make_pipeline(StandardScaler(),Ridge(alpha=100));obj.fit(train[cols],train[ycol]);resid=train[ycol].to_numpy()-obj.predict(train[cols]);pooled=float(np.mean(resid**2));early=train.min_games.to_numpy()<5
   sd0=np.sqrt((np.square(resid[early]).sum()+100*pooled)/(early.sum()+100));sd1=np.sqrt((np.square(resid[~early]).sum()+100*pooled)/((~early).sum()+100))
   result['mean_'+label]=test[basecol]+obj.predict(test[cols]);result['sd_'+label]=np.where(test.min_games<5,sd0,sd1)
   if month=='2025-11':
    rng=np.random.default_rng(110428);shuffle=make_pipeline(StandardScaler(),Ridge(alpha=100));shuffle.fit(train[cols],rng.permutation(train[ycol].to_numpy()));q=shuffle.predict(test[cols]);yy=test[ycol].to_numpy();sanity.append({'target':label,'month':month,'correlation_shuffled_prediction_vs_actual_residual':float(np.corrcoef(q,yy)[0,1]),'shuffled_rmse':float(np.sqrt(np.mean((q-yy)**2))),'zero_residual_rmse':float(np.sqrt(np.mean(yy**2)))})
  allout.append(result)
 out=pd.concat(allout,ignore_index=True);out.to_parquet(HERE/'cbb_v2_predictions.parquet',index=False);d.to_parquet(HERE/'cbb_v2_features.parquet',index=False)
 checks={'date_asserts':'PASS for every generated feature row and monthly training cutoff','same_game':'PASS: histories advance only after full day; outcomes are targets only','prices':'PASS: no price input read','shuffle':sanity,'shuffle_assessment':'descriptive; random predictions should not consistently improve residual RMSE'}
 (HERE/'leakage_checks.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps({'feature_rows':len(d),'predictions':len(out),'first_prediction':out.day.min(),'last_prediction':out.day.max(),'leakage_checks':checks},indent=2))
if __name__=='__main__':main()
