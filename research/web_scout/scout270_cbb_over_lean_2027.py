# scout270: has the CBB over lean vs the close (#242: +0.5 to +1.1 pts in 2023-24..2025-26) disappeared in 2026-27 so far?
# Season-by-season total residual, cushion hit rates, and a by-week view. read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['t']=pd.to_datetime(g.start_utc,utc=True)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['total','home_spread']).sort_values('priority').drop_duplicates('game_id')
d=g.merge(cl[['game_id','total','home_spread']],on='game_id'); d['tr']=d.home_score+d.away_score-d.total
d['day']=(d.t-d.groupby('season').t.transform('min')).dt.days
P('season label = spring year; 2027 = 2026-27 season through', d[d.season==2027].t.max().date())
for s,x in d.groupby('season'):
    se=x.tr.std()/np.sqrt(len(x))
    P(f'  {s} all n={len(x):5d} resid {x.tr.mean():+5.2f} (se {se:.2f}) sd {x.tr.std():5.2f} | over-8 holds {100*(x.tr>-8).mean():5.1f} over-12 {100*(x.tr>-12).mean():5.1f} | under+8 {100*(x.tr<8).mean():5.1f} under+12 {100*(x.tr<12).mean():5.1f}')
    y=x[x.day<=39]
    P(f'  {s} first 40 days n={len(y):5d} resid {y.tr.mean():+5.2f} (se {y.tr.std()/np.sqrt(len(y)):.2f}) | over-8 {100*(y.tr>-8).mean():5.1f} over-12 {100*(y.tr>-12).mean():5.1f} | under+8 {100*(y.tr<8).mean():5.1f} under+12 {100*(y.tr<12).mean():5.1f}')
p=d[(d.season<=2026)&(d.day<=39)]; c=d[(d.season==2027)&(d.day<=39)]
diff=c.tr.mean()-p.tr.mean(); se=np.sqrt(c.tr.var()/len(c)+p.tr.var()/len(p))
P(f'first-40-days 2026-27 minus 2024-26 pooled: {diff:+.2f} (se {se:.2f}); pooled prior n={len(p)} resid {p.tr.mean():+.2f}')
# what a model centred at the prior-season mean (+0.73) with sd 16.5 would say vs actual this season
from math import erf, sqrt
N=lambda z:0.5*(1+erf(z/sqrt(2)))
for k in (8,12):
    P(f'  over-{k}: Normal(+0.73, 16.5) says {100*N((0.73+k)/16.5):.1f}%, Normal(0,16.5) says {100*N(k/16.5):.1f}%, 2026-27 actual {100*(d[d.season==2027].tr>-k).mean():.1f}%')
open('research/web_scout/scout270_cbb_over_lean_2027.out.txt','w').write('\n'.join(out)+'\n')
