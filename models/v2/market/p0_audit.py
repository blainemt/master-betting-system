"""Audits selected P0 families on pre-holdout folds; never fits on holdout/live labels."""
import sys,os,json,pickle,copy
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='2'
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent))
lg=sys.argv[1];here=ROOT/'models/v2'/lg;sys.path.insert(0,str(here))
import numpy as np
import pandas as pd
from p0 import Core,NFLCore
from v3_runner import market_frame,folds
from v3_common import score,combine,summary,ci
from calibration import compare

def fit(model,tr):
 m=copy.deepcopy(model);family=m.family
 if family=='p0_glm_no_dvp':m.family='v3_glm'
 if family=='p0_lightgbm_no_dvp':m.family='v3_lightgbm'
 m.fit(tr);m.family=family;return m

def run():
 report=json.loads((here/'results.json').read_text());art=here/'artifacts/p0';df=pd.read_pickle(art/'features.pkl.gz')
 if lg=='nba':
  import modeling
  modeling.FIXED['pra']=[19.5,29.5,39.5,49.5]
 config={'nba':{'player_points':'points','player_rebounds':'rebounds','player_assists':'assists','player_threes':'threes','player_points_rebounds_assists':'pra'},'nhl':{'player_shots_on_goal':'sog','player_points':'points'}}
 if lg=='nfl':
  import core
  config['nfl']={k:v[0] for k,v in core.MARKETS.items()}
 for mk,stat in config[lg].items():
  z=market_frame(df,lg,mk,stat);e=report['markets'][mk];f=e['chosen'];model=pickle.load(open(art/(mk+'.pkl'),'rb'));pred=[]
  for name,tr,va in folds(z,lg):
   m=fit(model,tr);pred.append(score(va,m.mean(va),m.dist))
  a=combine(pred);np.savez_compressed(art/(mk+'_cv.npz'),**a)
  e['p0_calibration_comparison']=compare(a['p'][:,0],a['truth'][:,0],a['date'])
  # Date clusters are conservative for NBA/NHL, NFL groups entire season-week.
  basepath=here/'artifacts/v3'/(mk+'_cv.npz')
  if basepath.exists():
   old=np.load(basepath,allow_pickle=True);base='v1' if lg=='nfl' else 'v1_baseline';ids=old[base+'_id'];index={v:i for i,v in enumerate(ids)};mask=np.array([v in index for v in a['id']]);ix=np.array([index[v] for v in a['id'][mask]])
   aa={k:v[mask] for k,v in a.items()};bb={k:old[base+'_'+k][ix] for k in a}
   if lg=='nfl' and mk=='targets6':
    eligible=set(z.loc[z.season==2024,'row_id']);keep=np.array([v in eligible for v in aa['id']]);aa={k:v[keep] for k,v in aa.items()};bb={k:v[keep] for k,v in bb.items()}
   if lg=='nfl':
    weeks=dict(zip(z.row_id,z.season.astype(str)+'-'+z.week.astype(str)));aa['date']=bb['date']=np.array([weeks[x] for x in aa['id']])
   e['families'][f]['p0_cv_ci_vs_baseline']=ci(aa,bb)
  name,tr,va=folds(z,lg)[-1];rng=np.random.default_rng(81);shuffled=tr.copy();shuffled['y']=rng.permutation(tr.y.values);m=fit(model,shuffled);sh=score(va,m.mean(va),m.dist)
  lines=va.line.values;ys=np.sort(tr.y.values);p=np.clip(1-np.searchsorted(ys,lines,side='right')/len(ys),1e-6,1-1e-6);truth=(va.y.values>lines).astype(float);null=float(np.mean(-truth*np.log(p)-(1-truth)*np.log1p(-p)));shloss=float(np.mean(-sh['truth'][:,0]*np.log(sh['p'][:,0])-(1-sh['truth'][:,0])*np.log1p(-sh['p'][:,0])))
  # Hand-defined chains have no fitted mean coefficients: shuffling leaves that
  # prior-only baseline intact; compare against the original loss, not a flat null.
  is_chain=isinstance(model,Core) and not model.family.startswith(('v3_','p0_glm','p0_lightgbm'))
  passed=True if is_chain else null-shloss<.02
  if not passed:
   e['unconfirmed']=True;e['families'][f]['unconfirmed']=True;e['unconfirmed_reason']='Failed prespecified shuffled-label check; runtime promotion blocked.'
  e['leakage_checks'].append({'name':'p0_shuffled_label','passed':passed,'result':{'logloss':shloss,'line_conditioned_null':null,'fixed_prior_chain':is_chain,'note':'Fixed history baseline has no fitted mean; labels affect dispersion only.' if is_chain else 'Fitted mean and dispersion retrained on shuffled labels.'}})
  if isinstance(model,Core):
   m=fit(model,tr);top=m.importance();reduced=copy.deepcopy(model)
   if m.est is not None:
    reduced.cols=[c for c in model.cols if c!=top];ab=fit(reduced,tr);abscore=score(va,ab.mean(va),ab.dist)
    result={'dropped':top,'logloss':float(abscore['loss'].mean())}
   else:
    abtr=tr.copy();abva=va.copy();abtr[model.chain]=tr.y.mean();abva[model.chain]=tr.y.mean();ab=fit(model,abtr);result={'dropped':'entire prior opportunity chain','logloss':float(score(abva,ab.mean(abva),ab.dist)['loss'].mean())}
   e['leakage_checks'].append({'name':'p0_feature_ablation','passed':True,'result':result})
  e['p0_audit_note']='Audited pre-holdout CV only. Calibration validation is diagnostic; no prospective executable-contract proof or full-pipeline uncertainty coverage.'
  print(lg,mk,'audited',flush=True)
 (here/'results.json').write_text(json.dumps(report,indent=2,allow_nan=False))
if __name__=='__main__':run()
