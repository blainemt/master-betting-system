import pandas as pd, numpy as np
# scout #315: does #314's January over penalty show up in NHL and NFL props? Plus NBA January split by week (exploratory)
F={'nhl':['sog','points'],'nfl':['receiving_yards','receptions','rushing_yards'],'nba':['points','rebounds','assists','threes']}
a=pd.concat([pd.read_pickle(f'data/projection_cache/{sp}_{m}_scored.pkl')[['gid','date','y','market_p']].dropna().assign(sp=sp,mkt=m) for sp,ms in F.items() for m in ms])
a['date']=pd.to_datetime(a.date); a['r']=a.y-a.market_p; a['mo']=a.date.dt.month
a['season']=np.where(a.mo>=8,a.date.dt.year,a.date.dt.year-1)
def cse(x):
    if len(x)<100: return f'n={len(x)}'
    gg=x.groupby('gid').r.sum(); return f"{x.r.mean():+.4f} ({np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)}, g {x.gid.nunique()})"
for sp in ['nhl','nfl']:
    s=a[a.sp==sp]; print('==',sp,'by month (pooled)')
    for mo in [9,10,11,12,1,2,3,4]:
        x=s[s.mo==mo]
        if len(x): print('  mo',mo,cse(x),'| by season',' '.join(f"{yr}:{x[x.season==yr].r.mean():+.3f}" for yr in sorted(x.season.unique())))
n=a[a.sp=='nba']
print('== NBA by day of January (pooled) and late Dec')
for lab,m in [('Dec 1-24',(n.mo==12)&(n.date.dt.day<=24)),('Dec 25-31',(n.mo==12)&(n.date.dt.day>=25)),('Jan 1-10',(n.mo==1)&(n.date.dt.day<=10)),('Jan 11-20',(n.mo==1)&(n.date.dt.day.between(11,20))),('Jan 21-31',(n.mo==1)&(n.date.dt.day>=21)),('Feb 1-14',(n.mo==2)&(n.date.dt.day<=14))]:
    print('  ',lab,cse(n[m]))
