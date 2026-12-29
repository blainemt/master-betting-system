"""Probability calibration fitted only on explicitly supplied earlier data."""
import numpy as np
from scipy.special import expit
from scipy.optimize import minimize
from sklearn.isotonic import IsotonicRegression


def beta_features(p):
    p=np.clip(np.asarray(p,float),1e-9,1-1e-9)
    return np.column_stack([np.log(p),-np.log1p(-p),np.ones(len(p))])


class BetaCalibration:
    """Kull beta map; nonnegative slopes preserve probability ordering."""
    def fit(self,p,y):
        x=beta_features(p); y=np.asarray(y)
        if not len(y): raise ValueError('empty calibration population')
        fit=minimize(lambda t:np.mean(np.logaddexp(0,x@t)-y*(x@t)),[1.,1.,0.],
                     jac=lambda t:x.T@(expit(x@t)-y)/len(y),
                     bounds=[(0,None),(0,None),(None,None)],method='L-BFGS-B')
        if not fit.success: raise RuntimeError(fit.message)
        self.coef_=fit.x
        return self
    def predict(self,p): return expit(beta_features(p)@self.coef_)


def fit_apply(earlier_p, earlier_y, later_p, method='beta'):
    model=BetaCalibration() if method=='beta' else IsotonicRegression(out_of_bounds='clip') if method=='isotonic' else None
    if model is None: raise ValueError(method)
    model.fit(earlier_p,earlier_y)
    return model.predict(later_p), model


def reliability_table(y,p,bins=10):
    y=np.asarray(y); p=np.asarray(p); out=[]
    for k in range(bins):
        ix=(p>=k/bins)&(p<((k+1)/bins) if k<bins-1 else p<=1)
        out.append(dict(lower=k/bins,upper=(k+1)/bins,n=int(ix.sum()),
                        predicted=float(p[ix].mean()) if ix.any() else None,
                        observed=float(y[ix].mean()) if ix.any() else None))
    return out
