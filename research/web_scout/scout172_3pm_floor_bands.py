# scout-172 exploratory, read-only: NBA starter 3PM floor bands (1+/2+/3+) by prior 3PA volume, vs Poisson-thinning model
import pandas as pd, numpy as np
from scipy.stats import poisson
df=pd.read_pickle('data/nba_factors/player_features.pkl')
df=df.sort_values(['pid','date'])
# lag check: is p_3pa10 the mean of the PRIOR 10 games' tpa?
g=df[df.dnp==0].copy()
g['chk']=g.groupby('pid')['tpa'].transform(lambda s: s.shift(1).rolling(10,min_periods=10).mean())
m=g[['chk','p_3pa10']].dropna()
print('lag check corr', round(m.corr().iloc[0,1],4), 'mean abs diff', round((m.chk-m.p_3pa10).abs().mean(),3), 'n', len(m))
g['chk_same']=g.groupby('pid')['tpa'].transform(lambda s: s.rolling(10,min_periods=10).mean())
m2=g[['chk_same','p_3pa10']].dropna(); print('same-game-incl mean abs diff', round((m2.chk_same-m2.p_3pa10).abs().mean(),3))
s=g[(g.min_ewm10>=28)&(g.n_prior>=10)&g.season.isin([2023,2024,2025])&g.p_3pa10.notna()&g.p_3p_long.notna()].copy()
print('starter rows', len(s))
s['lam']=s.p_3pa10*s.p_3p_long
bins=[0,2,3,4,5,6,7,8,9,30]
s['bin']=pd.cut(s.p_3pa10,bins,right=False)
rows=[]
for k in [1,2,3]:
    s[f'hit{k}']=(s.tpm>=k).astype(int)
    s[f'pp{k}']=1-poisson.cdf(k-1,s.lam)
out=s.groupby('bin',observed=True).agg(n=('tpm','size'),lam=('lam','mean'),tpa=('tpa','mean'),
  hit1=('hit1','mean'),pois1=('pp1','mean'),hit2=('hit2','mean'),pois2=('pp2','mean'),hit3=('hit3','mean'),pois3=('pp3','mean'),
  var_tpm=('tpm','var'),mean_tpm=('tpm','mean'))
out['disp']=out.var_tpm/out.mean_tpm
print(out.round(3).to_string())
# by season for the high-volume bins
s['hv']=np.where(s.p_3pa10>=7,'7+',np.where(s.p_3pa10>=5,'5-7','<5'))
print(s.groupby(['hv','season']).agg(n=('tpm','size'),hit1=('hit1','mean'),pois1=('pp1','mean'),hit2=('hit2','mean'),pois2=('pp2','mean')).round(3).to_string())
# share of rows where Poisson p1 >= .80 and realized
hi=s[s.pp1>=0.80]; print('pois p1>=.80: n',len(hi),'pred',round(hi.pp1.mean(),3),'real',round(hi.hit1.mean(),3))
hi=s[s.pp1>=0.90]; print('pois p1>=.90: n',len(hi),'pred',round(hi.pp1.mean(),3),'real',round(hi.hit1.mean(),3))
hi=s[s.pp2>=0.80]; print('pois p2>=.80: n',len(hi),'pred',round(hi.pp2.mean(),3),'real',round(hi.hit2.mean(),3))
# zero-3PA games among 5+ prior 3PA
z=s[s.p_3pa10>=5]; print('5+ prior 3PA: share with 0 tpa', round((z.tpa==0).mean(),4), 'share 0 tpm', round((z.tpm==0).mean(),3), 'n', len(z))
