from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
src=Path('research/historical_trends/data/games_nba.parquet')
cols=['season','date','home','away','neutral','hs','as_','hml','aml','post','gid','src']
d=pd.read_parquet(src,columns=cols,filters=[('season','in',[2021,2023,2024])])
assert set(d.season.unique())<=set([2021,2023,2024])
d['date']=pd.to_datetime(d.date).dt.normalize()
c={'input_rows':len(d)}
h=pd.concat([d[['season','date','home']].rename(columns={'home':'team'}),d[['season','date','away']].rename(columns={'away':'team'})]).dropna()
h=h.groupby(['season','date','team']).size().rename('previous_count').reset_index()
q=d[(d.neutral==0)&(d.post==0)].copy(); c['regular_nonneutral']=len(q)
q['prev_date']=q.date-pd.Timedelta(days=1)
q=q.merge(h,left_on=['season','prev_date','away'],right_on=['season','date','team'],how='left',suffixes=('','_prior'))
c['prior_match_at_least_one']=int((q.previous_count>=1).sum()); c['prior_match_ambiguous']=int((q.previous_count>1).sum())
q=q[q.previous_count==1].copy();c['prior_match_unique']=len(q)
q=q[q[['season','date','home','away','gid']].notna().all(axis=1)].copy();c['valid_identity']=len(q)
dup=q.duplicated(['season','date','home','away'],keep=False)|q.duplicated(['gid'],keep=False);c['duplicate_current_rows_excluded']=int(dup.sum());q=q[~dup].copy();c['unique_current']=len(q)
q=q[q.hs.notna() & q.as_.notna() & (q.hs!=q.as_)].copy();c['valid_outcome']=len(q)
for col in ['hml','aml']: q[col]=pd.to_numeric(q[col],errors='coerce')
q=q[np.isfinite(q.hml)&np.isfinite(q.aml)&(q.hml.abs()>=100)&(q.aml.abs()>=100)].copy();c['valid_moneylines']=len(q)
def imp(a): return np.where(a>0,100/(a+100),np.abs(a)/(np.abs(a)+100))
h=imp(q.hml.to_numpy());a=imp(q.aml.to_numpy());q['p']=h/(h+a);q['y']=(q.hs>q.as_).astype(int)
q=q.sort_values(['season','date','gid']);q[['season','date','home','away','hs','as_','hml','aml','src','gid','p','y']].to_csv(P/'sample.csv',index=False)
train=q[q.season==2021]; val=q[q.season.isin([2023,2024])]
r={'prereg_commit':'8a15ee664','source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'counts':c,'season_counts':{str(k):int(v) for k,v in q.groupby('season').size().items()},'source_counts':{str(k):int(v) for k,v in q.groupby('src').size().items()},'training_n':len(train),'validation_n':len(val),'validation_dates':int(val.date.nunique()),'tests_planned':3}
if len(train)>0 and len(val)>0:
 residual=float((train.y-train.p).mean());y=val.y.to_numpy();base=np.clip(val.p.to_numpy(),.01,.99);alt=np.clip(base+residual,.01,.99)
 ll=lambda p: -(y*np.log(p)+(1-y)*np.log(1-p))
 arr=np.stack([y-base,(y-base)**2-(y-alt)**2,ll(base)-ll(alt)],axis=1)
 r.update(train_residual=residual,training_home_wins=int(train.y.sum()),validation_home_wins=int(y.sum()),validation_average_market=float(base.mean()),validation_average_adjusted=float(alt.mean()),baseline_brier=float(np.mean((y-base)**2)),adjusted_brier=float(np.mean((y-alt)**2)),baseline_log_loss=float(ll(base).mean()),adjusted_log_loss=float(ll(alt).mean()))
 dates,inv=np.unique(val.date.to_numpy(),return_inverse=True);groups=[np.flatnonzero(inv==i) for i in range(len(dates))]; ps=[1.]*3; ci=[None]*3
 if len(groups)>=2:
  rng=np.random.default_rng(133); sums=np.array([arr[g].sum(axis=0) for g in groups]);sizes=np.array([len(g) for g in groups]); boot=np.empty((10000,3))
  for i in range(len(boot)):
   k=rng.integers(0,len(groups),len(groups));boot[i]=sums[k].sum(axis=0)/sizes[k].sum()
  ci=np.quantile(boot,[.025,.975],axis=0).T.tolist();ps=[min(1,2*min(float((boot[:,j]<=0).mean()),float((boot[:,j]>=0).mean()))) for j in range(3)]
 def qvalues(p,by=False):
  n=len(p);idx=np.argsort(p); out=np.empty(n);v=1.;c=sum(1/i for i in range(1,n+1)) if by else 1
  for k in range(n-1,-1,-1): v=min(v,p[idx[k]]*n*c/(k+1));out[idx[k]]=v
  return out
 bh=qvalues(ps);by=qvalues(ps,True)
 r['tests']=[{'name':n,'estimate':float(arr[:,i].mean()),'ci95':ci[i],'p_approx':ps[i],'q_bh':float(bh[i]),'q_by':float(by[i])} for i,n in enumerate(['home_win_residual','brier_gain','log_loss_gain'])]
else: r['status']='insufficient data';r['tests']=[{'name':n,'p_approx':1.,'q_bh':1.,'q_by':1.} for n in ['home_win_residual','brier_gain','log_loss_gain']]
(P/'results.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print(json.dumps(r,indent=2,allow_nan=False))
