import pandas as pd, numpy as np
from scipy.stats import poisson, nbinom
df=pd.read_parquet('/workspace/gb216/rare.parquet')
df=df[df.game_date<'2026-12-28']
df=df[df.r30_minutes.notna() & (df.r10_minutes>=12)]
tr=df[df.game_date<'2026-11-25']; te=df[(df.game_date>='2026-11-25')]
print(len(tr), len(te))
def nb_sf(k, mu, alpha):
    # P(X>=k)
    if alpha<=1e-6: return poisson.sf(k-1, mu)
    r=1/alpha; p=r/(r+mu)
    return nbinom.sf(k-1, r, p)
for stat, ks in (('steals',[1,2,3]),('blocks',[1,2,3]),('stocks',[1,2,3,4])):
    mu_tr=0.5*tr['r10_'+stat]+0.5*tr['r30_'+stat]
    # dispersion
    m=mu_tr.clip(lower=0.01); y=tr[stat]
    alpha=max(0.0, float(((y-m)**2 - m).sum()/(m**2).sum()))
    print(stat,'alpha',round(alpha,3))
    mu=0.5*te['r10_'+stat]+0.5*te['r30_'+stat]
    for k in ks:
        p=np.array([nb_sf(k, max(x,0.01), alpha) for x in mu])
        hit=(te[stat]>=k).values
        for lo,hi in ((0.85,0.90),(0.90,0.95),(0.95,1.01)):
            msk=(p>=lo)&(p<hi)
            if msk.sum()>=20: print(f'  {stat} {k}+ [{lo},{hi}) n={msk.sum()} pred={p[msk].mean():.4f} act={hit[msk].mean():.4f}')
        # NO side: P(X<k) high
        q=1-p
        for lo,hi in ((0.85,0.95),):
            msk=(q>=lo)&(q<hi)
            if msk.sum()>=20: print(f'  {stat} under {k} [{lo},{hi}) n={msk.sum()} pred={q[msk].mean():.4f} act={(~hit)[msk].mean():.4f}')
for stat in ('dd','td'):
    p=(0.5*te['r10_'+stat]+0.5*te['r30_'+stat]).values
    hit=te[stat].values
    for side,pp,hh in (('yes',p,hit),('no',1-p,1-hit)):
        for lo,hi in ((0.85,0.90),(0.90,0.95),(0.95,1.01)):
            msk=(pp>=lo)&(pp<hi)
            if msk.sum()>=10: print(f'  {stat} {side} [{lo},{hi}) n={msk.sum()} pred={pp[msk].mean():.4f} act={hh[msk].mean():.4f}')
