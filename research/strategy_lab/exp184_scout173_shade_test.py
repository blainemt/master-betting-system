# Exp 184 (exploratory, paper-only, read-only): scout-173 NHL prop over/under shade, fit 2023-25, score 2026-27 only.
import pandas as pd, numpy as np, sys, json
from scipy.optimize import brentq
rng=np.random.default_rng(184)
q=pd.read_pickle('/workspace/master-betting/data/engine/quotes_nhl.pkl')
q=q[q.line.notna()&q.over_dec.notna()&q.under_dec.notna()&((q.line%1)!=0)].copy()
def pw(a,b):
    try: k=brentq(lambda k:a**k+b**k-1,0.5,3); return a**k
    except: return np.nan
q['pp']=[pw(1/a,1/b) for a,b in zip(q.over_dec,q.under_dec)]
c=q.groupby(['market','pid','gid','line']).agg(p=('pp','mean'),y=('y','first'),season=('season','first'),date=('date','first')).reset_index().dropna(subset=['p'])
tr=c[c.season<=2025]; te=c[c.season==2026].copy()
print('train n',len(tr),'holdout n',len(te),'holdout dates',te.date.min(),te.date.max(),'games',te.gid.nunique())
gap_o=(tr.y-tr.p).mean(); print('FIT over gap (hit-p) 2023-25: %.2f pp'%(100*gap_o))
# fit under side high-p cap evidence on train
tu=tr[(1-tr.p)>=0.80]; print('train under p>=.80 n',len(tu),'mean p %.4f hit %.4f'%((1-tu.p).mean(),(1-tu.y).mean()))
# fixed rule from scout (not tuned): over -0.02, under +0.02 (i.e. p_over-0.02), under capped .90
def shade(p): 
    po=np.clip(p-0.02,0.01,0.99); pu=np.minimum(1-po,0.90); return po,pu
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return -(y*np.log(p)+(1-y)*np.log(1-p))
def boot(g,f,B=2000):
    ids=g.gid.unique(); grp={k:v for k,v in g.groupby('gid')}; out=[]
    for _ in range(B):
        s=pd.concat([grp[i] for i in rng.choice(ids,len(ids))]); out.append(f(s))
    return np.percentile(out,[5,95])
def res(d,label):
    po,pu=shade(d.p.values)
    # over-side log loss: raw vs shaded
    dd=d.assign(po=po,pu=pu)
    def f_over(s): return (ll(s.p,s.y)-ll(s.po,s.y)).mean()  # >0 shading better
    # under side: log loss on under outcomes with capped shaded under prob vs raw
    def f_under(s): return (ll(1-s.p,1-s.y)-ll(s.pu,1-s.y)).mean()
    o=f_over(dd); u=f_under(dd)
    print(f'{label}: n={len(dd)} over mean p {dd.p.mean():.4f} hit {dd.y.mean():.4f} gap {100*(dd.y.mean()-dd.p.mean()):+.2f}pp | over-side logloss gain (raw-shaded) {o:+.5f} 90%CI {boot(dd,f_over)} | under-side gain {u:+.5f} 90%CI {boot(dd,f_under)}')
res(te,'ALL 2026-27')
for m,g in te.groupby('market'): res(g,m)
hu=te[(1-te.p)>=0.80]
print('holdout under p>=.80: n',len(hu), 'mean p %.4f hit %.4f'%((1-hu.p).mean(),(1-hu.y).mean()) if len(hu) else '')
# same-rule check on 2025 (in-sample-ish, for context)
res(c[c.season==2025],'ctx 2025-26 (in fit window, not evidence)')
# Kalshi NHL prop asks vs outcomes (U1, Nov 6-Dec 1)
sys.path.insert(0,'.')
try:
    import leg_selection_grid as L
    D,_=L.load_u1(); D=D[(D.lg=='nhl')&(D.blk=='props')&D.binary&(D.day>='2026-11-06')]
    print('Kalshi NHL props U1 rows',len(D),'days',D.day.nunique(),'games',D.gm.nunique())
    for side in ['yes','no']:
        for lo,hi in [(0.5,.8),(.8,.9),(.9,.99)]:
            x=D[(D.side==side)&(D.a>=lo)&(D.a<hi)]
            if len(x): print(f' {side} ask[{lo},{hi}) n={len(x)} games={x.gm.nunique()} hit {x.y.mean():.4f} ask {x.a.mean():.4f} gap {100*(x.y.mean()-x.a.mean()):+.2f}pp')
except Exception as e: print('Kalshi part error',repr(e))
