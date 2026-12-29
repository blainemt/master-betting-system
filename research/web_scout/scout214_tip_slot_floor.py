# Scout 214: read-only. Are >=80% alt floors priced worse in day (matinee) or late-night tips? quotes_nba.pkl 2023-25, quotes_nhl.pkl 2023-26, near-close modal lines, saved kalshi_alt NB.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
def rfor(sport,m,line):
    if sport=='nhl': return P[f'nhl|PROP:{m}|0:10']['dispersion']
    b=int(min(line//10,3 if m=='player_points' else 1 if m in('player_assists','player_rebounds') else 0))*10
    k=f'nba|PROP:{m}|{b}:{b+10}'; return P[k]['dispersion'] if k in P else P[f'nba|PROP:{m}|0:10']['dispersion']
def sf(k,mu,r): return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(p),0.01); hi=np.full(len(p),80.0)
    for _ in range(60):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1)), G
key=['gid','pid','market']
for sport in ['nba','nhl']:
    Q=pd.read_pickle(f'data/engine/quotes_{sport}.pkl'); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)&Q.modal].copy()
    mod=Q.groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),commence=('commence','first')).reset_index()
    et=pd.to_datetime(mod.commence,utc=True).dt.tz_convert('America/New_York'); h=et.dt.hour+et.dt.minute/60
    mod['slot']=np.select([h<17,h<19.5,h<21.5],['day<5pm','early 5-7:30','mid 7:30-9:30'],'late 9:30+')
    mod['wkend']=et.dt.dayofweek>=5
    mod['r']=[rfor(sport,m,l) for m,l in zip(mod.market,mod.line)]; mod['mu']=solve(mod.line.values,mod.p.values,mod.r.values)
    rows=[]
    for o in range(0,15):
        t=mod.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
    L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
    seas=sorted(L.season.unique()); last=seas[-1]
    print(f'\n######## {sport.upper()} seasons {seas} floors {len(L)}; games by slot:', mod.groupby('slot').gid.nunique().to_dict())
    print('-- floors p 0.80-0.95 by ET tip slot; gap = hit - p (pp), game-clustered se, G games')
    for per,x in [('early',L[L.season<last]),(f'{last}',L[L.season==last]),('all',L)]:
        for s in ['day<5pm','early 5-7:30','mid 7:30-9:30','late 9:30+']:
            z=x[x.slot==s]
            if len(z)<80: continue
            a=cl(z,z.y-z.pm); print(f'  {per:6s} {s:14s} n={len(z):6d} G={a[2]:5d} p={z.pm.mean():.4f} hit={z.y.mean():.4f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    print('-- day games weekend vs weekday, all seasons')
    for wk in [True,False]:
        z=L[(L.slot=='day<5pm')&(L.wkend==wk)]
        if len(z)>=80: a=cl(z,z.y-z.pm); print(f'  weekend={wk} n={len(z)} G={a[2]} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    print('-- by market, all seasons, day vs rest')
    for mk in sorted(L.market.unique()):
        s=[]
        for nm,z in [('day',L[(L.market==mk)&(L.slot=='day<5pm')]),('rest',L[(L.market==mk)&(L.slot!='day<5pm')])]:
            if len(z)>=80: a=cl(z,z.y-z.pm); s.append(f'{nm} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
        print(' ',mk,' | '.join(s))
    mod['ym']=(mod.actual>mod.line).astype(int)
    print('-- main-line over gap by slot:', {s:f"n={len(z)} {100*cl(z,z.ym-z.p)[0]:+.2f} se {100*cl(z,z.ym-z.p)[1]:.2f}" for s,z in mod.groupby('slot')})
