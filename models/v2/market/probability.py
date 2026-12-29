"""Exact settlement masses, same-contract de-vig and distribution-based line conversion."""
import math
from scipy.optimize import brentq

def masses(dist,mu,line):
 over=float(dist.sf(math.floor(line),mu));under=1-float(dist.sf(math.ceil(line)-1,mu))
 return dict(over=over,under=under,push=max(0.,1-over-under))

def convert(dist,line,fair,target,integer_refund=False):
 if not 0<fair<1:raise ValueError('Interior probability required')
 def f(mu):
  m=masses(dist,mu,line)
  return m['over']/max(1-m['push'],1e-15) if integer_refund else m['over']
 try:mu=brentq(lambda mu:f(mu)-fair,1e-6,10000)
 except (ValueError,OverflowError):return None
 return dict(mean=mu,fit_residual=abs(f(mu)-fair),**masses(dist,mu,target))

def devig(decimal,method='power'):
 if len(decimal)!=2 or any(not math.isfinite(x) or x<=1 for x in decimal):return None
 q=[1/x for x in decimal];total=sum(q)
 if total<1:return None
 if method=='power':
  k=brentq(lambda k:sum(x**k for x in q)-1,1,100);return [x**k for x in q]
 if method!='shin':raise ValueError('Unknown de-vig method')
 def p(z):return [(math.sqrt(z*z+4*(1-z)*x*x/total)-z)/(2*(1-z)) for x in q]
 try:z=brentq(lambda z:sum(p(z))-1,0,1-1e-9)
 except ValueError:return None
 return p(z)
