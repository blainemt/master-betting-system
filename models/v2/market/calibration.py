"""Chronological calibration alternatives; validation labels never fit the map.
Only group-frequency intervals are reported; no per-outcome coverage guarantee.
"""
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,logit
from sklearn.isotonic import IsotonicRegression

def compare(p,y,dates):
 p=np.clip(np.asarray(p),1e-6,1-1e-6);y=np.asarray(y);dates=np.asarray(dates)
 unique=np.unique(dates);cut=unique[max(1,int(len(unique)*.75))] if len(unique)>1 else None
 if cut is None:return {'status':'insufficient dated clusters','chosen':'identity'}
 train=dates<cut;valid=~train
 if train.sum()<1000 or len(np.unique(dates[train]))<100:return {'status':'insufficient data: 1000 rows / 100 clusters required','chosen':'identity'}
 x=logit(p);opt=minimize(lambda b:np.mean(np.logaddexp(0,b[0]+b[1]*x[train])-y[train]*(b[0]+b[1]*x[train])),[0,1],bounds=[(None,None),(0,None)])
 iso=IsotonicRegression(out_of_bounds='clip').fit(p[train],y[train]);maps={'identity':p[valid],'platt':expit(opt.x[0]+opt.x[1]*x[valid]),'isotonic':iso.predict(p[valid])}
 scores={}
 for k,v in maps.items():
  v=np.clip(v,1e-6,1-1e-6);scores[k]={'logloss':float(np.mean(-y[valid]*np.log(v)-(1-y[valid])*np.log1p(-v))),'brier':float(np.mean((v-y[valid])**2))}
 return {'status':'chronological validation; requires a later locked test before runtime promotion','chosen':min(scores,key=lambda k:scores[k]['logloss']),'scores':scores,'fit_max_date':str(max(dates[train])),'validation_min_date':str(min(dates[valid])),'standalone_validated':False,'platt_coefficients':opt.x.tolist()}

def block_interval(values,dates,seed=81):
 values=np.asarray(values);dates=np.asarray(dates);unique=np.unique(dates)
 if len(unique)<2:return None
 sums=np.array([values[dates==d].sum() for d in unique]);counts=np.array([(dates==d).sum() for d in unique]);idx=np.random.default_rng(seed).integers(0,len(unique),(1000,len(unique)));means=sums[idx].sum(1)/counts[idx].sum(1)
 return np.quantile(means,[.025,.975]).tolist()

def pipeline_interval(train,query,factory,probability,clusters,draws=200,seed=81):
 """Refit the supplied complete pipeline on date/week blocks, never individual rows.
 The caller must include exposure/availability scenarios in factory/probability.
 Empirical coverage must be established separately before confidence validation.
 """
 unique=np.unique(clusters)
 if len(unique)<100 or len(train)<1000:return {'interval':None,'validated':False,'reason':'insufficient independent clusters'}
 rng=np.random.default_rng(seed);samples=[]
 for _ in range(draws):
  indices=np.concatenate([np.flatnonzero(np.asarray(clusters)==c) for c in rng.choice(unique,len(unique),replace=True)])
  model=factory().fit(train.iloc[indices]);samples.append(probability(model,query))
 return {'interval':np.quantile(samples,[.025,.975],axis=0).tolist(),'validated':False,'reason':'model-estimation bootstrap; grouped empirical coverage not established','draws':draws,'clusters':len(unique)}
