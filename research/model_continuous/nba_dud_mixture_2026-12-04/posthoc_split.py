"""POST-HOC (not preregistered, descriptive): role gap split main<10 vs 10-15, void treatment (b). Re-imports score.py legs by exec of its leg builder is avoided: recomputes from results of score.py via the same functions."""
import runpy, numpy as np, pandas as pd, json, io, contextlib, os
buf=io.StringIO()
with contextlib.redirect_stdout(buf): ns=runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)),'score.py'))
U=ns['U']; rng=np.random.default_rng(20261203); B=2000; out={}
for nm,m in [('main<10',U.line<10),('main10-15',(U.line>=10)&(U.line<15))]:
    for a in ['plain','platt','mix']+(['live'] if nm=='main<10' else []):
        x=U[m&U.y_b.notna()&(U['p_'+a]>=.8)].copy(); x['e']=x.y_b-x['p_'+a]; g=x.groupby('gid').agg(e=('e','sum'),n=('e','size'))
        idx=rng.integers(len(g),size=(B,len(g))); v=g.e.values[idx].sum(1)/g.n.values[idx].sum(1)
        out[f'{nm}|{a}']=dict(n=int(len(x)),games=int(len(g)),gap=float(g.e.sum()/g.n.sum()),lo=float(np.percentile(v,2.5)),hi=float(np.percentile(v,97.5)))
        print(nm,a,{k:round(vv,4) if isinstance(vv,float) else vv for k,vv in out[f'{nm}|{a}'].items()})
json.dump(out,open('results_posthoc_split.json','w'),indent=1)
