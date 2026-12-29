"""Coherent integer-outcome CDFs, fitted without any test outcomes."""
import numpy as np
from scipy.stats import nbinom, poisson
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
from models.sport_priors.core import fit_cdf, transform
from common import VERSION

COUNTS = {'player_shots_on_goal','player_points','player_goals','player_assists','player_receptions'}


def estimator(market):
    params = dict(max_iter=120, learning_rate=.05, max_leaf_nodes=12,
                  min_samples_leaf=100, l2_regularization=40., random_state=173,
                  early_stopping=False)
    if market=='player_anytime_td':
        return HistGradientBoostingClassifier(**params)
    return HistGradientBoostingRegressor(loss='poisson' if market in COUNTS else 'squared_error', **params)


def predict(model, x, market):
    x = matrix(x)
    if market=='player_anytime_td':
        return model.predict_proba(x)[:,1]
    mu = model.predict(x)
    return np.maximum(mu,.001) if market in COUNTS or market=='player_saves' else mu


def matrix(x):
    # Sport-inapplicable columns can be entirely missing. Some installed
    # sklearn bin mappers reject all-NaN columns; a fixed sentinel preserves
    # unknown-vs-zero semantics and uses no fitted/test-population statistic.
    return np.nan_to_num(np.array(x,dtype=float),nan=-9999.)


def fit_distribution(y, means, market, training_cutoff, exposure_cv=None):
    y, mu = np.asarray(y,float), np.asarray(means,float)
    kind = 'bernoulli' if market=='player_anytime_td' else 'count' if market in COUNTS else 'residual'
    alpha = float(np.clip(np.sum((y-mu)**2-y)/max(np.sum(mu**2),1),0,3)) if kind=='count' else None
    mixture=kind=='count' and exposure_cv is not None
    if mixture:
        cv=np.asarray(exposure_cv,float)
        # Var(rate * random exposure) is explicit. Subtract that contribution
        # before estimating residual NB dispersion, avoiding double counting.
        alpha=float(np.clip(np.sum((y-mu)**2-y-mu**2*cv**2)/max(np.sum(mu**2*(1+cv**2)),1),0,3))
    residuals = np.quantile((y-mu)/np.sqrt(np.abs(mu)+25), np.linspace(0,1,1001)).tolist() if kind=='residual' else None
    return dict(version=VERSION, market=market, kind=kind, alpha=alpha, residuals=residuals,
                calibration=[1.,0.], training_cutoff=training_cutoff,
                exposure_mixture=mixture,default_exposure_cv=float(np.median(exposure_cv)) if mixture else None)


def sf(mu, boundary, artifact, calibrated=True, exposure_cv=None):
    mu, boundary = np.broadcast_arrays(np.asarray(mu,float),np.asarray(boundary,float))
    if artifact['kind']=='bernoulli':
        p = np.where(boundary<0,1.,np.where(boundary>=1,0.,np.clip(mu,0,1)))
    elif artifact['kind']=='count':
        a = artifact['alpha']
        def survival(mean):
            return nbinom.sf(np.floor(boundary),1/a,(1/a)/(1/a+mean)) if a>1e-7 else poisson.sf(np.floor(boundary),mean)
        if artifact.get('exposure_mixture'):
            cv=np.asarray(artifact['default_exposure_cv'] if exposure_cv is None else exposure_cv)
            step=np.sqrt(2)*np.clip(cv,.02,.45)
            p=.25*survival(mu*(1-step))+.5*survival(mu)+.25*survival(mu*(1+step))
        else:p=survival(mu)
    else:
        q = np.asarray(artifact['residuals'])
        z = (boundary-mu)/np.sqrt(np.abs(mu)+25)
        p = 1-np.interp(z,q,(np.arange(len(q))+.5)/len(q),left=0,right=1)
    return transform(p,artifact['calibration']) if calibrated else p


def masses(mu, line, artifact, calibrated=True, exposure_cv=None):
    line = np.asarray(line,float)
    if artifact['kind'] in ('count','bernoulli'):
        over = sf(mu,np.floor(line),artifact,calibrated,exposure_cv)
        at_least = sf(mu,np.ceil(line)-1,artifact,calibrated,exposure_cv)
    else:
        over = sf(mu,np.floor(line)+.5,artifact,calibrated)
        at_least = sf(mu,np.ceil(line)-.5,artifact,calibrated)
    push = np.where(line==np.floor(line),np.maximum(at_least-over,0),0.)
    return over, 1-at_least, push


def calibrate(artifact, y, mu, lines, cutoff, exposure_cv=None):
    p, truth = [], []
    for line in lines:
        p.extend(masses(mu,line,artifact,False,exposure_cv)[0])
        truth.extend(np.asarray(y)>line)
    artifact['calibration'] = fit_cdf(p,truth)
    artifact['calibration_cutoff'] = cutoff
    return artifact
