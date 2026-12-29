# scout298: NHL SOG props vs opponent shot-blocking rate (read-only)
import pandas as pd, numpy as np
t=pd.read_pickle('data/projection_cache/nhl_situ/team_games.pkl').sort_values(['date','gid'])
t=t[t.ca.notna()&(t.ca>0)].copy()
t['blk_rate']=t.blocks_made/t.ca            # share of opponent attempts this team blocks
t['sa_rate']=t.sog_a/t.ca                    # share of opponent attempts reaching goal
g=t.groupby(['team','season'])
for c in ['blk_rate','sa_rate','sog_a','ca']:
    t[c+'_ew']=g[c].transform(lambda s:s.shift().ewm(halflife=10,min_periods=5).mean())
s=pd.read_pickle('data/projection_cache/nhl_sog_scored.pkl')
s['gid']=s.gid.astype(str); t['gid']=t.gid.astype(str)
# opponent's row has opp == player's team; carry the opponent's own trailing stats
o=t[['gid','opp','blk_rate_ew','sa_rate_ew','sog_a_ew','ca_ew']].rename(columns={'opp':'team'})
x=s.drop(columns=['opp']).merge(o,on=['gid','team'],how='inner').dropna(subset=['blk_rate_ew'])
x['rm']=x.y-x.market_p; x['miss']=x.actual-x.line
print('props',len(s),'merged',len(x))
print('blk_rate_ew quantiles',x.blk_rate_ew.quantile([.1,.5,.9]).round(4).tolist())
se=lambda v:v.std()/np.sqrt(len(v))
x['bb']=pd.qcut(x.blk_rate_ew,3,labels=['low_blk','mid','high_blk'])
print('\nby opponent block rate tercile'); print(x.groupby('bb',observed=True).agg(n=('y','size'),over=('y','mean'),mkt=('market_p','mean'),rm=('rm','mean'),se=('rm',se),miss=('miss','mean'),opp_sog_a=('sog_a_ew','mean'),opp_ca=('ca_ew','mean')).round(4))
# control for opponent SOG allowed: within sog_a terciles
x['sb']=pd.qcut(x.sog_a_ew,3,labels=['sogA_low','mid','sogA_high'])
print('\nrm by opp SOG-allowed tercile x block tercile'); print(x.groupby(['sb','bb'],observed=True).rm.agg(['size','mean']).round(4).unstack())
x['dpos']=np.where(x.defense==1,'D','F')
print('\nby position x block tercile'); print(x.groupby(['dpos','bb'],observed=True).rm.agg(['size','mean']).round(4).unstack())
dt=pd.to_datetime(x.date); x['season']=np.where(dt.dt.month>=8,dt.dt.year,dt.dt.year-1)
print('\nby season x block tercile'); print(x.groupby(['season','bb'],observed=True).rm.agg(['size','mean']).round(4).unstack())
for side,p,hit in [('under',1-x.market_p,1-x.y),('over',x.market_p,x.y)]:
    m=p>=0.65
    if m.sum(): print('\n%s legs p>=0.65'%side); print(pd.DataFrame({'bb':x.bb[m],'p':p[m],'hit':hit[m]}).groupby('bb',observed=True).agg(n=('hit','size'),p=('p','mean'),hit=('hit','mean')).round(4))
