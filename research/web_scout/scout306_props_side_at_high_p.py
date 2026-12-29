import pandas as pd, numpy as np
FILES=['nba_points','nba_rebounds','nba_assists','nba_threes','nhl_sog','nhl_points','nfl_receiving_yards','nfl_receptions','nfl_rushing_yards']
rows=[]
for f in FILES:
    d=pd.read_pickle(f'data/projection_cache/{f}_scored.pkl').dropna(subset=['over_decimal','under_decimal','y'])
    d=d[(d.over_decimal>1)&(d.under_decimal>1)].copy()
    d['p']=(1/d.over_decimal)/((1/d.over_decimal)+(1/d.under_decimal))
    d['file']=f; d['sport']=f.split('_')[0]; d['date']=pd.to_datetime(d.date)
    rows.append(d[['file','sport','gid','date','y','p','line']])
a=pd.concat(rows)
a['fav_over']=a.p>=0.5
a['pf']=np.where(a.fav_over,a.p,1-a.p); a['yf']=np.where(a.fav_over,a.y,1-a.y)
a['season']=np.where(a.date.dt.month>=8,a.date.dt.year,a.date.dt.year-1)
def cse(x):
    if len(x)<5: return f'n={len(x)}'
    r=x.yf-x.pf; g=x.assign(r=r).groupby(['file','gid']).r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((g**2).sum())/len(x):.4f}, n={len(x)})"
for lo,hi in [(0.65,0.70),(0.70,0.75),(0.75,0.80),(0.80,1.0)]:
    x=a[(a.pf>=lo)&(a.pf<hi)]
    print(f'[{lo},{hi}) fav UNDER {cse(x[~x.fav_over])} | fav OVER {cse(x[x.fav_over])}')
x=a[a.pf>=0.70]
for s,g in x.groupby('sport'):
    print(' >=0.70',s,'UNDER',cse(g[~g.fav_over]),'| OVER',cse(g[g.fav_over]))
for f,g in x.groupby('file'):
    print('   >=0.70',f,'UNDER',cse(g[~g.fav_over]),'| OVER',cse(g[g.fav_over]))
for yr,g in x.groupby('season'):
    print(' >=0.70 season',yr,'UNDER',cse(g[~g.fav_over]),'| OVER',cse(g[g.fav_over]))
# low lines: favoured unders on tiny lines (0.5) vs others
u=x[~x.fav_over]
print(' >=0.70 UNDER line<=1.5',cse(u[u.line<=1.5]),'| line>1.5',cse(u[u.line>1.5]))
o=x[x.fav_over]
print(' >=0.70 OVER line<=1.5',cse(o[o.line<=1.5]),'| line>1.5',cse(o[o.line>1.5]))
