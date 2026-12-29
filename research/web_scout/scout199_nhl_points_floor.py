# Scout 199: read-only. NHL points alt floor "1+ point" for players whose main line is 1.5 (only route to a >=80% NHL points leg).
# Artifact r for nhl points is ~9e5 (Poisson). Compare Poisson vs NB r fit by likelihood on 2023-24, scored 2025+2026. Game-clustered.
import json, pandas as pd, numpy as np
from scipy.stats import nbinom, poisson
from scipy.optimize import minimize_scalar
Q=pd.read_pickle('data/engine/quotes_nhl.pkl'); q=Q[Q.modal&(Q.market=='player_points')]
d=q.groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),nb=('book','nunique')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy()
print('rows by season x line'); print(d.groupby(['season','line']).size().unstack().to_string())
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu)) if r<1e5 else poisson.sf(k-1,mu)
def solve(line,p,r):
    k=np.floor(line)+1; lo=np.full(len(k),0.001); hi=np.full(len(k),10.0)
    for _ in range(50):
        m=(lo+hi)/2; up=sf(k,m,r)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def nll(lr,x):
    r=np.exp(lr); mu=solve(x.line.values,x.p.values,r)
    return -np.log(np.maximum(nbinom.pmf(x.actual.values.astype(int),r,r/(r+mu)),1e-12)).mean()
tr=d[d.season<=2024]
res=minimize_scalar(nll,bounds=(np.log(0.3),np.log(1e4)),args=(tr,),method='bounded'); rfit=float(np.exp(res.x))
print('NB r fit on 2023-24 all lines: %.3f  train NLL %.5f vs Poisson(r=1e4) %.5f'%(rfit,res.fun,nll(np.log(1e4),tr)))
tr15=tr[tr.line==1.5]
if len(tr15)>100:
    r15=minimize_scalar(nll,bounds=(np.log(0.3),np.log(1e4)),args=(tr15,),method='bounded'); print('NB r fit on 2023-24 line 1.5 only: %.3f (n=%d)'%(np.exp(r15.x),len(tr15)))
def cl(x,pcol):
    gg=x.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z[pcol]).sum(),n=len(z)))); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1)); return gap,se,G
for name,r in [('poisson',1e6),('nb_fit',rfit)]:
    for per,x in [('train 2023-24',d[d.season<=2024]),('test 2025-26',d[d.season>=2025]),('2025',d[d.season==2025]),('2026',d[d.season==2026])]:
        x=x[x.line==1.5].copy()
        if len(x)==0: continue
        x['mu']=solve(x.line.values,x.p.values,r); x['pm']=sf(np.ones(len(x)),x.mu.values,r); x['y']=(x.actual>=1).astype(int)
        h=x[x.pm>=0.80]; a=x
        g1=cl(a,'pm'); g2=cl(h,'pm') if len(h)>20 else (np.nan,np.nan,len(h))
        print(f'{name:8s} {per:14s} 1+pt floors (line 1.5): all n={len(a)} p={a.pm.mean():.4f} hit={a.y.mean():.4f} gap={g1[0]:+.4f} se={g1[1]:.4f} | p>=0.80 n={len(h)} p={h.pm.mean() if len(h) else np.nan:.4f} hit={h.y.mean() if len(h) else np.nan:.4f} gap={g2[0]:+.4f} se={g2[1]:.4f} games={g2[2]}')
# main 0.5 line overs with high price (direct legs, not alts) for context
for per,x in [('2023-24',d[d.season<=2024]),('2025-26',d[d.season>=2025])]:
    x=x[x.line==0.5].copy(); x['y']=(x.actual>=1).astype(int)
    for lo,hi in [(0.6,0.7),(0.7,0.8),(0.8,1)]:
        h=x[(x.p>=lo)&(x.p<hi)]
        if len(h)>20:
            g=cl(h,'p'); print(f'main 0.5 over {per} p[{lo},{hi}) n={len(h)} p={h.p.mean():.4f} hit={h.y.mean():.4f} gap={g[0]:+.4f} se={g[1]:.4f}')
