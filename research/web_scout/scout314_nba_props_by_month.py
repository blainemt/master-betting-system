import pandas as pd, numpy as np
# scout #314: NBA main-line prop over-side bias by calendar month (does the market's over penalty deepen in January?) (exploratory)
a=pd.concat([pd.read_pickle(f'data/projection_cache/nba_{m}_scored.pkl')[['gid','date','y','market_p']].dropna().assign(mkt=m) for m in ['points','rebounds','assists','threes']])
a['date']=pd.to_datetime(a.date); a['r']=a.y-a.market_p; a['mo']=a.date.dt.month
a['season']=np.where(a.mo>=8,a.date.dt.year,a.date.dt.year-1)
def cse(x):
    if len(x)<100: return '-'
    gg=x.groupby('gid').r.sum(); return f"{x.r.mean():+.4f} ({np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)})"
for mk in ['points','rebounds','assists','threes','ALL']:
    s=a if mk=='ALL' else a[a.mkt==mk]
    print('==',mk)
    for mo in [10,11,12,1,2,3,4]:
        print('  mo',mo,' | '.join(f"{yr}: {cse(s[(s.mo==mo)&(s.season==yr)])}" for yr in [2023,2024,2025]))
ph=np.select([a.mo.isin([10,11,12]),a.mo==1],['Oct-Dec','Jan'],'Feb-Apr')
a['ph']=ph
print('== pooled by phase')
for mk in ['points','rebounds','assists','threes','ALL']:
    s=a if mk=='ALL' else a[a.mkt==mk]
    print('  ',mk,' | '.join(f"{p}: {cse(s[s.ph==p])}" for p in ['Oct-Dec','Jan','Feb-Apr']))
print('== Jan minus Oct-Dec by season (ALL)')
for yr in [2023,2024,2025]:
    s=a[a.season==yr]; print('  ',yr,'Jan',cse(s[s.ph=='Jan']),'| Oct-Dec',cse(s[s.ph=='Oct-Dec']),'| Feb-Apr',cse(s[s.ph=='Feb-Apr']))
