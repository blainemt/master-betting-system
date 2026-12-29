# scout225: CBB margin residual by game type (neutral / conference / non-conference home), favorite cushion legs; read-only, exploratory
import pandas as pd, numpy as np
from math import erf, sqrt
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
Phi=lambda z:0.5*(1+erf(z/sqrt(2)))
cl=pd.read_parquet('data/cbb/closing_lines.parquet'); cl=cl[cl.home_spread.notna()]
sp=cl.groupby('game_id',as_index=False).home_spread.median()
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
d=g.merge(sp,on='game_id')
d['m']=d.home_score-d.away_score; d['exp']=-d.home_spread; d['r']=d.m-d.exp
d['fav_res']=np.where(d.exp>=0,d.r,-d.r); d['fav_home']=d.exp>=0
d['conf']=(d.home_conference==d.away_conference)
d['type']=np.where(d.neutral,'neutral',np.where(d.conf,'conf-home','nonconf-home'))
sd=d.r.std(); P('games',len(d),'pooled resid sd',round(sd,2))
for t,x in d.groupby('type'):
    P(f'== {t} n={len(x)} home resid mean {x.r.mean():+.2f} (se {x.r.std()/np.sqrt(len(x)):.2f}) sd {x.r.std():.2f} fav resid mean {x.fav_res.mean():+.2f}')
    for s,xs in x.groupby('season'): P(f'     {s}: n={len(xs)} home resid {xs.r.mean():+.2f} fav resid {xs.fav_res.mean():+.2f} sd {xs.r.std():.2f}')
    for k in [10,12]:
        P(f'   fav wins by > |spread|-{k}: emp {(x.fav_res>-k).mean()*100:.1f}% vs N(pooled sd) {Phi(k/sd)*100:.1f}%; dog loses by < |spread|+{k} (dog cushion): {(x.fav_res<k).mean()*100:.1f}%')
    if t!='neutral':
        for fh,xf in x.groupby('fav_home'):
            P(f'   fav {"home" if fh else "road"} n={len(xf)} fav resid {xf.fav_res.mean():+.2f}; fav-10 cushion {(xf.fav_res>-10).mean()*100:.1f}%; dog+10 cushion {(xf.fav_res<10).mean()*100:.1f}%')
open('research/web_scout/scout225_cbb_gametype_cushions.out.txt','w').write('\n'.join(out)+'\n')

# 225b: dog cushion (dog loses by < |spread|+k) vs fav cushion by season and spread bucket, all game types
out2=[]
d['spabs']=d.exp.abs(); d=d[d.spabs>0]
for s,x in d.groupby('season'):
    out2.append(f'season {s} n={len(x)}: dog+10 {(x.fav_res<10).mean()*100:.1f}% fav-10 {(x.fav_res>-10).mean()*100:.1f}% (N {Phi(10/sd)*100:.1f}); dog+8 {(x.fav_res<8).mean()*100:.1f}% fav-8 {(x.fav_res>-8).mean()*100:.1f}% (N {Phi(8/sd)*100:.1f})')
for lo,hi in [(0.5,5),(5,10),(10,15),(15,60)]:
    x=d[(d.spabs>=lo)&(d.spabs<hi)]
    out2.append(f'|spread| {lo}-{hi} n={len(x)} fav resid {x.fav_res.mean():+.2f}: dog+10 {(x.fav_res<10).mean()*100:.1f}% fav-10 {(x.fav_res>-10).mean()*100:.1f}%; dog+8 {(x.fav_res<8).mean()*100:.1f}%')
print('\n'.join(out2)); open('research/web_scout/scout225_cbb_gametype_cushions.out.txt','a').write('\n# 225b\n'+'\n'.join(out2)+'\n')
