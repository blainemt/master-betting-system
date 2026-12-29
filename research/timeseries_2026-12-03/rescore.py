#!/usr/bin/env python3
"""Re-score saved forecasts after deduplicating player-stat-game observations."""
import json
from pathlib import Path
import pandas as pd
from backtest import summary,weights,frozen_blend
O=Path(__file__).resolve().parent
p=O/'historical_predictions.csv';df=pd.read_csv(p,dtype={'gid':str,'pid':str}).sort_values(['date','sport','gid','pid','hash']).drop_duplicates(['sport','stat_name','gid','pid']).reset_index(drop=True);df.to_csv(p,index=False)
dates=sorted(df.date.unique()); cutoff=dates[int(len(dates)*.8)]; hold=df[df.date>=cutoff].copy().reset_index(drop=True)
cols=['C1','market_p','autoets','autotheta','autoarima']+[x+'_'+y for x in ['chronos-bolt-small','chronos-bolt-base','chronos-2'] for y in ['quantile','residual']]
out={'sample':'historical sportsbook main lines; older C1, not current model or Kalshi','cutoff':cutoff,'eligible_total':len(df),'holdout':{},'all_walk_forward':{},'promotion':{'promoted':False,'reason':'No sealed eligible Kalshi market-anchored holdout or confirmed claim; historical cache is not a current or Kalshi baseline.'}}
for col in cols:
 for key,part in [('all_walk_forward',df),('holdout',hold)]:
  z=part[part[col].notna() & part.C1.notna()];out[key][col]=summary(z[col],z.y,z.sport+'|'+z.gid,z.C1)
 if col not in ['C1','market_p']:
  pred,_=weights(df,col); df['blend_'+col]=pred
  for key,part in [('all_walk_forward',df),('holdout',df[df.date>=cutoff])]:
   pp=part['blend_'+col] if key=='all_walk_forward' else frozen_blend(df,col,cutoff)[0]
   out[key]['blend_'+col]=summary(pp,part.y,part.sport+'|'+part.gid,part.C1)
out['current_cal_p']=None;out['current_model_p']=None;out['kalshi_ask']=None
(O/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print('unique player-stat-games',len(df),'holdout cutoff',cutoff)
