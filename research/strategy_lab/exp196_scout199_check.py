# Exp 196: scout-2026-12-04-199 chronological OOS + game-cluster bootstrap. READ-ONLY on data/engine/quotes_nhl.pkl. Paper only.
# Frozen rule (written before looking at 2026 separately): haircut h = -(gap) fit on 2023-24 for NHL player_points main 0.5 overs, p[0.6,0.7); score on 2025 and 2026 separately.
import pandas as pd, numpy as np, json
rng=np.random.default_rng(196)
Q=pd.read_pickle('data/engine/quotes_nhl.pkl'); q=Q[Q.modal&(Q.market=='player_points')]
d=q.groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)&(d.line==0.5)].copy(); d['y']=(d.actual>=1).astype(int)
def boot(x,B=2000):
    g=x.groupby('gid').apply(lambda z:pd.Series(dict(e=(z.y-z.p).sum(),n=len(z))));e=g.e.values;n=g.n.values;G=len(g)
    out=[];
    for _ in range(B):
        i=rng.integers(0,G,G); out.append(e[i].sum()/n[i].sum())
    return dict(n=int(n.sum()),games=G,gap_pp=round(100*e.sum()/n.sum(),2),ci=[round(100*np.percentile(out,2.5),2),round(100*np.percentile(out,97.5),2)])
res={}
for lo,hi in [(0.5,0.6),(0.6,0.7),(0.7,0.8),(0.8,1.0)]:
    for nm,s in [('train2023-24',d.season<=2024),('2025',d.season==2025),('2026',d.season==2026),('oos2025-26',d.season>=2025)]:
        x=d[s&(d.p>=lo)&(d.p<hi)]
        if len(x)>30: res[f'p[{lo},{hi}) {nm}']=boot(x)
for k,v in res.items(): print(k,v)
json.dump(res,default=float,fp=open('research/strategy_lab/exp196_scout199_results.json','w'),indent=1)
