# scout265: CBB total residual sd scales with the close total? Compare constant-sigma vs total-scaled sigma for total-ladder cushion events (train 2024-25, holdout 2026+). read-only, exploratory
import pandas as pd, numpy as np
from math import erf, sqrt
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
Phi=np.vectorize(lambda z:0.5*(1+erf(z/sqrt(2))))
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(cl[['game_id','total']],on='game_id'); d['tr']=d.home_score+d.away_score-d.total
tr=d[d.season<=2025].copy(); te=d[d.season>=2026].copy()
P('games train',len(tr),'holdout',len(te))
for name,x in (('train',tr),('holdout',te)):
    q=pd.qcut(x.total,5)
    P(f'== {name}: resid sd by close-total quintile:',{str(k):(len(v),round(v.tr.std(),2),round(v.tr.mean(),2)) for k,v in x.groupby(q,observed=True)})
mu=tr.tr.mean(); s0=tr.tr.std()
# fit sd = a + b*total by regressing |resid-mu|*sqrt(pi/2) on total
b,a=np.polyfit(tr.total,(tr.tr-mu).abs()*np.sqrt(np.pi/2),1)
P(f'fit: sd(total) = {a:.2f} + {b:.4f}*total (train); at 130 -> {a+b*130:.2f}, at 150 -> {a+b*150:.2f}, at 170 -> {a+b*170:.2f}; constant sd {s0:.2f}; train mean resid {mu:+.2f}')
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return -np.mean(y*np.log(p)+(1-y)*np.log(1-p))
for name,x in (('train',tr),('holdout',te)):
    sv=a+b*x.total.values
    for c in (8,10,12,15):
        for side,ev in (('under total+c',x.tr.values<c),('over total-c',x.tr.values>-c)):
            if side.startswith('under'): pc=Phi((c-mu)/s0); ps=Phi((c-mu)/sv)
            else: pc=1-Phi((-c-mu)/s0); ps=1-Phi((-c-mu)/sv)
            pc=np.full(len(x),pc); y=ev.astype(float)
            P(f'  {name:7s} {side.replace("c",str(c)):16s} hit {100*y.mean():5.1f}% | logloss const {ll(pc,y):.4f} scaled {ll(ps,y):.4f} diff {ll(ps,y)-ll(pc,y):+.4f}')
    # bucket check: low vs high total thirds, under+12
    lo=x.total<=x.total.quantile(1/3); hi=x.total>=x.total.quantile(2/3)
    for lbl,m in (('low-total third',lo),('high-total third',hi)):
        y=x[m]; svv=a+b*y.total.values
        P(f'  {name} {lbl}: under+12 hit {100*(y.tr<12).mean():5.1f}% const-model {100*Phi((12-mu)/s0):5.1f}% scaled-model {100*Phi((12-mu)/svv).mean():5.1f}% | over-12 hit {100*(y.tr>-12).mean():5.1f}% const {100*(1-Phi((-12-mu)/s0)):5.1f} scaled {100*(1-Phi((-12-mu)/svv)).mean():5.1f}')
open('research/web_scout/scout265_cbb_total_sigma.out.txt','w').write('\n'.join(out)+'\n')
