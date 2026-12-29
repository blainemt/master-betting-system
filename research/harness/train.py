"""One bounded-memory dataset per process; fixed models, nested chronological windows."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
 os.environ[k]='1'
import argparse
import gc
import importlib.metadata
from pathlib import Path
import resource
import time
import numpy as np
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier
from lightgbm import LGBMClassifier
from catboost import CatBoostClassifier, Pool
from . import VERSION
from .calibration import Calibrator, EventConformal
from .core import audit, date_splits, scores, losses, block_ci, grouped_scores, promotion_gate, write_json
from .data import props, games

FOLDS=[('2024-07-01','2025-07-01'),('2025-07-01','2026-07-01'),('2026-07-01','2026-11-05')]


def estimators():
 return {
  'logistic':make_pipeline(StandardScaler(),LogisticRegression(C=.1,max_iter=400)),
  'xgboost':XGBClassifier(n_estimators=90,max_depth=3,learning_rate=.045,min_child_weight=50,
                        subsample=.85,colsample_bytree=.9,reg_lambda=15,tree_method='hist',max_bin=64,n_jobs=1,random_state=4401),
  'lightgbm':LGBMClassifier(n_estimators=90,num_leaves=7,learning_rate=.045,min_child_samples=100,
                          reg_lambda=15,n_jobs=1,max_bin=63,verbosity=-1,random_state=4401),
  'catboost':CatBoostClassifier(iterations=90,depth=4,learning_rate=.045,l2_leaf_reg=15,
                               thread_count=1,random_seed=4401,verbose=False,allow_writing_files=False,
                               used_ram_limit='500mb')}


def prior_probability(d,sport,market):
 if market.startswith('prop_'):
  return norm.sf((d.line.to_numpy()-d.mean20.to_numpy())/np.maximum(d.std20.to_numpy(),1.))
 sd={'nba':16.,'nhl':2.5,'ncaab':17.,'nfl':14.,'cfb':21.}[sport]
 if market in ('moneyline','spread'):mu=d.margin_mean+d.line
 elif market=='total':mu=d.total_mean-d.line
 else:mu=d.team_mean-d.line;sd/=1.4
 return norm.cdf(mu.to_numpy()/sd)


def explain(model,name,X,columns):
 """Native TreeSHAP avoids loading the optional shap/numba stack."""
 sample=X[:min(256,len(X))]
 if name=='xgboost':
  from xgboost import DMatrix
  vals=model.get_booster().predict(DMatrix(sample),pred_contribs=True)[:,:-1]
 elif name=='catboost':vals=model.get_feature_importance(Pool(sample),type='ShapValues')[:,:-1]
 elif name=='lightgbm':vals=model.booster_.predict(sample,pred_contrib=True)[:,:-1]
 else:return {'kind':'standardized_logistic_coefficient','values':dict(zip(columns,map(float,model[-1].coef_[0])))}
 return {'kind':'native_TreeSHAP_mean_abs_log_odds','rows':len(sample),
         'values':dict(zip(columns,map(float,np.mean(np.abs(vals),axis=0))))}


def run(sport,market,out):
 began=time.time();out.mkdir(parents=True,exist_ok=False)
 d,features,manifest=props(sport,market[5:]) if market.startswith('prop_') else games(sport,market)
 evidence_audit=audit(d,features);columns=[f.name for f in features]
 write_json(out/'audit.json',{'version':VERSION,'audit':evidence_audit,'sources':manifest,
  'cutoff':'2026-11-04 inclusive','training_max_rows':80000,
  'note':'All evaluation rows retained. Training capped by deterministic row-id hash. Historical capture/ingestion times are proxies; no promotion.'})
 print(sport,market,'loaded',len(d),flush=True)
 X=d[columns].to_numpy(dtype='float32');y=d.y.to_numpy(dtype='int8')
 results=[];saved=[];skipped=[]
 for fold,(start,end) in enumerate(FOLDS):
  try:split,detail=date_splits(d,start,end,gap_days=7 if sport in ('nfl','cfb') else 2)
  except ValueError as exc:skipped.append({'start':start,'reason':str(exc)});continue
  if any(len(np.unique(y[ix]))<2 for ix in split.values()):
   skipped.append({'start':start,'reason':'single-class partition'});continue
  tr,ca,co,se,te=[split[k] for k in ('train','calibration','conformal','selection','test')]
  if len(tr)>80000:
   import pandas as pd
   h=pd.util.hash_pandas_object(d.iloc[tr].row_id,index=False).to_numpy()
   tr=tr[np.argsort(h,kind='stable')[:80000]]
  detail['actual_training_rows']=len(tr)
  # Raw base-rate and lagged distribution baselines are frozen before selection.
  base=float(y[tr].mean());p0={k:np.full(len(ix),base) for k,ix in split.items() if k!='train'}
  p1={k:np.clip(prior_probability(d.iloc[ix],sport,market),1e-6,1-1e-6) for k,ix in split.items() if k!='train'}
  candidates={'constant':p0,'prior_normal':p1};importance={}
  for name,model in estimators().items():
   model.fit(X[tr],y[tr]);q={k:model.predict_proba(X[ix])[:,1] for k,ix in split.items() if k!='train'}
   candidates[name]=q;importance[name]=explain(model,name,X[se],columns)
   del model;gc.collect()
  # Calibrator fits only its own window; conformal fits the NEXT window.
  for name,raw in list(candidates.items()):
   if name=='constant':continue
   for kind in ('isotonic','platt','beta'):
    cal=Calibrator(kind).fit(raw['calibration'],y[ca])
    candidates[name+'+'+kind]={k:cal.predict(p) for k,p in raw.items()}
  # Choose once on the penultimate window, then score every frozen candidate.
  selection={name:scores(y[se],q['selection']) for name,q in candidates.items()}
  chosen=min(selection,key=lambda name:selection[name]['log_loss'])
  test=d.iloc[te].copy();test['fold']=fold
  fr={'fold':fold,'split':detail,'selection':selection,'selected_before_test':chosen,
      'test':{},'importance_on_selection_only':importance}
  for name,q in candidates.items():
   p=np.asarray(q['test'],dtype='float32');s=scores(y[te],p)
   s['by_sport_market_side']=grouped_scores(d.iloc[te],p)
   delta=losses(y[te],p)-losses(y[te],p1['test'])
   s['delta_log_loss_vs_prior']=float(delta.mean())
   s['delta_date_block_ci95']=block_ci(delta,d.iloc[te].date.to_numpy(),samples=400)
   conformal=EventConformal().fit(d.iloc[co],q['conformal'])
   s['conformal']=conformal.evaluate(d.iloc[te],p)
   s['promotion']=promotion_gate(audit_ok=False,paired_loss_ci=s['delta_date_block_ci95'],tail_certified=False,
    roi_ci=[None,None],clv_ci=[None,None],prospective=False)
   fr['test'][name]=s;test['p_'+name]=p
  test['p_selected']=test['p_'+chosen];saved.append(test)
  results.append(fr)
  print(sport,market,'fold',fold,'selected',chosen,'test',len(te),'loss',fr['test'][chosen]['log_loss'],flush=True)
  del candidates;gc.collect()
 if saved:
  import pandas as pd
  alltest=pd.concat(saved,ignore_index=True)
  # Never mix probabilities from alternate test candidates into the chosen rule.
  alltest.to_parquet(out/'oos_predictions.parquet',index=False)
  overall={c[2:]:scores(alltest.y,alltest[c]) for c in alltest if c.startswith('p_')}
 else:overall={}
 write_json(out/'results.json',{'version':VERSION,'sport':sport,'market':market,'rows':len(d),
  'date_min':d.date.min(),'date_max':d.date.max(),'folds':results,'skipped_folds':skipped,'overall':overall,
  'promoted':False,'packages':{n:importlib.metadata.version(n) for n in ('numpy','scipy','scikit-learn','xgboost','lightgbm','catboost','pandas')},
  'elapsed_seconds':round(time.time()-began,2),'peak_rss_mb':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024})


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--sport',required=True);p.add_argument('--market',required=True);p.add_argument('--out',type=Path,required=True)
 a=p.parse_args();run(a.sport,a.market,a.out)
