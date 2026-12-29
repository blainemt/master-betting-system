import pandas as pd,numpy as np
from scipy import stats
df=pd.read_pickle('nhl_skaters.pkl').sort_values(['pid','date'])
df=df[df.toi>0]
g=df.groupby(['pid','season'])
sh=lambda s:s.shift(1)
df['n_prior']=g.cumcount()
df['l5']=g.sog.transform(lambda s:s.shift(1).rolling(5).mean())
df['l10']=g.sog.transform(lambda s:s.shift(1).rolling(10).mean())
df['std']=g.sog.transform(lambda s:s.shift(1).expanding().mean())
df['ewm']=g.sog.transform(lambda s:s.shift(1).ewm(halflife=10).mean())
df['cum_sog']=g.sog.transform(lambda s:s.shift(1).cumsum())
df['cum_toi']=g.toi.transform(lambda s:s.shift(1).cumsum())
df['toi_l5']=g.toi.transform(lambda s:s.shift(1).rolling(5).mean())
df['toi_l10']=g.toi.transform(lambda s:s.shift(1).rolling(10).mean())
# prior-season rate for shrinkage prior
ps=df.groupby(['pid','season']).agg(s=('sog','sum'),t=('toi','sum')).reset_index()
ps['season']=(ps.season.astype(int)+1).astype(str);ps['prev_rate']=ps.s/ps.t
df=df.merge(ps[['pid','season','prev_rate']],on=['pid','season'],how='left')
posrate=df.groupby('pos').apply(lambda x:x.sog.sum()/x.toi.sum())
df['prior_rate']=df.prev_rate.fillna(df.pos.map(posrate))
K=150 # minutes of prior
df['rate_shrunk']=(df.cum_sog+K*df.prior_rate)/(df.cum_toi+K)
df['rate_x_toi']=df.rate_shrunk*df.toi_l5
df['rate_x_toi10']=df.rate_shrunk*df.toi_l10
e=df[(df.n_prior>=10)].dropna(subset=['l10','toi_l10']).copy()
print('eval rows',len(e))
def dev(y,mu):
    mu=np.clip(mu,1e-3,None);return np.mean(2*(np.where(y>0,y*np.log(np.where(y>0,y,1)/mu),0)-(y-mu)))
res=[]
for c in ['l5','l10','std','ewm','rate_x_toi','rate_x_toi10']:
    res.append((c,np.mean(np.abs(e.sog-e[c])),np.mean((e.sog-e[c])**2),dev(e.sog.values,e[c].values)))
print(pd.DataFrame(res,columns=['pred','MAE','MSE','PoisDev']).round(4).to_string())
# Calibration of P(SOG>=3): empirical L10 hit rate vs Poisson(rate_x_toi10) vs NB
e['hit3_l10']=df.loc[e.index].groupby(['pid','season']).sog.transform(lambda s:(s.shift(1)>=3).rolling(10).mean()) if False else np.nan
