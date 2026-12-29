import pandas as pd, numpy as np
M=['points','rebounds','assists','threes']
ds=[]
for m in M:
    d=pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','pid','date','team','home','y','market_p','line']].dropna(subset=['team','home','y','market_p'])
    d['mkt']=m; ds.append(d)
a=pd.concat(ds); a['date']=pd.to_datetime(a.date); a['team']=a.team.astype(str)
sch=a[['team','gid','date','home']].drop_duplicates(['team','gid']).sort_values(['team','date'])
rows=[]
for t,g in sch.groupby('team'):
    g=g.reset_index(drop=True); streak=0; prev=None
    for i,r in g.iterrows():
        gap=(r.date-prev).days if prev is not None else 99
        if r.home==0:
            streak = streak+1 if (gap<=4 and i>0 and g.loc[i-1,'home']==0) else (1 if (gap<=4 or i==0 or True) else np.nan)
            if gap>4 and i>0 and g.loc[i-1,'home']==0: streak=np.nan  # coverage gap mid-trip: unknown
        else:
            streak=0
        nxt=g.loc[i+1] if i+1<len(g) else None
        last_leg = (r.home==0 and nxt is not None and nxt.home==1 and (nxt.date-r.date).days<=4)
        rows.append((t,r.gid,streak,last_leg,gap))
        prev=r.date
s=pd.DataFrame(rows,columns=['team','gid','trip_idx','last_leg','gap'])
a=a.merge(s,on=['team','gid'],how='left')
def cse(x):
    r=x.y-x.market_p; g=x.assign(r=r).groupby('gid').r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((g**2).sum())/len(x):.4f}, n={len(x)}, games {x.gid.nunique()})"
print('rows',len(a),'teams',a.team.nunique(),'date',a.date.min().date(),a.date.max().date())
print('ALL', cse(a))
print('home', cse(a[a.home==1]))
for k in [1,2,3,4]:
    m=(a.trip_idx==k) if k<4 else (a.trip_idx>=4)
    print(f'away trip game {k}{"+" if k==4 else ""}', cse(a[m]))
print('away unknown idx', cse(a[(a.home==0)&a.trip_idx.isna()]))
print('away last leg before home', cse(a[a.last_leg==True]), '| other away', cse(a[(a.home==0)&(a.last_leg!=True)]))
for mk in M:
    b=a[a.mkt==mk]
    print(mk, 'home',cse(b[b.home==1]), '| away1',cse(b[b.trip_idx==1]), '| away3+',cse(b[b.trip_idx>=3]))
b=a[a.trip_idx>=3]
for yr,gb in b.groupby(np.where(b.date.dt.month>=8,b.date.dt.year,b.date.dt.year-1)):
    print(' away3+ season',yr, cse(gb))
for lo,hi in [(0.7,1.01),(0,0.3)]:
    hi_=a[(a.market_p>=lo)&(a.market_p<hi)]
    print(f' market_p in [{lo},{hi}) away3+',cse(hi_[hi_.trip_idx>=3]),'| home',cse(hi_[hi_.home==1]))
