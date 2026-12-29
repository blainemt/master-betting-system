# Scout 181: read-only. Does a starter's own prior points volatility (CV) predict floor-leg misses beyond his scoring tier?
import pandas as pd, numpy as np
from math import erf, sqrt
df=pd.read_pickle('data/nba_factors/player_features.pkl')[['pid','date','season','dnp','min','pts','min_ewm10','n_prior','age']]
df=df.sort_values(['pid','date']); p=df[df.dnp==0].copy()
g=p.groupby(['pid','season'])
p['pmean']=g['pts'].transform(lambda s: s.shift(1).expanding().mean())
p['psd']=g['pts'].transform(lambda s: s.shift(1).expanding().std())
p['k']=g.cumcount()
s=p[(p.min_ewm10>=28)&(p.n_prior>=10)&p.pmean.notna()&(p.k>=8)].copy()
s['tier']=pd.cut(s.pmean,[14,18,22,26,99],right=False); s=s[s.tier.notna()]
s['cv']=s.psd/s.pmean
print('n',len(s),'players',s.pid.nunique())
def clus_diff(d,col,a,b):
    # player-clustered se of tier-adjusted residual mean difference, via cluster bootstrap
    rng=np.random.default_rng(0); pids=d.pid.unique(); grp={k:v for k,v in d.groupby('pid')}
    est=d[d[col]==a].res.mean()-d[d[col]==b].res.mean(); bs=[]
    for _ in range(300):
        dd=pd.concat([grp[x] for x in rng.choice(pids,len(pids))]); bs.append(dd[dd[col]==a].res.mean()-dd[dd[col]==b].res.mean())
    return round(est,4), round(np.nanstd(bs),4)
s['cvq']=s.groupby('tier',observed=True).cv.transform(lambda v: pd.qcut(v.rank(method='first'),3,labels=['low','mid','high']))
s['young']=np.where(s.age<25,'<25','25+')
for thr in [10,15]:
    s['hit']=(s.pts>=thr).astype(int); s['res']=s.hit-s.groupby('tier',observed=True).hit.transform('mean')
    print('\n== floor',thr)
    print(s.groupby(['tier','cvq'],observed=True).agg(n=('hit','size'),hit=('hit','mean'),cv=('cv','mean')).round(3).to_string())
    print('high-low CV tercile, tier-adjusted (est, player-cluster se):', clus_diff(s,'cvq','high','low'))
    print('young(<25)-25+, tier-adjusted (est, cluster se):', clus_diff(s,'young','<25','25+'))
    # does CV explain the young effect? residual after tier x cvq means
    s['res2']=s.hit-s.groupby(['tier','cvq'],observed=True).hit.transform('mean')
    print('young-25+ after tier x CV tercile:', round(s[s.young=='<25'].res2.mean()-s[s.young=='25+'].res2.mean(),4))
    # Brier: tier rate vs normal approx with player's own mean/sd (shrunk sd: 0.5 own + 0.5 tier-median CV*mean)
    tierrate=s.groupby('tier',observed=True).hit.transform('mean')
    med=s.groupby('tier',observed=True).cv.transform('median')
    for w in [0.0,0.5,1.0]:
        sd=(w*s.psd+(1-w)*med*s.pmean)
        z=(thr-0.5-s.pmean)/sd; pn=1-0.5*(1+z.apply(lambda x: erf(x/sqrt(2))))
        print(f' Brier normal(w_own_sd={w}):', round(((pn-s.hit)**2).mean(),5), 'mean p', round(pn.mean(),4))
    print(' Brier tier rate:', round(((tierrate-s.hit)**2).mean(),5), '(in-sample tier rate)')
    sub=s[(s.tier.astype(str)=='[26, 99)')]
    print(' 26+ tier by age x cvq'); print(sub.groupby(['young','cvq'],observed=True).agg(n=('hit','size'),hit=('hit','mean'),players=('pid','nunique')).round(3).to_string())
