#!/usr/bin/env python3
"""Preregistered weekly rivalry ablation, development years only."""
from pathlib import Path
import json,sys
import numpy as np,pandas as pd
from scipy.stats import ttest_1samp
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(ROOT/'research/cbb'))
from model import gt_probability,eq_probability
from eval_cbb_winner import loss,bootstrap
from build_cfb_v2 import M,T

def cond(mu,sd,line):
 p=gt_probability(mu,sd,line);e=np.where(np.isclose(line,np.round(line)),eq_probability(mu,sd,line),0.);return p/np.maximum(1-e,1e-9)
def main():
 f=pd.read_parquet(HERE/'cfb_v2_features.parquet');pred=pd.read_parquet(HERE/'cfb_v2_predictions.parquet');frames=[]
 for week,test in f[(f.season.isin([2023,2024,2025]))&(f.rivalry==1)].groupby('week'):
  train=f[f.date<week];v=pred[pred.event.isin(test.event)].copy();base=test.set_index('event').loc[v.event];
  if len(train)<300:continue
  for target,cols in [('margin',M),('total',T)]:
   cols=[c for c in cols if c!='rivalry'];mdl=make_pipeline(StandardScaler(),Ridge(alpha=100));mdl.fit(train[cols],train[target]);r=train[target].to_numpy()-mdl.predict(train[cols]);pool=np.mean(r*r);early=train.min_games.to_numpy()<3
   sd0=np.sqrt(((r[early]**2).sum()+100*pool)/(early.sum()+100));sd1=np.sqrt(((r[~early]**2).sum()+100*pool)/((~early).sum()+100))
   v['without_'+target]=mdl.predict(base[cols]);v['without_sd_'+target]=np.where(base.min_games<3,sd0,sd1)
  frames.append(v)
 d=pd.concat(frames,ignore_index=True);bet=pd.concat([pd.read_parquet(HERE/f'cfb_betting_{i}.parquet') for i in (2023,2024,2025)]);bet['event']=bet.game_id.astype(str);d=d.merge(bet[['event','home_team_spread','over_under']],on='event',how='left');report={}
 for market,target,linecol in [('winner','margin',None),('spread','margin','home_team_spread'),('total','total','over_under')]:
  x=d.copy();line=np.zeros(len(x)) if linecol is None else pd.to_numeric(x[linecol],errors='coerce').to_numpy()
  if market=='spread':line=-line
  mask=np.isfinite(line)&~np.isclose(x[target],line) if linecol else np.isfinite(line);x=x.loc[mask];line=line[mask];y=(x[target].to_numpy()>line).astype(int)
  if market=='winner':
   full=gt_probability(x.mean_margin,x.sd_margin,0,no_ties=True);without=gt_probability(x.without_margin,x.without_sd_margin,0,no_ties=True)
  else:
   full=cond(x['mean_'+target].to_numpy(),x['sd_'+target].to_numpy(),line);without=cond(x['without_'+target].to_numpy(),x['without_sd_'+target].to_numpy(),line)
  fb,fl=loss(full,y);ab,al=loss(without,y);record={'games':len(x)}
  for label,delta in [('brier',ab-fb),('logloss',al-fl)]:
   p=float(ttest_1samp(delta,0).pvalue) if len(delta)>=2 else None;record[label]={'ablation_minus_full':bootstrap(delta,x.event),'p_two_sided':p,'p_bonferroni_6':min(1,p*6) if p is not None else None}
  report[market]=record
 (HERE/'rivalry_ablation.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
