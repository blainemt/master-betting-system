"""Numerical primitives; no I/O or live model imports."""
import numpy as np
import pandas as pd
from scipy.stats import norm, nbinom
from scipy.special import expit
from scipy.optimize import minimize
from models.projection_v4.metrics import probability, loss

SEED = 20261021

def prob(mu, line, alpha=0., sigma=None):
    mu, line = np.broadcast_arrays(np.asarray(mu, float), np.asarray(line, float))
    if sigma is not None:
        sd = np.maximum(np.asarray(sigma, float), .001)
        logover = norm.logsf((np.floor(line)+.5-mu)/sd)
        logunder = norm.logcdf((np.ceil(line)-.5-mu)/sd)
        return np.clip(np.exp(logover-np.logaddexp(logover,logunder)), 1e-6, 1-1e-6)
    a = np.broadcast_to(np.asarray(alpha, float), mu.shape)
    # v4 accepts scalar dispersion. Reuse it for common alpha (including Poisson),
    # and vectorize its identical NB formula for heterogeneous DGB dispersion.
    if a.size and np.all(a == a.flat[0]):
        return probability(mu, line, float(a.flat[0]))
    m = np.maximum(mu, 1e-6)
    out = np.asarray(probability(m, line, 0.)).copy()
    ix = a > 1e-8
    r = 1/a[ix]; p = 1/(1+a[ix]*m[ix])
    over = nbinom.sf(np.floor(line[ix]), r, p)
    under = nbinom.cdf(np.ceil(line[ix])-1, r, p)
    out[ix] = np.clip(over/np.maximum(over+under, 1e-12), 1e-6, 1-1e-6)
    return out

def invert_market(line, market_p, alpha=0., sigma=None):
    line, target = np.broadcast_arrays(np.asarray(line, float), np.asarray(market_p, float))
    if sigma is not None:
        # Frozen M1 prior-mean formula; downstream Normal probabilities handle
        # continuity and condition away integer pushes.
        return line + np.asarray(sigma)*norm.ppf(target)
    lo = np.full(line.shape, 1e-6); hi = np.maximum(line+10, 10.)
    for _ in range(30):
        bad = prob(hi, line, alpha) < target
        if not bad.any(): break
        hi = np.where(bad, hi*2, hi)
    for _ in range(55):
        mid = (lo+hi)/2
        lower = prob(mid, line, alpha) < target
        lo = np.where(lower, mid, lo); hi = np.where(lower, hi, mid)
    return (lo+hi)/2

def conformal_confidence(mu, sd, line, side, residuals):
    r = np.sort(np.asarray(residuals, float))
    distance = np.where(side, np.asarray(mu)-line, line-np.asarray(mu))/np.maximum(sd, .001)
    # p_line=(1+# calibration residuals >= distance)/(n+1), ties conservative.
    return np.where(distance > 0, np.searchsorted(r, distance, side='left')/(len(r)+1), 0.)

def bh(p):
    p = np.asarray(p, float); order = np.argsort(p); q = np.empty(len(p))
    q[order] = np.minimum.accumulate((p[order]*len(p)/np.arange(1,len(p)+1))[::-1])[::-1]
    return np.minimum(q, 1.)

def bootstrap(games, values, reps=5000):
    a = pd.DataFrame({'g':np.asarray(games), 'v':np.asarray(values,float)}).groupby('g').v.agg(['sum','count']).to_numpy()
    if not len(a): return {'ci':[None,None], 'p':1.}
    rng = np.random.default_rng(SEED); draws = []
    # Aggregate games once; bounded batches keep memory independent of market size.
    batch = max(1, min(200, 1000000//len(a)))
    for j in range(0, reps, batch):
        s = a[rng.integers(len(a), size=(min(batch,reps-j),len(a)))].sum(axis=1)
        draws.append(s[:,0]/s[:,1])
    z = np.concatenate(draws)
    return {'ci':np.quantile(z,[.025,.975]).tolist(), 'p':float(np.mean(z<=0))}

def seasons(d, sport):
    dates = pd.to_datetime(d.date)
    return d.gid.astype(str).str[:4].astype(int) if sport=='nfl' else dates.dt.year-(dates.dt.month<7).astype(int)

def training_rows(d, sport, test_season, test_start):
    allowed = [2023] if test_season==2024 else [2023,2024]
    mask = seasons(d,sport).isin(allowed) & (pd.to_datetime(d.date)<pd.Timestamp(test_start))
    t = d.loc[mask].copy()
    assert t.empty or pd.to_datetime(t.date).max()<pd.Timestamp(test_start)
    assert set(seasons(t,sport)).issubset(allowed)
    return t

def features(d, sport):
    context = {'home','rest','player_rest','back_to_back','strength_differential',
               'missed_previous','role_change','rate_eb','rate_den'}
    if sport=='nfl': context |= {'blowout','total_line'}
    return [c for c in d if (('_ewm' in c or '_last' in c or c.startswith(('o_','r_','prior_'))) or c in context)
            and pd.api.types.is_numeric_dtype(d[c])]

def components(d):
    return np.column_stack([np.maximum(d['o_'+o].to_numpy()*d['r_'+r].to_numpy(),1e-6)
                            for o in ('ewma3','ridge','xgb') for r in ('ewma','ridge','xgb')])

def mab_inputs(d, yards):
    means = components(d); sd = np.maximum(d.sigma.to_numpy(float),.001)
    x = np.column_stack([np.ones(len(d)),np.log1p(d.rate_den.clip(lower=0).fillna(0)),
                         d.role_change.abs().fillna(0),d.missed_previous.fillna(0),
                         means.std(axis=1)/sd,np.log(d.books.clip(lower=1))])
    prior = invert_market(d.line, d.market_p, d.alpha.to_numpy(), sd if yards else None)
    return x, prior

class MAB:
    def fit(self, d, yards):
        self.yards = yards
        x, prior = mab_inputs(d,yards); delta = d.mu.to_numpy()-prior
        alpha = d.alpha.to_numpy(); sd = d.sigma.to_numpy(); line = d.line.to_numpy(); y = d.y.to_numpy()
        def objective(t):
            mu = prior+expit(x@t[:-1])*delta+t[-1]
            p = prob(mu,line,alpha,sd if yards else None)
            return float(loss(y,p).sum()+.5*np.sum(t[1:-1]**2))
        fit = minimize(objective,np.zeros(x.shape[1]+1),method='L-BFGS-B',options={'maxiter':200,'ftol':1e-9})
        self.theta = fit.x
        self.audit = {'success':bool(fit.success),'message':str(fit.message),'iterations':int(fit.nit),'theta_b':fit.x.tolist(),'objective':float(fit.fun)}
        return self
    def predict(self,d):
        x, prior = mab_inputs(d,self.yards)
        mu = prior+expit(x@self.theta[:-1])*(d.mu.to_numpy()-prior)+self.theta[-1]
        if not self.yards: mu = np.maximum(mu,1e-6)
        sd = d.sigma.to_numpy() if self.yards else np.sqrt(mu+d.alpha.to_numpy()*mu**2)
        return prob(mu,d.line,d.alpha.to_numpy(),sd if self.yards else None), mu, sd

class DGB:
    def fit(self, d, cols, yards):
        from lightgbm import LGBMRegressor
        from sklearn.model_selection import KFold
        self.cols = cols; self.yards = yards
        params = dict(n_estimators=400,learning_rate=.03,num_leaves=31,min_child_samples=50,
                      colsample_bytree=.8,subsample=.8,subsample_freq=1,random_state=SEED,n_jobs=2,
                      verbosity=-1,deterministic=True,force_col_wise=True)
        x = d[cols].replace([np.inf,-np.inf],np.nan); y = d.stat.to_numpy(float)
        objective = 'regression' if yards else 'poisson'
        oof = np.empty(len(d))
        for tr,va in KFold(5,shuffle=True,random_state=SEED).split(x):
            m = LGBMRegressor(objective=objective,**params).fit(x.iloc[tr],y[tr])
            oof[va] = m.predict(x.iloc[va])
        self.mean = LGBMRegressor(objective=objective,**params).fit(x,y)
        self.variance = LGBMRegressor(objective='gamma',**params).fit(x,np.maximum((y-oof)**2,1e-6))
        self.audit = {'n':len(d),'oof_folds':5,'oof_mse':float(np.mean((y-oof)**2))}
        return self
    def predict(self,d):
        x = d[self.cols].replace([np.inf,-np.inf],np.nan)
        m = self.mean.predict(x); v = np.maximum(self.variance.predict(x),1e-6)
        if self.yards: return prob(m,d.line,sigma=np.sqrt(v)),m,np.sqrt(v)
        m = np.maximum(m,1e-6); a = np.maximum(1e-4,(v-m)/m**2)
        return prob(m,d.line,a),m,np.sqrt(v)
