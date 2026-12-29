#!/usr/bin/env python3
"""Round 018: paper tickets, NO on high alternate lines (A) vs mixed with NHL assists NO (M1, M2), 10-50x. See PREREG.md.
(Rewritten with numpy arrays after a pandas-loop version proved too slow; same rules and seed.)"""
import numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent
d=pd.read_csv(H.parent/'round_017'/'rows_exposed.csv')
d['k']=pd.to_numeric(d.k,errors='coerce')
d=d[(d.no_ask>=.80)&(d.no_ask<=.97)&(d.age_h<=3)].copy()
d['player']=d.ticker.str.rsplit('-',n=1).str[0]
d['dist']=(d.no_ask-.88).abs()
d=d.sort_values(['dist','k'],ascending=[True,False]).drop_duplicates(['series','player'])
d['A']=((d.series=='KXNBAPTS')&(d.k>=20))|((d.series=='KXNBA3PT')&(d.k>=3))|((d.series=='KXNHLPTS')&(d.k>=2))
d['S']=d.series=='KXNHLAST'
rng=np.random.default_rng(18); NT=200
def build(ask,y,s_ask=None,s_y=None):
    prod=1.0; hit=1; n=0; ns=0
    order=rng.permutation(len(ask)); ptr=0
    if s_ask is not None: so=rng.permutation(len(s_ask)); sp=0
    while True:
        use_s=False
        if s_ask is not None and sp<len(s_ask) and (ns < 0.25*(n+1) or ptr>=len(order)): use_s=True
        if use_s: a=s_ask[so[sp]]; yy=s_y[so[sp]]; sp+=1; ns+=1
        else:
            if ptr>=len(order): return None
            a=ask[order[ptr]]; yy=y[order[ptr]]; ptr+=1
        n+=1; prod*=a; hit*=int(yy); mult=1/prod
        if mult>=10:
            return None if mult>50 else (hit,prod,n,ns)
rows=[]; pools=[]
for date,g in d.groupby('date'):
    A=g[g.A]; S=g[g.S]
    if len(A)<40: continue
    pools.append((date,len(A),len(S)))
    U=pd.concat([A,S])
    for name in ['A','M1','M2','X']:
        made=tries=0
        while made<NT and tries<NT*20:
            tries+=1
            if name=='A': t=build(A.no_ask.values,A.y.values)
            elif name=='M1': t=build(U.no_ask.values,U.y.values)
            elif name=='M2': t=build(A.no_ask.values,A.y.values,S.no_ask.values,S.y.values) if len(S) else None
            else: t=build(g.no_ask.values,g.y.values)
            if t is None: continue
            made+=1
            ast = t[3] if name=='M2' else (np.nan)
            rows.append(dict(date=date,build=name,hit=t[0],imp=t[1],legs=t[2],n_ast=ast,tries=tries))
t=pd.DataFrame(rows); t.to_csv(H/'tickets.csv',index=False)
# M1 assists share: recompute not stored; estimate from pool share
L=[f'eligible legs (one rung per player, .80-.97, fresh): {len(d)}; A pool {int(d.A.sum())}, assists {int(d.S.sum())}; slates used {t.date.nunique()}']
L.append('| build | tickets | slates | legs/ticket | hit rate | mean implied | hit/implied | $1 P&L per ticket |')
L.append('|---|---|---|---|---|---|---|---|')
for b in ['A','M1','M2','X']:
    s=t[t.build==b]
    L.append(f'| {b} | {len(s)} | {s.date.nunique()} | {s.legs.mean():.1f} | {s.hit.mean():.4f} | {s.imp.mean():.4f} | {s.hit.mean()/s.imp.mean():.3f} | {(s.hit/s.imp-1).mean():+.3f} |')
m2=t[t.build=='M2']; L.append(f'M2 assists legs per ticket: mean {m2.n_ast.mean():.2f} of {m2.legs.mean():.2f}')
by={(b,dt):g for (b,dt),g in t.groupby(['build','date'])}
def agg(b,sd,col):
    return np.concatenate([by[(b,dd)][col].values for dd in sd if (b,dd) in by])
def boot(fn,B=4000):
    dates=t.date.unique(); v=[]
    for _ in range(B):
        sd=rng.choice(dates,len(dates)); v.append(fn(sd))
    v=np.array(v,float); v=v[~np.isnan(v)]; return np.percentile(v,2.5),np.percentile(v,97.5)
for b2,h in [('M1','H1'),('M2','H2')]:
    pt=t[t.build=='A'].hit.mean()-t[t.build==b2].hit.mean()
    lo,hi=boot(lambda sd: agg('A',sd,'hit').mean()-agg(b2,sd,'hit').mean())
    L.append(f'{h}: hit(A) - hit({b2}) = {pt*100:+.2f}pp [{lo*100:+.2f}, {hi*100:+.2f}] (slate-clustered)')
for b in ['A','M1','M2','X']:
    lo,hi=boot(lambda sd,b=b: agg(b,sd,'hit').mean()/agg(b,sd,'imp').mean())
    s=t[t.build==b]
    L.append(f'{b}: hit/implied {s.hit.mean()/s.imp.mean():.3f} [{lo:.3f}, {hi:.3f}]')
# per-slate hit rates
pv=t.pivot_table(index='date',columns='build',values='hit',aggfunc='mean').round(3)
L.append('\nper-slate hit rate:'); L.append(pv.to_string())
L.append('pool sizes by slate: '+ '; '.join(f'{a}: A {b} ast {c}' for a,b,c in pools))
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
