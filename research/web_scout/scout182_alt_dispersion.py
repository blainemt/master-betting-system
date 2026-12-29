# Scout 182: read-only. Single pooled NB dispersion (as in models/lab/kalshi_alt.py) vs player-shrunk dispersion for low alt floors.
# Proxy: mu = player's prior within-season points mean (no market main line on disk here). Fit on seasons 2023-2024, score 2025.
import pandas as pd, numpy as np
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
df=pd.read_pickle('data/nba_factors/player_features.pkl')[['pid','date','season','dnp','pts','min_ewm10','n_prior']]
df=df.sort_values(['pid','date']); p=df[df.dnp==0].copy(); g=p.groupby(['pid','season'])
p['mu']=g['pts'].transform(lambda s: s.shift(1).expanding().mean()); p['v']=g['pts'].transform(lambda s: s.shift(1).expanding().var()); p['k']=g.cumcount()
s=p[(p.min_ewm10>=28)&(p.n_prior>=10)&(p.k>=8)&(p.mu>=14)].copy()
s['cv']=np.sqrt(s.v)/s.mu
tr=s[s.season<=2024]; te=s[s.season==2025]
def sf(thr,mu,r): return nbinom.sf(thr-1,r,r/(r+mu))
def ll(r,d,thrs=(10,15,20)):
    out=0
    for t in thrs:
        q=np.clip(sf(t,d.mu.values,r),1e-6,1-1e-6); y=(d.pts.values>=t); out-=np.mean(y*np.log(q)+(1-y)*np.log(1-q))
    return out
rp=minimize_scalar(lambda r: ll(r,tr),bounds=(1,200),method='bounded').x
print('pooled r (fit 2023-24):',round(rp,2),'| n train',len(tr),'n test',len(te))
# player r: method of moments from prior var, shrunk toward pooled on the 1/r scale with weight k/(k+K)
def player_r(d,K):
    inv_own=np.clip((d.v-d.mu)/d.mu**2,1e-4,5); w=d.k/(d.k+K)
    return 1/(w*inv_own+(1-w)/rp)
best=min([(ll_val,K) for K in [5,10,20,40,80] for ll_val in [sum(np.mean(-( (tr.pts>=t)*np.log(np.clip(sf(t,tr.mu,player_r(tr,K)),1e-6,1-1e-6)) + (tr.pts<t)*np.log(np.clip(1-sf(t,tr.mu,player_r(tr,K)),1e-6,1-1e-6)))) for t in (10,15,20))]])
K=best[1]; print('best shrink K (train):',K)
te=te.copy(); te['cvq']=pd.qcut(te.cv.rank(method='first'),3,labels=['low','mid','high'])
for t in (10,15,20):
    te['pp']=sf(t,te.mu,rp); te['pr']=sf(t,te.mu,player_r(te,K)); te['y']=(te.pts>=t).astype(int)
    print(f'\n== 2025 holdout, floor {t}: Brier pooled',round(((te.pp-te.y)**2).mean(),5),'player',round(((te.pr-te.y)**2).mean(),5))
    tab=te.groupby('cvq',observed=True).agg(n=('y','size'),hit=('y','mean'),p_pooled=('pp','mean'),p_player=('pr','mean')).round(4)
    print(tab.to_string())
    hi=te[te.pp>=0.80]; print(' legs with pooled p>=0.80: n',len(hi),'hit',round(hi.y.mean(),4),'mean pooled p',round(hi.pp.mean(),4),'| of those, high-CV n',int((hi.cvq=='high').sum()),'hit',round(hi[hi.cvq=='high'].y.mean(),4),'p',round(hi[hi.cvq=='high'].pp.mean(),4))
