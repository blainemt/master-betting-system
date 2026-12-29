# Scout 215: read-only. Do a player's OTHER prop lines (threes, assists, rebounds) flag how overpriced his NBA points floors are?
# Idea: points from threes are lumpier, so 3-point-dependent scorers should miss low points floors more than the points NB says. quotes_nba.pkl 2023-25 near-close, saved kalshi_alt NB.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
def rfor(m,line):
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
Q=pd.read_pickle('data/engine/quotes_nba.pkl'); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)&Q.modal].copy()
mod=Q.groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
mod['r']=[rfor(m,l) for m,l in zip(mod.market,mod.line)]; mod['mu']=solve(mod.line.values,mod.p.values,mod.r.values)
W=mod.pivot_table(index=['gid','pid'],columns='market',values='mu').rename(columns=lambda c:c.replace('player_','mu_')).reset_index()
rows=[]
for o in range(0,15):
    t=mod.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
L=L.merge(W,on=['gid','pid'],how='left')
L['lb']=pd.cut(L.line,[0,12,18,24,60],labels=['<12','12-18','18-24','24+'])
def report(df,feat,label):
    d=df[df[feat].notna()].copy()
    d['t']=d.groupby(['season','lb'],observed=True)[feat].transform(lambda s: pd.qcut(s.rank(method='first'),3,labels=['T1low','T2','T3high']))
    print(f'\n== {label}: floors p 0.80-0.95, terciles of {feat} within season x main-line bucket; gap = hit - p (pp), game-clustered se')
    for per,x in [('2023-24',d[d.season<=2024]),('2025',d[d.season==2025]),('all',d)]:
        s=[]
        for t in ['T1low','T2','T3high']:
            z=x[x.t==t]; a=cl(z,z.y-z.pm); s.append(f'{t} n={len(z)} {feat}={z[feat].mean():.3f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
        print(f'  {per:7s}',' | '.join(s))
    print('  by main-line bucket, all seasons (T1 vs T3):')
    for b in ['<12','12-18','18-24','24+']:
        s=[]
        for t in ['T1low','T3high']:
            z=d[(d.lb==b)&(d.t==t)]
            if len(z)>=80: a=cl(z,z.y-z.pm); s.append(f'{t} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
        print(f'    {b:6s}',' | '.join(s))
pts=L[L.market=='player_points'].copy()
pts['three_share']=3*pts.mu_threes/pts.mu_points; pts['ast_ratio']=pts.mu_assists/pts.mu_points; pts['reb_ratio']=pts.mu_rebounds/pts.mu_points
print('points floors', len(pts), 'with threes line', pts.three_share.notna().sum())
report(pts,'three_share','POINTS floors vs 3PT dependence (3*mu_threes/mu_points)')
report(pts,'ast_ratio','POINTS floors vs playmaker ratio (mu_assists/mu_points)')
report(pts,'reb_ratio','POINTS floors vs big-man ratio (mu_rebounds/mu_points)')
reb=L[L.market=='player_rebounds'].copy(); reb['pts_ratio']=reb.mu_points/reb.mu_rebounds
report(reb,'pts_ratio','REBOUNDS floors vs scorer ratio (mu_points/mu_rebounds)')
