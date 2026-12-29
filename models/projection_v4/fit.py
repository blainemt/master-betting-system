"""Monthly/weekly expanding fits; secondary-only frozen recipe selection."""
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor
from .panels import CACHE

OPPS=['last5','ewma3','ewma5','ewma10','ridge','xgb']
RATES=['ewma','ridge','xgb']

def estimator(name):
    if name=='ridge':return make_pipeline(StandardScaler(),Ridge(alpha=100.))
    return XGBRegressor(n_estimators=300,max_depth=4,learning_rate=.05,n_jobs=2,tree_method='hist',random_state=20261021,objective='reg:squarederror',verbosity=0)

def train_mask(d,cutoff):
    return (d.date<cutoff)&d["asof"].notna()&(d["asof"]<d.date)

def walkforward(d,cols,sport,stat):
    cache=CACHE/f'{sport}_{stat}_predictions.pkl'
    signature=hashlib.sha256((Path(__file__).read_text()+Path(__file__).with_name('panels.py').read_text()+repr(cols)+str(d.shape)+str(d.date.max())).encode()).hexdigest()
    stamp=cache.with_suffix('.sha256')
    if cache.exists() and stamp.exists() and stamp.read_text()==signature:return pd.read_pickle(cache)
    d=d.copy();d['rate_eb']=np.nan
    for k in OPPS:d['o_'+k]=np.nan
    for k in RATES:d['r_'+k]=np.nan
    for fold in sorted(d.fold.unique()):
        va=(d.fold==fold)&d["asof"].notna()&(d["asof"]<d.date);tr=train_mask(d,fold)
        if tr.sum()<500 or not va.any():continue
        t=d.loc[tr];v=d.loc[va]
        assert t.date.max()<v.date.min()
        x=t[cols].fillna(0).to_numpy(float);xv=v[cols].fillna(0).to_numpy(float)
        prior=t.stat.sum()/max(t.opp.sum(),1);weight=max(float(t.opp.median()),1.)*5
        rt=(t.rate_num.fillna(0)*5+weight*prior)/(t.rate_den.fillna(0)*5+weight)
        rv=(v.rate_num.fillna(0)*5+weight*prior)/(v.rate_den.fillna(0)*5+weight)
        d.loc[va,'rate_eb']=rv
        for name,c in [('last5','opp_last5'),('ewma3','opp_ewm3'),('ewma5','opp_ewm5'),('ewma10','opp_ewm10')]:d.loc[va,'o_'+name]=v[c].fillna(t.opp.mean()).to_numpy()
        d.loc[va,'r_ewma']=np.maximum(rv,0)
        for name in ('ridge','xgb'):
            om=estimator(name);om.fit(x,t.opp.to_numpy());d.loc[va,'o_'+name]=np.maximum(om.predict(xv),0)
            valid=t.opp.to_numpy()>0
            rm=estimator(name);rx=np.column_stack([x,rt]);rvx=np.column_stack([xv,rv])
            target=(t.stat/t.opp.where(t.opp>0)).fillna(prior).to_numpy()
            if name=='ridge':rm.fit(rx[valid],target[valid],ridge__sample_weight=t.opp.to_numpy()[valid])
            else:rm.fit(rx[valid],target[valid],sample_weight=t.opp.to_numpy()[valid])
            d.loc[va,'r_'+name]=np.maximum(rm.predict(rvx),0)
        print(f'{sport} {stat} {fold}: train={len(t)} test={len(v)}',flush=True)
    d.to_pickle(cache);stamp.write_text(signature);return d

def block(d,sport):
    yr=d.date.str[:4].astype(int);month=d.date.str[5:7].astype(int)
    season=d.gid.str[:4].astype(int) if sport=='nfl' else yr-(month<7)
    return pd.Series(np.where(season==(2024),'secondary',np.where((season==2025)|((sport=='nhl')&(season==2026)),'primary','training')),index=d.index)
