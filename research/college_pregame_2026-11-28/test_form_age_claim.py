#!/usr/bin/env python3
"""Fixed C-COLLEGE-FORM-AGE discovery contrast, paper only."""
from pathlib import Path
import hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'research/cbb'))
import numpy as np,pandas as pd
from scipy.stats import ttest_ind
from model import gt_probability
from eval_cbb_winner import loss
HERE=Path(__file__).resolve().parent
def main():
 p=pd.read_parquet(HERE/'kalshi_pregame_prices.parquet');p=p[(p.series=='KXNCAAMBTOTAL')&(p.tier=='historical')&(p.horizon=='last')].copy();m=(p.yes_bid>0)&(p.yes_ask<1)&(p.yes_bid<=p.yes_ask);p=p[m]
 pred=pd.read_parquet(HERE/'cbb_v2_predictions.parquet');f=pd.read_parquet(HERE/'cbb_v2_features.parquet');pred['game_id']=pred.game_id.astype(str);f['game_id']=f.game_id.astype(str);p['game_id']=p.game_id.astype(str);d=p.merge(pred,on='game_id').merge(f[['game_id','min_games']],on='game_id');d=d[pd.notna(d.floor_strike)].copy()
 d['_hash']=d.ticker.map(lambda t:hashlib.sha256(t.encode()).hexdigest());d=d.sort_values('_hash').drop_duplicates('game_id')
 d['prob']=gt_probability(d.mean_total,d.sd_total,d.floor_strike);d['mid']=(d.yes_bid+d.yes_ask)/2;d['y']=(d.result=='yes').astype(int);b,_=loss(d.prob,d.y);market,_=loss(d.mid,d.y);delta=b-market;early=d.min_games.to_numpy()<5;x=delta[early];y=delta[~early]
 result={'status':'OPEN','hypothesis':'early minus regular mean (model Brier minus midpoint Brier)','early_games':len(x),'regular_games':len(y),'eligible_unique_games':len(d),'promotion':'none; discovery only'}
 if len(x)>=30 and len(y)>=30:
  rng=np.random.default_rng(110428);bs=[]
  for _ in range(2000):bs.append(float(rng.choice(x,len(x),replace=True).mean()-rng.choice(y,len(y),replace=True).mean()))
  result.update({'early_mean_gap':float(x.mean()),'regular_mean_gap':float(y.mean()),'contrast':float(x.mean()-y.mean()),'ci95':[float(np.quantile(bs,.025)),float(np.quantile(bs,.975))],'p_two_sided_welch':float(ttest_ind(x,y,equal_var=False).pvalue),'bonferroni_factor':1})
 else:result['status']='OPEN — underpowered'
 (HERE/'form_age_claim.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
