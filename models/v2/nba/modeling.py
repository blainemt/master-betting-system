"""Fixed candidate specifications, training-only count dispersion, vectorized evaluation."""
import numpy as np
from scipy.stats import nbinom, poisson
from sklearn.linear_model import PoissonRegressor
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor
FIXED = dict(points=[9.5,14.5,19.5,24.5,29.5],rebounds=[3.5,5.5,7.5,9.5],assists=[2.5,4.5,6.5,8.5],threes=[.5,1.5,2.5,3.5])
KINDS=['glm','xgboost','lightgbm']
FAMILIES=['v1_baseline']+[k+'_'+s for k in KINDS for s in ('direct','two_stage')]+['ensemble']

def estimator(kind):
    if kind=='glm': return PoissonRegressor(alpha=.12,max_iter=250,tol=1e-6)
    common=dict(n_estimators=100,learning_rate=.04,max_depth=3,n_jobs=2,random_state=41)
    if kind=='xgboost': return XGBRegressor(objective='count:poisson',tree_method='hist',min_child_weight=40,reg_lambda=10,**common)
    return LGBMRegressor(objective='poisson',num_leaves=8,min_child_samples=100,reg_lambda=10,verbosity=-1,**common)

class Predictor:
    def __init__(self,kind,stage,cols): self.kind=kind; self.stage=stage; self.cols=list(cols)
    def fit(self,df,stat):
        self.stat=stat; X=df[self.cols].to_numpy(float); self.scale=StandardScaler().fit(X); X=self.scale.transform(X)
        y=df['target_'+stat].to_numpy(float)
        self.model=estimator(self.kind)
        if self.stage=='direct': self.model.fit(X,y)
        else:
            minutes=df.target_minutes.to_numpy(float)
            self.minute_model=estimator(self.kind).fit(X,minutes)
            self.model.fit(X,36*y/minutes,sample_weight=minutes/36)
        return self
    def predict(self,df):
        X=self.scale.transform(df[self.cols].to_numpy(float)); rate=self.model.predict(X)
        if self.stage=='two_stage': rate=rate*np.clip(self.minute_model.predict(X),0,48)/36
        return np.clip(rate,.005,90)
    def importance(self):
        values=np.abs(self.model.coef_) if self.kind=='glm' else self.model.feature_importances_
        return dict(sorted(zip(self.cols,map(float,values)),key=lambda p:-p[1]))

def distribution_logpmf(y,mu,r):
    return poisson.logpmf(y,mu) if np.isinf(r) else nbinom.logpmf(y,r,r/(r+mu))
def sf(line,mu,r): return poisson.sf(line,mu) if np.isinf(r) else nbinom.sf(line,r,r/(r+mu))

def dispersion(df,stat,mu,baseline=False):
    y=df['target_'+stat].to_numpy(); mu=np.clip(mu,.005,90)
    grid=[2,4,8,15,30,60,1000] if baseline else [.5,1,2,4,8,15,30,60,120,1000,float('inf')]
    if baseline:
        line=np.floor(df[stat+'_prior10'].to_numpy())+.5; yy=y>line
        def loss(r):
            pp=np.clip(sf(line,mu,r),1e-6,1-1e-6)
            return -np.mean(yy*np.log(pp)+(1-yy)*np.log1p(-pp))
    else:
        def loss(r): return -np.mean(distribution_logpmf(y,mu,r))
    return min(grid,key=loss)

def fit_candidates(df,stat,cols,families=None):
    families=FAMILIES if families is None else families
    models={}; means={}; r={}
    required=set(families)
    if 'ensemble' in required: required.update(FAMILIES[1:-1])
    for family in FAMILIES:
        if family not in required: continue
        if family=='v1_baseline': mu=df[stat+'_baseline'].to_numpy()
        elif family=='ensemble': mu=np.mean([means[f] for f in FAMILIES[1:-1]],axis=0)
        else:
            kind,stage=family.split('_',1); models[family]=Predictor(kind,stage,cols).fit(df,stat); mu=models[family].predict(df)
        means[family]=mu; r[family]=dispersion(df,stat,mu,family=='v1_baseline')
    return dict(models=models,dispersion=r,stat=stat,families=families)

def predict(bundle,df,family):
    if family=='v1_baseline': return np.clip(df[bundle['stat']+'_baseline'].to_numpy(),.005,90)
    if family=='ensemble': return np.mean([m.predict(df) for m in bundle['models'].values()],axis=0)
    return bundle['models'][family].predict(df)

def evaluate(df,stat,mu,r):
    y=df['target_'+stat].to_numpy(); prior=df[stat+'_prior10'].to_numpy()
    lines=np.column_stack([np.floor(prior)+.5]+[np.full(len(y),line) for line in FIXED[stat]])
    pp=np.clip(sf(lines,mu[:,None],r),1e-6,1-1e-6); yy=y[:,None]>lines
    losses=-(yy*np.log(pp)+(1-yy)*np.log1p(-pp)); brier=(pp-yy)**2
    return dict(date=df.date.to_numpy(),loss=losses.mean(axis=1),brier=brier.mean(axis=1),
                count=-distribution_logpmf(y,mu,r),err=np.abs(y-mu),p=pp,y=yy,
                mean=mu,target=y,dispersion=np.full(len(y),r))

def combine(items): return {k:np.concatenate([a[k] for a in items]) for k in items[0]}

def summary(a):
    cal=[]; p=a['p'].ravel(); y=a['y'].ravel()
    for i in range(10):
        mask=(p>=i/10)&(p<(i+1)/10)
        cal.append(dict(lo=i/10,hi=(i+1)/10,n=int(mask.sum()),pred=float(p[mask].mean()) if mask.any() else None,obs=float(y[mask].mean()) if mask.any() else None))
    metrics=dict(n=len(a['loss']),line_observations=int(a['p'].size),logloss=float(a['loss'].mean()),brier=float(a['brier'].mean()),
                 count_logscore=float(a['count'].mean()),mae=float(a['err'].mean()))
    metrics['by_line']={('pseudo' if j==0 else str(j)):dict(logloss=float(-(a['y'][:,j]*np.log(a['p'][:,j])+(1-a['y'][:,j])*np.log1p(-a['p'][:,j])).mean()),brier=float(((a['p'][:,j]-a['y'][:,j])**2).mean())) for j in range(a['p'].shape[1])}
    return metrics,cal

def bootstrap(a,b):
    import pandas as pd
    d=pd.DataFrame(dict(date=a['date'],diff=b['loss']-a['loss'])).groupby('date')['diff'].agg(['sum','count'])
    rng=np.random.default_rng(41); indices=rng.integers(0,len(d),(1000,len(d)))
    bs=d['sum'].to_numpy()[indices].sum(axis=1)/d['count'].to_numpy()[indices].sum(axis=1)
    return dict(diff=float((b['loss']-a['loss']).mean()),lo=float(np.quantile(bs,.025)),hi=float(np.quantile(bs,.975)),clusters=len(d))

def pmf(mu,r):
    if mu<=0: return [1.]
    end=int((poisson.ppf(.99999,mu) if np.isinf(r) else nbinom.ppf(.99999,r,r/(r+mu))))
    values=np.exp(distribution_logpmf(np.arange(end+1),mu,r))
    assert values.sum()>=.999
    return values.tolist()
