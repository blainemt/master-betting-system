# scout222: number of books quoting a player prop (attention/liquidity proxy) vs calibration; read-only, exploratory
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cfg=[('quotes_nhl','player_shots_on_goal',[1.5,2.5,3.5]),('quotes_nhl','player_points',[]),
     ('quotes_nfl','player_receptions',[1.5,2.5,3.5,4.5]),('quotes_nfl','player_reception_yds',[]),('quotes_nfl','player_rush_yds',[])]
for f,m,lines in cfg:
    q=pd.read_pickle(f'data/engine/{f}.pkl'); q=q[(q.modal)&(q.market==m)]
    d=q.groupby(['pid','gid','date','season'],as_index=False).agg(nb=('book','nunique'),line=('line','median'),actual=('actual','first'),y=('y','first'),p=('p_over_nv','mean'))
    P('==',f,m,'player-games',len(d),'books per row dist',d.nb.value_counts().sort_index().to_dict())
    d['nbg']=pd.cut(d.nb,[0,2,4,99],labels=['1-2','3-4','5+'])
    for s,ds in d.groupby('season'):
        P(' ',s,' | '.join(f'{g}: {(x.y-x.p).mean()*100:+.2f}pp (se {(x.y-x.p).std()/np.sqrt(max(len(x),1))*100:.2f}, n={len(x)})' for g,x in ds.groupby('nbg',observed=True)))
    P('  pooled',' | '.join(f'{g}: {(x.y-x.p).mean()*100:+.2f}pp (se {(x.y-x.p).std()/np.sqrt(len(x))*100:.2f}, n={len(x)}, mean p {x.p.mean()*100:.1f})' for g,x in d.groupby('nbg',observed=True)))
    for ln in lines:
        dl=d[d.line==ln]
        P(f'  1-step rung ({ln-1}) hit at main {ln}:',' | '.join(f'{g} {(x.actual>ln-1).mean()*100:.1f}% (n={len(x)}, main p {x.p.mean()*100:.1f})' for g,x in dl.groupby('nbg',observed=True)))
open('research/web_scout/scout222_book_count_props.out.txt','w').write('\n'.join(out)+'\n')
