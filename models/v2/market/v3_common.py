"""Shared v3 distributions/evaluation. Imported explicitly by league-local entrypoints."""
import os,sys
sys.dont_write_bytecode=True
os.environ.setdefault('OMP_NUM_THREADS','2')
import numpy as np
import pandas as pd
from scipy.stats import poisson,nbinom,norm
from scipy.optimize import minimize
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import PoissonRegressor,Ridge
from lightgbm import LGBMRegressor

# Approximate arena city coordinates and standard UTC offsets (DST cancels for most pairs).
CITIES={
 'ATL':(33.75,-84.39,-5),'BOS':(42.36,-71.06,-5),'BKN':(40.68,-73.98,-5),'NY':(40.75,-73.99,-5),'NYK':(40.75,-73.99,-5),'CHI':(41.88,-87.63,-6),'CHA':(35.23,-80.84,-5),'CLE':(41.50,-81.69,-5),'DAL':(32.78,-96.80,-6),'DEN':(39.74,-104.99,-7),'DET':(42.33,-83.05,-5),'GS':(37.77,-122.42,-8),'GSW':(37.77,-122.42,-8),'HOU':(29.76,-95.37,-6),'IND':(39.77,-86.16,-5),'LAC':(33.95,-118.34,-8),'LAL':(34.04,-118.27,-8),'MEM':(35.15,-90.05,-6),'MIA':(25.78,-80.19,-5),'MIL':(43.04,-87.92,-6),'MIN':(44.98,-93.27,-6),'NO':(29.95,-90.07,-6),'NOP':(29.95,-90.07,-6),'OKC':(35.47,-97.52,-6),'ORL':(28.54,-81.38,-5),'PHI':(39.95,-75.17,-5),'PHX':(33.45,-112.07,-7),'POR':(45.52,-122.68,-8),'SAC':(38.58,-121.49,-8),'SA':(29.42,-98.49,-6),'SAS':(29.42,-98.49,-6),'TOR':(43.65,-79.38,-5),'UTAH':(40.76,-111.89,-7),'UTA':(40.76,-111.89,-7),'WSH':(38.90,-77.04,-5),'WAS':(38.90,-77.04,-5),
 'ANA':(33.81,-117.88,-8),'BUF':(42.89,-78.88,-5),'CAR':(35.80,-78.72,-5),'CBJ':(39.97,-83.01,-5),'CGY':(51.04,-114.07,-7),'COL':(39.75,-105.01,-7),'EDM':(53.55,-113.50,-7),'FLA':(26.16,-80.33,-5),'LAK':(34.04,-118.27,-8),'MTL':(45.50,-73.57,-5),'NJD':(40.73,-74.17,-5),'NSH':(36.16,-86.78,-6),'NYI':(40.71,-73.73,-5),'NYR':(40.75,-73.99,-5),'OTT':(45.30,-75.93,-5),'PIT':(40.44,-79.99,-5),'SEA':(47.62,-122.35,-8),'SJS':(37.33,-121.90,-8),'STL':(38.63,-90.20,-6),'TBL':(27.94,-82.45,-5),'VAN':(49.28,-123.12,-8),'VGK':(36.10,-115.18,-8),'WPG':(49.89,-97.14,-6),'ARI':(33.45,-112.07,-7)}
def travel(previous,current):
 if previous not in CITIES or current not in CITIES:return 0.,0.,1.
 a,b=CITIES[previous],CITIES[current];x,y=np.radians(a[:2]),np.radians(b[:2]);v=np.sin((y[0]-x[0])/2)**2+np.cos(x[0])*np.cos(y[0])*np.sin((y[1]-x[1])/2)**2
 return float(12742*np.arcsin(np.sqrt(np.clip(v,0,1)))),float(max(b[2]-a[2],0)),0.
def decay(h,key,half,default):
 if not h:return default
 vals=np.array([x[key] for x in h[-60:]],float);w=2.**(-np.arange(len(vals)-1,-1,-1)/half)
 return float(np.dot(w,vals)/w.sum())
def eb(h,key,exposure,prior,strength,half=7):
 a=h[-60:];w=2.**(-np.arange(len(a)-1,-1,-1)/half)
 return float((sum(v*x[key] for v,x in zip(w,a))+strength*prior)/(sum(v*x[exposure] for v,x in zip(w,a))+strength))

class Distribution:
 """NB variance = mean + exp(b0)*mean**b1, fitted on training residuals only.
 Continuous yards use a heteroscedastic Gaussian fitted to training residual likelihood.
 """
 def fit(self,y,mu,count):
  self.count=count;y=np.asarray(y);mu=np.maximum(mu,.05)
  def loss(b):
   if count:
    excess=np.exp(b[0])*mu**b[1];r=mu**2/excess
    return -np.mean(nbinom.logpmf(y,r,r/(r+mu)))
   sd=np.exp(b[0])*mu**b[1]
   return -np.mean(norm.logpdf(y,mu,sd))
  initial=[-2.,2.] if count else [1.5,.5]
  bounds=[(-9,4),(0,3)] if count else [(-2,7),(0,1)]
  opt=minimize(loss,initial,bounds=bounds,method='L-BFGS-B');self.coef=opt.x
  self.fit_success=bool(opt.success);return self
 def params(self,mu):
  mu=np.maximum(np.asarray(mu),.05)
  if self.count:return mu**2/(np.exp(self.coef[0])*mu**self.coef[1])
  return np.exp(self.coef[0])*mu**self.coef[1]
 def sf(self,line,mu):
  p=self.params(mu)
  return nbinom.sf(np.floor(line),p,p/(p+mu)) if self.count else norm.sf(line,mu,p)
 def logscore(self,y,mu):
  p=self.params(mu)
  if self.count:return -nbinom.logpmf(y,p,p/(p+mu))
  return -np.log(np.maximum(norm.cdf(y+.5,mu,p)-norm.cdf(y-.5,mu,p),1e-12))
 def crps(self,y,mu):
  p=self.params(mu)
  if not self.count:
   z=(y-mu)/p;return p*(z*(2*norm.cdf(z)-1)+2*norm.pdf(z)-1/np.sqrt(np.pi))
  # Integer CRPS sum_k (CDF(k)-1[y<=k])**2; truncation at 99.9999% tail.
  end=int(min(3000,max(np.max(y),np.max(nbinom.ppf(.999999,p,p/(p+mu))))))+1
  total=np.zeros(len(mu))
  for start in range(0,end,100):
   k=np.arange(start,min(start+100,end));cdf=nbinom.cdf(k[None,:],p[:,None],(p/(p+mu))[:,None]);total+=np.sum((cdf-(y[:,None]<=k))**2,axis=1)
  return total
 def export(self,mu):
  p=float(self.params(np.array([mu]))[0])
  if self.count:
   end=int(nbinom.ppf(.99999,p,p/(p+mu)));pmf=nbinom.pmf(np.arange(end+1),p,p/(p+mu));assert pmf.sum()>=.999
   return {'mean':float(mu),'pmf':pmf.tolist()}
  return {'mean':float(mu),'quantiles':norm.ppf(np.arange(1,100)/100,mu,p).tolist()}

class Model:
 def __init__(self,family,cols,chain,count=True,exposure=None):self.family=family;self.cols=cols;self.chain=chain;self.count=count;self.exposure=exposure
 def fit(self,d):
  y=d.y.to_numpy(float);base=np.maximum(d[self.chain].values,.05);self.est=None;self.opportunity=None
  if self.family.startswith('v3_glm'):
   self.est=make_pipeline(StandardScaler(),PoissonRegressor(alpha=.15,max_iter=200)).fit(d[self.cols].values,np.maximum(y,0)/base,poissonregressor__sample_weight=base)
  elif self.family.startswith('v3_lightgbm'):
   self.est=LGBMRegressor(objective='poisson' if self.count else 'tweedie',n_estimators=120,num_leaves=8,min_child_samples=100,learning_rate=.035,reg_lambda=15,n_jobs=2,verbosity=-1,random_state=81)
   # Opportunity chain is an offset; correction learns opponent/role interactions.
   self.est.fit(d[self.cols].values,np.maximum(y,0)/base,sample_weight=base)
  mu=self.mean(d);self.dist=Distribution().fit(y,mu,self.count);return self
 def mean(self,d):
  mu=np.maximum(d[self.chain].to_numpy(float),.05)
  if self.est is not None:mu=mu*np.maximum(self.est.predict(d[self.cols].values),.01)
  return np.clip(mu,.01,1000 if not self.count else 100)
 def export(self,d):return self.dist.export(float(self.mean(d)[0]))
 def importance(self):
  if self.est is None:return self.chain
  imp=abs(self.est[-1].coef_) if self.family.startswith('v3_glm') else self.est.feature_importances_
  return self.cols[int(np.argmax(imp))]

def score(d,mu,dist):
 y=d.y.to_numpy(float);lines=np.column_stack([d.line.values]+[d[c].values for c in d if c.startswith('fixed_')]);p=np.clip(dist.sf(lines,mu[:,None]),1e-6,1-1e-6);truth=(y[:,None]>lines).astype(float)
 loss=-(truth*np.log(p)+(1-truth)*np.log1p(-p))
 return {'date':d.date.to_numpy(),'id':d.row_id.to_numpy(),'loss':loss[:,0] if d.attrs.get('primary_only') else loss.mean(1),'brier':((p-truth)**2)[:,0] if d.attrs.get('primary_only') else ((p-truth)**2).mean(1),'count':dist.logscore(y,mu),'err':abs(y-mu),'crps':dist.crps(y,mu),'p':p,'truth':truth,'mean':mu,'target':y}
def combine(items):return {k:np.concatenate([a[k] for a in items]) for k in items[0]}
def summary(a):
 metrics={k:float(np.mean(a[v])) for k,v in [('logloss','loss'),('brier','brier'),('count_logscore','count'),('mae','err'),('crps','crps')]};metrics['n']=len(a['loss'])
 metrics['by_line']={str(i):{'logloss':float(np.mean(-a['truth'][:,i]*np.log(a['p'][:,i])-(1-a['truth'][:,i])*np.log1p(-a['p'][:,i]))),'brier':float(np.mean((a['p'][:,i]-a['truth'][:,i])**2))} for i in range(a['p'].shape[1])}
 cal=[]
 for i in range(10):
  mask=(a['p']>=i/10)&(a['p']<(i+1)/10);cal.append({'lo':i/10,'hi':(i+1)/10,'n':int(mask.sum()),'pred':float(a['p'][mask].mean()) if mask.any() else None,'obs':float(a['truth'][mask].mean()) if mask.any() else None})
 return metrics,cal
def ci(a,b,key='loss'):
 assert np.array_equal(a['id'],b['id'])
 d=pd.DataFrame({'date':a['date'],'diff':b[key]-a[key]}).groupby('date')['diff'].agg(['sum','count']);rng=np.random.default_rng(81);idx=rng.integers(0,len(d),(1000,len(d)));v=d['sum'].values[idx].sum(1)/d['count'].values[idx].sum(1)
 return {'diff':float(np.mean(b[key]-a[key])),'lo':float(np.quantile(v,.025)),'hi':float(np.quantile(v,.975)),'clusters':len(d)}
