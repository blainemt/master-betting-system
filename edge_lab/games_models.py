"""Frozen season-level market-offset models; all transformations fitted earlier."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.linear_model import Ridge
from xgboost import XGBClassifier

SEED=20261021


def transform(train, test):
    """Earlier-season numeric medians, missing flags and standardization."""
    train=np.asarray(train,float); test=np.asarray(test,float)
    med=np.array([np.median(v[np.isfinite(v)]) if np.isfinite(v).any() else 0. for v in train.T])
    def fill(x):return np.column_stack((np.where(np.isfinite(x),x,med),~np.isfinite(x)))
    a,b=fill(train),fill(test); mean=a.mean(axis=0); std=a.std(axis=0);std[std==0]=1
    return (a-mean)/std,(b-mean)/std


def folds(seasons):
    ys=sorted(set(seasons))
    for y in ys[3:]:
        prior=np.asarray(seasons)<y
        yield y, np.flatnonzero(prior),np.flatnonzero(np.asarray(seasons)==y)


def predict(x,y,market,seasons):
    """Returns common OOS rows; no test-season outcome is used for any fit."""
    x,y,market,seasons=map(np.asarray,(x,y,market,seasons)); out=[]
    for season,tr,te in folds(seasons):
        last=max(seasons[tr]);fit=tr[seasons[tr]<last]; val=tr[seasons[tr]==last]
        if len(set(seasons[fit]))<2 or len(fit)<300 or len(val)<100:continue
        a,b=transform(x[fit],x[val]);params=dict(max_depth=2,learning_rate=.03,n_estimators=500,min_child_weight=20,subsample=1,colsample_bytree=1,reg_lambda=10,reg_alpha=0,gamma=0,objective='binary:logistic',eval_metric='logloss',tree_method='hist',n_jobs=1,random_state=SEED,base_score=.5)
        import inspect
        kwargs=dict(base_margin=logit(market[fit]),eval_set=[(b,y[val])],base_margin_eval_set=[logit(market[val])],verbose=False)
        if 'early_stopping_rounds' in inspect.signature(XGBClassifier.fit).parameters:kwargs['early_stopping_rounds']=30
        else:params['early_stopping_rounds']=30
        m=XGBClassifier(**params);m.fit(a,y[fit],**kwargs);trees=m.best_iteration+1
        a,b=transform(x[tr],x[te]);params.pop('early_stopping_rounds',None);params['n_estimators']=trees
        m=XGBClassifier(**params);m.fit(a,y[tr],base_margin=logit(market[tr]),verbose=False)
        px=m.predict_proba(b,base_margin=logit(market[te]))[:,1]
        aa=np.column_stack((np.ones(len(a)),a));bb=np.column_stack((np.ones(len(b)),b));off=logit(market[tr])
        def objective(beta):
            z=off+aa@beta;p=expit(z);pen=beta.copy();pen[0]=0
            return np.sum(np.logaddexp(0,z)-y[tr]*z)+.5*np.dot(pen,pen),aa.T@(p-y[tr])+pen
        opt=minimize(objective,np.zeros(aa.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':2000,'ftol':1e-8,'gtol':1e-8})
        if not opt.success:raise RuntimeError('Offset logistic failed: '+opt.message)
        pl=expit(logit(market[te])+bb@opt.x)
        ridge=Ridge(alpha=10).fit(a,y[tr]-market[tr]);pr=np.clip(market[te]+ridge.predict(b),.001,.999)
        for j,i in enumerate(te):out.append(dict(index=int(i),season=int(season),market=float(market[i]),xgboost=float(px[j]),logistic=float(pl[j]),ridge=float(pr[j]),trees=trees))
    return out
