# Comparison log: G3@1000x - G2@500x paired $1 P&L by (date, draw), same method as round_034/run_r034.py, under each pricing variant
import numpy as np, pandas as pd
src=open('run_r035.py').read()
ns={'__file__':'run_r035.py'}; exec(src.split('# ---------- re-price')[0].replace("print(txt)",""),ns)
t=pd.read_csv('../round_031/tickets.csv')
exec(src.split('# ---------- re-price')[1].split("L.append('## Re-pricing")[0],ns)
NB=2000; out=[]
a_=t[t.arm=='G3@1000'].set_index(['date','draw']); n_=t[t.arm=='G2@500'].set_index(['date','draw'])
dts=np.array(sorted(t.date.unique())); I=np.random.default_rng(3436).integers(0,len(dts),(NB,len(dts)))
for kd in ['R032','R034','MECH','CENS']:
    pa=pd.Series(np.asarray(ns['price'](t[t.arm=='G3@1000'],kd)[0]),index=a_.index); pn=pd.Series(np.asarray(ns['price'](t[t.arm=='G2@500'],kd)[0]),index=n_.index)
    wa=pd.DataFrame({'pnl':a_.hit*pa-1}); wn=pd.DataFrame({'pnl':n_.hit*pn-1})
    for lab,how in [('both built','inner'),('per attempt','outer')]:
        w=wa.join(wn,lsuffix='_q',rsuffix='_n',how=how).fillna(0.0).reset_index(); w['dd']=w.pnl_q-w.pnl_n
        aa=w.groupby('date').dd.sum().reindex(dts).fillna(0).values; c=w.groupby('date').size().reindex(dts).fillna(0).values
        Sm=aa[I].sum(1)/np.maximum(c[I].sum(1),1)
        out.append(f'  {kd} [{lab}]: n {len(w)} diff {w.dd.mean():+.2f} [{np.percentile(Sm,2.5):+.2f}, {np.percentile(Sm,97.5):+.2f}]')
print('\n'.join(out))
