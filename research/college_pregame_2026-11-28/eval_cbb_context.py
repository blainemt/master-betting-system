#!/usr/bin/env python3
"""Previous-season ESPN close context only; never an economic test."""
import argparse,json,sys
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import norm
from eval_cbb_winner import loss,bootstrap,calibration
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'research/cbb'))
from model import gt_probability,eq_probability,fit_calibrator,apply_calibrator

def american(x):
 x=pd.to_numeric(x,errors='coerce').to_numpy(float);result=np.full(len(x),np.nan);pos=x>0;neg=x<0;result[pos]=100/(x[pos]+100);result[neg]=-x[neg]/(-x[neg]+100);return result
def conditional(mean,sd,line):
 p=gt_probability(mean,sd,line);eq=np.where(np.isclose(line,np.round(line)),eq_probability(mean,sd,line),0.)
 return p/np.maximum(1-eq,1e-9)
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--three-seasons',action='store_true');args=parser.parse_args()
 b=pd.read_parquet(ROOT/'data/cbb/oos_predictions.parquet');b['game_id']=b.game_id.astype(str)
 if args.three_seasons:
  f=pd.read_parquet(ROOT/'data/cbb/features.parquet');extra=apply_calibrator(f[f.season==2024],fit_calibrator(f[f.season==2023]));extra['game_id']=extra.game_id.astype(str)
  close=pd.read_parquet(ROOT/'data/cbb/closing_lines.parquet');close['game_id']=close.game_id.astype(str);extra=extra.merge(close.drop(columns='season'),on='game_id',how='left');b=pd.concat([extra,b],ignore_index=True)
 v=pd.read_parquet(HERE/'cbb_v2_predictions.parquet');d=b.merge(v,on='game_id',suffixes=('_v1','_v2'),validate='one_to_one')
 specs=[('winner',np.asarray(d.home_score>d.away_score),np.zeros(len(d)),american(d.home_ml),american(d.away_ml),'margin'),('spread',np.asarray(d.home_score-d.away_score> -d.home_spread),-d.home_spread.to_numpy(float),american(d.home_spread_odds),american(d.away_spread_odds),'margin'),('total',np.asarray(d.home_score+d.away_score>d.total),d.total.to_numpy(float),american(d.over_odds),american(d.under_odds),'total')]
 report={}
 for name,y,line,p1,p2,target in specs:
  mid=p1/(p1+p2);mask=np.isfinite(mid)&np.isfinite(line)
  if name=='spread':mask &= ~(np.isclose(d.home_score-d.away_score,line))
  if name=='total':mask &= ~(np.isclose(d.home_score+d.away_score,line))
  x=d.loc[mask].copy();ln=line[mask];y=np.asarray(y[mask],int);market=mid[mask]
  if name=='winner':
   pold=np.asarray(x.p_home_win,float);pnew=gt_probability(x.mean_margin_v2,x.sd_margin_v2,0,no_ties=True)
  else:
   pold=conditional(x['mean_'+target+'_v1'].to_numpy(),x['sd_'+target+'_v1'].to_numpy(),ln)
   pnew=conditional(x['mean_'+target+'_v2'].to_numpy(),x['sd_'+target+'_v2'].to_numpy(),ln)
  values={'v1':pold,'v2':pnew,'espn_novig':market};scores={};losses={}
  for k,p in values.items():
   brier,ll=loss(p,y);losses[k]=(brier,ll);scores[k]={'brier':float(brier.mean()),'logloss':float(ll.mean()),'calibration':calibration(p,y)}
  report[name]={'games':int(len(x)),'first':str(x.game_day.min()),'last':str(x.game_day.max()),'scores':scores,'paired_v1_minus_v2':{'brier':bootstrap(losses['v1'][0]-losses['v2'][0],x.game_id),'logloss':bootstrap(losses['v1'][1]-losses['v2'][1],x.game_id)},'paired_espn_minus_v2':{'brier':bootstrap(losses['espn_novig'][0]-losses['v2'][0],x.game_id),'logloss':bootstrap(losses['espn_novig'][1]-losses['v2'][1],x.game_id)}}
 (HERE/('espn_context_3_seasons.json' if args.three_seasons else 'espn_context.json')).write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
 print(json.dumps({k:{'games':x['games'],'scores':{a:{q:z for q,z in b.items() if q!='calibration'} for a,b in x['scores'].items()},'v1_minus_v2':x['paired_v1_minus_v2']} for k,x in report.items()},indent=2))
if __name__=='__main__':main()
