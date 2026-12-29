# scout297: NFL player props, late-season weeks (15-18) vs earlier, over-side bias vs no-vig (read-only)
import pandas as pd, numpy as np
fr=[]
for m in ['receptions','rushing_yards','receiving_yards']:
    s=pd.read_pickle(f'data/projection_cache/nfl_{m}_scored.pkl'); s['mkt']=m; fr.append(s[['mkt','date','player','line','actual','y','market_p','snap_pct_ewm5','actual_book']])
x=pd.concat(fr); x['date']=pd.to_datetime(x.date)
x['season']=np.where(x.date.dt.month>=8,x.date.dt.year,x.date.dt.year-1)
st=x.groupby('season').date.transform('min'); x['week']=((x.date-st).dt.days//7+1).clip(upper=22)
x=x[x.week<=18]; x['rm']=x.y-x.market_p
x['wk']=pd.cut(x.week,[0,4,8,12,14,16,17,18],labels=['1-4','5-8','9-12','13-14','15-16','17','18'])
se=lambda g:g.std()/np.sqrt(len(g))
print('n',len(x),'seasons',sorted(x.season.unique()))
print(x.groupby('wk',observed=True).agg(n=('y','size'),over=('y','mean'),mkt=('market_p','mean'),rm=('rm','mean'),se=('rm',se),miss=('actual',lambda a:(a-x.loc[a.index,'line']).mean())).round(4))
print('\nweek 18 by season'); print(x[x.week==18].groupby('season').agg(n=('y','size'),rm=('rm','mean'),se=('rm',se)).round(4))
print('\nweek 17-18 by market'); print(x[x.week>=17].groupby('mkt').agg(n=('y','size'),rm=('rm','mean'),se=('rm',se)).round(4))
print('\nweeks 1-16 by market'); print(x[x.week<=16].groupby('mkt').agg(n=('y','size'),rm=('rm','mean')).round(4))
# zero / near-zero outcomes (DNP-ish or pulled early) share
x['zero']=(x.actual<=0).astype(int)
print('\nshare actual<=0 by wk'); print(x.groupby('wk',observed=True).zero.mean().round(4))
# under legs with p_under>=0.65
m=(1-x.market_p)>=0.60
print('\nunder legs p>=0.60'); print(x[m].assign(p=1-x.market_p[m],hit=1-x.y[m]).groupby(x.week[m]>=17).agg(n=('hit','size'),p=('p','mean'),hit=('hit','mean')).round(4))
