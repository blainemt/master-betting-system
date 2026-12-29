#!/usr/bin/env python3
"""Historical exploration, fixed sample, paired game-cluster uncertainty."""
import json, math, os, sys, warnings
from pathlib import Path
import numpy as np,pandas as pd
from ts_forecaster import history_before,classical,chronos_batch,cdf_probability,residual_probability
warnings.filterwarnings('ignore')
D=Path('/tmp/timeseries_2026_12_03'); O=Path(__file__).resolve().parent

def clip(p): return np.clip(np.asarray(p,dtype=float),.001,.999)
def loss(p,y): p=clip(p);return -(y*np.log(p)+(1-y)*np.log1p(-p))
def logit(p): p=clip(p);return np.log(p/(1-p))
def sigmoid(x): return 1/(1+np.exp(-np.clip(x,-30,30)))
def summary(p,y,groups,base):
 p=clip(p);y=np.asarray(y,float);base=clip(base); rng=np.random.default_rng(4043)
 ll=loss(p,y);bl=(p-y)**2; dl=ll-loss(base,y);db=bl-(base-y)**2
 uniq,inv=np.unique(groups,return_inverse=True); a=np.bincount(inv,weights=dl);b=np.bincount(inv,weights=db); n=np.bincount(inv)
 ix=rng.integers(0,len(uniq),size=(2000,len(uniq)));den=n[ix].sum(axis=1)
 ci=lambda x:[float(z) for z in np.quantile(x,[.05,.95])]
 buckets={}
 for label,lo,hi in [('70-75',.7,.75),('75-80',.75,.8),('80-85',.8,.85),('85+',.85,1.01),('>=75',.75,1.01),('>=80',.8,1.01),('>=85',.85,1.01)]:
  s=(p>=lo)&(p<hi);buckets[label]={'n':int(s.sum()),'hit_rate':float(y[s].mean()) if s.any() else None}
 cal=[]
 for j in range(10):
  s=(p>=j/10)&(p<(j+1)/10 if j<9 else p<=1)
  cal.append({'bin':f'{j*10}-{(j+1)*10}','n':int(s.sum()),'mean_p':float(p[s].mean()) if s.any() else None,'hit_rate':float(y[s].mean()) if s.any() else None})
 return {'n':len(y),'games':len(uniq),'log_loss':float(ll.mean()),'brier':float(bl.mean()),'delta_log_loss_ci90':ci(a[ix].sum(axis=1)/den),'delta_brier_ci90':ci(b[ix].sum(axis=1)/den),'buckets':buckets,'calibration':cal}

def weights(frame,col):
 # date grouping: fit on dates strictly earlier than the entire prediction day.
 out=np.full(len(frame),np.nan);used=[]
 for date,idx in frame.groupby('date',sort=True).groups.items():
  ix=np.asarray(list(idx)); hist=frame.index[frame.date<date].to_numpy()
  if len(hist)<100: w=0.
  else:
   y=frame.y.to_numpy()[hist]; a=logit(frame.C1.to_numpy()[hist]); b=logit(frame[col].to_numpy()[hist]);
   w=min([0,.25,.5,.75,1],key=lambda w:loss(sigmoid((1-w)*a+w*b),y).mean())
  out[ix]=sigmoid((1-w)*logit(frame.C1.to_numpy()[ix])+w*logit(frame[col].to_numpy()[ix]));used.append(w)
 return out,used

def frozen_blend(frame,col,cutoff):
 # Freeze the weight using only pre-holdout dates; never update it in holdout.
 train=frame[frame.date<cutoff]; hold=frame[frame.date>=cutoff]
 if len(train)<100: w=0.
 else:
  a=logit(train.C1);b=logit(train[col]);y=train.y.to_numpy()
  w=min([0,.25,.5,.75,1],key=lambda q:loss(sigmoid((1-q)*a+q*b),y).mean())
 return sigmoid((1-w)*logit(hold.C1)+w*logit(hold[col])),w

def main():
 c=pd.read_csv(D/'candidates.csv',dtype={'gid':str,'pid':str}); hist={s:pd.read_csv(D/f'{s}_raw.csv',dtype={'gid':str,'pid':str}) for s in ['nba','nhl']}; h=[]; records=[]
 indexes={}
 for sport,frame in hist.items():
  frame=frame[frame.opportunity>0].sort_values(['date','gid'])
  indexes[sport]={pid:g for pid,g in frame.groupby('pid',sort=False)}
 for pos,r in enumerate(c.to_dict('records')):
  if pos%100==0:print('classical rows',pos,flush=True)
  g=indexes[r['sport']].get(r['pid'])
  if g is None:continue
  v=g.loc[g.date.astype(str)<str(r['date']),r['stat_name']].dropna().to_numpy(dtype=float)
  if len(v)<10: continue
  k=math.floor(float(r['line']))+1
  # Only half-integer main lines are unambiguous as a >= integer event.
  if abs(float(r['line'])-(k-.5))>1e-6: continue
  means,probs=classical(v,k)
  r.update({'k':k,'y':int(float(r['actual'])>=k),'history_n':len(v),**probs});records.append(r);h.append(v)
 print('eligible',len(records),flush=True)
 for model in ['amazon/chronos-bolt-small','amazon/chronos-bolt-base','amazon/chronos-2']:
  name=model.split('/')[-1];print('inference',name,flush=True)
  for rec,v,(q,mean) in zip(records,h,chronos_batch(h,model)):
   rec[name+'_quantile']=cdf_probability(q,rec['k']);rec[name+'_residual']=residual_probability(v,mean,rec['k'])
  print('done',name,flush=True)
 df=pd.DataFrame(records).sort_values(['date','sport','gid','pid','hash']).drop_duplicates(['sport','stat_name','gid','pid']).reset_index(drop=True)
 df.to_csv(O/'historical_predictions.csv',index=False)
 dates=sorted(df.date.unique()); cutoff=dates[int(len(dates)*.8)]; hold=df[df.date>=cutoff].copy().reset_index(drop=True)
 cols=['C1','market_p','autoets','autotheta','autoarima']+[x+'_'+y for x in ['chronos-bolt-small','chronos-bolt-base','chronos-2'] for y in ['quantile','residual']]
 out={'sample':'historical sportsbook main lines; older C1, not current model or Kalshi','cutoff':cutoff,'eligible_total':len(df),'holdout':{},'all_walk_forward':{},'promotion':{'promoted':False,'reason':'No sealed eligible Kalshi market-anchored holdout or confirmed claim; historical cache is not a current or Kalshi baseline.'}}
 for col in cols:
  for key,part in [('all_walk_forward',df),('holdout',hold)]:
   ok=part[col].notna() & part.C1.notna(); z=part[ok];out[key][col]=summary(z[col],z.y,z.sport+'|'+z.gid,z.C1)
  if col not in ['C1','market_p']:
   pred,w=weights(df,col); df['blend_'+col]=pred
   for key,part in [('all_walk_forward',df),('holdout',df[df.date>=cutoff])]:
    pp=part['blend_'+col] if key=='all_walk_forward' else frozen_blend(df,col,cutoff)[0]
    out[key]['blend_'+col]=summary(pp,part.y,part.sport+'|'+part.gid,part.C1)
 out['current_cal_p']=None;out['current_model_p']=None;out['kalshi_ask']=None
 (O/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print('wrote results',flush=True)
if __name__=='__main__':main()
