# scout-2026-12-16-369: NFL home-venue total residual persistence (read-only, data/raw/nfl_games.csv)
import csv, collections, numpy as np
R=[x for x in csv.DictReader(open('data/raw/nfl_games.csv')) if x['game_type']=='REG' and x['total_line'] and x['total'] and x['result']!='']
def d(x): return float(x['total'])-float(x['total_line'])
norm={'OAK':'LV','SD':'LAC','STL':'LA'}
tm=lambda t: norm.get(t,t)
def s(rows,lab):
    v=[d(x) for x in rows]; n=len(v); m=sum(v)/n; sd=(sum((a-m)**2 for a in v)/(n-1))**.5
    print(lab,'n',n,'mean',round(m,2),'se',round(sd/n**.5,2),'over%',round(sum(a>0 for a in v)/max(1,sum(a!=0 for a in v)),3))
for lo,hi in ((2016,2020),(2021,2025),(2026,2026)):
    for roof in ('closed','dome','outdoors'): s([x for x in R if lo<=int(x['season'])<=hi and x['roof']==roof],f'{roof} {lo}-{hi}')
    s([x for x in R if lo<=int(x['season'])<=hi and x['home_team']=='DAL'],f'DAL home {lo}-{hi}')
    s([x for x in R if lo<=int(x['season'])<=hi and x['away_team']=='DAL'],f'DAL away {lo}-{hi}')
    s([x for x in R if lo<=int(x['season'])<=hi and x['roof']=='closed' and x['home_team']!='DAL'],f'closed non-DAL {lo}-{hi}')
def means(lo,hi):
    g=collections.defaultdict(list)
    for x in R:
        if lo<=int(x['season'])<=hi: g[tm(x['home_team'])].append(d(x))
    return {k:np.mean(v) for k,v in g.items()}
for (a,b),(c,e) in [((2011,2015),(2016,2020)),((2016,2020),(2021,2025)),((2021,2025),(2026,2026))]:
    A=means(a,b);B=means(c,e);ks=sorted(set(A)&set(B))
    x=np.array([A[k] for k in ks]);y=np.array([B[k] for k in ks])
    print(f'{a}-{b} -> {c}-{e}: teams',len(ks),'corr',round(np.corrcoef(x,y)[0,1],3),'slope',round(np.polyfit(x,y,1)[0],3))
A=means(2021,2025); rk=sorted(A.items(),key=lambda t:-t[1]); print('top 2021-25',[(k,round(v,2)) for k,v in rk[:5]])
