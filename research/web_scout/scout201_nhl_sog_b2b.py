# Scout 201: read-only. NHL SOG legs vs near-close price on a skater's 2nd night of a back-to-back (derived from the player's previous quoted game date = 1 day earlier).
import json, pandas as pd, numpy as np
from scipy.stats import nbinom
Q=pd.read_pickle('data/engine/quotes_nhl.pkl'); q=Q[Q.modal&(Q.market=='player_shots_on_goal')]
d=q.groupby(['gid','pid']).agg(season=('season','first'),date=('date','first'),commence=('commence','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
d['dt']=pd.to_datetime(d.commence,utc=True).dt.tz_convert('America/New_York').dt.normalize()
d=d.sort_values(['pid','dt']); d['gap']=d.groupby('pid').dt.diff().dt.days
d['grp']=np.select([d.gap==1,d.gap==2,d.gap>=3],['b2b','1off','2+off'],'unknown')
print(d.groupby(['season','grp']).size().unstack().to_string())
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']; r=P['nhl|PROP:player_shots_on_goal|0:10']['dispersion']
def sf(k,mu): return nbinom.sf(k-1,r,r/(r+mu))
k=np.floor(d.line.values)+1; lo=np.full(len(d),0.01); hi=np.full(len(d),20.0)
for _ in range(50):
    m=(lo+hi)/2; up=sf(k,m)<d.p.values; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
d['mu']=(lo+hi)/2
d['y_main']=(d.actual>d.line).astype(int)
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1)), G
print('== main line over: hit - p, and actual - mu (shots)')
for per,x in [('2023-24',d[d.season<=2024]),('2025-26',d[d.season>=2025])]:
    for g in ['b2b','1off','2+off']:
        z=x[x.grp==g]
        if len(z)<50: continue
        a=cl(z,z.y_main-z.p); b=cl(z,z.actual-z.mu)
        print(f'{per} {g:6s} n={len(z):5d} over gap={100*a[0]:+.2f}pp se={100*a[1]:.2f} | shots-mu={b[0]:+.3f} se={b[1]:.3f}')
rows=[]
for off in range(0,5):
    t=d.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=sf(t.thr.values,t.mu.values); rows.append(t)
L=pd.concat(rows); L=L[(L.pm>=0.80)&(L.pm<0.95)].sort_values('thr').groupby(['gid','pid']).tail(1); L['y']=(L.actual>=L.thr).astype(int)
print('== floors p in [0.80,0.95), one per player-game')
for per,x in [('2023-24',L[L.season<=2024]),('2025-26',L[L.season>=2025]),('all',L)]:
    for g in ['b2b','1off','2+off']:
        z=x[x.grp==g]
        if len(z)<50: continue
        a=cl(z,z.y-z.pm); print(f'{per} {g:6s} n={len(z):5d} p={z.pm.mean():.4f} hit={z.y.mean():.4f} gap={100*a[0]:+.2f}pp se={100*a[1]:.2f} games={a[2]}')
