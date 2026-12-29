import pandas as pd, numpy as np
ds=[]
for m in ['sog','points']:
    d=pd.read_pickle(f'data/projection_cache/nhl_{m}_scored.pkl')[['gid','pid','player','date','team','rest','y','market_p']].dropna(subset=['y','market_p','rest'])
    d['mkt']=m; ds.append(d)
a=pd.concat(ds); a['date']=pd.to_datetime(a.date)
def cse(x):
    if len(x)<5: return f'n={len(x)}'
    r=x.y-x.market_p; g=x.assign(r=r).groupby('gid').r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((g**2).sum())/len(x):.4f}, n={len(x)}, games {x.gid.nunique()})"
print('rest counts (team-games)', a.drop_duplicates(['gid','team']).rest.value_counts().sort_index().head(20).to_dict())
a=a[a.rest<60]
b=pd.cut(a.rest,[0,1,2,3,5,59],labels=['1 (b2b)','2','3','4-5','6+'])
a['rb']=b
for mk in ['sog','points','all']:
    x=a if mk=='all' else a[a.mkt==mk]
    print(mk, ' | '.join(f"{k}: {cse(x[x.rb==k])}" for k in b.cat.categories))
lr=a[a.rest>=6]
print('rest 6+ by month', lr.date.dt.to_period('M').value_counts().sort_index().to_dict())
s=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
for yr in sorted(set(s)): print(' season',yr,'rest 4+',cse(a[(s==yr)&(a.rest>=4)]),'| rest 2',cse(a[(s==yr)&(a.rest==2)]))
