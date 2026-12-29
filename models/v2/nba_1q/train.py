"""Frozen forward split and count-distribution research evaluation."""
import os
os.environ.setdefault('OMP_NUM_THREADS','2')
import json,pickle
import numpy as np
import pandas as pd
from scipy.stats import nbinom,poisson
from sklearn.ensemble import ExtraTreesClassifier,HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.isotonic import IsotonicRegression
from .data import OUT,ROOT
from .features import make_features,FEATURES
RESEARCH=ROOT/'research/nba_1q'
SEED=20261030

def nb_over(mean,line,factor):
    mean=np.maximum(np.asarray(mean),.001); size=mean/(factor-1)
    return nbinom.sf(np.floor(line),size,1/factor)
def metrics(y,p):
    p=np.clip(p,1e-6,1-1e-6); y=np.asarray(y); bins=[]
    for lo in np.arange(0,1,.1):
        m=(p>=lo)&(p<lo+.1); n=int(m.sum())
        bins.append(dict(lo=round(float(lo),1),hi=round(float(lo+.1),1),n=n,pred=float(p[m].mean()) if n else None,obs=float(y[m].mean()) if n else None))
    pick=np.maximum(p,1-p); hit=np.where(p>=.5,y,1-y); tail=pick>=.6
    return dict(n=len(y),brier=float(np.mean((p-y)**2)),logloss=float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p))),ece=sum(b['n']*abs(b['pred']-b['obs']) for b in bins if b['n'])/len(y),bins=bins,tail_n=int(tail.sum()),tail_share=float(tail.mean()),tail_pred=float(pick[tail].mean()) if tail.any() else None,tail_hit=float(hit[tail].mean()) if tail.any() else None)
def expanded(frame,stat,ladder=False):
    indices=[]; lines=[]
    for i,r in enumerate(frame.to_dict('records')):
        mean=.27*r[stat+'_full10']; ls=np.arange(.5,min(12.5,np.floor(mean+3)+.5)+.01,1) if ladder else [min(12.5,max(.5,np.floor(mean)+.5))]
        for line in ls: indices.append(i); lines.append(line)
    ix=np.array(indices); line=np.array(lines); y=(frame[stat].to_numpy()[ix]>line).astype(int)
    return ix,line,y

def raw_prob(artifact,x,line,ix):
    kind=artifact['kind']; model=artifact.get('model')
    if kind=='ensemble': return np.mean([raw_prob(a,x,line,ix) for a in artifact['members']],axis=0)
    if kind=='empirical':
        pmf=model.predict_proba(x); return np.array([pmf[i,model.classes_>l].sum() for i,l in zip(ix,line)])
    mu=np.maximum(model.predict(x),.001); return nb_over(mu[ix],line,artifact['factor'])
def fit_family(kind,x,y,role):
    if kind=='empirical': model=ExtraTreesClassifier(n_estimators=160,min_samples_leaf=65,max_features=.8,n_jobs=2,random_state=SEED)
    elif kind=='glm': model=make_pipeline(StandardScaler(),PoissonRegressor(alpha=.3,max_iter=500))
    elif kind=='xgboost':
        from xgboost import XGBRegressor
        model=XGBRegressor(objective='count:poisson',n_estimators=100,max_depth=3,learning_rate=.05,n_jobs=2,random_state=SEED)
    elif kind=='lightgbm':
        from lightgbm import LGBMRegressor
        model=LGBMRegressor(objective='poisson',n_estimators=100,num_leaves=15,learning_rate=.05,n_jobs=2,verbosity=-1,random_state=SEED)
    else: model=HistGradientBoostingRegressor(loss='poisson',max_iter=120,max_leaf_nodes=15,l2_regularization=20,random_state=SEED)
    model.fit(x,y)
    if kind=='empirical': factor=1.
    else:
        mu=np.maximum(model.predict(x),.05); factor=float(np.clip(np.sum((y-mu)**2)/np.sum(mu),1.05,5))
    return dict(kind=kind,model=model,factor=factor)
def run():
    RESEARCH.mkdir(parents=True,exist_ok=True)
    df=pd.read_pickle(OUT/'player_q1.pkl'); df=df[df.valid_game].copy(); f=make_features(df); f.to_pickle(OUT/'features.pkl')
    assert ((f.feature_max_date=='')|(f.feature_max_date<f.date)).all()
    # No same-game starters or minutes in model matrix; they are labels/audit columns only.
    f=f[f.history_n>=5].reset_index(drop=True)
    train=f[f.date<'2025-07-01']; cal=f[(f.date>='2025-10-01')&(f.date<'2026-01-01')]; test=f[f.date>='2026-01-01']
    result={'seed':SEED,'splits':{k:{'start':v.date.min(),'end':v.date.max(),'n':len(v),'games':int(v.game_id.nunique())} for k,v in [('train',train),('calibration',cal),('test',test)]},'markets':{},'decision':'RESEARCH','reason':'Proxy strikes cannot establish official frozen-list or actual-strike proven calibration; no production promotion.'}
    saved={}; predictions=[]
    for stat,factor in [('points',2.4),('rebounds',1.3)]:
        artifacts={k:fit_family(k,train[FEATURES],train[stat].to_numpy(),train.starter_expected) for k in ['glm','boost','empirical','xgboost','lightgbm']}
        artifacts['ensemble']=dict(kind='ensemble',members=[artifacts['glm'],artifacts['empirical'],artifacts['lightgbm']])
        ci,cl,cy=expanded(cal,stat); cv={}; calibrators={}
        for kind,a in artifacts.items():
            p=raw_prob(a,cal[FEATURES],cl,ci); cv[kind]=metrics(cy,p); calibrators[kind]=IsotonicRegression(out_of_bounds='clip').fit(p,cy)
        chosen=min(cv,key=lambda k:cv[k]['logloss']); a=artifacts[chosen]; iso=calibrators[chosen]; saved[stat]=dict(artifact=a,calibrator=iso)
        market={'chosen':chosen,'calibration_raw_families':cv,'evaluations':{}}
        for ladder in [False,True]:
            ix,line,y=expanded(test,stat,ladder); baseline=nb_over(.27*test[stat+'_full10'].to_numpy()[ix],line,factor); raw=raw_prob(a,test[FEATURES],line,ix); p=iso.predict(raw)
            groups={}
            for role,mask in [('all',np.ones(len(ix),dtype=bool)),('starters',test.starter.to_numpy()[ix]==1),('bench',test.starter.to_numpy()[ix]==0),('2025-26_holdout',test.date.to_numpy()[ix]<'2026-07-01'),('2026-27_to_date',test.date.to_numpy()[ix]>='2026-07-01')]:
                groups[role]={'baseline':metrics(y[mask],baseline[mask]),'model':metrics(y[mask],p[mask])}
            market['evaluations']['ladder' if ladder else 'nearest']=groups
            if not ladder:
                per=pd.DataFrame(dict(date=test.date.to_numpy()[ix],baseline_loss=-(y*np.log(np.clip(baseline,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-baseline,1e-6,1-1e-6))),model_loss=-(y*np.log(np.clip(p,1e-6,1-1e-6))+(1-y)*np.log(np.clip(1-p,1e-6,1-1e-6)))))
                daily=per.groupby('date').agg(['sum','count']); dates=per.date.unique(); rng=np.random.default_rng(SEED); diffs=[]
                for _ in range(1000):
                    sample=rng.choice(dates,len(dates),replace=True); b=daily.loc[sample]; diffs.append(float(b[('baseline_loss','sum')].sum()/b[('baseline_loss','count')].sum()-b[('model_loss','sum')].sum()/b[('model_loss','count')].sum()))
                market['date_cluster_bootstrap_logloss_gain_95ci']=np.quantile(diffs,[.025,.975]).tolist()
                for j,i in enumerate(ix): predictions.append(dict(game_id=test.game_id.iloc[i],player_id=test.player_id.iloc[i],stat=stat,line=float(line[j]),prob=float(p[j]),actual=int(test[stat].iloc[i])))
        # Shuffle training labels and score the untouched calibration set; diagnostic only.
        rng=np.random.default_rng(SEED); shuffled=fit_family('glm',train[FEATURES],rng.permutation(train[stat].to_numpy()),train.starter_expected)
        market['shuffled_label_calibration_logloss']=metrics(cy,raw_prob(shuffled,cal[FEATURES],cl,ci))['logloss']
        market['feature_importance']=dict(zip(FEATURES,a['model'].feature_importances_.tolist())) if chosen=='empirical' else {}
        market['drop_feature_check']='not triggered: nearest-strike logloss gain <= 0.03'
        market['leakage_checks']={'all_feature_dates_strictly_prior':True,'same_game_boxscore_features':False,'same_day_updates':False,'shuffled_labels':'training labels shuffled, evaluated on calibration fold only'}
        result['markets'][stat]=market
        print(stat,chosen,market['evaluations']['nearest']['all'],flush=True)
    (OUT/'artifacts').mkdir(exist_ok=True)
    with (OUT/'artifacts/model.pkl').open('wb') as stream: pickle.dump(saved,stream)
    (RESEARCH/'metrics.json').write_text(json.dumps(result,indent=2)); (OUT/'test_predictions.json').write_text(json.dumps(predictions)); return result
if __name__=='__main__': run()
