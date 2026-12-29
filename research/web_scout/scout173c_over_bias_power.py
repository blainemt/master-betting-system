import pandas as pd, numpy as np
from scipy.optimize import brentq
q=pd.read_pickle('/workspace/master-betting/data/engine/quotes_nhl.pkl')
q=q[q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
io,iu=1/q.over_dec,1/q.under_dec
def pw(a,b):
    try: k=brentq(lambda k:a**k+b**k-1,0.5,3); return a**k
    except: return np.nan
q['p_pow']=[pw(a,b) for a,b in zip(io,iu)]
c=q.groupby(['market','pid','gid','line']).agg(p=('p_pow','mean'),y=('y','first'),season=('season','first')).reset_index()
def se(g): return 100*np.sqrt((g.y.var())/len(g))
t=c.groupby(['market','season']).apply(lambda g: pd.Series(dict(n=len(g),p=round(g.p.mean(),4),hit=round(g.y.mean(),4),gap_pp=round(100*(g.y.mean()-g.p.mean()),2),se_pp=round(se(g),2))))
print('over side, power de-vig, by market x season'); print(t.to_string())
a=c.groupby('market').apply(lambda g: pd.Series(dict(n=len(g),gap_pp=round(100*(g.y.mean()-g.p.mean()),2),se_pp=round(se(g),2))))
print(a.to_string())
c['ys']=1-c.y; c['ps']=1-c.p
for lo in [0.80,0.85,0.90]:
    d=c[(c.ps>=lo)]
    print(f'under power p>={lo}: n={len(d)} mean_p={d.ps.mean():.4f} hit={d.ys.mean():.4f} by market', d.market.value_counts().to_dict())
