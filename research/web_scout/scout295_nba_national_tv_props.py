# scout295: NBA national-TV games vs book points props (read-only diagnostic)
import pandas as pd, numpy as np
s=pd.read_pickle('data/projection_cache/nba_points_scored.pkl')
f=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','national','star']]
for c in ['gid','pid']: s[c]=s[c].astype(str); f[c]=f[c].astype(str)
x=s.merge(f.drop_duplicates(['gid','pid']),on=['gid','pid'],how='inner')
x['rm']=x.y-x.market_p; x['miss']=x.actual-x.line
dt=pd.to_datetime(x.date); x['season']=np.where(dt.dt.month>=9,dt.dt.year,dt.dt.year-1)
x['mb']=pd.cut(x.market_p,[0,.35,.45,.55,.65,1])
def se(g): return g.std()/np.sqrt(len(g))
print('n',len(x)); 
g=x.groupby('national').agg(n=('y','size'),over_hit=('y','mean'),mkt=('market_p','mean'),rm=('rm','mean'),rm_se=('rm',se),miss=('miss','mean'))
print(g.round(4))
print('\nby season rm'); print(x.groupby(['season','national']).rm.agg(['size','mean']).round(4).unstack())
print('\nby market_p bucket rm'); print(x.groupby(['mb','national'],observed=True).rm.agg(['size','mean']).round(4).unstack())
print('\nby home rm'); print(x.groupby(['home','national']).rm.mean().round(4).unstack())
print('\nby star rm'); print(x.groupby(['star','national']).rm.mean().round(4).unstack())
# within-game-date control: national games vs other games same date
d=x.groupby(['date','national']).rm.mean().unstack().dropna()
print('\nsame-date paired diff (nat - non) mean %.4f se %.4f dates %d'%((d[1]-d[0]).mean(),(d[1]-d[0]).std()/np.sqrt(len(d)),len(d)))
# floor legs: under side >=0.80 and over side >=0.80
for side,p,hit in [('under',1-x.market_p,1-x.y),('over',x.market_p,x.y)]:
    m=p>=0.80
    print('\n%s legs p>=0.80'%side); print(pd.DataFrame({'nat':x.national[m],'p':p[m],'hit':hit[m]}).groupby('nat').agg(n=('hit','size'),p=('p','mean'),hit=('hit','mean')).round(4))
m=(1-x.market_p)>=0.65
print('\nunder legs p>=0.65'); print(pd.DataFrame({'nat':x.national[m],'p':(1-x.market_p)[m],'hit':(1-x.y)[m]}).groupby('nat').agg(n=('hit','size'),p=('p','mean'),hit=('hit','mean')).round(4))
