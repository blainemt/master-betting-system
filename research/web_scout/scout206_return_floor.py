# Scout 206: read-only. NBA alt floors and main overs vs near-close price for players in their first games back from a 3+ game absence
# (player_features first_back / games_since_return / missed_before). NB dispersion from the saved kalshi_alt artifact.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
Q=pd.read_pickle('data/engine/quotes_nba.pkl'); q=Q[Q.modal]
d=q.groupby(['gid','pid','market']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),nb=('book','nunique')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
F=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','first_back','games_since_return','missed_before','starter','min','min_ewm10','dnp']]
F['gid']=F.gid.astype(str); F['pid']=F.pid.astype(str); d['gid']=d.gid.astype(str); d['pid']=d.pid.astype(str)
print('features first_back counts', F.first_back.value_counts(dropna=False).to_dict())
print('games_since_return describe', F.games_since_return.describe().round(2).to_dict())
d=d.merge(F,on=['gid','pid'],how='left'); print('joined',d.first_back.notna().mean().round(3),'of',len(d))
d=d[d.first_back.notna()&(d.dnp==0)]
gsr=d.games_since_return.fillna(99)
d['grp']=np.where(d.first_back==1,'G1',np.where(gsr.between(1,3)&(d.first_back!=1),'G2-4','normal'))
print(d.groupby(['market','grp']).size().unstack().to_string())
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
def rfor(m,line):
    b=int(min(line//10,3 if m=='player_points' else 1 if m in('player_assists','player_rebounds') else 0))*10
    k=f'nba|PROP:{m}|{b}:{b+10}'; return P[k]['dispersion'] if k in P else P[f'nba|PROP:{m}|0:10']['dispersion']
d['r']=[rfor(m,l) for m,l in zip(d.market,d.line)]
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
k=np.floor(d.line.values)+1; lo=np.full(len(d),0.01); hi=np.full(len(d),80.0)
for _ in range(60):
    m=(lo+hi)/2; up=sf(k,m,d.r.values)<d.p.values; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
d['mu']=(lo+hi)/2; d['y_main']=(d.actual>d.line).astype(int)
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1)), G
print('\n== main line over: hit - p (pp), minutes - min_ewm10')
for mk in ['player_points','player_rebounds','player_assists','player_threes']:
    for g in ['G1','G2-4','normal']:
        z=d[(d.market==mk)&(d.grp==g)]
        if len(z)<40: continue
        a=cl(z,z.y_main-z.p); print(f'{mk:16s} {g:6s} n={len(z):5d} over gap={100*a[0]:+.2f} se={100*a[1]:.2f} | min-ewm10={(z["min"]-z.min_ewm10).mean():+.2f} | line={z.line.mean():.1f}')
rows=[]
for off in range(0,15):
    t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(['gid','pid','market']).tail(1); L['y']=(L.actual>=L.thr).astype(int)
print('\n== alt floors p in [0.80,0.95), one per player-game-market')
for per,x in [('2023-24',L[L.season<=2024]),('2025',L[L.season>=2025]),('all',L)]:
    for mk in ['player_points','ALL']:
        for g in ['G1','G2-4','normal']:
            z=x[(x.grp==g)&((x.market==mk)|(mk=='ALL'))]
            if len(z)<40: continue
            a=cl(z,z.y-z.pm); print(f'{per:7s} {mk:13s} {g:6s} n={len(z):5d} p={z.pm.mean():.4f} hit={z.y.mean():.4f} gap={100*a[0]:+.2f}pp se={100*a[1]:.2f} games={a[2]}')
z=L[L.grp=='G1']; print('\nG1 by missed_before: ', z.assign(mb=pd.cut(z.missed_before,[2,5,10,200])).groupby('mb',observed=True).apply(lambda x: f"n={len(x)} gap={100*(x.y-x.pm).mean():+.2f}pp").to_dict())
z=L[(L.grp=='G1')&(L.market=='player_points')]; print('G1 points: starters vs not', z.groupby('starter').apply(lambda x: f"n={len(x)} gap={100*(x.y-x.pm).mean():+.2f}pp").to_dict())
