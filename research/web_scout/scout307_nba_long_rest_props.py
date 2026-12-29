import pandas as pd, numpy as np
M=['points','rebounds','assists','threes']
ds=[]
for m in M:
    d=pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','pid','date','team','rest','player_rest','missed_previous','y','market_p']].dropna(subset=['y','market_p','rest'])
    d['mkt']=m; ds.append(d)
a=pd.concat(ds); a['date']=pd.to_datetime(a.date)
def cse(x):
    if len(x)<5: return f'n={len(x)}'
    r=x.y-x.market_p; g=x.assign(r=r).groupby('gid').r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((g**2).sum())/len(x):.4f}, n={len(x)}, games {x.gid.nunique()})"
a=a[a.rest<60]  # drop season openers
b=pd.cut(a.rest,[0,1,2,3,5,59],labels=['1 (b2b)','2','3','4-5','6+ (break)'])
a['rb']=b
print('team rest buckets')
for k in b.cat.categories: print(' ',k,cse(a[a.rb==k]))
# All-Star break: first game after mid-Feb gap >=5 days
ab=a[(a.rest>=6)&(a.date.dt.month==2)]
print('Feb rest>=6 (All-Star break return)',cse(ab))
for mk in M: print('  ',mk,'rest 6+',cse(a[(a.mkt==mk)&(a.rb=='6+ (break)')]),'| rest 2',cse(a[(a.mkt==mk)&(a.rb=='2')]))
s=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
for yr in sorted(set(s)): print(' season',yr,'rest 4+',cse(a[(s==yr)&(a.rest>=4)]),'| rest 2',cse(a[(s==yr)&(a.rest==2)]))
print('rest 6+ months', a[a.rb=='6+ (break)'].date.dt.month.value_counts().to_dict())
for yr in sorted(set(s)): print(' season',yr,'Feb rest>=6',cse(a[(s==yr)&(a.rest>=6)&(a.date.dt.month==2)]))
