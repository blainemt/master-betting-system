# Scout 212: read-only. Does the bookmaker hold (overround) on a player's modal prop line predict how overpriced its >=80% alt floors are?
# High hold = book less sure / less liquid market. Data: data/engine/quotes_nba.pkl, quotes_nhl.pkl (near-close). Floors from saved kalshi_alt NB r.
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
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
key=['gid','pid','market']
for sport in ['nba','nhl']:
    Q=pd.read_pickle(f'data/engine/quotes_{sport}.pkl'); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)].copy()
    Q['hold']=1/Q.over_dec+1/Q.under_dec-1
    M=Q[Q.modal]
    print(f'\n######## {sport.upper()} modal rows {len(M)}; hold median by book:', M.groupby('book').hold.median().round(4).to_dict())
    # book-adjusted hold: row hold minus that book's median hold in that market-season (removes book mix)
    M=M.assign(hadj=M.hold-M.groupby(['book','market','season']).hold.transform('median'))
    mod=M.groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),hold=('hold','mean'),hadj=('hadj','mean'),nb=('book','nunique')).reset_index()
    mod['r']=[rfor(sport,m,l) for m,l in zip(mod.market,mod.line)]; mod['mu']=solve(mod.line.values,mod.p.values,mod.r.values)
    mod['hq']=mod.groupby(['market','season']).hadj.transform(lambda s: pd.qcut(s.rank(method='first'),4,labels=['q1low','q2','q3','q4high']))
    rows=[]
    for o in range(0,15):
        t=mod.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
    L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
    seas=sorted(L.season.unique()); last=seas[-1]
    print('seasons',seas,'floors',len(L))
    print('-- floors p 0.80-0.95 by book-adjusted hold quartile (within market-season); gap = hit - p (pp), game-clustered se')
    for per,x in [('early',L[L.season<last]),(f'{last}',L[L.season==last]),('all',L)]:
        for q in ['q1low','q2','q3','q4high']:
            z=x[x.hq==q]
            if len(z)<80: continue
            a=cl(z,z.y-z.pm); print(f'  {per:6s} {q:6s} n={len(z):6d} hadj={100*z.hadj.mean():+.2f}pp p={z.pm.mean():.4f} hit={z.y.mean():.4f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
    print('-- by market, all seasons (q1low vs q4high)')
    for mk in sorted(L.market.unique()):
        s=[]
        for q in ['q1low','q4high']:
            z=L[(L.market==mk)&(L.hq==q)]
            if len(z)>=80: a=cl(z,z.y-z.pm); s.append(f'{q} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
        print(' ',mk,' | '.join(s))
    print('-- robustness by p bin, all seasons')
    for lo_,hi_ in [(0.80,0.85),(0.85,0.90),(0.90,0.95)]:
        s=[]
        for q in ['q1low','q4high']:
            z=L[(L.pm>=lo_)&(L.pm<hi_)&(L.hq==q)]
            if len(z)>=80: a=cl(z,z.y-z.pm); s.append(f'{q} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
        print(f'  [{lo_},{hi_})',' | '.join(s))
    mod['ym']=(mod.actual>mod.line).astype(int)
    print('-- main-line over gap by hold quartile:', {q:f"n={len(z)} {100*cl(z,z.ym-z.p)[0]:+.2f} se {100*cl(z,z.ym-z.p)[1]:.2f}" for q,z in mod.groupby('hq',observed=True)})
