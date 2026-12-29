# Scout 219: read-only. Model-free yardage floors: empirical survival of ratio actual/main-line, per market x line bucket, fit 2023-24, scored 2025.
# Compare with the parametric fits (#192 bucketed NB, #218 hurdle LN). Floors = rungs every 5 yds below main, p 0.80-0.95, one per player-game-market.
import pandas as pd, numpy as np
def cl(x,e):
    gg=x.assign(e=e).groupby('gid').agg(e=('e','sum'),n=('e','size')); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
    return gap, np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/max(G-1,1))
key=['gid','pid','market']
Q=pd.read_pickle('data/engine/quotes_nfl.pkl'); Q=Q[Q.actual.notna()&(Q.p_over_nv>0.02)&(Q.p_over_nv<0.98)&Q.modal].copy()
mod=Q.groupby(key).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
for mk in ['player_reception_yds','player_rush_yds']:
    y=mod[mod.market==mk].copy(); y['lb']=pd.qcut(y.line,4,labels=False,duplicates='drop'); y['z']=y.actual/y.line
    print('=====',mk,'n',len(y),'p sd',round(y.p.std(),3),'line quartile edges',np.round(np.quantile(y.line,[0,.25,.5,.75,1]),1))
    tr=y[y.season<=2024]; te=y[y.season==2025]
    # p-shift: within bucket, model S(t)=ECDF_z( t/line ) then logit shift so S at main = p (keeps market info)
    Z={b:np.sort(g.z.values) for b,g in tr.groupby('lb')}
    def S(b,r): z=Z[b]; return 1-np.searchsorted(z,r,side='left')/len(z)
    from scipy.special import logit, expit
    rows=[]
    for per,x in [('fit 2023-24 (in-sample)',tr),('holdout 2025',te)]:
        out=[]
        for o in range(1,20):
            t=x.copy(); t['thr']=np.floor(t.line)+1-5*o; t=t[t.thr>=1]
            if not len(t): continue
            s_thr=np.array([S(b,r) for b,r in zip(t.lb,(t.thr-1e-9)/t.line)]); s_main=np.array([S(b,r) for b,r in zip(t.lb,(np.floor(t.line)+1-1e-9)/t.line)])
            t['p_raw']=np.clip(s_thr,1e-4,1-1e-4); t['p_adj']=expit(logit(np.clip(s_thr,1e-4,1-1e-4))+logit(t.p)-logit(np.clip(s_main,1e-4,1-1e-4)))
            out.append(t)
        T=pd.concat(out)
        for col in ['p_raw','p_adj']:
            L=T[(T[col]>=0.80)&(T[col]<0.95)].sort_values('thr').groupby(key).tail(1).copy(); L['y']=(L.actual>=L.thr).astype(int)
            a=cl(L,L.y-L[col]); print(f'  {per:24s} {col}: n={len(L)} p={L[col].mean():.4f} hit={L.y.mean():.4f} gap={100*a[0]:+.2f} se={100*a[1]:.2f} thr {L.thr.mean():.1f} vs line {L.line.mean():.1f}')
            if per.startswith('holdout'):
                for b,z in L.groupby('lb'):
                    if len(z)>=40: a=cl(z,z.y-z[col]); print(f'      line q{b} n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
                for lo,hi in [(0.80,0.85),(0.85,0.90),(0.90,0.95)]:
                    z=L[(L[col]>=lo)&(L[col]<hi)]
                    if len(z)>=40: a=cl(z,z.y-z[col]); print(f'      p[{lo},{hi}) n={len(z)} gap={100*a[0]:+.2f} se={100*a[1]:.2f}')
