import pandas as pd, numpy as np
# scout #312: NBA schedule density (3-in-4, 4-in-6) vs prop calibration, beyond the plain back-to-back (exploratory)
P=pd.read_pickle('data/projection_cache/nba_points_predictions.pkl')
print('pred cols has', [c for c in ['gid','date','team','opp','rest'] if c in P.columns], 'rows',len(P))
sch=P[['gid','date','team']].drop_duplicates(); sch['date']=pd.to_datetime(sch.date)
sch=sch.drop_duplicates(['team','date']).sort_values(['team','date'])
print('team-games',len(sch),'games',sch.gid.nunique(),'per season', sch.groupby(np.where(sch.date.dt.month>=8,sch.date.dt.year,sch.date.dt.year-1)).gid.nunique().to_dict())
def cnt(g,days):
    d=g.date.values.astype('datetime64[D]').astype(int)
    return pd.Series([((d>=x-days+1)&(d<=x)).sum() for x in d],index=g.index)
sch['g4']=sch.groupby('team',group_keys=False).apply(lambda g:cnt(g,4))
sch['g6']=sch.groupby('team',group_keys=False).apply(lambda g:cnt(g,6))
sch['prev']=sch.groupby('team').date.shift(); sch['b2b']=(sch.date-sch.prev).dt.days==1
M=['points','rebounds','assists','threes']
a=pd.concat([pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','date','team','y','market_p','starter']].dropna(subset=['y','market_p']).assign(mkt=m) for m in M])
a['date']=pd.to_datetime(a.date)
a=a.merge(sch[['team','date','g4','g6','b2b']],on=['team','date'],how='left')
o=sch[['gid','team','g4','g6','b2b']].rename(columns={'team':'oteam','g4':'og4','g6':'og6','b2b':'ob2b'})
a=a.merge(o,on='gid',how='left'); a=a[a.oteam!=a.team]
print('matched',a.g4.notna().mean().round(3),'opp matched',a.og4.notna().mean().round(3))
a['r']=a.y-a.market_p
a['season']=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
def cse(x):
    if len(x)<30: return f'n={len(x)}'
    gg=x.groupby('gid').r.sum(); return f"{x.r.mean():+.4f} (se {np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)}, g {x.gid.nunique()})"
print('== own schedule (over-side hit minus no-vig p)')
print('  not b2b, g4<=2',cse(a[(~a.b2b.astype(bool))&(a.g4<=2)]))
print('  b2b, not 3-in-4',cse(a[(a.b2b==True)&(a.g4<3)]))
print('  b2b and 3-in-4',cse(a[(a.b2b==True)&(a.g4>=3)]))
print('  3-in-4 not b2b',cse(a[(a.b2b!=True)&(a.g4>=3)]))
print('  4-in-6',cse(a[a.g6>=4]),'| not 4-in-6',cse(a[a.g6<4]))
print('== opponent schedule')
print('  opp 3-in-4',cse(a[a.og4>=3]),'| opp 4-in-6',cse(a[a.og6>=4]),'| opp normal',cse(a[(a.og4<=2)&(a.ob2b!=True)]))
print('== 3-in-4 by season and market')
for yr,s in a.groupby('season'): print('  ',yr,'3-in-4',cse(s[s.g4>=3]),'| normal',cse(s[(s.g4<=2)&(s.b2b!=True)]))
for m,s in a.groupby('mkt'): print('  ',m,'3-in-4',cse(s[s.g4>=3]),'| normal',cse(s[(s.g4<=2)&(s.b2b!=True)]))
print('  starters 3-in-4',cse(a[(a.g4>=3)&(a.starter==1)]),'| bench 3-in-4',cse(a[(a.g4>=3)&(a.starter==0)]))

print('== opponent split vs #302 (opp b2b)')
print('  opp b2b & 3-in-4',cse(a[(a.ob2b==True)&(a.og4>=3)]),'| opp b2b only',cse(a[(a.ob2b==True)&(a.og4<3)]))
print('  opp 3-in-4 NOT b2b',cse(a[(a.ob2b!=True)&(a.og4>=3)]),'| opp normal',cse(a[(a.og4<=2)&(a.ob2b!=True)]))
for yr,s in a.groupby('season'): print('  ',yr,'opp 3-in-4 not b2b',cse(s[(s.ob2b!=True)&(s.og4>=3)]),'| opp normal',cse(s[(s.og4<=2)&(s.ob2b!=True)]))
for m,s in a.groupby('mkt'): print('  ',m,'opp 3-in-4 not b2b',cse(s[(s.ob2b!=True)&(s.og4>=3)]),'| opp normal',cse(s[(s.og4<=2)&(s.ob2b!=True)]))
print('  own rested (not b2b) & opp 3-in-4 not b2b',cse(a[(a.b2b!=True)&(a.ob2b!=True)&(a.og4>=3)]))

