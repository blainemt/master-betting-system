# Scout 183: read-only. Kill test for #182 with REAL near-close main lines (data/engine/quotes_nba.pkl, player_points, modal line).
# Mimics models/lab/kalshi_alt.py NB branch: solve mu so NB_sf(main) = consensus no-vig p, one pooled r fit on train by likelihood of actual points.
import pandas as pd, numpy as np
from scipy.stats import nbinom
from scipy.optimize import brentq, minimize_scalar
q=pd.read_pickle('data/engine/quotes_nba.pkl')
q=q[(q.market=='player_points')&(q.modal)]
d=q.groupby(['gid','pid']).agg(season=('season','first'),date=('date','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean'),nb=('book','nunique')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)]
print('player-games',len(d),'seasons',d.season.value_counts().sort_index().to_dict())
def sf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))  # P(X>=k)
def solve_mu(line,p,r):
    k=int(np.floor(line))+1
    try: return brentq(lambda m: sf(k,m,r)-p,0.05,90)
    except ValueError: return np.nan
tr=d[d.season<=d.season.max()-1]; te=d[d.season==d.season.max()]
sub=tr.sample(min(6000,len(tr)),random_state=0)
def negll(r):
    mu=np.array([solve_mu(l,p,r) for l,p in zip(sub.line,sub.p)]); ok=~np.isnan(mu)
    return -np.mean(nbinom.logpmf(sub.actual.values[ok].astype(int),r,r/(r+mu[ok])))
r=minimize_scalar(negll,bounds=(1,150),method='bounded').x
print('pooled r fit on train seasons <=',d.season.max()-1,':',round(r,2),'| test season',d.season.max(),'n',len(te))
te=te.copy(); te['mu']=[solve_mu(l,p,r) for l,p in zip(te.line,te.p)]; te=te[te.mu.notna()]
# volatility: player's prior sd/mean of actual points in this file, same season, >=8 prior games
d2=d.sort_values('date'); g=d2.groupby(['pid','season']).actual
d2['cv']=g.transform(lambda s: s.shift(1).expanding().std())/g.transform(lambda s: s.shift(1).expanding().mean()); d2['k']=g.cumcount()
te=te.merge(d2[['gid','pid','cv','k']],on=['gid','pid'],how='left')
rows=[]
for off in [2,4,6,8,10]:
    t=te.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]
    t['pm']=sf(t.thr.values,t.mu.values,r); t['y']=(t.actual>=t.thr).astype(int)
    for lo,hi in [(0.80,0.85),(0.85,0.90),(0.90,0.95),(0.95,1.0)]:
        b=t[(t.pm>=lo)&(t.pm<hi)]
        if len(b)>=100: rows.append(dict(off=off,bucket=f'{lo:.2f}-{hi:.2f}',n=len(b),p=round(b.pm.mean(),4),hit=round(b.y.mean(),4),gap=round(b.y.mean()-b.pm.mean(),4),se=round(np.sqrt(b.pm.mean()*(1-b.pm.mean())/len(b)),4)))
    h=t[t.pm>=0.80]; c=h[h.k>=8].copy()
    if len(c)>300:
        c['cvq']=pd.qcut(c.cv.rank(method='first'),3,labels=['low','mid','high'])
        cv=c.groupby('cvq',observed=True).apply(lambda x: pd.Series(dict(n=len(x),gap=round(x.y.mean()-x.pm.mean(),4)))).to_dict('index')
    else: cv={}
    print(f'offset -{off}: legs p>=0.80 n={len(h)} hit={h.y.mean():.4f} p={h.pm.mean():.4f} gap={h.y.mean()-h.pm.mean():+.4f} | by CV tercile {cv}')
print(pd.DataFrame(rows).to_string(index=False))
