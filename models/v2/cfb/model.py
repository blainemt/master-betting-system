"""Fixed CFB families and distributions, fitted only on earlier date folds."""
import numpy as np
from scipy.special import ndtr
from scipy.stats import nbinom, poisson
from sklearn.linear_model import Ridge, PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from models.v2.cfb.core import FEATURES

FAMILIES=['baseline','glm','lightgbm','xgboost','ensemble']

def count_market(m):return m in ['player_receptions','player_pass_tds','player_pass_completions']

def fit_model(train,market,family):
    x=train[FEATURES].to_numpy(float);y=train.y.to_numpy(float)
    obj={'family':family,'market':market,'train_max_date':train.date.max(),'pooled':float(y.mean()),'position_priors':train.groupby('position').y.mean().to_dict()}
    if family=='glm':
        model=make_pipeline(StandardScaler(),PoissonRegressor(alpha=.1,max_iter=300) if count_market(market) else Ridge(alpha=100))
        model.fit(x,y)
        obj['estimator']=model
    elif family=='lightgbm':
        from lightgbm import LGBMRegressor
        model=LGBMRegressor(n_estimators=80,num_leaves=7,min_child_samples=40,learning_rate=.05,verbosity=-1,n_jobs=1,random_state=10302026,objective='poisson' if count_market(market) else 'regression')
        model.fit(x,y);obj['estimator']=model
    elif family=='xgboost':
        from xgboost import XGBRegressor
        model=XGBRegressor(n_estimators=80,max_depth=2,learning_rate=.05,n_jobs=1,random_state=10302026,objective='count:poisson' if count_market(market) else 'reg:squarederror')
        model.fit(x,y);obj['estimator']=model
    elif family=='ensemble':
        obj['members']=[fit_model(train,market,f) for f in FAMILIES[1:4]]
    mu=means(obj,train)
    if count_market(market):
        obj['alpha']=float(max(0,np.sum((y-mu)**2-y)/max(np.sum(mu**2),1)))
    else:
        residual=(y-mu)/np.sqrt(np.maximum(mu,1))
        obj['residual_quantiles']=np.quantile(residual,np.linspace(.0005,.9995,999))
    return obj

def means(obj,rows):
    if obj['family']=='baseline':
        # Three pooled pseudo-games; per-position prior is added by the panel when available.
        exposure=rows.baseline_exposure.to_numpy(float)
        pooled=rows.position.map(obj['position_priors']).fillna(obj['pooled']).to_numpy(float)
        return np.maximum(.05,(rows.prior_mean.to_numpy(float)*exposure+3*pooled)/(exposure+3))
    if obj['family']=='ensemble':return np.mean([means(m,rows) for m in obj['members']],axis=0)
    return np.maximum(.05,obj['estimator'].predict(rows[FEATURES].to_numpy(float)))

def over(obj,rows,lines,clip=True):
    mu=means(obj,rows);lines=np.asarray(lines,float)
    if count_market(obj['market']):
        alpha=obj['alpha']
        p=nbinom.sf(np.floor(lines),1/alpha,(1/alpha)/(1/alpha+mu)) if alpha>1e-6 else poisson.sf(np.floor(lines),mu)
    else:
        # Smooth empirical residual CDF by half an outcome unit, preserving negative yards.
        rq=obj['residual_quantiles'];p=np.empty(len(mu))
        for start in range(0,len(mu),256):
            means_at=mu[start:start+256,None]+np.sqrt(np.maximum(mu[start:start+256,None],1))*rq[None,:]
            p[start:start+256]=ndtr((means_at-lines[start:start+256,None])/.5).mean(axis=1)
    return np.clip(p,.001,.999) if clip else p

def export_distribution(obj,row):
    mu=float(means(obj,row)[0]);out={'family':obj['family'],'mean':mu,'features_asof':str(row.features_asof.iloc[0]),'train_max_date':obj['train_max_date']}
    if count_market(obj['market']):
        a=obj['alpha'];n=1/a if a>1e-6 else None
        hi=int(nbinom.ppf(.9999,n,n/(n+mu)) if n else poisson.ppf(.9999,mu));support=np.arange(max(hi+1,2))
        pmf=nbinom.pmf(support,n,n/(n+mu)) if n else poisson.pmf(support,mu)
        out['pmf']=pmf.tolist()
    else:out['quantiles']=(mu+np.sqrt(max(mu,1))*np.quantile(obj['residual_quantiles'],np.arange(1,100)/100)).tolist()
    return out


def count_logscore(obj,rows):
    y=rows.y.to_numpy(float);mu=means(obj,rows)
    if count_market(obj['market']):
        a=obj['alpha']
        return -(nbinom.logpmf(y,1/a,(1/a)/(1/a+mu)) if a>1e-6 else poisson.logpmf(y,mu))
    mass=over(obj,rows,y-.5,clip=False)-over(obj,rows,y+.5,clip=False)
    return -np.log(np.maximum(mass,1e-12))
