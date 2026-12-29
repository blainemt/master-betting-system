import pandas as pd, numpy as np
df=pd.read_pickle('data/nba_factors/player_features.pkl').sort_values(['pid','date'])
print([c for c in df.columns if c.startswith(('min','n_','p_3'))])
g=df[df.dnp==0].copy()
gb=g.groupby('pid')
cands={
 'ewm_span10': gb['min'].transform(lambda s: s.shift(1).ewm(span=10).mean()),
 'ewm_span10_adj0': gb['min'].transform(lambda s: s.shift(1).ewm(span=10,adjust=False).mean()),
 'ewm_hl10': gb['min'].transform(lambda s: s.shift(1).ewm(halflife=10).mean()),
 'ewm_com10': gb['min'].transform(lambda s: s.shift(1).ewm(com=10).mean()),
}
for k,v in cands.items():
    m=pd.concat([v,g.min_ewm10],axis=1).dropna(); print(k, round((m.iloc[:,0]-m.iloc[:,1]).abs().mean(),4))
cum_m=gb['tpm'].transform(lambda s: s.shift(1).cumsum()); cum_a=gb['tpa'].transform(lambda s: s.shift(1).cumsum())
for k0 in [0,20,50,100,200]:
    for pr in [0.36,0.355,0.35]:
        v=(cum_m+k0*pr)/(cum_a+k0)
        m=pd.concat([v,g.p_3p_long],axis=1).dropna(); print('3p long k0',k0,pr, round((m.iloc[:,0]-m.iloc[:,1]).abs().mean(),4))
v=gb.cumcount(); m=pd.concat([v,g.n_prior],axis=1).dropna(); print('n_prior=cumcount nondnp', round((m.iloc[:,0]-m.iloc[:,1]).abs().mean(),3))
v2=df.groupby('pid').cumcount().loc[g.index]; m=pd.concat([v2,g.n_prior],axis=1).dropna(); print('n_prior=cumcount all', round((m.iloc[:,0]-m.iloc[:,1]).abs().mean(),3))
print(g[['pid','date','min','min_ewm10','tpm','tpa','p_3p_long','n_prior']].head(15).to_string())
