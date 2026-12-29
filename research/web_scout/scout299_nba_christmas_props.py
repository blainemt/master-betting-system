# scout299: NBA Christmas Day games vs book props (points, rebounds, assists, threes) (read-only)
import pandas as pd, numpy as np
fr=[]
for m in ['points','rebounds','assists','threes']:
    s=pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl'); s['mkt']=m; fr.append(s[['mkt','date','gid','player','line','actual','y','market_p']])
x=pd.concat(fr); x=x.reset_index(drop=True); x['date']=pd.to_datetime(x.date); x['rm']=x.y-x.market_p
x['xmas']=(x.date.dt.month==12)&(x.date.dt.day==25)
se=lambda v:v.std()/np.sqrt(len(v))
print('props',len(x),'xmas props',int(x.xmas.sum()),'xmas dates',sorted(x[x.xmas].date.dt.date.unique()))
print(x.groupby('xmas').agg(n=('y','size'),over=('y','mean'),mkt=('market_p','mean'),rm=('rm','mean'),se=('rm',se)).round(4))
print('\nxmas by market'); print(x[x.xmas].groupby('mkt').agg(n=('y','size'),rm=('rm','mean'),se=('rm',se)).round(4))
print('\nxmas by year'); print(x[x.xmas].groupby(x.date.dt.year).agg(n=('y','size'),games=('gid','nunique'),rm=('rm','mean'),se=('rm',se)).round(4))
# December baseline (Dec 15-31 excluding 25th) to control for season phase
dec=x[(x.date.dt.month==12)&(x.date.dt.day>=15)&(~x.xmas)]
print('\nDec 15-31 non-xmas rm %.4f se %.4f n %d'%(dec.rm.mean(),se(dec.rm),len(dec)))
m=(1-x.market_p)>=0.65
print('\nunder legs p>=0.65'); print(x[m].assign(p=1-x.market_p[m],hit=1-x.y[m]).groupby(x.xmas[m]).agg(n=('hit','size'),p=('p','mean'),hit=('hit','mean')).round(4))
