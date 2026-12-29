# scout224: CBB totals - half-to-half total residual dependence and alt-total cushion tails by total size; read-only, exploratory
import pandas as pd, numpy as np
from math import erf, sqrt
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
Phi=lambda z:0.5*(1+erf(z/sqrt(2)))
cl=pd.read_parquet('data/cbb/closing_lines.parquet'); cl=cl[cl.total.notna()]
tt=cl.groupby('game_id',as_index=False).total.median()
g=pd.read_parquet('data/cbb/games.parquet')
g=g[(g.final==True)&g.home_h1.notna()&g.away_h1.notna()]
d=g.merge(tt,on='game_id'); d['ot']=d.periods>2
d['TT']=d.home_score+d.away_score; d['T1']=d.home_h1+d.away_h1; d['T2']=d.TT-d.T1
P('games',len(d),'OT share',round(d.ot.mean(),4))
r=d[~d.ot]
r=r.assign(e1=r.T1-r.total*r.T1.sum()/r.TT.sum(), e2=r.T2-r.total*r.T2.sum()/r.TT.sum())
for s,x in r.groupby('season'):
    P(f'  {s}: 2H total resid on 1H total resid slope {np.polyfit(x.e1,x.e2,1)[0]:+.3f} corr {np.corrcoef(x.e1,x.e2)[0,1]:+.3f} n={len(x)}')
res=d.TT-d.total
P(f'  all games full total resid mean {res.mean():+.2f} sd {res.std():.2f} excess kurt {res.kurt():+.2f}; non-OT mean {(r.TT-r.total).mean():+.2f}')
sd=res.std()
for k in [10,12,15]:
    P(f'  over total-{k}: emp {(res>-k).mean()*100:.1f}% vs N {Phi(k/sd)*100:.1f}% | under total+{k}: emp {(res<k).mean()*100:.1f}% vs N {Phi(k/sd)*100:.1f}%')
d['tb']=pd.cut(d.total,[0,130,140,150,250],labels=['<130','130-140','140-150','150+'])
for b,x in d.groupby('tb',observed=True):
    rx=x.TT-x.total; s2=rx.std()
    P(f'  total {b} n={len(x)} mean {rx.mean():+.2f} sd {s2:.2f} OT {x.ot.mean()*100:.1f}%: '+' | '.join(f'over-{k} {(rx>-k).mean()*100:.1f} / under+{k} {(rx<k).mean()*100:.1f} vs N(pooled sd) {Phi(k/sd)*100:.1f}' for k in [12]))
    for s,xs in x.groupby('season'):
        rs=xs.TT-xs.total; P(f'      {s}: n={len(xs)} over-12 {(rs>-12).mean()*100:.1f} under+12 {(rs<12).mean()*100:.1f} sd {rs.std():.2f}')
open('research/web_scout/scout224_cbb_total_cushions.out.txt','w').write('\n'.join(out)+'\n')
