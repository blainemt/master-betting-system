import json, numpy as np, pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize
R='/workspace/master-betting'
ART=json.load(open(f'{R}/models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
def art_r(market):
    a={k.split('|')[-1]:v['dispersion'] for k,v in ART.items() if k.startswith(f'nba|PROP:{market}|')}
    return lambda l: a.get(f'{int(l//10*10)}:{int(l//10*10)+10}')
PLATT={'role':(0.132,0.780),'star':(0.017,0.917)}
SCOUT={'role':(0.024,0.0),'star':(0.012,0.215)}
def nsf(k,mu,r): return nbinom.sf(np.asarray(k)-1,r,r/(r+mu))
def msf(k,mu,r,d,c): return (1-d)*nsf(k,mu,r)+d*nsf(k,c*mu,r)
def mpmf(x,mu,r,d,c): return (1-d)*nbinom.pmf(x,r,r/(r+mu))+d*nbinom.pmf(x,r,r/(r+c*mu))
def solve(line,p,r,d,c):
    k=np.floor(line)+1; lo=np.full(len(k),0.05); hi=np.full(len(k),150.0)
    for _ in range(45):
        m=(lo+hi)/2; up=msf(k,m,r,d,c)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def nll(w,line,p,r,actual):
    d=1/(1+np.exp(-w[0])); c=1/(1+np.exp(-w[1])); mu=solve(line,p,r,d,c)
    return -np.log(np.maximum(mpmf(actual.astype(int),mu,r,d,c),1e-12)).mean()
def fit(line,p,r,actual,starts=([-2.5,-0.7],[-3.5,-2.0]),maxiter=600):
    best=None
    for s in starts:
        res=minimize(nll,s,args=(line,p,r,actual),method='Nelder-Mead',options=dict(maxiter=maxiter,xatol=1e-4,fatol=1e-8))
        if best is None or res.fun<best.fun: best=res
    base=nll([-30,0],line,p,r,actual)
    return dict(d=float(1/(1+np.exp(-best.x[0]))),c=float(1/(1+np.exp(-best.x[1]))),nll=float(best.fun),nll_plain=float(base),n=int(len(line)))
def platt(pm,g):
    a=np.where(g=='role',PLATT['role'][0],PLATT['star'][0]); b=np.where(g=='role',PLATT['role'][1],PLATT['star'][1])
    z=np.log(pm/(1-pm)); return 1/(1+np.exp(-(a+b*z)))
