# Scout 210: read-only. Are book prop floors (and main overs) less calibrated on big slates (books spread thin) or on certain weekdays?
import json, pandas as pd, numpy as np
from scipy.stats import nbinom, poisson
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
for sport in ['nba','nhl']:
    Q=pd.read_pickle(f'data/engine/quotes_{sport}.pkl'); q=Q[Q.modal&Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)]
    key=['gid','pid','market']
    d=q.groupby(key).agg(season=('season','first'),date=('date','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    ng=Q.groupby('date').gid.nunique().rename('ngames'); d=d.merge(ng,on='date')
    d['dow']=pd.to_datetime(d.date).dt.day_name().str[:3]
    def rfor(m,line):
        if sport=='nba':
            b=int(min(line//10,3 if m=='player_points' else 1 if m in('player_assists','player_rebounds') else 0))*10
            k=f'nba|PROP:{m}|{b}:{b+10}'; return P[k]['dispersion'] if k in P else P[f'nba|PROP:{m}|0:10']['dispersion']
        ks=[k for k in P if k.startswith(f'nhl|PROP:{m}|')]
        return P[ks[0]]['dispersion'] if ks else 1e6
    d['r']=[rfor(m,l) for m,l in zip(d.market,d.line)]
    k=np.floor(d.line.values)+1; lo=np.full(len(d),0.01); hi=np.full(len(d),80.0)
    for _ in range(60):
        m=(lo+hi)/2; up=sf(k,m,d.r.values)<d.p.values; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    d['mu']=(lo+hi)/2; d['ymain']=(d.actual>d.line).astype(int)
    rows=[]
    for o in range(0,15):
        t=d.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
    L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
    bins=[0,4,7,10,20] if sport=='nba' else [0,5,9,13,20]
    print(f'\n######## {sport.upper()}  markets={sorted(d.market.unique())}  player-game-markets={len(d)} floor legs={len(L)}')
    print('games per date distribution:', ng.describe().round(1).to_dict())
    for per,x,xm in [('early',L[L.season<=L.season.max()-1],d[d.season<=d.season.max()-1]),('latest season',L[L.season==L.season.max()],d[d.season==d.season.max()]),('all',L,d)]:
        print(f'-- {per}: floor gap (hit-p, pp) | main over gap, by games on date')
        for b,z in x.groupby(pd.cut(x.ngames,bins),observed=True):
            zm=xm[pd.cut(xm.ngames,bins)==b]; a=cl(z,z.y-z.pm); c=cl(zm,zm.ymain-zm.p)
            print(f'  ngames {str(b):9s} floors n={len(z):6d} gap={100*a[0]:+.2f} se={100*a[1]:.2f} | main n={len(zm):6d} over gap={100*c[0]:+.2f} se={100*c[1]:.2f}')
    print('-- all seasons by weekday (floors | main overs)')
    for dw,z in L.groupby('dow'):
        zm=d[d.dow==dw]; a=cl(z,z.y-z.pm); c=cl(zm,zm.ymain-zm.p)
        print(f'  {dw} floors n={len(z):6d} gap={100*a[0]:+.2f} se={100*a[1]:.2f} | main n={len(zm):6d} gap={100*c[0]:+.2f} se={100*c[1]:.2f}')

# Real NBA slate size: games per date from player_features.pkl (all games), since the quotes file covers only a sample of games per date.
print('\n######## NBA real slate size (games per date from nba_factors/player_features.pkl)')
F=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','date']].drop_duplicates(); F['date']=pd.to_datetime(F.date).dt.strftime('%Y-%m-%d')
ns=F.groupby('date').gid.nunique().rename('slate')
Q=pd.read_pickle('data/engine/quotes_nba.pkl'); q=Q[Q.modal&Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)]
key=['gid','pid','market']
d=q.groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
gd=F.assign(gid=F.gid.astype(str)).drop_duplicates('gid').set_index('gid').date
d['date']=d.gid.astype(str).map(gd); d=d[d.date.notna()].merge(ns,left_on='date',right_index=True)
print('joined',len(d),'slate describe',d.slate.describe().round(1).to_dict())
def rf(m,line):
    b=int(min(line//10,3 if m=='player_points' else 1 if m in('player_assists','player_rebounds') else 0))*10
    k=f'nba|PROP:{m}|{b}:{b+10}'; return P[k]['dispersion'] if k in P else P[f'nba|PROP:{m}|0:10']['dispersion']
d['r']=[rf(m,l) for m,l in zip(d.market,d.line)]
k=np.floor(d.line.values)+1; lo=np.full(len(d),0.01); hi=np.full(len(d),80.0)
for _ in range(60):
    m=(lo+hi)/2; up=sf(k,m,d.r.values)<d.p.values; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
d['mu']=(lo+hi)/2; d['ymain']=(d.actual>d.line).astype(int)
rows=[]
for o in range(0,15):
    t=d.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
for per,x,xm in [('2023-24',L[L.season<=2024],d[d.season<=2024]),('2025',L[L.season>=2025],d[d.season>=2025]),('all',L,d)]:
    print(f'-- {per}: by real slate size')
    for b,z in x.groupby(pd.cut(x.slate,[0,4,7,10,15]),observed=True):
        zm=xm[pd.cut(xm.slate,[0,4,7,10,15])==b]; a=cl(z,z.y-z.pm); c=cl(zm,zm.ymain-zm.p)
        print(f'  slate {str(b):8s} floors n={len(z):6d} gap={100*a[0]:+.2f} se={100*a[1]:.2f} | main n={len(zm):6d} over gap={100*c[0]:+.2f} se={100*c[1]:.2f}')
