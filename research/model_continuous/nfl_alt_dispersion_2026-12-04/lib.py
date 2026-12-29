import numpy as np, pandas as pd
from scipy.stats import nbinom, gamma as GM, norm
from scipy.optimize import minimize_scalar
EDGES=[0,30,45,60,80,1e9]
OFFS={'player_receptions':list(range(1,5)),'player_reception_yds':list(range(5,41,5)),'player_rush_yds':list(range(5,41,5))}
def sf_nb(k,mu,r): return nbinom.sf(np.asarray(k,float)-1,r,r/(r+np.asarray(mu,float)))
def pmf_nb(a,mu,r): return nbinom.pmf(np.asarray(a).astype(int),r,r/(r+mu))
def bucket(line): return np.clip(np.searchsorted(EDGES,np.asarray(line,float),side='right')-1,0,len(EDGES)-2)
def _bis(f,p,n,lo0,hi0):
    lo=np.full(n,lo0);hi=np.full(n,hi0)
    for _ in range(60):
        m=(lo+hi)/2; up=f(m)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def mu_nb(line,p,r):
    line=np.asarray(line,float);p=np.asarray(p,float);r=np.broadcast_to(np.asarray(r,float),line.shape)
    k=np.floor(line)+1
    m=_bis(lambda m: sf_nb(k,m,r),p,len(k),0.01,600.0)
    return np.where(np.abs(sf_nb(k,m,r)-p)<1e-3,m,np.nan)
def mu_gamma(line,p,a):
    line=np.asarray(line,float);p=np.asarray(p,float);a=np.broadcast_to(np.asarray(a,float),line.shape)
    x=np.floor(line)+.5
    m=_bis(lambda m: GM.sf(x,a,scale=m/a),p,len(x),0.01,600.0)
    return np.where(np.abs(GM.sf(x,a,scale=m/a)-p)<1e-3,m,np.nan)
def m_lognorm(line,p,s):
    x=np.floor(np.asarray(line,float))+.5
    return np.log(x)-np.asarray(s,float)*norm.ppf(1-np.asarray(p,float))
def sf_gamma(thr,mu,a): return GM.sf(np.asarray(thr,float)-.5,a,scale=np.asarray(mu,float)/a)
def sf_logn(thr,m,s): return norm.sf((np.log(np.asarray(thr,float)-.5)-m)/s)
def fit_nb_r(line,p,act,lo=0.2,hi=500):
    def nll(lr):
        r=np.exp(lr); mu=mu_nb(line,p,r); ok=~np.isnan(mu)
        return -nbinom.logpmf(act[ok].astype(int),r,r/(r+mu[ok])).mean()
    return float(np.exp(minimize_scalar(nll,bounds=(np.log(lo),np.log(hi)),method='bounded').x))
def fit_gamma_a(line,p,act):
    def nll(la):
        a=np.exp(la); mu=mu_gamma(line,p,a); ok=~np.isnan(mu); s=mu[ok]/a
        c=lambda x: GM.cdf(x,a,scale=s)
        pm=np.where(act[ok]<=0,c(.5),c(act[ok]+.5)-c(act[ok]-.5)); return -np.log(np.maximum(pm,1e-12)).mean()
    return float(np.exp(minimize_scalar(nll,bounds=(np.log(.2),np.log(500)),method='bounded').x))
def fit_logn_s(line,p,act):
    def nll(ls):
        s=np.exp(ls); m=m_lognorm(line,p,s)
        c=lambda x: norm.cdf((np.log(np.maximum(x,1e-9))-m)/s)
        pm=np.where(act<=0,c(.5),c(act+.5)-c(act-.5)); return -np.log(np.maximum(pm,1e-12)).mean()
    return float(np.exp(minimize_scalar(nll,bounds=(np.log(.05),np.log(10)),method='bounded').x))
def load_train():
    q=pd.read_pickle('data/engine/quotes_nfl.pkl'); q=q[q.modal]
    out={}
    for mk in OFFS:
        d=q[q.market==mk].groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
        out[mk]=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)&(d.actual>=0)].reset_index(drop=True)
    return out
def fit_all(d,mk,seasons):
    """fit all arms for a market on seasons in `seasons`"""
    tr=d[d.season.isin(seasons)]; L=tr.line.values;P=tr.p.values;A=tr.actual.values
    F={'n_train':len(tr)}
    F['nb_pool']=fit_nb_r(L,P,A)
    if mk!='player_receptions':
        b=bucket(L); F['n_bucket']={int(k):int((b==k).sum()) for k in range(len(EDGES)-1)}
        rb={};gb={};lb={}
        for k in range(len(EDGES)-1):
            m=b==k
            if m.sum()<150: continue
            rb[k]=fit_nb_r(L[m],P[m],A[m]); gb[k]=fit_gamma_a(L[m],P[m],A[m]); lb[k]=fit_logn_s(L[m],P[m],A[m])
        def fill(dct):
            out={};last=None
            for k in range(len(EDGES)-1):
                if k in dct: out[k]=dct[k]; last=dct[k]
                elif last is not None: out[k]=last
            for k in range(len(EDGES)-2,-1,-1):  # if lowest missing, borrow upward
                if k not in out and k+1 in out: out[k]=out[k+1]
            return out
        F['nb_bucket']=fill(rb);F['gamma_a']=fill(gb);F['logn_s']=fill(lb)
    return F
def price(te,mk,F,arm):
    """te: frame with line,p ; returns mu-like param array and function sf(thr)"""
    L=te.line.values;P=te.p.values
    if arm=='NB_POOL': r=np.full(len(te),F['nb_pool']); mu=mu_nb(L,P,r); return (lambda thr: sf_nb(thr,mu,r)),~np.isnan(mu)
    b=bucket(L)
    if arm=='NB_BUCK':
        r=np.array([F['nb_bucket'][k] for k in b]); mu=mu_nb(L,P,r); return (lambda thr: sf_nb(thr,mu,r)),~np.isnan(mu)
    if arm=='GAMMA':
        a=np.array([F['gamma_a'][k] for k in b]); mu=mu_gamma(L,P,a); return (lambda thr: sf_gamma(thr,mu,a)),~np.isnan(mu)
    if arm=='LOGN':
        s=np.array([F['logn_s'][k] for k in b]); m=m_lognorm(L,P,s); return (lambda thr: sf_logn(thr,m,s)),np.isfinite(m)
    raise ValueError(arm)
