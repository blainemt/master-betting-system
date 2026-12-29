"""Recover retained fold distributions without fitting to validation outcomes.
V3 NB parameters are identified from retained mean and survival probabilities.
Old NFL empirical residual models are refit on the original earlier-season folds.
"""
import sys,pickle,hashlib
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import nbinom,norm
from scipy.special import logit
from models.angles.harness import ROOT

def residuals(lg,mk,f,a,z,frame):
 mu=a[f+'_mean'];target=a[f+'_target'];date=a[f+'_date'].astype(str);ps=a[f+'_p'];ids=a[f+'_id'];pit=np.full(len(mu),np.nan)
 if f.startswith('v3_'):
  fixed={'player_points':9.5 if lg=='nba' else .5,'player_rebounds':3.5,'player_assists':2.5,'player_threes':.5,'player_shots_on_goal':1.5,'player_receptions':3.5,'targets6':5.5}.get(mk)
  if fixed is None:return pit
  folds=date.astype('U7') if lg!='nfl' else (np.asarray(z.season).astype(str))
  for fold in sorted(set(folds)):
   ix=np.flatnonzero(folds==fold);sample=ix[(ps[ix,1]>1e-5)&(ps[ix,1]<1-1e-5)][::max(1,len(ix)//500)]
   if len(sample)<5:continue
   def pred(b,ix):
    r=mu[ix]**2/(np.exp(b[0])*mu[ix]**b[1]);return np.clip(nbinom.sf(fixed,r,r/(r+mu[ix])),1e-6,1-1e-6)
   opt=least_squares(lambda b:logit(pred(b,sample))-logit(ps[sample,1]),[-2,2],bounds=([-9,0],[4,3]))
   if np.max(abs(pred(opt.x,sample)-ps[sample,1]))>1e-4:continue
   r=mu[ix]**2/(np.exp(opt.x[0])*mu[ix]**opt.x[1]);lo=nbinom.cdf(target[ix]-1,r,r/(r+mu[ix]));mass=nbinom.pmf(target[ix],r,r/(r+mu[ix]));u=np.array([int(hashlib.sha256((str(ids[i])+':'+mk).encode()).hexdigest()[:12],16)/16**12 for i in ix]);pit[ix]=lo+u*mass
 elif lg=='nfl':
  here=ROOT/'models/v2/nfl';sys.path.insert(0,str(here));import core
  cols=pickle.load(open(here/'artifacts'/f'{mk}.pkl','rb')).cols;full=frame[frame.market==mk]
  for season in sorted(z.season.unique()):
   ix=np.flatnonzero(z.season.values==season);m=core.Model(f,mk,cols).fit(full[full.season<season]);va=z.iloc[ix]
   if np.max(abs(m.prob(va,va.line.values)-ps[ix,0]))>1e-5:continue
   pit[ix]=1-m.prob(va,target[ix])
 return norm.ppf(np.clip(pit,1e-6,1-1e-6))
