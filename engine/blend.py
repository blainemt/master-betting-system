"""Secondary-only trust fitting, followed by secondary-only beta calibration.

Gap bins extend the E1 cutpoints to [0,.03) so every forecast has a bin.
Gap is on the C1-selected side (C1 >= .5 means over). Empty fit bins use w=0.
No finite upper bound is imposed on the preregistered nonnegative weight.
"""
import numpy as np
from scipy.special import logit,expit
from scipy.optimize import minimize
from engine.calibrate import BetaCalibration

CUTS=np.array([.03,.06,.10,.20])


def gap_bucket(p,m):
    p=np.asarray(p); m=np.asarray(m)
    return np.searchsorted(CUTS,np.where(p>=.5,p-m,m-p),side='right')


def trust_probability(m,p,w):
    return expit(logit(np.clip(m,1e-9,1-1e-9))+np.asarray(w)*(logit(np.clip(p,1e-9,1-1e-9))-logit(np.clip(m,1e-9,1-1e-9))))


def fit_trust(d):
    weights={}
    for market,g in d.groupby('market'):
        bins=gap_bucket(g.C1,g.market_p)
        for k in range(5):
            a=g.loc[bins==k]
            if a.empty: weights[(market,k)]=0.; continue
            base=logit(np.clip(a.market_p.to_numpy(),1e-9,1-1e-9))
            delta=logit(np.clip(a.C1.to_numpy(),1e-9,1-1e-9))-base; y=a.y.to_numpy()
            fit=minimize(lambda w:np.mean(np.logaddexp(0,base+w[0]*delta)-y*(base+w[0]*delta)),[0.],
                         jac=lambda w:np.array([np.mean((expit(base+w[0]*delta)-y)*delta)]),bounds=[(0,None)],method='L-BFGS-B')
            if not fit.success: raise RuntimeError(fit.message)
            weights[(market,k)]=float(fit.x[0])
    return weights


def apply_trust(d,weights):
    w=[weights.get((m,int(k)),0.) for m,k in zip(d.market,gap_bucket(d.C1,d.market_p))]
    return trust_probability(d.market_p,d.C1,w)


def fit_apply_blocks(d):
    secondary=d.loc[d.block=='secondary']; primary=d.loc[d.block=='primary'].copy()
    if secondary.empty: raise ValueError('secondary block missing')
    if not primary.empty and max(secondary.date)>=min(primary.date): raise ValueError('blocks are not chronological')
    weights=fit_trust(secondary)
    cal=BetaCalibration().fit(apply_trust(secondary,weights),secondary.y)
    primary['blend']=cal.predict(apply_trust(primary,weights))
    return primary,dict(weights={f'{m}|{k}':v for (m,k),v in sorted(weights.items())}, beta=cal.coef_.tolist(),secondary_n=len(secondary))
