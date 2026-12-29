"""Do NBA Cup group-play games differ for our leg types? Read-only analysis.
Cup gids from ESPN scoreboard notes (data/raw/games_v2). Control = non-Cup regular-season
games in the same seasons inside the Cup window (Oct 25 - Dec 3) so early-season effects cancel."""
import json, pandas as pd, numpy as np
cup=json.load(open('research/live_snipe/oct30/cup/cup_gids.json'))
grp={int(k) for k,v in cup.items() if 'Group' in v[1]}
def win(dt):
    dt=pd.to_datetime(dt); return ((dt.dt.month==11)|((dt.dt.month==10)&(dt.dt.day>=24))|((dt.dt.month==12)&(dt.dt.day<=3)))
out={}
# ---- team level
t=pd.read_pickle('data/nba_factors/team_games.pkl'); t=t[t.season<2026]
t['gid']=t.gid.astype(int); t=t[win(t.date)]; t['cup']=t.gid.isin(grp)
t['blow']=t.margin.abs()>=15
t['lead_blow']=t.margin>=15
print('TEAM-GAMES in window: cup',t.cup.sum(),'non-cup',(~t.cup).sum())
g=t.groupby('cup')[['starter_min','bench_min','tpa','tpm','ast','pts','periods']].mean(); print(g.round(2))
print('blowout rate (|m|>=15):',t.groupby('cup').blow.mean().round(3).to_dict(), 'abs margin',t.groupby('cup').margin.apply(lambda x:x.abs().mean()).round(2).to_dict())
for lab,m in [('blowout |m|>=15',t.blow),('leading by 15+',t.lead_blow),('trailing by 15+',t.margin<=-15),('close |m|<10',t.margin.abs()<10)]:
    s=t[m].groupby('cup').starter_min.agg(['mean','count']); print('starter_min',lab,s.round(1).to_dict())
# ---- player level: starters
p=pd.read_pickle('data/nba_factors/player_features.pkl'); p=p[(p.season<2026)&(p.dnp==0)]
p['gid']=p.gid.astype(int); p=p[win(p.date)]; p['cup']=p.gid.isin(grp)
s=p[p.starter==1]
for lab,m in [('all',s.margin.abs()>=0),('blowout',s.margin.abs()>=15),('lead 15+',s.margin>=15)]:
    x=s[m].groupby('cup')['min'].agg(['mean','count']); print('starter player min',lab,x.round(2).to_dict())
# ---- prop level
d=pd.read_pickle('data/nba_factors/predictions_ns1.pkl'); d['gid']=d.gid.astype(int)
d=d[win(d.date)&d.market_p.notna()]; d['cup']=d.gid.isin(grp)
d['under']=1-d.y; d['mkt_under']=1-d.market_p; d['mdl_under']=1-d.p_v4
rows=[]
for mk,gd in d.groupby('market'):
    for c,gg in gd.groupby('cup'):
        rows.append(dict(market=mk,cup=c,n=len(gg),under_rate=gg.under.mean(),mkt_under=gg.mkt_under.mean(),mdl_under=gg.mdl_under.mean(),
            under_minus_mkt=(gg.under-gg.mkt_under).mean(),under_minus_mdl=(gg.under-gg.mdl_under).mean(),
            se=gg.under.std()/np.sqrt(len(gg)), mean_resid=(gg.actual-gg.mu).mean()))
r=pd.DataFrame(rows); pd.set_option('display.width',200); print(r.round(3))
# diff-in-diff + p-value (cup minus non-cup in under-minus-market)
from math import erf,sqrt
for mk,gd in d.groupby('market'):
    a=(gd.under-gd.mkt_under)[gd.cup]; b=(gd.under-gd.mkt_under)[~gd.cup]
    diff=a.mean()-b.mean(); se=sqrt(a.var()/len(a)+b.var()/len(b)); z=diff/se
    print(mk,'cup-noncup (under-mkt) = %+.3f  se %.3f z %+.2f n_cup %d'%(diff,se,z,len(a)))
# high-confidence unders (model under >=0.8) - the legs we actually use
h=d[d.mdl_under>=0.8]
print('model-under>=80% legs:'); print(h.groupby(['market','cup']).agg(n=('under','size'),hit=('under','mean'),stated=('mdl_under','mean')).round(3))
h=d[d.p_v4>=0.8]
print('model-over>=80% legs:'); print(h.groupby(['market','cup']).agg(n=('y','size'),hit=('y','mean'),stated=('p_v4','mean')).round(3))
