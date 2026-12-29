# scout-172 exploratory: fit shrink of prior 3PA toward the player's expanding mean + NB dispersion on 2023-24, check 2025
import pandas as pd, numpy as np
from scipy.stats import poisson, nbinom
df=pd.read_pickle('data/nba_factors/player_features.pkl').sort_values(['pid','date'])
g=df[df.dnp==0].copy()
g['tpa_exp']=g.groupby('pid')['tpa'].transform(lambda s: s.shift(1).expanding().mean())
s=g[(g.min_ewm10>=28)&(g.n_prior>=10)&g.season.isin([2023,2024,2025])&g.p_3pa10.notna()&g.p_3p_long.notna()&g.tpa_exp.notna()].copy()
tr=s[s.season<2025]; te=s[s.season==2025]
# least squares tpa ~ a*p_3pa10 + b*tpa_exp (no intercept)
X=tr[['p_3pa10','tpa_exp']].values; a,b=np.linalg.lstsq(X,tr.tpa.values,rcond=None)[0]
print('fit a(prior10)=%.3f b(expanding)=%.3f'%(a,b))
lam_tr=(a*tr.p_3pa10+b*tr.tpa_exp)*tr.p_3p_long
d=((tr.tpm-lam_tr)**2).sum()/lam_tr.sum(); print('train var/mean of residual approx', round(d,3))
def ev(t,label,lam,disp):
    if disp<=1.0: p1=1-poisson.cdf(0,lam); p2=1-poisson.cdf(1,lam)
    else:
        r=lam/(disp-1); p=r/(r+lam); p1=1-nbinom.cdf(0,r,p); p2=1-nbinom.cdf(1,r,p)
    for k,pp in [(1,p1),(2,p2)]:
        hit=(t.tpm>=k).values
        for thr in [0.80,0.90]:
            m=pp>=thr
            if m.sum(): print(label,'k=%d p>=%.2f n=%d pred=%.3f real=%.3f'%(k,thr,m.sum(),pp[m].mean(),hit[m].mean()))
        print(label,'k=%d brier=%.4f'%(k,((pp-hit)**2).mean()))
lam0=(te.p_3pa10*te.p_3p_long).values
lam1=((a*te.p_3pa10+b*te.tpa_exp)*te.p_3p_long).values
ev(te,'2025 naive-poisson',lam0,1.0)
ev(te,'2025 shrunk-poisson',lam1,1.0)
ev(te,'2025 shrunk-NB',lam1,max(d,1.0001))
