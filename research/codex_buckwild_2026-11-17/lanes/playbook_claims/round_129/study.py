#!/usr/bin/env python3
"""Synthetic C1.8 Brier inference drill. No external data or network."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
import json, subprocess
import numpy as np
from scipy.stats import norm, t, binomtest
P=Path(__file__).resolve().parent
assert subprocess.check_output(['git','show','86aa6ffae:research/codex_buckwild_2026-11-17/lanes/playbook_claims/round_129/PREREG.md']) == (P/'PREREG.md').read_bytes()
M=np.array([.3,.4,.5]); N=1200; rng=np.random.default_rng(129001)
def wilson(k,n):
 z=norm.ppf(.975); a=k/n; den=1+z*z/n
 c=(a+z*z/(2*n))/den; h=z*np.sqrt(a*(1-a)/n+z*z/(4*n*n))/den
 return [float(c-h),float(c+h)]
out=[]
for days in (48,192):
 for name,shifts in [('null',(0.,0.)),('wide', (0.,.04)),('narrow',(.04,0.))]:
  truth=float(np.mean((M+shifts[1])*(1-M)**2+(1-M-shifts[1])*M**2)-np.mean((M+shifts[0])*(1-M)**2+(1-M-shifts[0])*M**2))
  estimates=[];lo=[];hi=[]
  for _ in range(12):
   shape=(100,days,2,9)
   latent=np.sqrt(.05)*rng.standard_normal((100,days,1,1))+np.sqrt(.10)*rng.standard_normal((100,days,2,1))+np.sqrt(.85)*rng.standard_normal(shape)
   group=[]
   for shift,sl in [(shifts[0],slice(0,3)),(shifts[1],slice(3,9))]:
    y=latent[:,:,:,sl,None] < norm.ppf(M+shift)
    assert np.all(y[...,0]<=y[...,1]) and np.all(y[...,1]<=y[...,2])
    group.append(np.mean((y-M)**2,axis=(2,3,4)))
   diff=group[1]-group[0]; mean=diff.mean(axis=1); se=diff.std(axis=1,ddof=1)/np.sqrt(days); h=t.ppf(.975,days-1)*se
   estimates.extend(mean.tolist());lo.extend((mean-h).tolist());hi.extend((mean+h).tolist())
  e=np.array(estimates);l=np.array(lo);h=np.array(hi);valid=np.isfinite(l)&np.isfinite(h)&(l<=h)
  misses=(~valid)|(l>truth)|(h<truth); k=int(misses.sum()); plus=int((valid&(l>0)).sum());minus=int((valid&(h<0)).sum()); correct=plus if truth>0 else minus if truth<0 else plus+minus;wrong=minus if truth>0 else plus if truth<0 else 0
  out.append(dict(days=days,games=days*2,players_narrow=days*2*3,players_wide=days*2*6,observations=days*2*9*3,scenario=name,truth=truth,mean_estimate=float(e.mean()),estimate_mc_se=float(e.std(ddof=1)/np.sqrt(N)),misses=k,miss_wilson=wilson(k,N),correct_zero_exclusions=correct,correct_wilson=wilson(correct,N),wrong_sign_exclusions=wrong,invalid=int((~valid).sum()),mean_interval_width=float((h-l).mean()),p=float(binomtest(k,N,.05).pvalue)))
p=np.array([r['p'] for r in out]);order=np.argsort(p)
for label,factor in [('bh',1),('by',sum(1/i for i in range(1,7)))]:
 q=np.empty(6);m=1.
 for rank in range(6,0,-1):
  j=order[rank-1];m=min(m,float(p[j]*6*factor/rank));q[j]=m
 for r,v in zip(out,q):r[label]=float(v)
result={'prereg':'86aa6ffae','seed':129001,'datasets_per_cell':N,'family_m':6,'method_screen_pass':all(r['by']>.10 and .90<=1-r['misses']/N<=.99 for r in out),'practical_detection_pass':all(r['correct_zero_exclusions']/N>=.8 for r in out if r['days']==192 and r['scenario']!='null'),'cells':out}
(P/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps(result,indent=2,allow_nan=False))
