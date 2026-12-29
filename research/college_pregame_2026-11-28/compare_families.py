#!/usr/bin/env python3
"""Fixed earlier-season score-mean family diagnostics; no 2026 holdout."""
import json,sys
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import poisson
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import PoissonRegressor
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(ROOT/'research/cbb'))
from model import gt_probability,eq_probability
from eval_cbb_winner import loss,bootstrap,calibration
from build_cbb_v2 import M as CM,T as CT
from build_cfb_v2 import M as FM,T as FT

def family(name):
 if name=='glm':return make_pipeline(StandardScaler(),PoissonRegressor(alpha=1,max_iter=300))
 if name=='xgboost':return XGBRegressor(objective='count:poisson',n_estimators=60,max_depth=2,learning_rate=.05,n_jobs=1,verbosity=0,random_state=110428)
 if name=='lightgbm':return LGBMRegressor(objective='poisson',n_estimators=60,num_leaves=7,max_depth=3,learning_rate=.05,n_jobs=1,verbosity=-1,random_state=110428)
 raise ValueError(name)
def stdres(train,yhat):
 r=train-yhat;allvar=float(np.mean(r*r));return float(np.sqrt(max(allvar,1.)))
def predict(sport):
 if sport=='cbb':
  f=pd.read_parquet(HERE/'cbb_v2_features.parquet');g=pd.read_parquet(ROOT/'data/cbb/games.parquet');g['game_id']=g.game_id.astype(str);f=f.merge(g[['game_id','home_score','away_score']],on='game_id');f['margin']=f.home_score-f.away_score;f['total']=f.home_score+f.away_score;f['fold']=f.day.str[:7]+'-01';f['date']=f.day;key='game_id';cols=list(dict.fromkeys(CM+CT));years=(2025,2026)
  v=pd.read_parquet(ROOT/'data/cbb/oos_predictions.parquet');v['game_id']=v.game_id.astype(str);v=v[['game_id','mean_margin','sd_margin','mean_total','sd_total']].rename(columns={x:'v1_'+x for x in ['mean_margin','sd_margin','mean_total','sd_total']})
 else:
  f=pd.read_parquet(HERE/'cfb_v2_features.parquet');f['home_score']=(f.total+f.margin)/2;f['away_score']=(f.total-f.margin)/2;f['fold']=f.week;key='event';cols=list(dict.fromkeys(FM+FT));years=(2023,2024,2025)
  v=pd.read_parquet(HERE/'cfb_v2_predictions.parquet')[[key,'v1_mean_margin','v1_sd_margin','v1_mean_total','v1_sd_total']]
 rows=[];test=f[f.season.isin(years)]
 for fold,group in test.groupby('fold',sort=True):
  train=f[f.date<fold]
  if len(train)<300:continue
  out=group[[key,'date','season','home_score','away_score','margin','total']].copy();out['train_max_date']=train.date.max();assert out.train_max_date.max()<fold
  estimates={}
  for name in ['glm','xgboost','lightgbm']:
   pair=[];pred_train=[]
   for target in ('home_score','away_score'):
    obj=family(name);obj.fit(train[cols],train[target]);pair.append(np.maximum(.01,obj.predict(group[cols])));pred_train.append(np.maximum(.01,obj.predict(train[cols])))
   estimates[name]=(pair,pred_train)
  estimates['ensemble']=([np.mean([estimates[n][0][i] for n in ('glm','xgboost','lightgbm')],axis=0) for i in (0,1)],[np.mean([estimates[n][1][i] for n in ('glm','xgboost','lightgbm')],axis=0) for i in (0,1)])
  for name,(pair,tr) in estimates.items():
   hm,am=pair;ht,at=tr;out[name+'_home']=hm;out[name+'_away']=am;out[name+'_mean_margin']=hm-am;out[name+'_mean_total']=hm+am
   out[name+'_sd_margin']=stdres(train.margin.to_numpy(),ht-at);out[name+'_sd_total']=stdres(train.total.to_numpy(),ht+at)
  rows.append(out)
 res=pd.concat(rows,ignore_index=True).merge(v,on=key,how='inner',validate='one_to_one');res.to_parquet(HERE/f'{sport}_family_development_predictions.parquet',index=False);return res,key

def odds(sport,d,key):
 if sport=='cbb':
  x=pd.read_parquet(ROOT/'data/cbb/closing_lines.parquet');x['game_id']=x.game_id.astype(str);return d.merge(x[['game_id','home_spread','total']],on=key,how='left',validate='one_to_one').rename(columns={'total_y':'line_total','total_x':'total'})
 x=pd.concat([pd.read_parquet(HERE/f'cfb_betting_{year}.parquet') for year in (2023,2024,2025)]);x['event']=x.game_id.astype(str);return d.merge(x[['event','home_team_spread','over_under']],on=key,how='left',validate='one_to_one').rename(columns={'home_team_spread':'home_spread','over_under':'line_total'})
def conditional(mu,sd,line):
 p=gt_probability(mu,sd,line);eq=np.where(np.isclose(line,np.round(line)),eq_probability(mu,sd,line),0.);return p/np.maximum(1-eq,1e-9)
def score(sport,d,key):
 d=odds(sport,d,key);summary={}
 for market,target,col in [('winner','margin',None),('spread','margin','home_spread'),('total','total','line_total')]:
  if col is None:x=d.copy();line=np.zeros(len(x))
  else:
   x=d[pd.to_numeric(d[col],errors='coerce').notna()].copy();line=pd.to_numeric(x[col]).to_numpy(float)
   if market=='spread':line=-line
   mask=~np.isclose(x[target].to_numpy(float),line);x=x.loc[mask];line=line[mask]
  y=(x[target].to_numpy()>line).astype(int);out={'games':len(x),'families':{}};vals={}
  for name in ['v1','glm','xgboost','lightgbm','ensemble']:
   mu=x[name+'_mean_'+target].to_numpy(float);sd=x[name+'_sd_'+target].to_numpy(float);prob=gt_probability(mu,sd,0,no_ties=True) if market=='winner' else conditional(mu,sd,line);b,ll=loss(prob,y);vals[name]=ll
   if name=='v1':home=np.maximum(.01,(x.v1_mean_total+x.v1_mean_margin)/2);away=np.maximum(.01,(x.v1_mean_total-x.v1_mean_margin)/2)
   else:home=x[name+'_home'];away=x[name+'_away']
   count=-(poisson.logpmf(x.home_score,home)+poisson.logpmf(x.away_score,away))/2
   out['families'][name]={'brier':float(b.mean()),'logloss':float(ll.mean()),'mae':float(np.abs(x[target]-mu).mean()),'marginal_poisson_count_logscore':float(np.mean(count)),'calibration':calibration(prob,y)}
  for name in ['glm','xgboost','lightgbm','ensemble']:out['families'][name]['paired_game_v1_minus_candidate_logloss']=bootstrap(vals['v1']-vals[name],x[key])
  summary[market]=out
 return summary
def main():
 report={'status':'exposed earlier-season diagnostic, no model selection or 2026 retest','models':'Poisson GLM, fixed XGBoost, fixed LightGBM, equal-weight score means','variance':'earlier-fold training residual; independent score Poisson logscore is marginal only','sports':{}}
 for sport in ('cfb','cbb'):
  frame,key=predict(sport);report['sports'][sport]=score(sport,frame,key);print(sport,'rows',len(frame),flush=True)
 (HERE/'family_diagnostics.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps({s:{m:{'games':v['games'],'logloss':{k:q['logloss'] for k,q in v['families'].items()}} for m,v in z.items()} for s,z in report['sports'].items()},indent=2))
if __name__=='__main__':main()
