from pathlib import Path
import json
import numpy as np
import pandas as pd

P = Path(__file__).resolve().parent
src = Path('research/historical_trends/data/games_nba.parquet')
cols = ['season','date','home','away','neutral','hs','as_','hml','aml','post','gid','src']
d = pd.read_parquet(src, columns=cols, filters=[('season','in',[2021,2023,2024])])
assert set(d.season.unique()) <= {2021,2023,2024}
d['date'] = pd.to_datetime(d.date).dt.normalize()
counts={'input':len(d)}
h = pd.concat([d[['season','date','home']].rename(columns={'home':'team'}),d[['season','date','away']].rename(columns={'away':'team'})]).dropna()
h = h.groupby(['season','date','team']).size().to_dict()
q=d[(d.neutral==0)&(d.post==0)].copy();counts['regular_nonneutral']=len(q)
q=q[q[['season','date','home','away','gid']].notna().all(axis=1)].copy();counts['identity_valid']=len(q)
dup=q.duplicated(['season','date','home','away'],keep=False)|q.duplicated(['gid'],keep=False);counts['duplicate_excluded']=int(dup.sum());q=q[~dup].copy()
q=q[q.hs.notna() & q.as_.notna() & np.isfinite(q.hs) & np.isfinite(q.as_) & (q.hs!=q.as_)].copy();counts['outcome_valid']=len(q)
for c in ['hml','aml']:q[c]=pd.to_numeric(q[c],errors='coerce')
q=q[np.isfinite(q.hml)&np.isfinite(q.aml)&(q.hml.abs()>=100)&(q.aml.abs()>=100)].copy();counts['odds_valid']=len(q)
def count(row, team, lag):return h.get((row.season,row.date-pd.Timedelta(days=lag),getattr(row,team)),0)
q['visitor_prev']=[count(row,'away',1) for row in q.itertuples(index=False)]
q['home_prev']=[count(row,'home',1) for row in q.itertuples(index=False)]
q['home_prev2']=[count(row,'home',2) for row in q.itertuples(index=False)]
counts['visitor_prior_exactly_one']=int((q.visitor_prev==1).sum());counts['visitor_prior_ambiguous']=int((q.visitor_prev>1).sum())
q=q[q.visitor_prev==1].copy()
q['group']=np.where(q.home_prev==1,'B2B',np.where((q.home_prev==0)&(q.home_prev2==1),'rest1','excluded'))
counts['home_excluded']=int((q.group=='excluded').sum());q=q[q.group!='excluded'].copy();counts['final']=len(q)
def implied(a):return np.where(a>0,100/(a+100),abs(a)/(abs(a)+100))
hp=implied(q.hml.to_numpy());ap=implied(q.aml.to_numpy());q['p']=np.clip(hp/(hp+ap),.01,.99);q['y']=(q.hs>q.as_).astype(int)
q=q.sort_values(['season','date','gid']); q.to_csv(P/'sample.csv',index=False)
train=q[q.season==2021];v=q[q.season.isin([2023,2024])].copy()
r={'prereg_commit':'96b476ed5','counts':counts,'season_group_counts':{f'{s}_{g}':int(n) for (s,g),n in q.groupby(['season','group']).size().items()},'source_counts':{str(k):int(x) for k,x in q.groupby('src').size().items()},'n_planned':3,'n_dates':int(v.date.nunique())}
names=['residual_difference_B2B_minus_rest1','brier_gain','log_loss_gain']
if set(train.group)=={'B2B','rest1'} and set(v.group)=={'B2B','rest1'} and v.date.nunique()>=2:
 offsets=train.groupby('group').apply(lambda x:(x.y-x.p).mean()).to_dict();v['adjusted']=np.clip(v.p+v.group.map(offsets),.01,.99)
 y=v.y.to_numpy();p=v.p.to_numpy();a=v.adjusted.to_numpy();ll=lambda x:-(y*np.log(x)+(1-y)*np.log(1-x))
 v['resid']=y-p;v['bg']=(y-p)**2-(y-a)**2;v['lg']=ll(p)-ll(a)
 r.update(discovery_offsets=offsets,validation_n=len(v),home_wins=int(y.sum()),observed=float(y.mean()),market_p=float(p.mean()),model_p=float(a.mean()),baseline_brier=float(((y-p)**2).mean()),model_brier=float(((y-a)**2).mean()),baseline_log_loss=float(ll(p).mean()),model_log_loss=float(ll(a).mean()),validation_group={g:{'n':int(len(x)),'residual':float(x.resid.mean())} for g,x in v.groupby('group')})
 groups=list(v.groupby('date',sort=True)); ng=len(groups);sums=np.zeros((ng,6))
 for i,(_,x) in enumerate(groups):
  for j,g in enumerate(['B2B','rest1']):
   t=x[x.group==g];sums[i,j*2]=t.resid.sum();sums[i,j*2+1]=len(t)
  sums[i,4]=x.bg.sum();sums[i,5]=x.lg.sum()
 rng=np.random.default_rng(134);boots=[[],[],[]]
 for _ in range(10000):
  z=sums[rng.integers(0,ng,ng)].sum(axis=0);n=z[1]+z[3]
  if z[1] and z[3]:boots[0].append(z[0]/z[1]-z[2]/z[3])
  if n:boots[1].append(z[4]/n);boots[2].append(z[5]/n)
 est=[r['validation_group']['B2B']['residual']-r['validation_group']['rest1']['residual'],float(v.bg.mean()),float(v.lg.mean())];tests=[]
 for name,e,b in zip(names,est,boots):
  b=np.array(b);pval=min(1.,(2*min(int((b<=0).sum()),int((b>=0).sum()))+1)/(len(b)+1)) if len(b)>=9000 else 1.
  tests.append({'name':name,'estimate':float(e),'ci95':np.quantile(b,[.025,.975]).tolist() if len(b)>=9000 else None,'p_approx':pval,'valid_bootstrap':len(b)})
else: tests=[{'name':name,'estimate':None,'ci95':None,'p_approx':1.,'valid_bootstrap':0} for name in names]
def qvalue(p,by=False):
 m=len(p);idx=np.argsort(p);out=np.empty(m);x=1.;c=sum(1/i for i in range(1,m+1)) if by else 1.
 for k in range(m-1,-1,-1):x=min(x,p[idx[k]]*m*c/(k+1));out[idx[k]]=x
 return out
ps=[x['p_approx'] for x in tests]
for x,b,y in zip(tests,qvalue(ps),qvalue(ps,True)):x['q_bh']=float(b);x['q_by']=float(y)
r['tests']=tests
(P/'results.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print(json.dumps(r,indent=2,allow_nan=False))
