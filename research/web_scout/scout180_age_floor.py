# Scout 180: read-only. Do older NBA starters miss points floor legs more than their scoring tier implies (esp. on back-to-backs)?
import pandas as pd, numpy as np
df=pd.read_pickle('data/nba_factors/player_features.pkl')[['pid','date','season','dnp','min','pts','pf','min_ewm10','n_prior','age','b2b']]
df=df.sort_values(['pid','date'])
p=df[df.dnp==0].copy()
g=p.groupby(['pid','season'])
p['pmean']=g['pts'].transform(lambda s: s.shift(1).expanding().mean())
s=p[(p.min_ewm10>=28)&(p.n_prior>=10)&p.pmean.notna()&p.age.notna()].copy()
s['tier']=pd.cut(s.pmean,[14,18,22,26,99],right=False); s=s[s.tier.notna()]
s['ageb']=pd.cut(s.age,[0,25,30,34,99],right=False,labels=['<25','25-29','30-33','34+'])
print('n',len(s),'age range',round(s.age.min(),1),round(s.age.max(),1))
for thr in [10,15,20]:
    s['hit']=(s.pts>=thr).astype(int)
    t=s.groupby(['tier','ageb'],observed=True).agg(n=('hit','size'),hit=('hit','mean'),mins=('min','mean')).round(3)
    print('\n== floor',thr); print(t.to_string())
    # tier-adjusted: hit minus tier mean, by age band
    s['res']=s.hit-s.groupby('tier',observed=True).hit.transform('mean')
    r=s.groupby('ageb',observed=True).res.agg(['size','mean','std']); r['se']=r['std']/np.sqrt(r['size'])
    print('tier-adjusted residual by age band'); print(r[['size','mean','se']].round(4).to_string())
    rb=s.groupby(['ageb','b2b'],observed=True).res.agg(['size','mean','std']); rb['se']=rb['std']/np.sqrt(rb['size'])
    print('by age band x b2b'); print(rb[['size','mean','se']].round(4).to_string())
s['hit']=(s.pts>=10).astype(int); s['res']=s.hit-s.groupby('tier',observed=True).hit.transform('mean')
print('\n10+ residual 34+ vs 25-29 by season')
for yr,gg in s.groupby('season'):
    a=gg[gg.ageb=='34+'].res; b=gg[gg.ageb=='25-29'].res; print(yr, round(a.mean(),4), len(a), round(b.mean(),4), len(b))
