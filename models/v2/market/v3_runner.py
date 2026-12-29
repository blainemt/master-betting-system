"""League adapter for frozen CV selection and one-shot v3 holdout evaluation."""
import sys,os,json,pickle,time,hashlib
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
import pandas as pd
from v3_common import Model,Distribution,score,summary,combine,ci

def write(path,obj):path.write_text(json.dumps(obj,indent=2,allow_nan=False))
def setup(league,here):
 import v3_features as vf
 if league=='nba':
  from features import load_games,columns,STATS
  df=pd.read_pickle(here/'artifacts/v3/features.pkl') if (here/'artifacts/v3/features.pkl').exists() else vf.build3(load_games())[0];cols=columns(df);cols=[c for c in cols if c not in ['target_minutes']]
  config={k:(v,True,None) for k,v in STATS.items()};hold='2025-26';cv='2024-25';base='v1_baseline'
 elif league=='nhl':
  df=pd.read_pickle(here/'artifacts/v3/features.pkl') if (here/'artifacts/v3/features.pkl').exists() else vf.build3()[0];cols=[c for c in df if c not in ['date','season','pid','gid','asof','sog','points']];config={'player_shots_on_goal':('sog',True,None),'player_points':('points',True,None)};hold='2025';cv='2024';base='v1_baseline'
 else:
  import core
  d,g=core.load();df=pd.read_pickle(here/'artifacts/v3/features.pkl') if (here/'artifacts/v3/features.pkl').exists() else vf.enrich(core.build(d,g),d,g);cols=core.features(df);config={k:(v[0],k in ['targets6','player_receptions'],None) for k,v in core.MARKETS.items()};hold=2025;cv=2024;base='v1'
 return df,cols,config,hold,cv,base

def market_frame(df,league,mk,stat):
 if league=='nfl':
  z=df[df.market==mk].copy();z['fixed_0']=z['fixed_line'];z=z.drop(columns='fixed_line');z.loc[:,'line']=5.5 if mk=='targets6' else z.line
  z['row_id']=z.game_id.astype(str)+':'+z.player_id.astype(str);z.attrs['primary_only']=True
 else:
  z=df.copy();z['y']=z['target_'+stat] if league=='nba' else z[stat];z['line']=np.floor(z[stat+'_prior10' if league=='nba' else stat+'_10'])+.5
  if league=='nba':
   from modeling import FIXED
   fixed=FIXED[stat]
  else:fixed=[1.5,2.5,3.5] if stat=='sog' else [.5,1.5]
  for j,l in enumerate(fixed):z['fixed_'+str(j)]=l
  z['row_id']=z.gid.astype(str)+':'+z.pid.astype(str)
 return z

def folds(z,league,hold=False):
 if league=='nfl':
  seasons=[2025] if hold else range(2021,2025)
  return [(str(s),z[z.season<s],z[z.season==s]) for s in seasons]
 season=('2025-26' if hold else '2024-25') if league=='nba' else ('2025' if hold else '2024')
 if league=='nhl' and hold:return [('2025',z[z.season<'2025'],z[z.season=='2025'])]
 return [(m,z[z.date<m+'-01'],z[(z.season==season)&(z.date.str[:7]==m)]) for m in sorted(z.loc[z.season==season,'date'].str[:7].unique())]

def old_cv(z,league,mk,stat,old,here):
 """Use retained NBA predictions; reconstruct only pre-holdout v1/v2 CV elsewhere."""
 base='v1' if league=='nfl' else 'v1_baseline';chosen=old['markets'][mk]['chosen'];out={f:[] for f in set([base,chosen])}
 if league=='nba':
  from scipy.stats import nbinom,poisson
  a=np.load(here/'artifacts'/(mk+'_cv.npz'));va=pd.concat([va for _,tr,va in folds(z,league)])
  for f in out:
   # Re-score retained predictions, never refit the v2 artifacts.
   mu=a[f+'_mean'];r=a[f+'_dispersion'];dist=SavedNB(r);out[f]=score(va,mu,dist)
  return out
 if league=='nhl':
  import core
  oldcols=pickle.load(open(here/'artifacts'/(mk+'.pkl'),'rb'))['features']
  for name,tr,va in folds(z,league):
   models=core.fit_all(tr,oldcols,stat);p=core.predict(models,va,oldcols,stat)
   for f in out:
    mu,alpha=p[f];out[f].append(score(va,mu,SavedNB(np.full(len(va),1/alpha if alpha>0 else np.inf))))
 else:
  import core
  oldcols=pickle.load(open(here/'artifacts'/(mk+'.pkl'),'rb')).cols
  for name,tr,va in folds(z,league):
   for f in out:
    m=core.Model(f,mk,oldcols).fit(tr);mu=m.mean(va)
    # Preserve old probability and residual distribution, score CRPS by integration.
    out[f].append(old_nfl_score(m,va))
 return {f:combine(v) for f,v in out.items()}
class SavedNB:
 def __init__(self,r):self.r=np.asarray(r)
 def sf(self,l,mu):
  from scipy.stats import nbinom,poisson
  r=self.r[:,None] if np.ndim(mu)==2 else self.r
  with np.errstate(invalid='ignore'):p=nbinom.sf(np.floor(l),r,r/(r+mu))
  return np.where(np.isinf(r),poisson.sf(np.floor(l),mu),p)
 def logscore(self,y,mu):
  from scipy.stats import nbinom,poisson
  with np.errstate(invalid='ignore'):p=nbinom.logpmf(y,self.r,self.r/(self.r+mu))
  return -np.where(np.isinf(self.r),poisson.logpmf(y,mu),p)
 def crps(self,y,mu):
  from scipy.stats import nbinom,poisson
  with np.errstate(invalid='ignore'):end=np.where(np.isinf(self.r),poisson.ppf(.999999,mu),nbinom.ppf(.999999,self.r,self.r/(self.r+mu)))
  total=np.zeros(len(mu))
  for k in range(int(max(np.max(y),np.nanmax(end)))+1):total+=(1-self.sf(np.full(len(mu),k),mu)-(y<=k))**2
  return total

def old_nfl_score(m,d):
 from scipy.stats import norm
 mu=m.mean(d);lines=np.column_stack([d.line.values,d.fixed_0.values]);p=np.column_stack([m.prob(d,lines[:,i]) for i in range(2)]);y=d.y.values;truth=(y[:,None]>lines).astype(float)
 if m.count:crps=SavedNB(np.full(len(d),1/m.disp if m.disp>1e-5 else np.inf)).crps(y,mu)
 else:
  # Empirical residual CRPS, deterministic 999 points; Gaussian smoothing omitted (<1 yard).
  q=mu[:,None]+m.scale(mu)[:,None]*m.res;weights=(2*np.arange(1,len(m.res)+1)-len(m.res)-1)/len(m.res)**2
  crps=abs(q-y[:,None]).mean(1)-q@weights
 return {'date':d.date.values,'id':d.row_id.values,'loss':-truth[:,0]*np.log(p[:,0])-(1-truth[:,0])*np.log1p(-p[:,0]),'brier':(p[:,0]-truth[:,0])**2,'count':m.logscore(d),'err':abs(y-mu),'crps':crps,'p':p,'truth':truth,'mean':mu,'target':y}

def main(league,here):
 start=time.time();here=Path(here);art=here/'artifacts/v3';art.mkdir(exist_ok=True);old=json.loads((here/'results_v2.json').read_text());result=json.loads((here/'results_v2.json').read_text())
 if (art/'holdout_started.json').exists():raise SystemExit('v3 holdout was already opened; refusing a second evaluation. Use retained predictions.')
 df,cols,config,hold,cvseason,base=setup(league,here);df.to_pickle(art/'features.pkl');datecol='features_asof' if league=='nfl' else 'asof';assert (df[datecol]<df.date).all()
 selections={};allcv={};allold={};frames={};specs={};checks={}
 for mk,(stat,count,exposure) in config.items():
  z=market_frame(df,league,mk,stat);frames[mk]=z
  oldpred=old_cv(z,league,mk,stat,old,here);allold[mk]=oldpred
  candidates={}
  halves=(7,) if league=='nfl' else (3,7,14)
  for half in halves:candidates[f'v3_eb_h{half}']=(cols,f'{stat}_chain_h{half}')
  candidates['v3_glm']=(cols,f'{stat}_chain_h7');candidates['v3_lightgbm']=(cols,f'{stat}_chain_h7')
  if league=='nba':
   import v3_features as vf
   clean=[c for c in cols if c not in vf.SENSITIVE];candidates={f:(clean,ch) for f,(_,ch) in candidates.items()}
   candidates['v3_glm_availability']=(cols,f'{stat}_available_chain');candidates['v3_lightgbm_availability']=(cols,f'{stat}_available_chain')
  specs[mk]=candidates;pred={f:[] for f in candidates};fold_info=[]
  for name,tr,va in folds(z,league):
   assert tr.date.max()<va.date.min()
   fold_info.append({'fold':name,'train_n':len(tr),'test_n':len(va),'train_max_date':tr.date.max(),'test_min_date':va.date.min()})
   for f,(use,chain) in candidates.items():
    m=Model(f,use,chain,count).fit(tr);pred[f].append(score(va,m.mean(va),m.dist))
   print(league,mk,'CV',name,flush=True)
  pred={f:combine(a) for f,a in pred.items()};allcv[mk]=pred
  selection_mask=lambda a: np.isin(a['id'],z.loc[z.season==2024,'row_id'].values) if league=='nfl' and mk=='targets6' else np.ones(len(a['date']),bool)
  losses={f:float(a['loss'][selection_mask(a)].mean()) for f,a in {**oldpred,**pred}.items()}
  # All original families remain selectable using their original CV scores.
  for f,v in old['markets'][mk]['families'].items():
   if f not in losses:losses[f]=v['by_season']['2024']['logloss'] if league=='nfl' and mk=='targets6' else v['cv']['logloss']
  best=min(losses,key=losses.get);tol=.002 if league=='nfl' else .001
  simple=[f for f in losses if ('glm' in f or f.startswith('v3_eb') or f==base) and losses[f]<=losses[best]+tol]
  chosen=min(simple,key=losses.get) if simple else best
  # Choose one v3 challenger without looking at the holdout, even when v2 wins overall.
  best3=min(pred,key=lambda f:losses[f]);simple3=[f for f in pred if ('glm' in f or f.startswith('v3_eb')) and losses[f]<=losses[best3]+tol]
  challenger=min(simple3,key=losses.get) if simple3 else best3
  selections[mk]={'chosen':chosen,'v3_challenger':challenger,'scores':losses,'folds':fold_info,'simplicity_tolerance':tol}
  e=result['markets'][mk];e['v2_chosen']=old['markets'][mk]['chosen'];e['chosen']=chosen;e['v3_challenger']=challenger
  for f,a in pred.items():
   metrics,cal=summary(a);e['families'][f]={'cv':metrics,'holdout':None,'ci_vs_baseline':ci(a,oldpred[base]),'ci_vs_v2':ci(a,oldpred[e['v2_chosen']]),'calibration':cal,'selection_eligible':True}
  for f,a in oldpred.items():
   e['families'][f]['cv']['crps']=float(a['crps'].mean());e['families'][f]['v3_comparison_cv']=summary(a)[0]
  # Real shuffled-label and most-important-feature diagnostics on final CV fold.
  name,tr,va=folds(z,league)[-1];tr=tr.copy();rng=np.random.default_rng(81);tr['y']=rng.permutation(tr.y.values);use,chain=candidates[challenger]
  sm=Model('v3_glm',use,chain,count).fit(tr);sh=score(va,sm.mean(va),sm.dist)
  sorted_y=np.sort(tr.y.values);lines=np.column_stack([va.line.values]+[va[c].values for c in va if c.startswith('fixed_')]);p=np.clip(1-np.searchsorted(sorted_y,lines,side='right')/len(sorted_y),1e-6,1-1e-6);truth=(va.y.values[:,None]>lines).astype(float);null=-(truth*np.log(p)+(1-truth)*np.log1p(-p));null=float(null[:,0].mean() if league=='nfl' else null.mean())
  check=[{'name':'v3_strict_prior_dates','passed':True,'result':f'All {len(z)} provenance dates strictly earlier; all CV cutoffs asserted.'},{'name':'v3_shuffled_label','passed':bool(null-sh['loss'].mean()<.02),'result':{'logloss':float(sh['loss'].mean()),'empirical_marginal_null':null,'gain_vs_null':float(null-sh['loss'].mean()),'threshold':.02}}]
  origtr=folds(z,league)[-1][1];fit=Model(challenger,use,chain,count).fit(origtr);top=fit.importance()
  # Always run an ablation (rather than only for suspicious improvement).
  if fit.est is not None:
   reduced=[c for c in use if c!=top];ab=Model(challenger,reduced,chain,count).fit(origtr);av=score(va,ab.mean(va),ab.dist);abresult={'dropped':top,'final_cv_fold_logloss':float(av['loss'].mean())}
  else:
   abdist=Distribution().fit(origtr.y.values,np.full(len(origtr),origtr.y.mean()),count);av=score(va,np.full(len(va),origtr.y.mean()),abdist);abresult={'dropped':'entire opportunity chain (constant training mean)','final_cv_fold_logloss':float(av['loss'].mean())}
  check.append({'name':'v3_important_feature_ablation','passed':True,'result':abresult})
  if league=='nba':
   import v3_features as vf
   clean=[c for c in use if c not in vf.SENSITIVE];nochain=chain.replace('_available_chain','_chain_h7');sensitivity=[]
   for name,tr,va in folds(z,league):
    m=Model(challenger.replace('_availability',''),clean,nochain,count).fit(tr);sensitivity.append(score(va,m.mean(va),m.dist))
   a=combine(sensitivity);e['teammate_out_sensitivity']={'cv_without_feature':summary(a)[0],'ci_full_vs_removed':ci(pred[challenger],a),'holdout_without_feature':None,'note':'Retrospective appearance-derived proxy; late scratches/DNP-CD and stale roster membership introduce leakage. Clean candidate never reads current participation.'};allcv[mk]['v3_sensitivity_removed']=a
  checks[mk]=check;e['leakage_checks'].extend(check);e['v3_features']=use;e['v3_cv_folds']=fold_info
  np.savez_compressed(art/(mk+'_cv.npz'),**{f+'_'+k:v for f,a in {**oldpred,**pred}.items() for k,v in a.items()})
  print('FROZEN',league,mk,chosen,'challenger',challenger,losses[challenger],flush=True)
 write(art/'selection.json',{'frozen_at':datetime.now(timezone.utc).isoformat(),'choices':selections,'policy':'CV only; prior v2 holdout already public. New v3 holdout is evaluated once; never used to change selection.'})
 write(art/'holdout_started.json',{'started':datetime.now(timezone.utc).isoformat(),'selection_sha256':hashlib.sha256((art/'selection.json').read_bytes()).hexdigest()})
 for mk,(stat,count,_) in config.items():
  z=frames[mk];sel=selections[mk];f=sel['v3_challenger'];use,chain=specs[mk][f];holdpred=[];removed=[]
  for name,tr,va in folds(z,league,True):
   m=Model(f,use,chain,count).fit(tr);holdpred.append(score(va,m.mean(va),m.dist))
   if league=='nba':
    import v3_features as vf
    clean=[c for c in use if c not in vf.SENSITIVE];ab=Model(f.replace('_availability',''),clean,chain.replace('_available_chain','_chain_h7'),count).fit(tr);removed.append(score(va,ab.mean(va),ab.dist))
  a=combine(holdpred);e=result['markets'][mk];e['families'][f]['holdout'],e['families'][f]['holdout_calibration']=summary(a)
  # Saved NBA holdout arrays permit paired CIs without another baseline model evaluation.
  if league=='nba':
   olda=np.load(here/'artifacts'/(mk+'_holdout.npz'));holdframe=pd.concat([va for _,tr,va in folds(z,league,True)])
   for bf in set([base,e['v2_chosen']]):
    b=score(holdframe,olda[bf+'_mean'],SavedNB(olda[bf+'_dispersion']));e['families'][bf]['holdout']['crps']=float(b['crps'].mean());e['families'][f]['holdout_ci_vs_'+('baseline' if bf==base else 'v2')]=ci(a,b)
   b=combine(removed);e['teammate_out_sensitivity']['holdout_without_feature']=summary(b)[0];e['teammate_out_sensitivity']['holdout_ci_full_vs_removed']=ci(a,b)
  else:e['families'][f]['holdout_ci_note']='v2 per-row holdout predictions were not retained; paired v3-v2 holdout CI/CRPS cannot be recovered without re-evaluating old holdout models. Aggregate v2 scores retained.'
  # Date-cluster bootstrap uncertainty for absolute v3 holdout loss (no fictitious paired baseline).
  zero={**a,'loss':np.zeros(len(a['loss']))};e['families'][f]['holdout_logloss_ci']=ci(zero,a)
  payload={f+'_'+k:v for k,v in a.items()}
  if removed:payload.update({'removed_'+k:v for k,v in combine(removed).items()})
  np.savez_compressed(art/(mk+'_holdout.npz'),**payload)
  train=z[z.date<'2026-07-01'] if league!='nfl' else z[z.date<'2026-10-20']
  operational=Model(f,use,chain,count).fit(train);operational.market=mk;operational.train_max_date=train.date.max();pickle.dump(operational,open(art/(mk+'.pkl'),'wb'))
  e['v3_notes']='Mean-dependent NB dispersion fitted only on training; yards use training heteroscedastic Gaussian. Distribution fit uses in-sample means, potentially optimistic. Full count logscore is negative log probability, lower is better. CRPS lower is better. No probability recalibration. Holdout previously examined for v2; v3 challenger frozen using CV only.'
  print('HOLDOUT',league,mk,f,e['families'][f]['holdout']['logloss'],flush=True)
 result['v3']={'generated':datetime.now(timezone.utc).isoformat(),'runtime_seconds':time.time()-start,'selection':'artifacts/v3/selection.json','holdout_evaluation':'One frozen challenger per market, plus preregistered NBA feature-removal sensitivity. No retuning. Earlier v2 holdout was already examined.','limitations':['No claim of sportsbook superiority without eligible closing odds.','NHL actual starter marker is assumed to represent pregame confirmation; announcement timestamps unavailable. Daily fallback uses .900 prior until confirmed.','NHL cached summary provides SOG, not all shot attempts. Attempts/60 unavailable; SOG/60 used explicitly.','NFL FTN availability and PBP coverage recorded in raw source manifest. No invented FTN routes. Lagged weather remains a weak proxy, not a forecast.','NBA absence proxy can leak late DNP information; clean models and paired sensitivity reported.','NHL/NFL old holdout per-row forecasts missing: old holdout CRPS and paired improvement CIs unavailable.']}
 write(here/'results.json',result);write(art/'completed.json',{'completed':datetime.now(timezone.utc).isoformat()});readme(result,here)
 print('COMPLETE',league,round(time.time()-start,1),'seconds',flush=True)

def readme(r,here):
 text=(here/'README_v2.md').read_text()+'\n\n## v3 upgrade and frozen evaluation\n\n'
 text+='Run `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=2 python3 models/v2/'+r['league']+'/v3_train.py`. A persisted holdout guard refuses a second scoring run. Original v2 artifacts remain unchanged; `results_v2.json` and `README_v2.md` retain the original reports. Selection in `artifacts/v3/selection.json` is frozen before holdout scoring. `results.json` chooses among old and new families by CV with the existing simplicity tolerance; daily inference reads that choice.\n\n'
 text+='The v2 holdout was already examined. This is a frozen new-model evaluation on the same seasons, not a fresh blind holdout. All model inputs use dates strictly before the game; NBA inferred absences and NHL starter identity are explicitly permitted exceptions with availability caveats. Half-life candidates 3/7/14 appearances are compared by CV only. GLM and LightGBM learn multiplicative corrections to the EB opportunity chain. NB excess variance is exp(b0) × mean^b1, fitted by training likelihood. Yards use a training-fitted heteroscedastic Gaussian; negative-yard support is retained. Selection uses binary loss at the original scoring lines; CRPS is reported as an independent distribution diagnostic rather than tuned on holdout.\n\n'
 text+='| Market | Daily chosen | v3 challenger | CV v1 / v2 / v3 | Holdout v1 / v2 / v3 | v3 CV Brier / CRPS | v3 holdout Brier / CRPS |\n|---|---|---|---|---|---|---|\n'
 base='v1' if r['league']=='nfl' else 'v1_baseline'
 for mk,e in r['markets'].items():
  b=e['families'][base];v=e['families'][e['v2_chosen']];f=e['families'][e['v3_challenger']];text+=f"| {mk} | {e['chosen']} | {e['v3_challenger']} | {b['cv']['logloss']:.5f} / {v['cv']['logloss']:.5f} / {f['cv']['logloss']:.5f} | {b['holdout']['logloss']:.5f} / {v['holdout']['logloss']:.5f} / {f['holdout']['logloss']:.5f} | {f['cv']['brier']:.5f} / {f['cv']['crps']:.3f} | {f['holdout']['brier']:.5f} / {f['holdout']['crps']:.3f} |\n"
 text+='\nCalibration tables, date-clustered 1,000-replicate CIs, per-line metrics, feature ablations and shuffled-label results are in results.json. Positive improvement CI means baseline minus candidate loss. Holdout absolute-loss CIs are labelled separately. NHL v2 count logscore has the opposite sign from v3. NFL retains pseudo-line-only selection; fixed-line scores are separate. WR6 selection and CI comparisons should use clean 2024 only: the saved Blaine baseline trained on 2021–23.\n\n'
 for mk,e in r['markets'].items():
  f=e['families'][e['v3_challenger']];text+=f"- {mk}: CV gain vs v2 `{f['ci_vs_v2']}`; holdout loss CI `{f['holdout_logloss_ci']}`.\n"
  if 'teammate_out_sensitivity' in e:text+='  Teammate-out sensitivity: `'+json.dumps(e['teammate_out_sensitivity'])+'`.\n'
 text+='\n'+'\n'.join('- '+x for x in r['v3']['limitations'])+'\n\n'
 if r['league']=='nba':text+='Rotation absence = same latest-known team, >=20 mean minutes over prior 10 appearances, not present in target box; last appearance within 180 days prevents permanently stale members. Prior usage is FGA+.44 FTA+TO share. Conditional teammate-out rates shrink toward position/role rates with 150 minutes. Starter change is an absence-derived projection, never current starter status. Late scratches and DNP-CD leak slightly; the feature-removal comparison also removes conditional rates/chains. Position is from prior appearance; rates pool prior games by G/F/C and prior starting role. Travel uses previous venue to current city, standard time zones (DST/international venues approximate). No archived spread feature was added.\n'
 if r['league']=='nhl':text+='ES/PP/SH means use cached timeonice endpoints. PP1/PP2 proxy = top five/next five prior PP usage on team. Goalie save% shrinks with 180 saves/200 shots; actual explicit starter identity is assumed announced pregame, but historical announcement timestamps are absent and confirmation cannot be certified. A backup entering midgame is never selected by minutes. Daily unconfirmed goalies default to .900. Cached summary lacks blocked/missed attempts; the rate is SOG/60, not mislabeled attempts/60.\n'
 if r['league']=='nfl':text+='Targets = prior projected team dropbacks × snap share × shrunk targets/(snaps × prior team dropbacks). Receptions multiply an aDOT-shrunk catch rate; receiving yards multiply shrunk yards/reception. QB yards use dropbacks × shrunk Y/A. Implied total, spread and pass-rate are learned correction inputs. Opponent-adjusted EPA state has a learned coefficient, never a fixed bump. Prior target rank defines WR1/WR2; TE/RB defense uses position. PBP availability is explicit. FTN play charting does not establish complete routes and is not used as if it did. Lagged weather retained; no realized same-game weather.\n'
 text+=f"\nTraining runtime: {r['v3']['runtime_seconds']:.1f} seconds. No wager profitability established.\n";(here/'README.md').write_text(text)
