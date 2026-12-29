"""Library: surprise indices (as-of strictly earlier dates), 1-parameter offset-logit fit, game-clustered bootstrap, Holm."""
import numpy as np, pandas as pd, bisect, os
D=os.path.dirname(os.path.abspath(__file__)); DT=f'{D}/data'
R='/workspace/master-betting'
def lam(h): return 0.5**(1.0/h)
VARS_WM={'W_U':('W',None),'W_D5':('W',5),'W_D10':('W',10),'W_D20':('W',20),'M_U':('M',None),'M_D10':('M',10)}
VARS_T={'T_U':('T',None),'T_D5':('T',5),'T_D10':('T',10),'T_D20':('T',20)}
ALLV={**VARS_WM,**VARS_T}
def load_panel():
    P=pd.read_csv(f'{DT}/panel.csv.gz',dtype={'gid':str,'home_id':str,'away_id':str})
    return P.sort_values(['sbdate','gid']).reset_index(drop=True)
def team_series(P):
    """dict[(season,team)] -> dict(dates=[...], after={var: array of state after each game}, n_after). Seasons reset the index to 0."""
    out={}
    L=pd.concat([P.assign(team=P.home_id,side=1),P.assign(team=P.away_id,side=-1)])
    for (s,t),g in L.groupby(['season','team']):
        g=g.sort_values(['sbdate','gid']); n=len(g)
        pc=np.where(g.side==1,g.p_close,1-g.p_close)
        w=np.where(g.side==1,g.hs>g['as'],g['as']>g.hs).astype(float)
        sw=np.where(np.isnan(pc),0.0,w-np.nan_to_num(pc))
        im=np.where(g.side==1,-g.spread,g.spread); mg=np.where(g.side==1,g.hs-g['as'],g['as']-g.hs)
        sm=np.where(np.isnan(im),0.0,mg-np.nan_to_num(im))
        tv=g.total.values; st=np.where(np.isnan(tv),0.0,g.tot.values-np.nan_to_num(tv))
        after={}
        for v,(k,h) in ALLV.items():
            x={'W':sw,'M':sm,'T':st}[k]; Lm=1.0 if h is None else lam(h); S=0.0; a=np.zeros(n)
            for i in range(n): S=Lm*S+x[i]; a[i]=S
            after[v]=a
        out[(s,t)]=dict(dates=g.sbdate.tolist(),after=after)
    return out
def state_at(ts,season,team,date,var):
    r=ts.get((season,team))
    if r is None: return np.nan
    i=bisect.bisect_left(r['dates'],date)   # games with date strictly earlier
    return 0.0 if i==0 else float(r['after'][var][i-1])
def n_before(ts,season,team,date):
    r=ts.get((season,team)); return 0 if r is None else bisect.bisect_left(r['dates'],date)
def logit(p): p=np.clip(p,1e-6,1-1e-6); return np.log(p/(1-p))
def sig(z): return 1/(1+np.exp(-z))
def fit_offset(y,z,X,w=None,iters=50):
    """MLE of b in P(y=1)=sig(z+X b). X: n x k. returns b, se"""
    X=np.asarray(X,float).reshape(len(y),-1); b=np.zeros(X.shape[1]); w=np.ones(len(y)) if w is None else w
    for _ in range(iters):
        p=sig(z+X@b); g=X.T@(w*(y-p)); H=(X*(w*p*(1-p))[:,None]).T@X+1e-9*np.eye(len(b))
        step=np.linalg.solve(H,g); b=b+step
        if np.abs(step).max()<1e-10: break
    p=sig(z+X@b); H=(X*(w*p*(1-p))[:,None]).T@X+1e-9*np.eye(len(b))
    return b,np.sqrt(np.diag(np.linalg.inv(H)))
def ll(y,p): p=np.clip(p,1e-9,1-1e-9); return -(y*np.log(p)+(1-y)*np.log(1-p))
def br(y,p): return (y-p)**2
def boot_mean(gain,cl,B=2000,seed=20261203):
    """cluster bootstrap of ratio mean: gain per row, cl = cluster id per row. returns draws of mean gain"""
    rng=np.random.default_rng(seed); u,inv=np.unique(cl,return_inverse=True)
    sg=np.bincount(inv,weights=gain); sn=np.bincount(inv).astype(float); k=len(u)
    idx=rng.integers(0,k,size=(B,k))
    return sg[idx].sum(1)/sn[idx].sum(1)
def holm(pvals,alpha=0.05):
    names=list(pvals); order=sorted(names,key=lambda n:pvals[n]); m=len(order); adj={}; run=0.0
    for i,n in enumerate(order):
        run=max(run,min(1.0,(m-i)*pvals[n])); adj[n]=run
    return adj
