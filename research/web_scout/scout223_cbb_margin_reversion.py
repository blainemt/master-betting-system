# scout223: CBB score-margin mean reversion (Backhoff-Veraguas et al. arXiv 2612.13313 delayed halftime) and its pregame tail implication; read-only, exploratory
import pandas as pd, numpy as np
from math import erf, sqrt
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet'); P('phases',cl.phase.value_counts().to_dict())
cl=cl[cl.home_spread.notna()]
sp=cl.groupby('game_id',as_index=False).home_spread.median()
g=pd.read_parquet('data/cbb/games.parquet')
g=g[(g.final==True)&g.home_h1.notna()&g.away_h1.notna()&(g.periods==2)]
d=g.merge(sp,on='game_id')
d['m']=d.home_score-d.away_score; d['m1']=d.home_h1-d.away_h1; d['m2']=d.m-d.m1
d['exp']=-d.home_spread
P('games with close spread, halves, regulation only:',len(d),'seasons',d.season.value_counts().sort_index().to_dict())
# (1) H2 residual vs H1 residual: e1 = m1 - exp/2 ; e2 = m2 - exp/2
d['e1']=d.m1-d.exp/2; d['e2']=d.m2-d.exp/2
for s,x in d.groupby('season'):
    b=np.polyfit(x.e1,x.e2,1)[0]; P(f'  season {s}: slope of H2 resid on H1 resid {b:+.3f} (n={len(x)}); sd e1 {x.e1.std():.2f} sd e2 {x.e2.std():.2f} corr {np.corrcoef(x.e1,x.e2)[0,1]:+.3f}')
b=np.polyfit(d.e1,d.e2,1)[0]; P(f'  pooled slope {b:+.3f}; sd full resid {(d.m-d.exp).std():.2f} vs sqrt(2)*sd e1 {sqrt(2)*d.e1.std():.2f}')
# (2) full-game residual tails vs Normal with the same sd (regulation games only, so OT excluded)
r=(d.m-d.exp); sd=r.std()
Phi=lambda z:0.5*(1+erf(z/sqrt(2)))
P(f'  full resid mean {r.mean():+.2f} sd {sd:.2f} kurtosis(excess) {r.kurt():+.2f}')
# favorite-side alt legs: favorite margin >= spread_abs - k  ; resid_fav = fav margin - fav expected
d['fav_res']=np.where(d.exp>=0,r,-r); d['spabs']=d.exp.abs()
for k in [6,8,10,12,14]:
    emp=(d.fav_res> -k).mean(); nrm=Phi(k/sd); P(f'  fav wins by > |spread|-{k}: empirical {emp*100:.1f}% vs Normal(sd) {nrm*100:.1f}% (n={len(d)})')
for lo,hi in [(0,5),(5,10),(10,40)]:
    x=d[(d.spabs>=lo)&(d.spabs<hi)]; s2=x.fav_res.std()
    row=[f'k={k}: emp {(x.fav_res> -k).mean()*100:.1f} vs N(own sd {s2:.2f}) {Phi(k/s2)*100:.1f}' for k in [8,10,12]]
    P(f'  |spread| {lo}-{hi} n={len(x)} mean fav resid {x.fav_res.mean():+.2f}:',' | '.join(row))
open('research/web_scout/scout223_cbb_margin_reversion.out.txt','w').write('\n'.join(out)+'\n')
