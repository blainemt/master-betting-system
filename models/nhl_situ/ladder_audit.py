"""Proper scores for frozen alt ladders, with conditional training-only NB audit."""
import json
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar, root
from scipy.stats import nbinom
from models.nhl_situ import analysis as A
from models.nhl_situ.bootstrap import sums_draws
from models.nhl_situ.round2 import OUT, metrics


def main():
    g=pd.read_pickle(OUT/'games_analysis.pkl')
    tr=g[(g.season==2023)&(g.date>='2023-12-01')].copy()
    tr['disp']=((tr.reg_h-tr.lam_sa_h)**2/tr.lam_sa_h+(tr.reg_a-tr.lam_sa_a)**2/tr.lam_sa_a)/2
    v=sums_draws(np.column_stack([np.ones(len(tr)),tr.disp]),tr.date,A.RNG,A.B)
    ci=np.percentile(v[:,1]/v[:,0],[2.5,97.5]);supported=bool(ci[0]>1)
    result=dict(dispersion_training=dict(n=len(tr),estimate=float(tr.disp.mean()),ci=ci.tolist(),supports_nb=supported),nb_fits={},models={})
    nb_rows=[]
    for S in sorted(g.season.unique()):
        if S<2024:continue
        train=g[(g.season<S)&(g.date>='2023-12-01')]
        y=np.r_[train.reg_h,train.reg_a];mu=np.r_[train.lam_sa_h,train.lam_sa_a]
        size=float(np.exp(minimize_scalar(lambda z:-nbinom.logpmf(y,np.exp(z),np.exp(z)/(np.exp(z)+mu)).mean(),bounds=(-2,12),method='bounded').x)) if supported else None
        result['nb_fits'][str(S)]=dict(n_train=len(y),size=size)
        for r in g[g.season==S].itertuples():
            if size is None or not np.isfinite([r.lam_h,r.lam_a]).all():continue
            k=np.arange(32)
            def joint(lh,la):return np.outer(nbinom.pmf(k,size,size/(size+lh)),nbinom.pmf(k,size,size/(size+la)))
            def f(z):
                L=A.ladder(joint(*np.exp(np.clip(z,-5,5))),r.q)
                # ESPN main totals are half-integers in the available paired cache.
                key=f'tot_over_{r.close_tot}'
                if key not in L:return [1.,1.]
                return [L['home_win']-r.close_p_ml,L[key]-r.close_p_over]
            sol=root(f,np.log([r.lam_h,r.lam_a]))
            if sol.success and np.max(np.abs(f(sol.x)))<1e-5:
                nb_rows.append(dict(gid=r.gid,**A.ladder(joint(*np.exp(sol.x)),r.q)))
    P={name:pd.DataFrame([A.ladder(A.joint(getattr(r,a),getattr(r,b)),r.q) if np.isfinite([getattr(r,a),getattr(r,b)]).all() else {} for r in g.itertuples()],index=g.index) for name,a,b in [('MA','lam_h','lam_a'),('SA','lam_sa_h','lam_sa_a')]}
    if nb_rows:P['MA-NB']=g[['gid']].merge(pd.DataFrame(nb_rows),on='gid',how='left').drop(columns='gid').set_axis(g.index)
    Y=pd.DataFrame([A.outcomes_ladder(r) for r in pd.DataFrame(dict(gf_h=g.gf_h_fin,ga_h=g.ga_h_fin)).itertuples()],index=g.index)
    for name,p in P.items():
        result['models'][name]={}
        for label,mask in [('selection2024',g.season==2024),('confirmation2025plus',g.season>=2025)]:
            ix=mask&p.notna().all(axis=1)&P['MA'].notna().all(axis=1)
            per={c:metrics(p.loc[ix,c],Y.loc[ix,c]) for c in p.columns}
            flatp=p.loc[ix].values.ravel();flaty=Y.loc[ix,p.columns].values.ravel()
            side=np.maximum(flatp,1-flatp);hit=np.where(flatp>=.5,flaty,1-flaty);hi=side>=.8
            result['models'][name][label]=dict(games=int(ix.sum()),thresholds=per,pooled=metrics(flatp,flaty),ge80=dict(n=int(hi.sum()),pred=float(side[hi].mean()),hit=float(hit[hi].mean())),note='Pooled thresholds are dependent and are descriptive, not independent bets.')
    (OUT/'ladder_scores.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    print('ladder audit complete; NB supported:',supported,flush=True)

if __name__=='__main__':main()
