#!/usr/bin/env python3
"""Synthetic ladder-rung exploration; thresholds depend only on past games."""
import json,math
from pathlib import Path
import numpy as np,pandas as pd
from ts_forecaster import classical,chronos_batch,cdf_probability,residual_probability
from backtest import summary
D=Path('/tmp/timeseries_2026_12_03');O=Path(__file__).resolve().parent

def main():
 c=pd.read_csv(O/'historical_predictions.csv',dtype={'gid':str,'pid':str}); hist={s:pd.read_csv(D/f'{s}_raw.csv',dtype={'gid':str,'pid':str}) for s in ['nba','nhl']};idx={}
 for s,df in hist.items():
  df=df[df.opportunity>0].sort_values(['date','gid']);idx[s]={pid:g for pid,g in df.groupby('pid',sort=False)}
 contexts=[]; base=[]
 for i,r in enumerate(c.to_dict('records')):
  v=idx[r['sport']][r['pid']];v=v.loc[v.date<r['date'],r['stat_name']].dropna().to_numpy(dtype=float);mean=v[-10:].mean()
  low=max(1,round(.6*mean));high=max(low+1,math.ceil(1.6*mean));means,_=classical(v,low)
  base.append((r,low,high,means));contexts.append(v)
  if i%100==0:print('classical',i,flush=True)
 outputs={}
 for model in ['amazon/chronos-bolt-small','amazon/chronos-bolt-base','amazon/chronos-2']:
  print('inference',model,flush=True);outputs[model.split('/')[-1]]=chronos_batch(contexts,model)
 rows=[]
 for i,((r,lo,hi,means),v) in enumerate(zip(base,contexts)):
  for k,side in [(lo,'yes'),(hi,'no')]:
   p={name:residual_probability(v,m,k) for name,m in means.items()}
   for name,vals in outputs.items():
    q,m=vals[i];p[name+'_quantile']=cdf_probability(q,k);p[name+'_residual']=residual_probability(v,m,k)
   if side=='no':p={name:1-value for name,value in p.items()}
   y=int(float(r['actual'])>=k); y=y if side=='yes' else 1-y
   rows.append(dict(sport=r['sport'],gid=r['gid'],date=r['date'],pid=r['pid'],stat=r['stat_name'],threshold=k,side=side,y=y,**p))
 df=pd.DataFrame(rows);df.to_csv(O/'ladder_predictions.csv',index=False)
 results={'description':'Synthetic prior-history-based thresholds; no market or current model comparison available','n':len(df),'metrics':{}}
 for name in list(means)+[n+'_'+v for n in outputs for v in ['quantile','residual']]:
  z=summary(df[name],df.y,df.sport+'|'+df.gid,np.full(len(df),.5));z['delta_log_loss_ci90']=None;z['delta_brier_ci90']=None;results['metrics'][name]=z
 (O/'ladder_results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
 print('done',len(df),flush=True)
if __name__=='__main__':main()
