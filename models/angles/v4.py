"""Feature-conditioned log-odds tilt of a fitted count/yard CDF.
A constant shift per player-game preserves a monotone, proper distribution.
Frozen CV coefficients; base family refit operationally under the v2 contract.
"""
import numpy as np
from scipy.special import expit,logit
from scipy.optimize import brentq
from scipy.stats import norm
from models.angles.harness import feature
class AngleModel:
 family='v4_angle_tilt'
 def __init__(self,base,spec):
  if base.count:raise ValueError('Frozen v4 family supports yard distributions only')
  self.base=base;self.spec=spec;self.market=base.market;self.cols=base.cols;self.count=base.count
 def shift(self,d):
  X=np.column_stack([feature(d,n,'nfl',self.market) for n in self.spec['angles']]);X=(X-self.spec['mean'])/self.spec['scale'];b=np.array(self.spec['coef']);return b[0]+X@b[1:]
 def prob(self,d,line):return expit(logit(self.base.prob(d,line))+self.shift(d))
 def export(self,d):
  # Invert the smoothed fitted CDF, rather than interpolating old 99 quantiles.
  shift=float(self.shift(d)[0]);mu=float(self.base.mean(d)[0]);scale=float(self.base.scale(np.array([mu]))[0]);lo=mu+scale*(min(self.base.res)-20*self.base.band);hi=mu+scale*(max(self.base.res)+20*self.base.band)
  qs=[]
  for q in np.arange(1,100)/100:
   target=float(expit(logit(1-q)-shift));qs.append(brentq(lambda x:float(np.mean(norm.sf(((x-mu)/scale-self.base.res)/self.base.band)))-target,lo,hi))
  return {'mean':float(np.mean(qs)),'quantiles':qs}
