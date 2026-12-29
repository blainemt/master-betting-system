"""MR-55 shared code: variant distributions (fit by count log-likelihood) and pmf matrices."""
import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.stats import nbinom, poisson
from scipy.special import expit

KMAX = {'points': 90, 'rebounds': 50, 'assists': 40, 'threes': 22}
LADDER = {'threes': [1,2,3,4,5,6], 'assists': [2,4,6,8,10,12], 'points': [5,10,15,20,25,30,35,40,45], 'rebounds': [2,4,6,8,10,12,14,16]}
EPS = 1e-12

def nb_logpmf(y, mu, alpha):
    mu = np.maximum(mu, .01)
    if alpha <= 1e-9: return poisson.logpmf(y, mu)
    r = 1/alpha
    return nbinom.logpmf(y, r, r/(r+mu))

def nb_pmf_matrix(mu, alpha, K):
    k = np.arange(K+1)[None, :]
    mu = np.maximum(mu, .01)[:, None]
    if alpha <= 1e-9: return poisson.pmf(k, mu)
    r = 1/alpha
    return nbinom.pmf(k, r, r/(r+mu))

def nbv_pmf_matrix(mu, b0, b1, K):
    mu = np.maximum(mu, .05)
    var = mu + np.exp(b0)*mu**b1
    r = mu**2/np.maximum(var-mu, 1e-9)
    k = np.arange(K+1)[None, :]
    return nbinom.pmf(k, r[:, None], (r/(r+mu))[:, None])

def nbv_logpmf(y, mu, b0, b1):
    mu = np.maximum(mu, .05)
    var = mu + np.exp(b0)*mu**b1
    r = mu**2/np.maximum(var-mu, 1e-9)
    return nbinom.logpmf(y, r, r/(r+mu))

def fit_nb2(y, mu):
    f = lambda la: -np.mean(nb_logpmf(y, mu, np.exp(la)))
    o = minimize_scalar(f, bounds=(-9, 2), method='bounded')
    a = float(np.exp(o.x))
    if -np.mean(poisson.logpmf(y, np.maximum(mu, .01))) <= o.fun: a = 0.
    return a

def fit_nbv(y, mu):
    f = lambda b: -np.mean(nbv_logpmf(y, mu, b[0], b[1]))
    o = minimize(f, [-2., 2.], bounds=[(-9, 4), (0, 3)], method='L-BFGS-B')
    return [float(o.x[0]), float(o.x[1])]

def fit_zi(y, p0y, p00, p01):
    """d0,d1 by MLE: pmf' = (1-d0-d1) pmf0 + d0 d_0 + d1 d_1."""
    is0 = (y == 0).astype(float); is1 = (y == 1).astype(float)
    def nll(t):
        d0, d1 = expit(t[0])*.5, expit(t[1])*.5
        return -np.mean(np.log(np.maximum((1-d0-d1)*p0y + d0*is0 + d1*is1, EPS)))
    o = minimize(nll, [-3., -3.], method='Nelder-Mead', options=dict(xatol=1e-4, fatol=1e-9, maxiter=400))
    return [float(expit(o.x[0])*.5), float(expit(o.x[1])*.5)]

def minfeat_matrix(mm10, ms10):
    cv = ms10/np.maximum(mm10, 1.)
    return np.column_stack([np.ones(len(mm10)), cv, np.log(np.maximum(mm10, 1.))])

def fit_zimin(y, p0y, X):
    is0 = (y == 0).astype(float)
    def nll(t):
        d0 = np.clip(expit(X@t), 1e-6, .6)
        return -np.mean(np.log(np.maximum((1-d0)*p0y + d0*is0, EPS)))
    o = minimize(nll, [-3., 0., 0.], method='BFGS')
    return [float(v) for v in o.x]

def hot_logpmf(y, mu, c, m, alpha):
    mu0 = mu/(1+c*(m-1))
    return np.log(np.maximum((1-c)*np.exp(nb_logpmf(y, mu0, alpha)) + c*np.exp(nb_logpmf(y, mu0*m, alpha)), EPS))

def hot_pmf_matrix(mu, c, m, alpha, K):
    mu0 = mu/(1+c*(m-1))
    return (1-c)*nb_pmf_matrix(mu0, alpha, K) + c*nb_pmf_matrix(mu0*m, alpha, K)

def fit_hot(y, mu, alpha2):
    best = None
    for m in (1.5, 2.0):
        for c in (.01, .02, .04, .07, .10, .15):
            for am in (.5, .75, 1.0):
                a = alpha2*am
                ll = np.mean(hot_logpmf(y, mu, c, m, a))
                if best is None or ll > best[0]: best = (ll, c, m, a)
    return dict(c=best[1], m=best[2], alpha=best[3], ll=float(best[0]))

def fit_all(stat, y, mu, p0y, p00, p01, mm10=None, ms10=None):
    """Fit every variant's parameters on the given rows (V0 pmf values at y,0,1 supplied)."""
    y = np.asarray(y, float)
    P = {}
    P['V2'] = dict(alpha=fit_nb2(y, mu))
    P['V3'] = dict(b=fit_nbv(y, mu))
    P['V4'] = dict(d=fit_zi(y, p0y, p00, p01))
    if mm10 is not None:
        P['V5'] = dict(t=fit_zimin(y, p0y, minfeat_matrix(mm10, ms10)))
    if stat in ('points', 'threes', 'assists'):
        P['V6'] = fit_hot(y, mu, P['V2']['alpha'])
    return P

def pmf_variants(stat, mu, pmf0, P, mm10=None, ms10=None):
    """Return dict variant -> pmf matrix [N, K+1] (K=KMAX[stat])."""
    K = KMAX[stat]
    out = {'V0': pmf0, 'V1': nb_pmf_matrix(mu, 0., K), 'V2': nb_pmf_matrix(mu, P['V2']['alpha'], K),
           'V3': nbv_pmf_matrix(mu, P['V3']['b'][0], P['V3']['b'][1], K)}
    d0, d1 = P['V4']['d']
    z = (1-d0-d1)*pmf0; z[:, 0] += d0; z[:, 1] += d1; out['V4'] = z
    if 'V5' in P and mm10 is not None:
        d = np.clip(expit(minfeat_matrix(mm10, ms10)@np.array(P['V5']['t'])), 1e-6, .6)[:, None]
        z = (1-d)*pmf0; z[:, 0] += d[:, 0]; out['V5'] = z
    if 'V6' in P:
        h = P['V6']; out['V6'] = hot_pmf_matrix(mu, h['c'], h['m'], h['alpha'], K)
    return out
