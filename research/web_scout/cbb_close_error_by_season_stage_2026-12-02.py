"""Exploratory read-only: does the CBB closing-spread error shrink as the season progresses (published: Int J Sport Finance 2022, 10.32731/ijsf/171.022022.03)?
Uses data/cbb/oos_predictions.parquet (frozen 2025, 2026 folds) with the 'min_games' column (games played by the lower-count team, >=5) and home_spread.
NOT preregistered; not proof."""
import pandas as pd, numpy as np
d=pd.read_parquet('data/cbb/oos_predictions.parquet')
d=d[d.final & d.margin.notna() & d.home_spread.notna() & (d.min_games>=5)].copy(); d['cm']=-d.home_spread
d['e_close']=d.margin-d.cm; d['e_model']=d.margin-d.mean_margin
d['stage']=pd.cut(d.min_games,[4,8,12,16,20,25,40],labels=['5-8','9-12','13-16','17-20','21-25','26+'])
g=d.groupby('stage',observed=True)
r=g.agg(n=('e_close','size'),sd_close=('e_close','std'),sd_model=('e_model','std'),mean_close=('e_close','mean'),abs_close=('e_close',lambda s:s.abs().mean())).round(3)
print(r)
for s,gg in d.groupby('season'):
    print('season',s,gg.groupby('stage',observed=True).e_close.std().round(2).to_dict())
# P(fav wins) calibration of Phi(close/11.14) by stage for favorites with P>=0.8
from scipy.stats import norm
d['pm']=norm.cdf(d.cm/11.14); y=(d.margin>0).astype(float)
pf=np.where(d.pm>=.5,d.pm,1-d.pm); win=np.where(d.pm>=.5,y,1-y)
d['pf']=pf; d['win']=win
k=d[d.pf>=0.8]
print('\nmarket-normal favorites P>=0.80 by stage:'); print(k.groupby('stage',observed=True).agg(n=('win','size'),pred=('pf','mean'),obs=('win','mean')).round(3))
