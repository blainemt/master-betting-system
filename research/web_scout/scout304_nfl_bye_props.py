import pandas as pd, numpy as np
ds=[]
for m in ['receiving_yards','receptions','rushing_yards']:
    d=pd.read_pickle(f'data/projection_cache/nfl_{m}_scored.pkl')[['gid','pid','date','team','home','rest','y','market_p','line']].dropna(subset=['team','y','market_p','rest'])
    d['mkt']=m; ds.append(d)
a=pd.concat(ds); a['date']=pd.to_datetime(a.date); a['team']=a.team.astype(str)
print('rest counts', a.drop_duplicates(['gid','team']).rest.value_counts().sort_index().to_dict())
tr=a.groupby(['gid','team']).rest.median().reset_index()
o=tr.rename(columns={'team':'opp','rest':'opp_rest'})
a=a.merge(tr[['gid','team']].merge(o,on='gid').query('team!=opp'),on=['gid','team'],how='left')
def cse(x):
    if len(x)<2: return 'n<2'
    r=x.y-x.market_p; g=x.assign(r=r).groupby('gid').r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((g**2).sum())/len(x):.4f}, n={len(x)}, games {x.gid.nunique()})"
a=a[a.date.dt.month.isin([9,10,11,12,1])]  # regular season
own=pd.cut(a.rest,[-1,5,9,12,99],labels=['short<=5','normal6-9','mini10-12','bye13+'])
opp=pd.cut(a.opp_rest,[-1,5,9,12,99],labels=['short<=5','normal6-9','mini10-12','bye13+'])
a['own']=own; a['oppr']=opp
print('ALL',cse(a))
for k in own.cat.categories: print('own',k,cse(a[a.own==k]))
for k in opp.cat.categories: print('opp',k,cse(a[a.oppr==k]))
n=a[(a.own=='normal6-9')&(a.oppr=='normal6-9')]
print('both normal',cse(n))
print('own bye, opp normal',cse(a[(a.own=='bye13+')&(a.oppr=='normal6-9')]))
print('opp bye, own normal',cse(a[(a.oppr=='bye13+')&(a.own=='normal6-9')]))
for mk in ['receiving_yards','receptions','rushing_yards']:
    b=a[a.mkt==mk]; print(' ',mk,'own bye',cse(b[b.own=='bye13+']),'| opp bye',cse(b[b.oppr=='bye13+']),'| both normal',cse(b[(b.own=='normal6-9')&(b.oppr=='normal6-9')]))
s=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
for yr in sorted(set(s)):
    m=s==yr; print(' season',yr,'own bye',cse(a[m&(a.own=='bye13+')]),'| opp bye',cse(a[m&(a.oppr=='bye13+')]),'| both normal',cse(n[np.where(n.date.dt.month>=8,n.date.dt.year,n.date.dt.year-1)==yr]))
