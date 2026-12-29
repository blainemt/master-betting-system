#!/usr/bin/env python3
"""CFB prior-season score-model context, no market prices or returns."""
from pathlib import Path
import json,sys
import numpy as np,pandas as pd
from scipy.stats import norm
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(ROOT/'research/cbb'))
from model import gt_probability,eq_probability
from eval_cbb_winner import loss,bootstrap,calibration

def conditional(mean,sd,line):
 p=gt_probability(mean,sd,line);eq=np.where(np.isclose(line,np.round(line)),eq_probability(mean,sd,line),0.);return p/np.maximum(1-eq,1e-9)
def main():
 x=pd.read_parquet(HERE/'cfb_v2_predictions.parquet');x=x[x.season.isin([2023,2024,2025])].copy();bet=pd.concat([pd.read_parquet(HERE/f'cfb_betting_{i}.parquet') for i in (2023,2024,2025)],ignore_index=True);bet['event']=bet.game_id.astype(str);x=x.merge(bet[['event','home_team_spread','over_under','odds_source']],on='event',how='left',validate='one_to_one');out={}
 for market,target,linecol in [('winner','margin',None),('spread','margin','home_team_spread'),('total','total','over_under')]:
  if linecol is None:valid=x.copy();line=np.zeros(len(valid))
  else:
   valid=x[pd.to_numeric(x[linecol],errors='coerce').notna()].copy();line=pd.to_numeric(valid[linecol]).to_numpy(float)
   if market=='spread':line=-line
   keep=~np.isclose(valid[target].to_numpy(float),line);valid=valid.loc[keep];line=line[keep]
  y=(valid[target].to_numpy()>line).astype(int)
  if market=='winner':
   p=gt_probability(valid.mean_margin.to_numpy(),valid.sd_margin.to_numpy(),0,no_ties=True);p1=gt_probability(valid.v1_mean_margin.to_numpy(),valid.v1_sd_margin.to_numpy(),0,no_ties=True)
  else:
   p=conditional(valid['mean_'+target].to_numpy(),valid['sd_'+target].to_numpy(),line);p1=conditional(valid['v1_mean_'+target].to_numpy(),valid['v1_sd_'+target].to_numpy(),line)
  b,l=loss(p,y);b1,l1=loss(p1,y)
  out[market]={'games':len(valid),'first':valid.date.min(),'last':valid.date.max(),'v2':{'brier':float(b.mean()),'logloss':float(l.mean()),'calibration':calibration(p,y)},'v1':{'brier':float(b1.mean()),'logloss':float(l1.mean()),'calibration':calibration(p1,y)},'v1_minus_v2':{'brier':bootstrap(b1-b,valid.event),'logloss':bootstrap(l1-l,valid.event)},'line_note':'ESPN-derived line; close timestamp and both-side prices unavailable' if linecol else 'winning probability without sportsbook market comparator'}
 (HERE/'cfb_context.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
 print(json.dumps({k:{'games':v['games'],'v1':{n:v['v1'][n] for n in ('brier','logloss')},'v2':{n:v['v2'][n] for n in ('brier','logloss')},'v1_minus_v2':v['v1_minus_v2']} for k,v in out.items()},indent=2))
if __name__=='__main__':main()
