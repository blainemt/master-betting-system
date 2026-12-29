# Scout 207: read-only. NBA alt floors and main overs vs near-close price by road-trip depth (trip_game_no),
# first home game after a long trip (home_after_trip_len), and visitors at altitude. NB dispersion from saved kalshi_alt artifact.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
Q=pd.read_pickle('data/engine/quotes_nba.pkl'); q=Q[Q.modal]
d=q.groupby(['gid','pid','market']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),nb=('book','nunique')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
F=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','home','trip_game_no','home_after_trip_len','altitude_visitor','altitude_game','b2b','starter','min','min_ewm10','dnp']]
F['gid']=F.gid.astype(str); F['pid']=F.pid.astype(str); d['gid']=d.gid.astype(str); d['pid']=d.pid.astype(str)
print('trip_game_no', F.trip_game_no.value_counts(dropna=False).sort_index().head(12).to_dict()); print('home_after_trip_len', F.home_after_trip_len.value_counts(dropna=False).sort_index().head(12).to_dict()); print('altitude_visitor', F.altitude_visitor.value_counts(dropna=False).to_dict())
d=d.merge(F,on=['gid','pid'],how='left'); print('joined',d.home.notna().mean().round(3),'of',len(d))
d=d[d.home.notna()&(d.dnp==0)]
tg=d.trip_game_no.fillna(0); ha=d.home_after_trip_len.fillna(0)
d['grp']=np.where(d.home==1, np.where(ha>=3,'home_after3+','home_other'), np.where(tg>=4,'road4+',np.where(tg>=2,'road2-3','road1')))
d['altv']=(d.altitude_visitor.fillna(0)==1)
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

G=['road1','road2-3','road4+','home_other','home_after3+']
print('\n== main line over: hit - p (pp), minutes - min_ewm10')
for mk in ['player_points','player_rebounds','player_assists','player_threes']:
    for g in G:
        z=d[(d.market==mk)&(d.grp==g)]
        if len(z)<40: continue
        a=cl(z,z.y_main-z.p); print(f'{mk:16s} {g:12s} n={len(z):5d} over gap={100*a[0]:+.2f} se={100*a[1]:.2f} | min-ewm10={(z["min"]-z.min_ewm10).mean():+.2f}')
rows=[]
for off in range(0,15):
    t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(['gid','pid','market']).tail(1); L['y']=(L.actual>=L.thr).astype(int)
print('\n== alt floors p in [0.80,0.95), one per player-game-market')
for per,x in [('2023-24',L[L.season<=2024]),('2025',L[L.season>=2025]),('all',L)]:
    for mk in ['player_points','ALL']:
        for g in G:
            z=x[(x.grp==g)&((x.market==mk)|(mk=='ALL'))]
            if len(z)<40: continue
            a=cl(z,z.y-z.pm); print(f'{per:7s} {mk:13s} {g:12s} n={len(z):5d} p={z.pm.mean():.4f} hit={z.y.mean():.4f} gap={100*a[0]:+.2f}pp se={100*a[1]:.2f} games={a[2]}')
print('\n== altitude visitors (all markets, floors)')
for per,x in [('2023-24',L[L.season<=2024]),('2025',L[L.season>=2025]),('all',L)]:
    for v in [True,False]:
        z=x[(x.home==0)&(x.altv==v)]
        if len(z)<40: continue
        a=cl(z,z.y-z.pm); print(f'{per:7s} road altv={v} n={len(z):5d} gap={100*a[0]:+.2f}pp se={100*a[1]:.2f} games={a[2]}')
print('\n== road4+ x b2b (all markets, floors)')
for b in [0,1]:
    for g in ['road1','road2-3','road4+']:
        z=L[(L.grp==g)&(L.b2b.fillna(0)==b)]
        if len(z)<40: continue
        a=cl(z,z.y-z.pm); print(f'b2b={b} {g:8s} n={len(z):5d} gap={100*a[0]:+.2f}pp se={100*a[1]:.2f}')

print('\n== home vs road pooled, by season (floors), and main overs pooled')
for per,x,dd in [('2023-24',L[L.season<=2024],d[d.season<=2024]),('2025',L[L.season>=2025],d[d.season>=2025])]:
    for mk in ['player_points','ALL']:
        for h in [1,0]:
            z=x[(x.home==h)&((x.market==mk)|(mk=='ALL'))]; a=cl(z,z.y-z.pm)
            w=dd[(dd.home==h)&((dd.market==mk)|(mk=='ALL'))]; b=cl(w,w.y_main-w.p)
            print(f'{per:7s} {mk:13s} home={h} floors n={len(z):5d} gap={100*a[0]:+.2f}pp se={100*a[1]:.2f} | main over n={len(w):5d} gap={100*b[0]:+.2f} se={100*b[1]:.2f}')
    for h in [1,0]:
        for b2 in [0,1]:
            z=x[(x.home==h)&(x.b2b.fillna(0)==b2)]; a=cl(z,z.y-z.pm)
            print(f'{per:7s} ALL floors home={h} b2b={b2} n={len(z):5d} gap={100*a[0]:+.2f}pp se={100*a[1]:.2f}')
