import pandas as pd, numpy as np
M=['points','rebounds','assists','threes']
ds=[]
for m in M:
    d=pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','pid','date','team','home','back_to_back','rest','y','market_p','line']].dropna(subset=['team','y','market_p'])
    d['mkt']=m; ds.append(d)
a=pd.concat(ds); a['date']=pd.to_datetime(a.date); a['team']=a.team.astype(str)
tr=a.groupby(['gid','team']).agg(b2b=('back_to_back','max'),rest=('rest','median')).reset_index()
o=tr.rename(columns={'team':'opp','b2b':'opp_b2b','rest':'opp_rest'})
a=a.merge(tr[['gid','team']].merge(o,on='gid').query('team!=opp'),on=['gid','team'],how='left')
def cse(x):
    if len(x)<2: return 'n<2'
    r=x.y-x.market_p; g=x.assign(r=r).groupby('gid').r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((g**2).sum())/len(x):.4f}, n={len(x)}, games {x.gid.nunique()})"
print('rows',len(a),'opp found',round(a.opp.notna().mean(),3), 'b2b share own',round(a.back_to_back.mean(),3),'opp',round(a.opp_b2b.mean(),3))
print('rest values', a.rest.describe().round(2).to_dict())
own=a.back_to_back==1; opp=a.opp_b2b==1
for lab,m in [('neither b2b',~own&~opp),('opp b2b only (player rested)',~own&opp),('own b2b only',own&~opp),('both b2b',own&opp)]:
    print(lab, cse(a[m]))
for mk in M:
    b=a[a.mkt==mk]; print(' ',mk,'neither',cse(b[(b.back_to_back!=1)&(b.opp_b2b!=1)]),'| opp-b2b only',cse(b[(b.back_to_back!=1)&(b.opp_b2b==1)]))
b=a[(a.back_to_back!=1)&(a.opp_b2b==1)]; c=a[(a.back_to_back!=1)&(a.opp_b2b!=1)]
for nm,mm in [('home player',1),('away player',0)]:
    print(' ',nm,'opp-b2b only',cse(b[b.home==mm]),'| neither',cse(c[c.home==mm]))
season=lambda x: np.where(x.date.dt.month>=8,x.date.dt.year,x.date.dt.year-1)
for yr in sorted(set(season(b))):
    print('  season',yr,'opp-b2b only',cse(b[season(b)==yr]),'| neither',cse(c[season(c)==yr]))
# legs >=0.70 either side
for nm,x in [('opp-b2b only',b),('neither',c)]:
    hi=x[x.market_p>=0.70]; lo=x[x.market_p<=0.30]
    print(f'  {nm}: over legs p>=0.70 {cse(hi)} | under legs (p_over<=0.30) over-side {cse(lo)}')
