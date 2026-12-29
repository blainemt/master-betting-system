import pandas as pd, numpy as np
# scout #311: daylight saving time transitions vs prop calibration (exploratory)
F={'nba':['points','rebounds','assists','threes'],'nhl':['sog','points'],'nfl':['receiving_yards','receptions','rushing_yards']}
ds=[]
for sp,ms in F.items():
    for m in ms:
        d=pd.read_pickle(f'data/projection_cache/{sp}_{m}_scored.pkl')[['gid','date','y','market_p','home']].dropna(subset=['y','market_p'])
        d['sp']=sp; d['mkt']=m; ds.append(d)
a=pd.concat(ds,ignore_index=True); a['date']=pd.to_datetime(a.date); a['r']=a.y-a.market_p
spring=pd.to_datetime(['2024-03-10','2025-03-09','2026-03-08']); fall=pd.to_datetime(['2023-11-05','2024-11-03','2025-11-02'])
def cse(x):
    if len(x)<30: return f'n={len(x)}'
    gg=x.groupby('gid').r.sum(); return f"{x.r.mean():+.4f} (se {np.sqrt((gg**2).sum())/len(x):.4f}, n={len(x)}, g {x.gid.nunique()})"
def near(dts,lo,hi):
    m=np.zeros(len(a),bool)
    for d in dts: dd=(a.date-d).dt.days; m|=(dd>=lo)&(dd<=hi)
    return m
for sp in F:
    s=a.sp==sp
    print('==',sp,'over-side hit minus no-vig p')
    print('  spring fwd day 0-2',cse(a[s&near(spring,0,2)]),'| day 3-6',cse(a[s&near(spring,3,6)]),'| control -21..-1 and 7..28',cse(a[s&(near(spring,-21,-1)|near(spring,7,28))]))
    print('  fall back day 0-2',cse(a[s&near(fall,0,2)]),'| day 3-6',cse(a[s&near(fall,3,6)]),'| control -21..-1 and 7..28',cse(a[s&(near(fall,-21,-1)|near(fall,7,28))]))
    for d in spring: print('    spring',d.date(),cse(a[s&near([d],0,2)]))
    for d in fall: print('    fall',d.date(),cse(a[s&near([d],0,2)]))
