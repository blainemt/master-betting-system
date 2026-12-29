# Scout 179: read-only. Do foul-prone starters miss 10+ pts floor legs more than their scoring tier implies?
import pandas as pd, numpy as np
df=pd.read_pickle('data/nba_factors/player_features.pkl', )[['pid','team','gid','date','season','starter','dnp','min','pts','pf','min_ewm10','n_prior','p_pf36','dvp_posg_pts','b2b']]
df=df.sort_values(['pid','date'])
played=df[df.dnp==0].copy()
g=played.groupby(['pid','season'])
played['pmean']=g['pts'].transform(lambda s: s.shift(1).expanding().mean())
played['pf36_prior']=g.apply(lambda x: (x['pf'].shift(1).expanding().sum()/x['min'].shift(1).expanding().sum()*36)).reset_index(level=[0,1],drop=True)
s=played[(played.min_ewm10>=28)&(played.n_prior>=10)&played.pmean.notna()].copy()
s['hit']=(s.pts>=10).astype(int)
s['tier']=pd.cut(s.pmean,[14,18,22,26,99],right=False)
s=s[s.tier.notna()]
print('n',len(s),'seasons',sorted(s.season.unique()))
print('p_pf36 vs own prior pf36 corr', round(s[['p_pf36','pf36_prior']].corr().iloc[0,1],3))
for col in ['pf36_prior','p_pf36','dvp_posg_pts']:
    s['q']=s.groupby('tier',observed=True)[col].transform(lambda v: pd.qcut(v.rank(method='first'),3,labels=['low','mid','high']))
    t=s.groupby(['tier','q'],observed=True).agg(n=('hit','size'),hit=('hit','mean'),min_mean=('min','mean'),min_lt24=('min',lambda m:(m<24).mean())).round(3)
    print('\n==',col); print(t.to_string())
    hi=s[s.q=='high']; lo=s[s.q=='low']
    # tier-adjusted difference: high minus low within tier, weighted
    d=[]
    for tr,gg in s.groupby('tier',observed=True):
        a=gg[gg.q=='high'].hit; b=gg[gg.q=='low'].hit
        d.append((len(a)+len(b), a.mean()-b.mean(), np.sqrt(a.var()/len(a)+b.var()/len(b))))
    w=np.array([x[0] for x in d]); diff=np.array([x[1] for x in d]); se=np.array([x[2] for x in d])
    print('tier-weighted high-low diff', round((w*diff).sum()/w.sum(),4), 'approx se', round(np.sqrt(((w/w.sum())**2*se**2).sum()),4))
    if col=='pf36_prior':
        for yr,gg in s.groupby('season'):
            a=gg[gg.q=='high'].hit.mean(); b=gg[gg.q=='low'].hit.mean(); print(' season',yr,'high',round(a,3),'low',round(b,3),'n',len(gg))
        # foul-outs / early foul trouble proxy
        print(' share games pf>=5: high', round((hi.pf>=5).mean(),3),'low', round((lo.pf>=5).mean(),3))
        print(' 10+ hit when pf>=5:', round(s[s.pf>=5].hit.mean(),3), 'n', int((s.pf>=5).sum()), '| pf<=3:', round(s[s.pf<=3].hit.mean(),3))
