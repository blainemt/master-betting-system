"""scout-2026-12-10-294: NBA in-season age drift vs trailing means and vs book prop prices. Read-only, exploratory.
Inputs: data/nba_factors/player_features.pkl, data/projection_cache/nba_points_scored.pkl."""
import pandas as pd, numpy as np
d=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','dnp','min','pts','date','season','age']]
d=d[d.dnp==0].sort_values(['pid','date']); g=d.groupby(['pid','season'])
d['pts_prior']=g.pts.transform(lambda s:s.shift().ewm(halflife=8,min_periods=8).mean())
d['min_prior']=g['min'].transform(lambda s:s.shift().ewm(halflife=8,min_periods=8).mean())
s=d[(d.min_prior>=20)&d.pts_prior.notna()&d.season.isin([2023,2024,2025])].copy()
s['res']=s.pts-s.pts_prior; s['mres']=s['min']-s.min_prior; s['floor']=s.pts>=np.floor(0.6*s.pts_prior)
s['ab']=pd.cut(s.age,[0,22,24,28,31,45],labels=['<=22','22-24','24-28','28-31','31+'])
print('A. pts minus trailing EWM (halflife 8 games, >=8 prior, prior min>=20), by age band and season')
print(s.groupby(['season','ab'],observed=True).agg(n=('res','size'),pts_res=('res','mean'),min_res=('mres','mean')).round(2).unstack(0))
print('floor hit rate (pts >= floor(0.6*trailing EWM)) by age band'); print(s.groupby('ab',observed=True).agg(n=('floor','size'),hit=('floor','mean'),pts_res=('res','mean')).round(3))
x=pd.read_pickle('data/projection_cache/nba_points_scored.pkl')
f=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','age']]
for c in ['gid','pid']: x[c]=x[c].astype(str); f[c]=f[c].astype(str)
x=x.merge(f,on=['gid','pid'],how='left'); x=x[x.age.notna()]
dt=pd.to_datetime(x.date); x['season']=np.where(dt.dt.month>=9,dt.dt.year,dt.dt.year-1); x['rm']=x.y-x.market_p
x['ab']=pd.cut(x.age,[0,22,24,28,31,45],labels=['<=22','22-24','24-28','28-31','31+'])
print('B. book points props (over side): actual minus no-vig market_p by age band')
print(x.groupby('ab',observed=True).agg(n=('y','size'),y=('y','mean'),mkt=('market_p','mean'),y_minus_mkt=('rm','mean')).round(4))
print(x.groupby(['season','ab'],observed=True).rm.mean().round(4).unstack(0))
print('pooled y-mkt %.4f'%x.rm.mean())
