import pandas as pd, numpy as np
from scipy.optimize import brentq
FILES=['nba_points','nba_rebounds','nba_assists','nba_threes','nhl_sog','nhl_points','nfl_receiving_yards','nfl_receptions','nfl_rushing_yards']
def power(o,u):
    po,pu=1/o,1/u
    if po+pu<=1: return po/(po+pu)
    k=brentq(lambda k: po**k+pu**k-1,1,10); return po**k
def shin(o,u):
    po,pu=1/o,1/u; S=po+pu
    # Shin two-outcome closed form
    z=brentq(lambda z: sum(np.sqrt(z**2+4*(1-z)*p*p/S)-z for p in (po,pu))/(2*(1-z))-1,0,0.5) if S>1 else 0
    return (np.sqrt(z**2+4*(1-z)*po*po/S)-z)/(2*(1-z))
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return -(y*np.log(p)+(1-y)*np.log(1-p))
rows=[]
for f in FILES:
    d=pd.read_pickle(f'data/projection_cache/{f}_scored.pkl').dropna(subset=['over_decimal','under_decimal','y','market_p'])
    d=d[(d.over_decimal>1)&(d.under_decimal>1)]
    mult=(1/d.over_decimal)/((1/d.over_decimal)+(1/d.under_decimal))
    d['mult']=mult; d['pow']=[power(o,u) for o,u in zip(d.over_decimal,d.under_decimal)]
    d['add']=(1/d.over_decimal)-((1/d.over_decimal)+(1/d.under_decimal)-1)/2
    if f=='nba_points': print('market_p vs mult max abs diff',float((d.market_p-d.mult).abs().max()),'median',float((d.market_p-d.mult).abs().median()))
    d['file']=f; rows.append(d[['file','gid','y','market_p','mult','pow','add','over_decimal','under_decimal']])
a=pd.concat(rows)
# favourite side: side with p>=0.5 under multiplicative
a['fav_over']=a.mult>=0.5
for c in ['mult','pow','add','market_p']:
    a[c+'_fav']=np.where(a.fav_over,a[c],1-a[c])
a['y_fav']=np.where(a.fav_over,a.y,1-a.y)
def cse(x,col):
    r=x.y_fav-x[col]; g=x.assign(r=r).groupby(['file','gid']).r.sum(); return f"{r.mean():+.4f} (se {np.sqrt((g**2).sum())/len(x):.4f})"
bins=[0.5,0.55,0.6,0.65,0.7,0.8,1.0]
a['b']=pd.cut(a.mult_fav,bins,right=False)
print('favourite side hit minus p, by multiplicative fav p bucket (all 9 files)')
for b,x in a.groupby('b',observed=True):
    print(f' {b} n={len(x)} hit {x.y_fav.mean():.4f} | mult {cse(x,"mult_fav")} | power {cse(x,"pow_fav")} | additive {cse(x,"add_fav")} | mean shift pow-mult {(x.pow_fav-x.mult_fav).mean():+.4f}')
print('log loss (lower better), all rows:', {c: round(float(ll(a[c],a.y).mean()),5) for c in ['market_p','mult','pow','add']})
hi=a[a.mult_fav>=0.65]
print('log loss fav>=0.65 rows n=%d:'%len(hi), {c: round(float(ll(hi[c],hi.y).mean()),5) for c in ['mult','pow','add']})
for f,x in a.groupby('file'):
    h=x[x.mult_fav>=0.6]
    if len(h)>=100: print(' ',f,'fav>=0.60 n',len(h),'mult',cse(h,'mult_fav'),'power',cse(h,'pow_fav'),'| fav side is over share',round(h.fav_over.mean(),2))
# over-favoured vs under-favoured
for side,x in hi.groupby('fav_over'):
    print(' fav>=0.65, fav side is', 'OVER' if side else 'UNDER', 'n',len(x),'mult',cse(x,'mult_fav'),'power',cse(x,'pow_fav'))
