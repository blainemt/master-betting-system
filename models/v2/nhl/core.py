import os,sys
sys.dont_write_bytecode=True
os.environ.setdefault('OMP_NUM_THREADS','1')
import json,glob,math,pickle
from collections import defaultdict
from datetime import date,datetime,timezone
import numpy as np
import pandas as pd
from scipy.stats import poisson,nbinom
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import PoissonRegressor
from sklearn.isotonic import IsotonicRegression
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
from fetch import ROOT,CACHE
import sys
sys.path.insert(0,str(ROOT))
from models import nhl as v1

def latest_game_date():
 """Refresh cursor without loading every stats report and box into memory."""
 latest=None
 for folder in (ROOT/'data/raw/nhl_box',CACHE/'box'):
  for path in folder.glob('*.json'):
   with path.open() as source:d=json.load(source)
   day=d.get('gameDate','')
   if d.get('playerByGameStats') and day<date.today().isoformat():
    latest=max(latest or day,day)
 if latest is None:raise ValueError('No usable completed NHL boxes')
 return latest

def load():
 stats={};summary={}
 for f in (CACHE/'complete_stats').glob('*.json'):
  target=stats if 'timeonice' in f.name else summary
  for p in json.load(open(f)).get('data',[]):target[(p['gameId'],p['playerId'])]=p
 games={}
 for f in list((ROOT/'data/raw/nhl_box').glob('*.json'))+list((CACHE/'box').glob('*.json')):
  d=json.load(open(f))
  if d.get('playerByGameStats') and d.get('gameDate','')<date.today().isoformat():games[d['id']]=d
 return sorted(games.values(),key=lambda d:(d['gameDate'],d['id'])),stats,summary

def avg(h,k,n,default):return float(np.mean([x[k] for x in h[-n:]])) if h else default

def feature(p,team,opp,day,season,home,ph,th):
 h=[x for x in ph.get(p['playerId'],[]) if x['date']<day];s=[x for x in h if x['season']==season];a=[x for x in th.get(team,[]) if x['date']<day];b=[x for x in th.get(opp,[]) if x['date']<day]
 f={'home':float(home),'defense':float(p.get('position')=='D'),'season_gp':len(s),'career_gp':len(h)}
 for k,default in [('sog',1.5576436187283813),('points',.45),('toi',14),('pp',1),('pppoints',.12)]:
  for n in (3,5,10,20):f[f'{k}_{n}']=avg(h,k,n,default)
  f[k+'_season']=avg(s,k,max(len(s),1),default)
  for n in (3,5,10,20):
   z=default
   for x in h[-100:]:z=2/(n+1)*x[k]+(1-2/(n+1))*z
   f[f'{k}_ewm{n}']=z
 f['v1_toi']=avg(s,'toi',10,0)
 f['shrunk_sog']=(sum(x['sog'] for x in s[-10:])+10*v1.PRIOR)/(len(s[-10:])+10)
 f['shrunk_points']=(sum(x['points'] for x in s[-10:])+4.5)/(len(s[-10:])+10)
 for k in ('sog','points'):f[k+'_per60']=60*f[k+'_20']/max(f['toi_20'],1)
 f['pp_toi_share']=f['pp_20']/max(f['toi_20'],1);f['pp_points_share']=f['pppoints_20']/max(f['points_20'],.1)
 for label,hist in [('team',a),('opp',b)]:
  rest=min((date.fromisoformat(day)-date.fromisoformat(hist[-1]['date'])).days,14) if hist else 7
  f[label+'_rest']=rest;f[label+'_b2b']=float(rest==1)
  for n in (10,20):
   for k,default in [('sf',30),('sa',30),('gf',3),('ga',3)]:f[f'{label}_{k}_{n}']=avg(hist,k,n,default)
  recent=hist[-20:];f[label+'_sv']= (sum(x['saves'] for x in recent)+90)/(sum(x['shots'] for x in recent)+100)
 latest=max([x['date'] for x in h+a+b],default='1900-01-01')
 return f,latest

def build():
 games,stats,summary=load();ph=defaultdict(list);th=defaultdict(list);rows=[]
 for d in games:
  day=d['gameDate'];season=str(d['id'])[:4]
  for side,other in [('awayTeam','homeTeam'),('homeTeam','awayTeam')]:
   team=d[side]['abbrev'];opp=d[other]['abbrev']
   for group in ('forwards','defense'):
    for p in d['playerByGameStats'][side].get(group,[]):
     toi=v1.toi_min(p.get('toi','0:00'))
     if toi<=0:continue
     f,latest=feature(p,team,opp,day,season,side=='homeTeam',ph,th)
     t=stats.get((d['id'],p['playerId']),{});s=summary.get((d['id'],p['playerId']),{})
     r=dict(pid=p['playerId'],name=p['name']['default'],position=p.get('position','D' if group=='defense' else 'C'),team=team,opp=opp,date=day,season=season,gid=d['id'],sog=p.get('sog',0),points=p.get('goals',0)+p.get('assists',0),toi=toi,pp=t.get('ppTimeOnIce',0)/60,pppoints=s.get('ppPoints',s.get('powerPlayPoints',0)),asof=latest,pp_available=bool(t))
     rows.append(dict(r,**f));ph[p['playerId']].append(r)
   goalies=d['playerByGameStats'][side].get('goalies',[])
   shots=sum(g.get('shotsAgainst',0) for g in goalies);saves=sum(g.get('saves',0) for g in goalies)
   # Some api-web schemas encode saves as saveShotsAgainst instead.
   if not shots:
    for g in goalies:
     try:sv,sh=map(int,g.get('saveShotsAgainst','0/0').split('/'));saves+=sv;shots+=sh
     except Exception:pass
   th[team].append(dict(date=day,sf=d[side]['sog'],sa=d[other]['sog'],gf=d[side]['score'],ga=d[other]['score'],saves=saves,shots=shots))
 return pd.DataFrame(rows),ph,th

def v1x(df,market):
 lam=df['shrunk_'+market].values;n=np.minimum(df.season_gp.values,10);toi=np.where(n>0,df.v1_toi,0)
 return np.array([np.log1p(lam),np.log1p(toi),df.defense,np.log1p(n),(n==0).astype(float)]).T

def fit_all(tr,features,market):
 X=tr[features].values;y=tr[market].values
 models={};models['v1_glm']=v1.fit_poisson(v1x(tr,market),y)
 models['glm_poisson']=make_pipeline(StandardScaler(),PoissonRegressor(alpha=.05,max_iter=250)).fit(X,y)
 # NB2 log-link IRLS; fixed dispersion estimated using training Poisson residuals.
 mu=models['glm_poisson'].predict(X);alpha=max(.001,float(np.sum((y-mu)**2-y)/np.sum(mu**2)))
 z=StandardScaler().fit(X);Z=np.c_[np.ones(len(X)),z.transform(X)];w=np.zeros(Z.shape[1]);w[0]=np.log(y.mean())
 for _ in range(35):
  m=np.exp(np.clip(Z@w,-8,5));weights=m/(1+alpha*m);target=Z@w+(y-m)/m
  nw=np.linalg.solve((Z*weights[:,None]).T@Z+np.diag([0]+[10]*(Z.shape[1]-1)),Z.T@(weights*target))
  if np.max(abs(nw-w))<1e-6:break
  w=nw
 models['negbin_glm']=(z,w,alpha)
 models['xgboost']=XGBRegressor(objective='count:poisson',n_estimators=170,max_depth=3,learning_rate=.035,min_child_weight=80,subsample=.85,colsample_bytree=.85,n_jobs=2,random_state=42).fit(X,y)
 models['lightgbm']=LGBMRegressor(objective='poisson',n_estimators=180,num_leaves=12,learning_rate=.025,min_child_samples=150,reg_lambda=10,verbosity=-1,n_jobs=2,random_state=42).fit(X,y)
 return models

def predict(models,df,features,market):
 X=df[features].values;out={'v1_baseline':(df['shrunk_'+market].values,0)}
 for k,m in models.items():
  if k=='v1_glm':mu=np.exp(np.clip(np.c_[np.ones(len(df)),(v1x(df,market)-m['mu'])/m['sd']]@m['w'],-8,5));a=0
  elif k=='negbin_glm':z,w,a=m;mu=np.exp(np.clip(np.c_[np.ones(len(df)),z.transform(X)]@w,-8,5))
  else:mu=m.predict(X);a=0
  out[k]=(np.clip(mu,.02,15),a)
 out['ensemble']=(np.mean([out[k][0] for k in ('glm_poisson','negbin_glm','xgboost','lightgbm')],axis=0),models['negbin_glm'][2]/2)
 return out

def probs(mu,a,lines):return nbinom.sf(lines,1/a,(1/a)/(1/a+mu)) if a>.00001 else poisson.sf(lines,mu)
def evaluate(df,mu,a,market,cal=None):
 fixed=[1.5,2.5,3.5] if market=='sog' else [.5,1.5];lines=np.column_stack([np.floor(df[market+'_10'])+.5]+[np.full(len(df),l) for l in fixed]);y=df[market].values;target=y[:,None]>lines;p=probs(mu[:,None],a,np.floor(lines));p=np.clip(cal.predict(p.ravel()).reshape(p.shape) if cal is not None else p,1e-6,1-1e-6)
 loss=-(target*np.log(p)+(1-target)*np.log1p(-p));ll=nbinom.logpmf(y,1/a,(1/a)/(1/a+mu)) if a>.00001 else poisson.logpmf(y,mu)
 bins=[]
 for lo in np.arange(0,1,.1):
  sel=(p>=lo)&(p<lo+.1);bins.append(dict(lo=float(lo),hi=float(lo+.1),n=int(sel.sum()),pred=float(p[sel].mean()) if sel.any() else None,obs=float(target[sel].mean()) if sel.any() else None))
 metrics=dict(n=len(df),logloss=float(loss.mean()),brier=float(((p-target)**2).mean()),count_logscore=float(ll.mean()),mae=float(abs(y-mu).mean()),by_line={str(l):{'logloss':float(loss[:,j].mean()),'brier':float(((p[:,j]-target[:,j])**2).mean())} for j,l in enumerate(['pseudo']+fixed)})
 return metrics,bins,loss.mean(1),p.ravel(),target.ravel()
