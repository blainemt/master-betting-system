#!/usr/bin/env python3
"""Pre-registered discovery-only calibration and validation, night bootstrap + BY."""
import json,math
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import logit,expit
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression
O=Path(__file__).resolve().parent
f=pd.read_parquet(O/'joined.parquet');f=f[(f.horizon==60)&f.y.notna()].copy()
f['split']=np.where(f.date<='2026-11-12','discovery','validation');f['pcal']=np.nan
cells=[(s,k,b) for s in ('nba','nhl') for k in ('ML','SPREAD','TOTAL','TEAM_TOTAL') for b in (['ML'] if k=='ML' else ['main','near','far','high-alt NO'])]
def matrix(x,mu,sd):
 p=np.clip(x.p.to_numpy(float),.001,.999);mid=np.clip(x.mid.to_numpy(float),.001,.999)
 d=x.signed_distance.fillna(0).to_numpy(float)
 return np.column_stack([logit(p),logit(mid),(d-mu)/sd])
models={};estimators={};status={}
for s,k,b in cells:
 mask=(f.sport==s)&(f.market==k)&(f.bucket==b);train=f[mask&(f.split=='discovery')];key=f'{s}:{k}:{b}'
 if train.gid.nunique()<30 or train.date.nunique()<3 or train.y.nunique()<2:
  status[key]='insufficient discovery';continue
 d=train.signed_distance.fillna(0).to_numpy(float);mu=float(d.mean());sd=max(float(d.std()),1e-9)
 model=LogisticRegression(C=1.,solver='lbfgs',max_iter=2000).fit(matrix(train,mu,sd),train.y.astype(int))
 f.loc[mask,'pcal']=model.predict_proba(matrix(f[mask],mu,sd))[:,1]
 estimators[key]=(model,mu,sd)
 models[key]=dict(intercept=float(model.intercept_[0]),coef=model.coef_[0].tolist(),distance_mean=mu,distance_sd=sd,n=len(train),games=int(train.gid.nunique()),nights=int(train.date.nunique()))
# Exact one-contract taker fee at the slipped price, rounding upward to cents.
f['slipped']=f.ask+.01;f['cost']=f.slipped+np.ceil(7*f.slipped*(1-f.slipped)-1e-12)/100
f['edge']=f.pcal-f.cost
f['selected']=(f.edge>0)&(f.cost<1)&(f.split=='validation')
# One side per market contract even if separate cells disagree.
sel=f[f.selected].sort_values(['edge','side'],ascending=[False,True]).drop_duplicates(['sport','gid','ticker'],keep='first').index
f.loc[f.selected,'selected']=False;f.loc[sel,'selected']=True
rng=np.random.default_rng(20261128)
def night_boot(x,values,denom=None):
 if x.date.nunique()<2:return None,None,None
 z=pd.DataFrame({'date':x.date,'v':values,'d':np.ones(len(x)) if denom is None else denom}).groupby('date').sum()
 a=z.v.to_numpy();d=z.d.to_numpy();n=len(a);inds=rng.integers(0,n,(10000,n));den=d[inds].sum(axis=1);num=a[inds].sum(axis=1);sample=num[den>0]/den[den>0]
 if len(sample)<9500:return None,None,len(sample)
 return [float(v) for v in np.quantile(sample,[.025,.975])],sample,len(sample)
def slope(x,col):
 p=x[col].to_numpy(float);y=x.y.to_numpy(float)
 if len(y)<10 or len(np.unique(y))<2 or np.std(p)<1e-8:return None
 lp=logit(np.clip(p,1e-6,1-1e-6))
 def obj(t):
  z=t[0]+t[1]*lp;return np.sum(np.logaddexp(0,z)-y*z)
 result=minimize(obj,[0,1],method='BFGS')
 return [float(v) for v in result.x] if result.success and np.all(np.isfinite(result.x)) else None
def metric(x):
 if x.empty:return dict(n=0,games=0,nights=0)
 y=x.y.to_numpy(float);r=dict(n=len(x),games=int(x.gid.nunique()),nights=int(x.date.nunique()),yes=int((x.side=='yes').sum()),no=int((x.side=='no').sum()),hit=float(y.mean()),mean_ask=float(x.ask.mean()),mean_mid=float(x.mid.mean()),mean_p=float(x.p.mean()))
 for col in ('p','pcal','ask','mid'):
  if x[col].isna().any():continue
  p=x[col].to_numpy(float);pclip=np.clip(p,1e-6,1-1e-6);r[col]=dict(brier=float(np.mean((p-y)**2)),logloss=float(np.mean(-y*np.log(pclip)-(1-y)*np.log(1-pclip))),calibration=slope(x,col))
 for col in ('p','pcal'):
  if x[col].isna().any():continue
  for comparator in ('ask','mid'):
   gain=(x[comparator].to_numpy(float)-y)**2-(x[col].to_numpy(float)-y)**2
   ci,samples,n=night_boot(x,gain);est=float(gain.mean());pvalue=float((1+(np.abs(samples-est)>=abs(est)).sum())/(1+len(samples))) if samples is not None else None
   r[col+'_vs_'+comparator]=dict(gain=est,ci=ci,p=pvalue,replicates=n)
 bets=x[x.selected]
 if len(bets):
  num=bets.y.to_numpy(float)-bets.cost.to_numpy(float);den=bets.cost.to_numpy(float);ci,_,n=night_boot(bets,num,den)
  r['roi']=dict(bets=len(bets),games=int(bets.gid.nunique()),nights=int(bets.date.nunique()),value=float(sum(num)/sum(den)),ci=ci,replicates=n)
 return r
result={}
for s,k,b in cells:
 key=f'{s}:{k}:{b}';x=f[(f.sport==s)&(f.market==k)&(f.bucket==b)]
 result[key]=dict(discovery=metric(x[x.split=='discovery']),validation=metric(x[x.split=='validation']),fit=models.get(key),fit_status=status.get(key,'fit'))
# BY over the full prespecified family; untestable cells get p=1.
mcount=len(cells);harm=sum(1/i for i in range(1,mcount+1))
ps=[]
for key,r in result.items():
 v=r['validation'];p=v.get('pcal_vs_ask',{}).get('p');ps.append((1. if p is None else p,key))
ps.sort();q=1.
for rank in range(mcount,0,-1):
 p,key=ps[rank-1];q=min(q,p*mcount*harm/rank);result[key]['by_q']=float(min(1,q));result[key]['test_p']=float(p)
for r in result.values():
 v=r['validation'];gain=v.get('pcal_vs_ask',{});roi=v.get('roi',{})
 r['gate_numerical']=bool(v['games']>=30 and v['nights']>=3 and gain.get('ci') and gain['ci'][0]>0 and roi.get('value',-1)>0 and roi.get('ci') and roi['ci'][0]>-.02 and r['by_q']<.05)
 # Archived historical input availability is not established; production cannot use these retrospective results.
 r['verdict']='NEEDS_DATA: point-in-time provenance' if r['gate_numerical'] else ('NEEDS_DATA: insufficient fit/validation' if not r['fit'] or v['games']<30 or v['nights']<3 else 'NOT_GO')
# Descriptive extreme check; clustered uncertainty for hit minus probability, not binomial.
x=f[(f.sport=='nba')&(f.p>=.95)]
extreme={}
for split in ['discovery','validation']:
 z=x[x.split==split];r=metric(z)
 if len(z):
  ci,_,n=night_boot(z,z.y.to_numpy(float)-z.p.to_numpy(float));r['hit_minus_model']={'difference':float((z.y-z.p).mean()),'ci':ci,'replicates':n}
 extreme[split]=r
# Apply the same discovery T-60 fits to the independent T-3h price snapshots as sensitivity only.
t=pd.read_parquet(O/'joined.parquet');t=t[(t.horizon==180)&t.y.notna()&(t.date>='2026-11-13')].copy();t['split']='validation';t['pcal']=np.nan
for (sport,market,bucket) in cells:
 key=f'{sport}:{market}:{bucket}';mask=(t.sport==sport)&(t.market==market)&(t.bucket==bucket)
 if key in estimators and mask.any():
  model,mu,sd=estimators[key];t.loc[mask,'pcal']=model.predict_proba(matrix(t[mask],mu,sd))[:,1]
t['slipped']=t.ask+.01;t['cost']=t.slipped+np.ceil(7*t.slipped*(1-t.slipped)-1e-12)/100;t['edge']=t.pcal-t.cost;t['selected']=(t.edge>0)&(t.cost<1)
chosen=t[t.selected].sort_values(['edge','side'],ascending=[False,True]).drop_duplicates(['sport','gid','ticker']).index
t.loc[t.selected,'selected']=False;t.loc[chosen,'selected']=True
sensitivity={}
for sport,market,bucket in cells:
 key=f'{sport}:{market}:{bucket}';z=t[(t.sport==sport)&(t.market==market)&(t.bucket==bucket)];sensitivity[key]=metric(z)
# Directional descriptive tail calibration, each side separately.
tails={}
for sport in ('nba','nhl'):
 for bucket in ('far','high-alt NO'):
  for side in ('yes','no'):
   z=f[(f.sport==sport)&(f.market=='SPREAD')&(f.bucket==bucket)&(f.side==side)&(f.split=='validation')]
   if len(z):
    ci,_,n=night_boot(z,z.y.to_numpy(float)-z.p.to_numpy(float));tails[f'{sport}:{bucket}:{side}']=dict(n=len(z),games=int(z.gid.nunique()),nights=int(z.date.nunique()),hit=float(z.y.mean()),model=float(z.p.mean()),ask=float(z.ask.mean()),hit_minus_model=float((z.y-z.p).mean()),ci=ci)
(O/'results.json').write_text(json.dumps(dict(cells=result,extreme_nba_95=extreme,tail_checks=tails,t3h_sensitivity=sensitivity,model_parameters=models),indent=2,allow_nan=False)+'\n')
print('fit',len(models),'numeric gates',sum(r['gate_numerical'] for r in result.values()))
print('extreme',json.dumps(extreme))
for key,r in result.items():
 print(key,'discovery',r['discovery']['n'],r['discovery']['games'],'validation',r['validation']['n'],r['validation']['games'],'q',r['by_q'],r['verdict'])
