# scout250: historical check of #248 - are heavy CBB favorites' blowup-loss tails (fav wins by less than spread-c) thinner than Normal? book closes 2023-24+; read-only, exploratory
import pandas as pd, numpy as np
from math import erf, sqrt
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
Phi=lambda z:0.5*(1+erf(z/sqrt(2)))
cl=pd.read_parquet('data/cbb/closing_lines.parquet')
agg=cl.groupby('game_id',as_index=False).agg(home_spread=('home_spread','median'))
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(agg,on='game_id').dropna(subset=['home_spread'])
d['r']=(d.home_score-d.away_score)+d.home_spread
d['S']=d.home_spread.abs()
d['fav_res']=np.where(-d.home_spread>=0,d.r,-d.r)
d=d[d.S>0]
P('games',len(d),'seasons',sorted(d.season.unique().tolist()))
tr=d[d.season<=2025]; te=d[d.season>=2026]
for name,x in [('train <=2025',tr),('holdout 2026+',te)]:
    sd=x.fav_res.std() if name.startswith('train') else tr.fav_res.std()
    P(f'== {name} n={len(x)}; Normal sd used {sd:.2f} (train pooled)')
    for lo,hi in [(0,8),(8,15),(15,60)]:
        xs=x[(x.S>=lo)&(x.S<hi)]
        if len(xs)<100: continue
        line=[]
        for c in [14,18,22]:
            emp=(xs.fav_res>-c).mean(); nrm=Phi(c/sd); dog=(xs.fav_res<c).mean()
            line.append(f'c={c}: fav-side {emp*100:.1f}% vs N {nrm*100:.1f} ({(emp-nrm)*100:+.1f}) | dog-side {dog*100:.1f}% ({(dog-nrm)*100:+.1f})')
        P(f'  |S| [{lo},{hi}) n={len(xs)} sd {xs.fav_res.std():.2f} mean fav_res {xs.fav_res.mean():+.2f} skew {xs.fav_res.skew():+.2f}; '+'; '.join(line))
open('research/web_scout/scout250_cbb_fav_tail.out.txt','w').write('\n'.join(out)+'\n')
