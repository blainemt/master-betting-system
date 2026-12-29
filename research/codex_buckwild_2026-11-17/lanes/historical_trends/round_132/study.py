from pathlib import Path
import hashlib, json, math
import numpy as np
import pandas as pd

P=Path(__file__).resolve().parent
source=Path('research/historical_trends/data/games_nba.parquet')
cols=['season','date','home','away','neutral','hs','as_','hml','aml','post','gid','src']
d=pd.read_parquet(source,columns=cols,filters=[('season','>=',2021),('season','<=',2024)])
assert set(d.season.unique()).issubset({2021,2022,2023,2024})
d['date']=pd.to_datetime(d['date']).dt.normalize()
d['prior_date']=d['date']-pd.Timedelta(days=1)
counts={'input_rows':len(d)}
a=d[['season','date','home']].rename(columns={'home':'team'})
b=d[['season','date','away']].rename(columns={'away':'team'})
history=pd.concat([a,b],ignore_index=True).dropna(subset=['season','date','team'])
history=history.groupby(['season','date','team'],dropna=False).size().rename('prior_game_count').reset_index()
q=d[(d.home.isin(['DEN','Denver'])) & (d.neutral==0) & (d.post==0)].copy()
counts['denver_home_regular_nonneutral']=len(q)
q=q.merge(history,left_on=['season','prior_date','away'],right_on=['season','date','team'],how='left',suffixes=('','_prior'))
counts['previous_day_any_match']=int((q.prior_game_count>=1).sum())
counts['excluded_multiple_prior_games']=int((q.prior_game_count>1).sum())
q=q[q.prior_game_count==1].copy(); counts['unique_previous_game']=len(q)
valid_key=q[['season','date','home','away']].notna().all(axis=1)
q=q[valid_key].copy(); counts['valid_identity']=len(q)
q=q[q.hs.notna() & q.as_.notna() & (q.hs!=q.as_)].copy(); counts['valid_outcome']=len(q)
for col in ['hml','aml']:
 q[col]=pd.to_numeric(q[col],errors='coerce')
valid_odds=np.isfinite(q.hml) & np.isfinite(q.aml) & (q.hml.abs()>=100) & (q.aml.abs()>=100)
q=q[valid_odds].copy(); counts['valid_both_moneylines']=len(q)
def imp(a): return np.where(a>0, 100/(a+100), np.abs(a)/(np.abs(a)+100))
h=imp(q.hml.to_numpy()); a=imp(q.aml.to_numpy())
q['p']=h/(h+a); q['y']=(q.hs>q.as_).astype(int)
q=q.sort_values(['season','date','gid'])
q[['season','date','home','away','hs','as_','hml','aml','src','gid','p','y']].to_csv(P/'sample.csv',index=False)
train=q[q.season.isin([2021,2022])]; val=q[q.season.isin([2023,2024])]
result={'prereg':'8dd662b53','input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'counts':counts,'per_season':{str(k):int(v) for k,v in q.groupby('season').size().items()},'train_n':len(train),'validation_n':len(val),'validation_dates':int(val.date.nunique()),'tests_planned':3}
if len(train) and len(val):
 r=(train.y-train.p).mean(); base=np.clip(val.p.to_numpy(),.01,.99); y=val.y.to_numpy(); alt=np.clip(base+r,.01,.99)
 arr=np.array([y-base,(y-base)**2-(y-alt)**2, -(y*np.log(base)+(1-y)*np.log(1-base))+ (y*np.log(alt)+(1-y)*np.log(1-alt))]).T
 result.update(train_residual=float(r),train_home_wins=int(train.y.sum()),validation_wins=int(y.sum()),validation_avg_book_probability=float(base.mean()),validation_avg_adjusted_probability=float(alt.mean()),baseline_brier=float(np.mean((y-base)**2)),adjusted_brier=float(np.mean((y-alt)**2)),baseline_log_loss=float(np.mean(-(y*np.log(base)+(1-y)*np.log(1-base)))),adjusted_log_loss=float(np.mean(-(y*np.log(alt)+(1-y)*np.log(1-alt)))))
 dates,inv=np.unique(val.date.to_numpy(),return_inverse=True); groups=[np.flatnonzero(inv==i) for i in range(len(dates))]
 estimates=arr.mean(axis=0); ps=[1.0]*3; intervals=[None]*3
 if len(dates)>=2:
  rng=np.random.default_rng(132); draws=np.empty((10000,3))
  for i in range(len(draws)):
   ids=rng.integers(0,len(groups),len(groups)); sample=np.concatenate([groups[j] for j in ids]); draws[i]=arr[sample].mean(axis=0)
  intervals=np.quantile(draws,[.025,.975],axis=0).T.tolist()
  ps=[min(1.,2*min(float((draws[:,j]<=0).mean()),float((draws[:,j]>=0).mean()))) for j in range(3)]
 def correct(p,by=False):
  n=len(p); order=np.argsort(p); out=np.empty(n); running=1.; c=sum(1/i for i in range(1,n+1)) if by else 1
  for k in range(n-1,-1,-1):
   idx=order[k]; running=min(running,p[idx]*n*c/(k+1));out[idx]=running
  return out.tolist()
 bh,by=correct(ps),correct(ps,True)
 result['tests']=[{'name':name,'estimate':float(estimates[i]),'ci95':intervals[i],'p_approx':ps[i],'q_bh':bh[i],'q_by':by[i]} for i,name in enumerate(['home_win_residual','brier_gain','log_loss_gain'])]
else:
 result['status']='insufficient eligible data'; result['tests']=[{'name':name,'estimate':None,'ci95':None,'p_approx':1.,'q_bh':1.,'q_by':1.} for name in ['home_win_residual','brier_gain','log_loss_gain']]
(P/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps(result,indent=2,allow_nan=False))
