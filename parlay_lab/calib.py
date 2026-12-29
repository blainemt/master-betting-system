"""Historical calibration and clustered inference."""
import numpy as np
import pandas as pd
from scipy.special import logit,expit
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from edge_lab.stats import clustered,bh
from .data import SEED

def fit(p,y):
    p=np.asarray(p);y=np.asarray(y);ok=np.isfinite(p)&np.isfinite(y);p=p[ok];y=y[ok]
    if len(p)<30 or len(np.unique(y))<2:return None
    lr=LogisticRegression(C=1e6,max_iter=300).fit(logit(np.clip(p,1e-6,1-1e-6))[:,None],y)
    iso=IsotonicRegression(out_of_bounds='clip').fit(p,y)
    return dict(intercept=float(lr.intercept_[0]),slope=float(lr.coef_[0,0]),x=iso.X_thresholds_.tolist(),y=iso.y_thresholds_.tolist(),n=len(p))

def predict(model,p,method):
    p=np.asarray(p)
    if model is None:return np.full(len(p),np.nan)
    if method=='platt':return expit(model['intercept']+model['slope']*logit(np.clip(p,1e-6,1-1e-6)))
    return np.interp(p,model['x'],model['y'])

def walk_forward(d,source='p',strict=False):
    out=d.copy();out['platt']=np.nan;out['isotonic']=np.nan;out['train_max_date']=pd.NaT
    for block,ix in out.groupby('season' if strict else 'block_start').groups.items():
        tr=out[out.season<block] if strict else out[out.date<block]
        tr=tr[np.isfinite(tr[source])]
        pooled=fit(tr[source],tr.y)
        for _,indices in out.loc[ix].groupby(['sport','market','kind']).groups.items():
            row=out.loc[indices[0]];t=tr[(tr.sport==row.sport)&(tr.market==row.market)&(tr.kind==row.kind)]
            model=fit(t[source],t.y) if len(t)>=500 else pooled
            for method in ['platt','isotonic']:out.loc[indices,method]=predict(model,out.loc[indices,source],method)
            if len(tr):out.loc[indices,'train_max_date']=tr.date.max()
    return out

def inference(v,clusters,reps=9999):
    r=clustered(v,np.asarray(clusters).astype(str),reps,SEED);r['n']=len(v);r['clusters']=len(np.unique(clusters));r['underpowered']=r['clusters']<30
    return r

def loss(p,y,metric):
    p=np.clip(np.asarray(p),1e-8,1-1e-8);y=np.asarray(y)
    return (p-y)**2 if metric=='brier' else -(y*np.log(p)+(1-y)*np.log1p(-p))

def buckets(d,source):
    rows=[];edges=[.50,.55,.60,.65,.70,.75,.80,.85,.90,.95,1.000001]
    valid=d[np.isfinite(d[source])].copy();valid['bucket']=pd.cut(valid[source],edges,right=False)
    for scope,cols in [('pooled',[]),('sport',['sport']),('market',['sport','market'])]:
        groups=[('all',valid)] if not cols else valid.groupby(cols,observed=True)
        for key,g in groups:
            for bucket,x in g.groupby('bucket',observed=True):
                r=inference(x.y-x[source],x.game);r.update(scope=scope,key=str(key),bucket=str(bucket),mean_p=float(x[source].mean()),hit=float(x.y.mean()),source=source,ece_component=float(abs((x.y-x[source]).mean())*len(x)/g.bucket.notna().sum()));rows.append(r)
    return rows

def topk(d,p,k):
    x=d.dropna(subset=[p]).sort_values(p,ascending=False,kind='stable')
    x=x.drop_duplicates(['slate','sport','pid']).groupby('slate',sort=False).head(k)
    g=x.groupby('slate',sort=False).agg(hit=('y','mean'),season=('season','first'),n=('y','size'),games=('game','nunique')).reset_index()
    return g[(g.n==k)&(g.games>=2)][['slate','hit','season']]
