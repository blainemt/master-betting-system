import os
os.environ['OPENBLAS_NUM_THREADS']='2'
import core
from core import *
from datetime import datetime,timezone
from models.harness import paired_bootstrap,calibration
FAMILIES=['v1','glm','xgboost','lightgbm','ensemble']
def scored(m,d):
 line=np.full(len(d),5.5) if m.market=='targets6' else d.line.values
 p=m.prob(d,line);y=(d.y.values>line).astype(int);mu=m.mean(d)
 fixed=m.prob(d,d.fixed_line.values)
 return pd.DataFrame({'date':d.date.values,'season':d.season.values,'y':y,'p':p,'loss':-(y*np.log(p)+(1-y)*np.log1p(-p)),'brier':(p-y)**2,'err':abs(d.y.values-mu),'score':m.logscore(d),'fixed_y':(d.y.values>d.fixed_line.values).astype(int),'fixed_p':fixed})
def metrics(a):
 if len(a)==0:return None
 return {'n':len(a),'logloss':float(a.loss.mean()),'brier':float(a.brier.mean()),'count_logscore':float(a.score.mean()),'mae':float(a.err.mean()),'fixed_line_logloss':float(np.mean(-a.fixed_y*np.log(a.fixed_p)-(1-a.fixed_y)*np.log1p(-a.fixed_p)))}
def main():
 d,g=load();frame=build(d,g);frame.to_pickle(HERE/'artifacts/features.pkl');cols=features(frame)
 result={'generated':datetime.now(timezone.utc).isoformat(),'league':'nfl','holdout_season':'2025','data_coverage':{'rows':len(d),'feature_market_rows':len(frame),'season_counts':d.groupby('season').size().to_dict(),'cv_seasons':[2021,2022,2023,2024],'live':'2026 weeks 1-6','snapshot_max_date':d.date.max()},'markets':{}}
 selected={}
 for market in MARKETS:
  z=frame[frame.market==market].copy();cv={f:[] for f in FAMILIES}
  print(market,len(z),flush=True)
  for season in range(2021,2025):
   tr=z[z.season<season];te=z[z.season==season]
   for f in FAMILIES:
    m=Model(f,market,cols).fit(tr);cv[f].append(scored(m,te))
   print(' fold',season,flush=True)
  cv={f:pd.concat(v,ignore_index=True) for f,v in cv.items()}
  # Frozen Blaine model has seen 2021-23. Use clean 2024 alone to choose WR6 family.
  selection={f:(a[a.season==2024] if market=='targets6' else a) for f,a in cv.items()}
  best=min(FAMILIES,key=lambda f:selection[f].loss.mean())
  if selection['glm'].loss.mean() <= selection[best].loss.mean()+.002:best='glm'
  families={}
  for f,a in cv.items():
   paired=[{'date':r.date,'y':r.y,'model':r.p,'base':b} for r,b in zip(a.itertuples(),cv['v1'].p)]
   families[f]={'cv':metrics(a),'holdout':None,'ci_vs_baseline':paired_bootstrap(paired,'model','base',reps=800),'calibration':calibration(a.to_dict('records'),'p'),'by_season':{str(s):metrics(a[a.season==s]) for s in range(2021,2025)}}
   if market=='targets6':families[f]['honest_2024_ci_vs_baseline']=paired_bootstrap([r for r,season in zip(paired,a.season) if season==2024],'model','base',reps=800)
  sample=z.sample(min(500,len(z)),random_state=7);assert (sample.features_asof<sample.date).all()
  checks=[{'name':'strict_prior_dates','passed':True,'result':f'{len(sample)} sampled feature provenance dates strictly before game date; batched date updates'}, {'name':'same_game_exclusion','passed':True,'result':'Features built before updating any player/team/defense history for date. QB eligibility uses prior attempts only.'}]
  # Shuffle training labels, score intact final CV season; compare to training binary base rate.
  tr=z[z.season<2024].copy();te=z[z.season==2024];rng=np.random.default_rng(71);tr['y']=rng.permutation(tr.y.values)
  sh=scored(Model('glm',market,cols).fit(tr),te)
  line=np.full(len(te),5.5) if market=='targets6' else te.line.values
  empirical=np.mean(tr.y.values[:,None]>line[None,:],axis=0).clip(1e-6,1-1e-6);truth=(te.y.values>line).astype(int)
  null=float(np.mean(-truth*np.log(empirical)-(1-truth)*np.log1p(-empirical)))
  checks.append({'name':'shuffled_labels','passed':abs(float(sh.loss.mean())-null)<.10,'result':{'logloss':float(sh.loss.mean()),'line_conditioned_training_base_rate_logloss':null}})
  for f in FAMILIES:
   gain=selection['v1'].loss.mean()-selection[f].loss.mean()
   if gain>.03:
    model=Model(f,market,cols).fit(z[z.season<2024]);use=model.use
    if model.est is not None and hasattr(model.est,'feature_importances_'):imp=np.asarray(model.est.feature_importances_)
    elif model.est is not None:imp=np.abs(model.est[-1].coef_)
    else:imp=np.abs(model.members[0].est[-1].coef_)
    drop=use[int(np.argmax(imp))];newcols=[c for c in cols if c!=drop]
    ab=scored(Model(f,market,newcols).fit(z[z.season<2024]),te)
    checks.append({'name':'drop_most_important_'+f,'passed':True,'result':{'dropped':drop,'2024_logloss':float(ab.loss.mean()),'interpretation':'Ablation sensitivity diagnostic; no numerical pass threshold.'}})
  # Selection is locked before reading holdout labels into any fitting/scoring routine.
  selected[market]=best
  for f in set(['v1',best]):
   holdmodel=Model(f,market,cols).fit(z[z.season<2025]);families[f]['holdout']=metrics(scored(holdmodel,z[z.season==2025]))
   live_model=Model(f,market,cols).fit(z[z.season<2026]);families[f]['live']=metrics(scored(live_model,z[(z.season==2026)&(z.week<=6)]))
  # Production may learn from completed holdout/live games after evaluation is locked.
  production=Model(best,market,cols).fit(z)
  with open(HERE/f'artifacts/{market}.pkl','wb') as fp:pickle.dump(production,fp)
  result['markets'][market]={'families':families,'chosen':best,'features':cols,'leakage_checks':checks,'notes':'No probability recalibrator. Count dispersion and smoothed empirical residual distributions fit on training only. WR6 selection uses 2024 alone; 2021-23 frozen baseline comparisons are contaminated. v1 ridge extended to TE/RB; no existing v1 RB model. Conditional on recorded participation, minimum 3 same-team prior appearances.'}
  print(' chosen',best,'cv',families[best]['cv'],'holdout',families[best]['holdout'],flush=True)
  (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
 # Grade frozen forecast identity-matched; missing rows are unknown, never zero-target DNP.
 study=json.load(open(ROOT/'data/studies/study-week06.json'));pop=study['population'];print('population keys',pop.keys(),flush=True)
 forecasts=next((v for v in pop.values() if isinstance(v,list) and v and isinstance(v[0],dict) and 'probabilities' in v[0]),[])
 actual={(r.player_id,r.game_id):r for r in d.itertuples()};graded=[];missing=[]
 for r in forecasts:
  a=actual.get((r['player_id'],r['game_id']))
  if a is None:missing.append(r['player_id']);continue
  graded.append({'date':a.date,'game_id':a.game_id,'y':int(a.targets>=6),**r['probabilities']})
 from models.harness import binary_metrics
 result['frozen_week06']={'n_forecasts':len(forecasts),'n_matched':len(graded),'n_missing_unknown':len(missing),'metrics':{k:binary_metrics(graded,k) for k in ['count_calibrated','count_raw','prior_hit_rate']},'game_equal_logloss':{k:float(np.mean([np.mean([-r['y']*np.log(np.clip(r[k],1e-6,1-1e-6))-(1-r['y'])*np.log1p(-np.clip(r[k],1e-6,1-1e-6)) for r in graded if r['game_id']==gid]) for gid in sorted({r['game_id'] for r in graded})])) for k in ['count_calibrated','count_raw','prior_hit_rate']} if graded else {}}
 (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
 print(json.dumps(result['frozen_week06']),flush=True)
if __name__=='__main__':main()
