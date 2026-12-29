import pandas as pd, numpy as np
# scout #313: NHL check of #312 (opponent 3-in-4 lifts prop overs?) (exploratory)
P=pd.concat([pd.read_pickle(f'data/projection_cache/nhl_{m}_predictions.pkl')[['gid','date','team']] for m in ['sog','points']])
sch=P.drop_duplicates(); sch['date']=pd.to_datetime(sch.date); sch=sch.drop_duplicates(['team','date']).sort_values(['team','date'])
print('team-games',len(sch),'games',sch.gid.nunique(),'per season',sch.groupby(np.where(sch.date.dt.month>=8,sch.date.dt.year,sch.date.dt.year-1)).gid.nunique().to_dict())
def cnt(g,days):
    d=g.date.values.astype('datetime64[D]').astype(int)
    return pd.Series([((d>=x-days+1)&(d<=x)).sum() for x in d],index=g.index)
sch['g4']=sch.groupby('team',group_keys=False).apply(lambda g:cnt(g,4))
sch['prev']=sch.groupby('team').date.shift(); sch['b2b']=(sch.date-sch.prev).dt.days==1
a=pd.concat([pd.read_pickle(f'data/projection_cache/nhl_{m}_scored.pkl')[['gid','date','team','y','market_p']].dropna(subset=['y','market_p']).assign(mkt=m) for m in ['sog','points']])
a['date']=pd.to_datetime(a.date)
a=a.merge(sch[['team','date','g4','b2b']],on=['team','date'],how='left')
o=sch[['gid','team','g4','b2b']].rename(columns={'team':'oteam','g4':'og4','b2b':'ob2b'})
a=a.merge(o,on='gid',how='left'); a=a[a.oteam!=a.team]
print('matched',round(a.g4.notna().mean(),3),'rows',len(a))
a['r']=a.y-a.market_p; a['season']=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
def cse(x):
    if len(x)<30: return f'n={len(x)}'
    gg=x.groupby('gid').r.sum(); return f"{x.r.mean():+.4f} (se {np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)}, g {x.gid.nunique()})"
on=(a.og4<=2)&(a.ob2b!=True)
print('opp 3-in-4 not b2b',cse(a[(a.ob2b!=True)&(a.og4>=3)]),'| opp b2b',cse(a[a.ob2b==True]),'| opp normal',cse(a[on]))
print('own 3-in-4',cse(a[a.g4>=3]),'| own normal',cse(a[(a.g4<=2)&(a.b2b!=True)]))
for m,s in a.groupby('mkt'):
    o2=(s.og4<=2)&(s.ob2b!=True); print('  ',m,'opp 3-in-4 (any)',cse(s[s.og4>=3]),'| opp normal',cse(s[o2]))
for yr,s in a.groupby('season'):
    o2=(s.og4<=2)&(s.ob2b!=True); print('  ',yr,'opp 3-in-4 (any)',cse(s[s.og4>=3]),'| opp normal',cse(s[o2]))
