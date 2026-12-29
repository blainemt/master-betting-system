#!/usr/bin/env python3
"""Frozen R135 replay. Never reads 2026+ or changes source files."""
import hashlib,json,math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

ROOT=Path('/workspace/master-betting')
OUT=ROOT/'research/codex_buckwild_2026-11-17/lanes/quirky_edges/round_135'
PATHS=[ROOT/'research/quirky_edges/data/nba_games_pbp.parquet',ROOT/'research/quirky_edges/data/nba_joined.parquet']
filt=[('season','>=',2022),('season','<=',2025)]
pcols=['game_id','season','date','home','away','max_period','h1_fta','h2_fta','a1_fta','a2_fta']+[f'{s}_q{i}' for s in ['h','a'] for i in range(1,5)]
qcols=['game_id','season','date','home','away','hs','as_','total','spread','over_odds','under_odds','post']
p=pd.read_parquet(PATHS[0],columns=pcols,filters=filt)
q=pd.read_parquet(PATHS[1],columns=qcols,filters=filt)
p['date']=pd.to_datetime(p['date'],format='%Y%m%d');q['date']=pd.to_datetime(q['date'])
for df in [p,q]:
 for c in ['home','away']: df[c]=df[c].replace({'SAN':'SAS','SA':'SAS','GS':'GSW','NY':'NYK','NO':'NOP','UTAH':'UTA','WSH':'WAS'})
q=q[q.game_id.notna()].copy();q['game_id']=q.game_id.astype('int64')
p=p[p.apply(lambda r: str(int(r.game_id)).startswith(str(200+int(r.season)-2000)),axis=1)].copy()
# IDs such as 22200001 use 222 for the 2022 season.
q=q[q.apply(lambda r: str(int(r.game_id)).startswith(str(200+int(r.season)-2000)),axis=1)].copy()
if p.game_id.duplicated().any() or q.game_id.duplicated().any(): raise ValueError('duplicate matched source IDs')
scorecols=[f'{s}_q{i}' for s in ['h','a'] for i in range(1,5)]
p=p.dropna(subset=scorecols+['home','away','date','h1_fta','h2_fta','a1_fta','a2_fta']).copy()
p=p[(p[['h1_fta','h2_fta','a1_fta','a2_fta']]>=0).all(axis=1)].copy()
p['first']=p.h_q1+p.a_q1+p.h_q2+p.a_q2
p['second']=p.h_q3+p.a_q3+p.h_q4+p.a_q4
p['rh']=p.h_q1+p.h_q2+p.h_q3+p.h_q4;p['ra']=p.a_q1+p.a_q2+p.a_q3+p.a_q4
hist={}; feature=[]
for (season,date), group in p.sort_values(['season','date','game_id']).groupby(['season','date'],sort=True):
 for row in group.itertuples(index=False):
  h=hist.get((season,row.home),[]);a=hist.get((season,row.away),[])
  if len(h)>=5 and len(a)>=5:
   h=np.array(h[-5:]);a=np.array(a[-5:])
   feature.append({'game_id':row.game_id,'season':season,'date':date,'home':row.home,'away':row.away,'rh':row.rh,'ra':row.ra,'max_period':row.max_period,'recent_total':(h[:,2].mean()+a[:,2].mean())/2,'total_fta':h[:,3].mean()+a[:,3].mean(),'f1':h[:,0].mean()+a[:,0].mean(),'f2':h[:,1].mean()+a[:,1].mean(),'f3':abs(h[:,0].mean()-a[:,1].mean())+abs(a[:,0].mean()-h[:,1].mean()),'f4':h[:,0].std()+a[:,0].std(),'f5':(h[-1,0]-h[:-1,0].mean())+(a[-1,0]-a[:-1,0].mean())})
 for row in group.itertuples(index=False):
  total=row.rh+row.ra
  hshift=row.h2_fta-row.h1_fta; ashift=row.a2_fta-row.a1_fta
  hist.setdefault((season,row.home),[]).append((hshift,ashift,total,row.h1_fta+row.h2_fta))
  hist.setdefault((season,row.away),[]).append((ashift,hshift,total,row.a1_fta+row.a2_fta))

f=pd.DataFrame(feature); m=f.merge(q,on=['game_id','season'],suffixes=('_p','_q'),validate='one_to_one')
initial=len(m)
m=m[(m.date_p==m.date_q)&(m.home_p==m.home_q)&(m.away_p==m.away_q)&(m.post==0)&(m.total.between(170,275)) & m.spread.notna() & m.hs.notna() & m.as_.notna() & m.over_odds.notna() & m.under_odds.notna() & (m.over_odds.abs()>=100)&(m.under_odds.abs()>=100)].copy()
# Regulation scores must match final when no overtime; for OT they cannot exceed it.
no_ot=m.max_period==4
m=m[((no_ot)&(m.rh==m.hs)&(m.ra==m.as_))|((m.max_period>4)&(m.rh<=m.hs)&(m.ra<=m.as_))].copy()
push=int(((m.hs+m.as_)==m.total).sum());m=m[(m.hs+m.as_)!=m.total].copy()
def american(o):
 out=np.empty(len(o),dtype=float); pos=o>0; out[pos]=100/(o[pos]+100); out[~pos]=-o[~pos]/(-o[~pos]+100); return out
m['p_over']=american(m.over_odds.to_numpy());m['p_under']=american(m.under_odds.to_numpy());m['fair']=m.p_over/(m.p_over+m.p_under);m['fair_logit']=np.log(m.fair/(1-m.fair));m['y']=((m.hs+m.as_)>m.total).astype(int)
base=['fair_logit','total','spread','recent_total','total_fta']
train=m[m.season.isin([2022,2023])].copy();val=m[m.season.isin([2024,2025])].copy().reset_index(drop=True)
if len(train)<100 or len(val)<100: raise RuntimeError(f'insufficient data train={len(train)} val={len(val)}')
def fit(cols):
 x=train[cols].to_numpy(float);z=val[cols].to_numpy(float);avg=x.mean(axis=0);sd=x.std(axis=0);sd[sd==0]=1
 x=np.column_stack([np.ones(len(x)),(x-avg)/sd]);z=np.column_stack([np.ones(len(z)),(z-avg)/sd]);y=train.y.to_numpy()
 def objective(b):
  v=x@b; return np.mean(np.logaddexp(0,v)-y*v)+.01*np.sum(b[1:]**2)
 def jac(b):
  d=x.T@(expit(x@b)-y)/len(y);d[1:]+=.02*b[1:];return d
 fit=minimize(objective,np.zeros(x.shape[1]),jac=jac,method='BFGS',options={'gtol':1e-8,'maxiter':2000})
 if not fit.success and np.linalg.norm(jac(fit.x))>1e-6: raise RuntimeError(f'optimizer: {fit.message}')
 return np.clip(expit(z@fit.x),.001,.999),fit.x.tolist()
def ll(y,pr):return -(y*np.log(pr)+(1-y)*np.log1p(-pr))
y=val.y.to_numpy();b,bcoef=fit(base);fair=val.fair.to_numpy();dates=pd.factorize(val.date_p)[0]; D=int(dates.max()+1);counts=np.bincount(dates);rng=np.random.default_rng(135)
def cluster_ci(values,n=10000):
 sums=np.bincount(dates,weights=values,minlength=D);draw=rng.integers(0,D,size=(n,D));return np.quantile(sums[draw].sum(axis=1)/counts[draw].sum(axis=1),[.025,.975]).tolist()
def sign_p(values):
 sums=np.bincount(dates,weights=values,minlength=D);obs=abs(sums.sum());exceed=0
 for _ in range(20):
  signs=rng.choice([-1,1],size=(1000,D));exceed+=int((abs(signs@sums)>=obs-1e-15).sum())
 return (exceed+1)/20001

def describe(pr,mask):
 return {'n':int(mask.sum()),'dates':int(val.loc[mask,'date_p'].nunique()),'observed':float(y[mask].mean()),'predicted':float(pr[mask].mean()),'log_loss':float(ll(y[mask],pr[mask]).mean()),'brier':float(np.mean((y[mask]-pr[mask])**2))}
def economics(pr):
 po=val.p_over.to_numpy();pu=val.p_under.to_numpy();fee=lambda p:.07*p*(1-p)
 eo=pr-po-fee(po);eu=(1-pr)-pu-fee(pu);side=np.where((eo>0)&(eo>=eu),1,np.where(eu>0,-1,0));select=side!=0
 price=np.where(side==1,po,pu);win=np.where(side==1,y,1-y)
 def one(c):
  ok=select&(c<1); n=int(ok.sum())
  if n==0:return {'n':0,'roi':None,'ci95':None}
  cost=np.where(ok,c,0);net=np.where(ok,win-c-fee(c),0);den=cost.sum();denc=np.bincount(dates,weights=cost,minlength=D);numc=np.bincount(dates,weights=net,minlength=D);draw=rng.integers(0,D,size=(10000,D));num=numc[draw].sum(axis=1);de=denc[draw].sum(axis=1);good=de>0
  return {'n':n,'roi':float(net.sum()/den),'ci95':np.quantile(num[good]/de[good],[.025,.975]).tolist()}
 return {'converted_close':one(price),'plus_1c':one(price+.01)}
res={'sources':{'paths':[str(path.relative_to(ROOT)) for path in PATHS], 'note':'full-file hashes omitted to avoid reading any sealed-season row groups'},'counts':{'pbp_filtered':len(p),'price_filtered':len(q),'hist_ready':len(f),'joined':initial,'pushes':push,'train':len(train),'train_by_season':{str(s):int((train.season==s).sum()) for s in [2022,2023]},'validation':len(val),'validation_dates':D},'baseline_coefficients':bcoef,'seasons':{},'tests':[]}
for name,mask in [('2024',val.season.to_numpy()==2024),('2025',val.season.to_numpy()==2025),('pooled',np.ones(len(val),dtype=bool))]:res['seasons'][name]={'market_no_vig':describe(fair,mask),'baseline':describe(b,mask)}
for k in range(1,6):
 pred,coef=fit(base+[f'f{k}']);gain=ll(y,b)-ll(y,pred);ci=cluster_ci(gain);pval=sign_p(gain)
 entry={'feature':f'f{k}','coefficients':coef,'pooled_gain':float(gain.mean()),'gain_ci95':ci,'p_two_sided':pval,'seasons':{},'book_price_conversion_descriptive':economics(pred)}
 for season in [2024,2025]:
  mask=val.season.to_numpy()==season;entry['seasons'][str(season)]={'gain':float(gain[mask].mean()),'metrics':describe(pred,mask)}
 res['tests'].append(entry)
ps=np.array([x['p_two_sided'] for x in res['tests']]+[1.]*5);n=len(ps);order=np.argsort(ps);qs=np.empty(n);prev=1
for rank in range(n-1,-1,-1):
 i=order[rank];prev=min(prev,ps[i]*n/(rank+1));qs[i]=prev
for i,t in enumerate(res['tests']):
 t['q_bh']=float(qs[i]);t['q_by']=float(min(1,qs[i]*sum(1/j for j in range(1,n+1))))
 t['developmental_lead']=bool(t['gain_ci95'][0]>0 and t['q_by']<.1 and all(t['seasons'][str(s)]['gain']>0 and t['seasons'][str(s)]['metrics']['n']>=100 and t['seasons'][str(s)]['metrics']['dates']>=30 for s in (2024,2025)))
(OUT/'results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
print(json.dumps({'counts':res['counts'],'test_count':len(res['tests'])},indent=2))
