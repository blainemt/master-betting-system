#!/usr/bin/env python3
# EXPLORATORY (post-hoc, not preregistered): Tobit convergence recheck; OLS of log price without censoring; paper price distribution.
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm
src=open('run_r035.py').read()
head=src.split('# mechanical-floor model')[0]
ns={'__file__':__file__}; exec(head,ns)
d=ns['d']; X=ns['X']; y=ns['y']; cens=ns['cens']; C=ns['C']; bc=ns['bc']; sig=ns['sig']; iq=ns['iq']
k=X.shape[1]
def nll(th):
    b=th[:k]; s=np.exp(th[k]); mu=X@b
    return -np.where(cens, norm.logcdf((C-mu)/s), norm.logpdf((y-mu)/s)-np.log(s)).sum()
th=np.r_[bc,np.log(sig)]
r1=minimize(nll,th,method='Nelder-Mead',options=dict(maxiter=60000,xatol=1e-11,fatol=1e-12))
r2=minimize(nll,r1.x,method='BFGS',options=dict(maxiter=20000,gtol=1e-8))
r3=minimize(nll,r2.x,method='L-BFGS-B',options=dict(maxiter=20000,ftol=1e-15,gtol=1e-10))
print('reported nll',round(nll(th),5),'coefs',np.round(th,4))
for nm,r in [('NM',r1),('BFGS',r2),('LBFGSB',r3)]: print(nm,'success',r.success,'nll',round(r.fun,5),'coefs',np.round(r.x,4))
# since prices below 0.001 are observed, fit plain OLS of ln px (no censoring)
b=np.linalg.lstsq(X,y,rcond=None)[0]; res=y-X@b
dates=np.array(sorted(d.date.unique())); rng=np.random.default_rng(3535); byd={k_:np.flatnonzero(d.date.values==k_) for k_ in dates}
B=[]
for _ in range(2000):
    ii=np.concatenate([byd[k_] for k_ in rng.choice(dates,len(dates))]); B.append(np.linalg.lstsq(X[ii],y[ii],rcond=None)[0])
B=np.array(B)
print('OLS ln px on all 236 fills (no censoring):')
for c_,bb,l_,h_ in zip(['const','n','maxgame','hasNHL','pairs','lq'],b,np.percentile(B,2.5,0),np.percentile(B,97.5,0)): print(f'  {c_:8s} {bb:+.4f} [{l_:+.4f}, {h_:+.4f}]')
# OLS of ln M on -ln q for below-floor vs rest
d['nlq']=-d.lq
for lab,m in [('px<=0.001',cens),('px>0.001',~cens)]:
    Z=np.column_stack([np.ones(m.sum()),d.n[m],d.maxgame[m],d.hasNHL[m],d.pairs[m],d.nlq[m]])
    bb=np.linalg.lstsq(Z,d.lM[m],rcond=None)[0]; print(lab,'n',int(m.sum()),'-ln q slope on ln M',round(bb[-1],3),'geoM',round(np.exp(d.lM[m].mean()),2),'median q',round(d.q[m].median(),5))
# paper ticket price distribution
exec(src.split('# mechanical-floor model')[1].split('# ---------- re-price')[0],ns)
t=pd.read_csv('../round_031/tickets.csv')
ns['t']=t; exec(src.split('# ---------- re-price')[1].split("L.append('## Re-pricing")[0],ns)
ns['bc']=bc
for arm in ['G2@250','G2@500','G2@1000','G3@1000']:
    s=t[t.arm==arm]; out=[]
    for kd in ['R032','R034','MECH','CENS']:
        pay,p,M=ns['price'](s,kd); out.append(f'{kd}: p10 {np.percentile(p,10):.5f} med {np.median(p):.5f} share payout=1000 {float((pay>=999.99).mean()):.3f}')
    print(arm,' | '.join(out))
