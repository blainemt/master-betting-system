"""Disjoint-window probability calibration and event-block conformal sets."""
import math
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from .core import losses


class Calibrator:
 def __init__(self,kind):self.kind=kind
 def fit(self,p,y):
  p=np.clip(p,1e-6,1-1e-6);y=np.asarray(y)
  if len(np.unique(y))<2:raise ValueError('calibration requires both classes')
  if self.kind=='isotonic':self.model=IsotonicRegression(out_of_bounds='clip').fit(p,y)
  elif self.kind=='platt':self.model=LogisticRegression(C=10.,max_iter=300).fit(logit(p)[:,None],y)
  elif self.kind=='beta':
   x=np.c_[np.log(p),-np.log1p(-p),np.ones(len(p))]
   def objective(w):
    z=x@w
    return float(np.mean(np.logaddexp(0,z)-y*z)+1e-5*np.sum(w[:2]**2))
   fit=minimize(objective,[1.,1.,0.],method='L-BFGS-B',bounds=[(0,None),(0,None),(None,None)])
   if not fit.success:raise ValueError('beta calibration failed: '+fit.message)
   self.model=fit.x
  else:raise ValueError('unknown calibration')
  return self
 def predict(self,p):
  p=np.clip(p,1e-6,1-1e-6)
  if self.kind=='isotonic':q=self.model.predict(p)
  elif self.kind=='platt':q=self.model.predict_proba(logit(p)[:,None])[:,1]
  else:q=expit(np.c_[np.log(p),-np.log1p(-p),np.ones(len(p))]@self.model)
  return np.clip(q,1e-6,1-1e-6)


class EventConformal:
 """Max nonconformity per event protects all rungs together under exchangeability.

 Temporal drift violates the exchangeability assumption. No conditional tail
 probability, or profitable-bet certification, follows from marginal coverage.
 """
 def __init__(self,alpha=.05):self.alpha=alpha
 def fit(self,frame,p):
  import pandas as pd
  z=np.where(frame.y.to_numpy()==1,1-np.asarray(p),p)
  a=pd.DataFrame({'event':frame.sport.astype(str)+':'+frame.event_id.astype(str),'score':z})
  s=np.sort(a.groupby('event').score.max().to_numpy());self.n=len(s)
  k=math.ceil((self.n+1)*(1-self.alpha))
  self.q=float(s[k-1]) if k<=self.n else 1.
  return self
 def sets(self,p):
  p=np.asarray(p);return np.c_[p<=self.q,1-p<=self.q]
 def evaluate(self,frame,p):
  import pandas as pd
  s=self.sets(p);covered=s[np.arange(len(s)),frame.y.to_numpy(dtype=int)]
  a=pd.DataFrame({'event':frame.sport.astype(str)+':'+frame.event_id.astype(str),'covered':covered})
  one=s[:,1]&~s[:,0]
  return {'alpha':self.alpha,'calibration_events':self.n,'q':self.q,
          'row_coverage':float(covered.mean()),'event_all_rungs_coverage':float(a.groupby('event').covered.min().mean()),
          'mean_set_size':float(s.sum(1).mean()),'singleton_yes_n':int(one.sum()),
          'singleton_yes_hit_rate':float(frame.y.to_numpy()[one].mean()) if one.any() else None,
          'certifies_tail_probability':False,'assumption':'exchangeable event blocks; temporal drift may invalidate coverage'}
