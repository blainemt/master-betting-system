# Scout 216: read-only. Extends #215 (other prop lines as a floor-risk key) to NBA rebounds/assists/threes floors and to NHL SOG floors.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
def rfor(sport,m,line):
    if sport=='nhl':
        k=f'nhl|PROP:{m}|0:10'; return P[k]['dispersion'] if k in P else None
    b=int(min(line//10,3 if m=='player_points' else 1 if m in('player_assists','player_rebounds') else 0))*10
    k=f'nba|PROP:{m}|{b}:{b+10}'; return P[k]['dispersion'] if k in P else P[f'nba|PROP:{m}|0:10']['dispersion']
def sf(k,mu,r): return nbinom.sf(np.asarray(k)-1,r,r/(r+np.asarray(mu)))
def solve(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(p),0.001); hi=np.full(len(p),80.0)
    for _ in range(60):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
key=['gid','pid','market']
def build(sport):
    Q=pd.read_pickle(f'data/engine/quotes_{sport}.pkl'); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)&Q.modal].copy()
    mod=Q.groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    mod['r']=[rfor(sport,m,l) for m,l in zip(mod.market,mod.line)]
    if sport=='nhl': print('NHL r:', mod.groupby('market').r.first().to_dict())
    mod['r']=mod.r.fillna(1e4)  # Poisson-like where no NB r (NHL points)
    mod['mu']=solve(mod.line.values,mod.p.values,mod.r.values)
    W=mod.pivot_table(index=['gid','pid'],columns='market',values='mu').rename(columns=lambda c:c.replace('player_','mu_')).reset_index()
    rows=[]
    for o in range(0,15):
        t=mod.copy(); t['thr']=np.floor(t.line)+1-o; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
    L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
    return L.merge(W,on=['gid','pid'],how='left')
def report(d,feat,label,split):
    d=d[d[feat].notna()&np.isfinite(d[feat])].copy()
    d['lb']=pd.qcut(d.line.rank(method='first'),3,labels=['lineLo','lineMid','lineHi'])
    d['t']=d.groupby(['season','lb'],observed=True)[feat].transform(lambda s: pd.qcut(s.rank(method='first'),3,labels=['T1low','T2','T3high']))
    print(f'\n== {label} (n={len(d)}): terciles of {feat} within season x line tercile; gap = hit - p (pp)')
    for per,x in [('early',d[d.season<split]),('late',d[d.season>=split]),('all',d)]:
        s=[]
        for t in ['T1low','T2','T3high']:
            z=x[x.t==t]
            if len(z)>=60: a=cl(z,z.y-z.pm); s.append(f'{t} n={len(z)} {feat}={z[feat].mean():.3f} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
        print(f'  {per:5s}',' | '.join(s))
# NBA part skipped: data/engine/quotes_nba.pkl was offloaded to Drive by backup_bot at 17:55 PT Dec 8 (disk 98%).
if False:
  A=build('nba')
  for mk,lab in [('player_rebounds','NBA REB floors'),('player_assists','NBA AST floors'),('player_threes','NBA 3PM floors')]:
    x=A[A.market==mk].copy(); x['three_share']=3*x.mu_threes/x.mu_points; report(x,'three_share',lab+' vs three_share',2025)
  x=A[A.market=='player_threes'].copy(); report(x,'mu_points','NBA 3PM floors vs points mean',2025)
H=build('nhl')
x=H[H.market=='player_shots_on_goal'].copy(); x['pts_per_sog']=x.mu_points/x.mu_shots_on_goal
report(x,'pts_per_sog','NHL SOG floors vs points-per-shot (low = shooter/defenseman volume)',2025)
x=H[H.market=='player_shots_on_goal'].copy(); report(x,'mu_points','NHL SOG floors vs points mean (scoring role)',2025)
