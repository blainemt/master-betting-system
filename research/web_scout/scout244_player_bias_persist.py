# scout244: is NHL prop over-mispricing player-persistent? per-player mean (over hit - de-vigged p_over) in one season vs the next, near-close main lines (quotes_nba.pkl). read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
Q=pd.read_pickle('data/engine/quotes_nhl.pkl')
P('columns',list(Q.columns)[:40]); P('seasons',sorted(Q.season.unique().tolist()))
Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)&Q.modal].copy()
m=Q.groupby(['gid','pid','market']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
m=m[(m.actual!=m.line)]
m['e']=(m.actual>m.line).astype(float)-m.p
ss=sorted(m.season.unique())
for mk in sorted(m.market.unique().tolist())+['ALL']:
    x=m if mk=='ALL' else m[m.market==mk]
    for a,b in zip(ss,ss[1:]):
        ga=x[x.season==a].groupby('pid').e.agg(['mean','count']); gb=x[x.season==b].groupby('pid').e.agg(['mean','count'])
        j=ga.join(gb,lsuffix='_a',rsuffix='_b',how='inner'); j=j[(j.count_a>=10)&(j.count_b>=10)]
        if len(j)<30: continue
        r=np.corrcoef(j.mean_a,j.mean_b)[0,1]
        # reliability: expected sd of noise per player
        noise=np.sqrt((0.25/j.count_a).mean()); sig=j.mean_a.std()
        q=pd.qcut(j.mean_a,3,labels=['worst third','mid','best third'])
        nxt=j.groupby(q,observed=True).apply(lambda z:(z.mean_b*z.count_b).sum()/z.count_b.sum())
        P(f'{mk:16s} {a}->{b}: players={len(j)} corr {r:+.3f} | sd of season-a player means {sig:.3f} vs noise ~{noise:.3f} | next-season e by season-a tercile: '+', '.join(f'{k} {100*v:+.1f}pp' for k,v in nxt.items()))
open('research/web_scout/scout244_player_bias_persist.out.txt','w').write('\n'.join(out)+'\n')
