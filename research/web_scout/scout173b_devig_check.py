import pandas as pd, numpy as np
from scipy.optimize import brentq
q=pd.read_pickle('/workspace/master-betting/data/engine/quotes_nhl.pkl')
q=q[q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
io,iu=1/q.over_dec,1/q.under_dec
q['vig']=io+iu-1
def pw(a,b):
    try: k=brentq(lambda k:a**k+b**k-1,0.5,3); return a**k
    except: return np.nan
q['p_pow']=[pw(a,b) for a,b in zip(io,iu)]
# additive
q['p_add']=io-(q.vig/2)
k=['market','pid','gid','line']
c=q.groupby(k).agg(p_mul=('p_over_nv','mean'),p_pow=('p_pow','mean'),p_add=('p_add','mean'),y=('y','first'),season=('season','first'),vig=('vig','mean'),books=('book',lambda s:','.join(sorted(set(s))))).reset_index()
def wil(k,n,z=1.96):
    p=k/n; den=1+z*z/n; ce=(p+z*z/(2*n))/den; h=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/den; return f"{ce-h:.3f}-{ce+h:.3f}"
u=c.copy(); 
for m in ['mul','pow','add']: u['u_'+m]=1-u['p_'+m]
u['yu']=1-u.y
print('mean vig at high-p under rows vs all:', round(u[u.u_mul>=0.7].vig.mean(),4), round(u.vig.mean(),4))
for m in ['mul','pow','add']:
    d=u[u['u_'+m]>=0.80]; n=len(d); k=d.yu.sum()
    print(f"under p_{m}>=0.80: n={n} mean_p={d['u_'+m].mean():.4f} hit={k/n:.4f} gap_pp={100*(k/n-d['u_'+m].mean()):.2f} ci={wil(k,n)}")
    d=u[u['u_'+m]>=0.70]; n=len(d); k=d.yu.sum()
    print(f"under p_{m}>=0.70: n={n} mean_p={d['u_'+m].mean():.4f} hit={k/n:.4f} gap_pp={100*(k/n-d['u_'+m].mean()):.2f} ci={wil(k,n)}")
print('books on under>=0.80 rows:', u[u.u_mul>=0.8].books.value_counts().head(6).to_dict())
# whole-range calibration of over side, by market, multiplicative
c['bin']=pd.cut(c.p_mul,[0,0.3,0.4,0.45,0.5,0.55,0.6,0.7,1])
t=c.groupby(['market','bin'],observed=True).agg(n=('y','size'),p=('p_mul','mean'),hit=('y','mean'))
t['gap_pp']=100*(t.hit-t.p); print(t.round(4).to_string())
# reduce: was 2026 distinct? shot props over/under at modal lines
print(c.groupby(['market','season']).apply(lambda g: pd.Series(dict(n=len(g),p=g.p_mul.mean(),hit=g.y.mean()))).round(4).to_string())
