"""Prespecified P0 families. No book features, realized role or availability inputs."""
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import nbinom, poisson
from v3_common import Model

class NB2:
 def fit(self,y,mu):
  self.alpha=float(minimize_scalar(lambda a:-np.mean(nbinom.logpmf(y,1/a,1/(1+a*mu))),bounds=(1e-7,5),method='bounded').x)
  if -np.mean(poisson.logpmf(y,mu))<=-np.mean(nbinom.logpmf(y,1/self.alpha,1/(1+self.alpha*mu))):self.alpha=0.
  return self
 def sf(self,line,mu):return nbinom.sf(np.floor(line),1/self.alpha,1/(1+self.alpha*mu)) if self.alpha else poisson.sf(np.floor(line),mu)
 def logscore(self,y,mu):return -nbinom.logpmf(y,1/self.alpha,1/(1+self.alpha*mu)) if self.alpha else -poisson.logpmf(y,mu)
 def crps(self,y,mu):
  result=np.zeros(len(mu))
  for k in range(int(max(np.max(y),np.max(mu+15*np.sqrt(mu+self.alpha*mu**2))))+1):result+=(1-self.sf(k,mu)-(y<=k))**2
  return result
 def export(self,mu):
  end=int(nbinom.ppf(.999999,1/self.alpha,1/(1+self.alpha*mu)) if self.alpha else poisson.ppf(.999999,mu));k=np.arange(end+1)
  return dict(mean=float(mu),predictive_sd=float(np.sqrt(mu+self.alpha*mu**2)),pmf=(nbinom.pmf(k,1/self.alpha,1/(1+self.alpha*mu)) if self.alpha else poisson.pmf(k,mu)).tolist())

class Core(Model):
 def mean(self,d):
  mu=super().mean(d)
  if getattr(self,'adjustment',None) is not None:mu=mu*np.exp(np.clip(d[self.adjust_cols].values@self.adjustment,-5,5))
  return mu
 def fit(self,d):
  super().fit(d)
  self.adjustment=None
  if self.family in ('p0_shrunk_toi_opponent_nb2','p0_shrunk_toi_rest_nb2'):
   from scipy.optimize import minimize
   self.adjust_cols=['sog_p0_opp_log']+(['team_b2b','opp_b2b'] if 'rest' in self.family else [])
   X=d[self.adjust_cols].values;base=np.maximum(d[self.chain].values,.05);y=d.y.values
   opt=minimize(lambda b:np.mean(base*np.exp(np.clip(X@b,-5,5))-y*(np.log(base)+X@b))+.001*np.dot(b,b),np.zeros(X.shape[1]),method='BFGS');self.adjustment=opt.x
  if self.count:self.dist=NB2().fit(d.y.values,self.mean(d))
  return self

def nba_features(h,stat):
 """Cumulative same-season rate, prior-season anchor, L5 minutes; half-life 10 EWMA."""
 if stat=='pra':
  val=lambda x:x['points']+x['rebounds']+x['assists'];default=.75
 else:val=lambda x:x[stat];default={'points':.46,'rebounds':.18,'assists':.11,'threes':.05}[stat]
 if not h:return {stat+'_p0_ewma':12*default,**{stat+f'_p0_rate{tau}':12*default for tau in (0,150,300)}}
 # No reset for EWMA: appearance decay across earlier history; all history strictly prior.
 ew=val(h[0])
 for x in h[1:]:ew=(1-2**(-.1))*val(x)+2**(-.1)*ew
 minutes=np.mean([x['minutes'] for x in h[-5:]])
 return {stat+'_p0_ewma':ew,**{stat+f'_p0_rate{tau}':minutes*(sum(val(x) for x in h)+tau*default)/max(sum(x['minutes'] for x in h)+tau,1) for tau in (0,150,300)}}

def nhl_features(h,season,position_prior=.12):
 s=[x for x in h if x['season']==season];prior=[x for x in h if x['season']==str(int(season)-1)]
 r0=sum(x['sog'] for x in prior)/max(sum(x['toi'] for x in prior),1) if prior else position_prior
 r=(sum(x['sog'] for x in s)+150*r0)/(sum(x['toi'] for x in s)+150)
 toi=np.mean([x['toi'] for x in h[-5:]]) if h else 14.
 return {'sog_p0_chain':r*toi,'sog_p0_replicated':float(len(s)>=10)}

class Empirical:
 def __init__(self,base):self.base=base
 def sf(self,line,mu):
  from scipy.stats import norm
  line,mu=np.broadcast_arrays(line,mu);out=np.empty(line.shape)
  # Bound memory for large holdout matrices.
  a=line.ravel();b=mu.ravel();v=out.ravel()
  for start in range(0,len(a),1000):
   sl=slice(start,start+1000);t=(a[sl]-b[sl])/self.base.scale(b[sl]);v[sl]=np.mean(norm.sf((t[:,None]-self.base.res)/self.base.band),axis=1)
  return np.clip(out,1e-6,1-1e-6)
 def logscore(self,y,mu):return -np.log(np.maximum(self.sf(y-.5,mu)-self.sf(y+.5,mu),1e-12))
 def crps(self,y,mu):
  q=mu[:,None]+self.base.scale(mu)[:,None]*self.base.res;w=(2*np.arange(1,len(self.base.res)+1)-len(self.base.res)-1)/len(self.base.res)**2
  return abs(q-y[:,None]).mean(1)-q@w
 def export(self,mu):
  q=mu+float(self.base.scale(np.array([mu]))[0])*np.quantile(self.base.res,np.arange(1,100)/100)
  return dict(mean=float(mu),predictive_sd=float(np.std(q)),quantiles=q.tolist())

class NFLCore:
 def __init__(self,family,market,cols):self.family=family;self.market=market;self.cols=cols
 def fit(self,d):
  import core
  kind=self.family.removeprefix('p0_v2_').removesuffix('_no_dvp');self.base=core.Model(kind,self.market,self.cols).fit(d);self.count=self.base.count
  self.dist=NB2().fit(d.y.values,self.base.mean(d)) if self.count else Empirical(self.base)
  return self
 def mean(self,d):return self.base.mean(d)
 def export(self,d):return self.dist.export(float(self.mean(d)[0]))

def nfl_opportunity(frame,d):
 """Team-pass-attempt denominator, cumulative prior team-season means; date batches."""
 from collections import defaultdict
 players=defaultdict(list);teams=defaultdict(list);queries=defaultdict(list);actual=defaultdict(list);out={}
 for r in frame.drop_duplicates(['game_id','player_id']).to_dict('records'):queries[r['date']].append(r)
 for r in d.to_dict('records'):actual[r['date']].append(r)
 for day in sorted(set(queries)|set(actual)):
  for r in queries[day]:
   key=(r['team'],r['season']);h=[x for x in players[r['player_id']] if x['team']==r['team'] and x['season']==r['season']];th=teams[key];prior=[x for x in players[r['player_id']] if x['season']<r['season']]
   # Position pooled defaults are explicitly low-history priors, never fabricated routes.
   position_prior=.2 if r['position']=='WR' else .15 if r['position']=='TE' else .1
   tg=sum(x['targets'] for x in h);attempts=sum(th);a=np.mean(th) if th else 34.
   catch=(sum(x['receptions'] for x in h)+20*.65)/(tg+20)
   f={'attempts_p0_projection':a,'targets_p0_history_n':len(h)}
   for k in (0,30,60):
    share=(tg+k*position_prior)/max(attempts+k,1) if h or k else position_prior
    f[f'targets_p0_share{k}']=max(.05,share*a);f[f'receptions_p0_share{k}']=max(.05,share*a*catch)
   out[(r['game_id'],r['player_id'])]=f
  groups=defaultdict(float)
  for r in actual[day]:players[r['player_id']].append(r);groups[(r['team'],r['season'],r['game_id'])]+=r['attempts']
  for (t,s,g),a in groups.items():teams[(t,s)].append(a)
 return __import__('pandas').concat([frame,__import__('pandas').DataFrame([out[(r.game_id,r.player_id)] for r in frame.itertuples()],index=frame.index)],axis=1)

class EmpiricalCount:
 """Smoothed training residual count distribution, including a boundary atom at 0.
 PRA residuals are fitted on the joint sum, preserving within-player covariance.
 """
 def fit(self,y,mu):
  z=(y-mu)/np.sqrt(np.maximum(mu,1));self.res=np.quantile(z,np.linspace(.001,.999,199));self.band=max(.08,float(np.std(z)*len(z)**(-.2)*.5));return self
 def sf(self,line,mu):
  from scipy.stats import norm
  line,mu=np.broadcast_arrays(line,mu);out=np.empty(line.shape);a=np.floor(line).ravel();b=mu.ravel();v=out.ravel()
  for i in range(0,len(a),1000):
   sl=slice(i,i+1000);t=(a[sl]+.5-b[sl])/np.sqrt(np.maximum(b[sl],1));v[sl]=np.where(a[sl]<0,1,np.mean(norm.sf((t[:,None]-self.res)/self.band),axis=1))
  return out
 def logscore(self,y,mu):return -np.log(np.maximum(self.sf(y-1,mu)-self.sf(y,mu),1e-12))
 def crps(self,y,mu):
  q=np.maximum(0,np.floor(mu[:,None]+np.sqrt(np.maximum(mu,1))[:,None]*self.res+.5));w=(2*np.arange(1,len(self.res)+1)-len(self.res)-1)/len(self.res)**2
  return abs(q-y[:,None]).mean(1)-q@w  # finite residual-quantile CRPS approximation
 def export(self,mu):
  end=max(1,int(mu+np.sqrt(max(mu,1))*(max(self.res)+9*self.band))+1);k=np.arange(end+1);p=self.sf(k-1,mu)-self.sf(k,mu);mean=float(np.dot(k,p));return dict(mean=mean,predictive_sd=float(np.sqrt(np.dot((k-mean)**2,p))),pmf=p.tolist())

class ResidualCore(Core):
 def fit(self,d):
  super().fit(d);self.dist=EmpiricalCount().fit(d.y.values,self.mean(d));return self
