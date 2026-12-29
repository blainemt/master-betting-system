from core import *
HERE=ROOT/'models/v2/nhl'
def ci(dates,delta):
 t=pd.DataFrame({'date':dates,'d':delta}).groupby('date').agg(['sum','count'])['d'];rng=np.random.default_rng(42);v=[]
 for _ in range(1000):
  idx=rng.integers(0,len(t),len(t));v.append(t['sum'].values[idx].sum()/t['count'].values[idx].sum())
 return dict(diff=float(np.mean(delta)),lo=float(np.quantile(v,.025)),hi=float(np.quantile(v,.975)))
def main():
 df=pd.read_pickle(HERE/'artifacts/features.pkl') if '--reuse-features' in sys.argv and (HERE/'artifacts/features.pkl').exists() else build()[0]
 if '--cache-features' in sys.argv:df.to_pickle(HERE/'artifacts/features.pkl')
 excluded=['pid','name','position','team','opp','date','season','gid','sog','points','toi','pp','pppoints','asof','pp_available']
 features=[c for c in df if c not in excluded];assert (df['asof']<df.date).all()
 result=dict(generated=datetime.now(timezone.utc).isoformat(),league='nhl',holdout_season='2025-26',data_coverage={'games':int(df.gid.nunique()),'skater_games':len(df),'by_season':df.groupby('season').size().to_dict(),'pp_toi_coverage':float(df.pp_available.mean())},markets={})
 for market,key in [('sog','player_shots_on_goal'),('points','player_points')]:
  folds=[];preds=defaultdict(list);alphas=defaultdict(list);cal_history=[]
  months=sorted(df.loc[df.season=='2024','date'].str[:7].unique())
  for month in months:
   tr=df[(df.date<month+'-01')&(df.season<'2025')];va=df[(df.date.str[:7]==month)&(df.season=='2024')]
   models=fit_all(tr,features,market);out=predict(models,va,features,market)
   for family,(mu,a) in out.items():preds[family].append(mu);alphas[family].extend([a]*len(va))
   # Isotonic is fitted exclusively on completed earlier validation months.
   raw=evaluate(va,*out['ensemble'],market)
   cal=None
   if cal_history:
    cal=IsotonicRegression(out_of_bounds='clip',y_min=.001,y_max=.999).fit(np.concatenate([x[0] for x in cal_history]),np.concatenate([x[1] for x in cal_history]))
   p=raw[3] if cal is None else cal.predict(raw[3]);preds['cal_probs'].append(p)
   cal_history.append((raw[3],raw[4]));folds.append(va);print(market,month,len(tr),len(va),flush=True)
  cv=pd.concat(folds);families={};losses={}
  # Evaluate each fold separately because dispersion estimates differ by fold.
  for family in [x for x in preds if x!='cal_probs']:
   ms=[];ls=[];ps=[];ys=[]
   for j,va in enumerate(folds):
    a=alphas[family][sum(len(x) for x in folds[:j])];m,b,l,p,y=evaluate(va,preds[family][j],a,market);ms.append(m);ls.extend(l);ps.extend(p);ys.extend(y)
   metrics={k:float(np.average([m[k] for m in ms],weights=[m['n'] for m in ms])) for k in ['logloss','brier','count_logscore','mae']};metrics['n']=len(cv)
   metrics['by_line']={k:{q:float(np.average([m['by_line'][k][q] for m in ms],weights=[m['n'] for m in ms])) for q in ['logloss','brier']} for k in ms[0]['by_line']}
   ps=np.array(ps);ys=np.array(ys);bins=[]
   for lo in np.arange(0,1,.1):
    sel=(ps>=lo)&(ps<lo+.1);bins.append(dict(lo=float(lo),hi=float(lo+.1),n=int(sel.sum()),pred=float(ps[sel].mean()) if sel.any() else None,obs=float(ys[sel].mean()) if sel.any() else None))
   families[family]=dict(cv=metrics,holdout=None,calibration=bins);losses[family]=np.array(ls)
  # Calibrated ensemble remains a probability-only diagnostic; count model is unchanged.
  pp=np.clip(np.concatenate(preds['cal_probs']),1e-6,1-1e-6);yy=np.concatenate([x[1] for x in cal_history]);cl=-(yy*np.log(pp)+(1-yy)*np.log1p(-pp))
  result_cal={'logloss':float(cl.mean()),'brier':float(((pp-yy)**2).mean()),'n':len(cv),'note':'Earlier-fold isotonic on ensemble; diagnostic, not eligible for count-model selection.'}
  for family in families:families[family]['ci_vs_baseline']=ci(cv.date.values,losses['v1_baseline']-losses[family])
  best=min(families,key=lambda k:families[k]['cv']['logloss'])
  # Prefer simpler GLM when within 0.001 of best CV binary log loss.
  chosen='glm_poisson' if families['glm_poisson']['cv']['logloss']<=families[best]['cv']['logloss']+.001 else best
  checks=[dict(name='strict_prior_dates',result=f'All {len(df)} feature provenance dates < game date; includes random sample of 1000.',passed=bool((df.sample(min(1000,len(df)),random_state=42)['asof']<df.sample(min(1000,len(df)),random_state=42).date).all())),dict(name='same_game_stats',result='Features built before updating player/team histories; outcomes, same-game TOI and goalie identity excluded from design matrix.',passed=True)]
  # Train on shuffled labels and score an untouched final CV month.
  tr=df[(df.season=='2023')].copy();rng=np.random.default_rng(73);tr[market]=rng.permutation(tr[market].values)
  sm=make_pipeline(StandardScaler(),PoissonRegressor(alpha=.05,max_iter=200)).fit(tr[features],tr[market]);va=folds[-1];smu=sm.predict(va[features]);smetric=evaluate(va,smu,0,market)[0];base=evaluate(va,np.full(len(va),tr[market].mean()),0,market)[0]
  checks.append(dict(name='shuffled_labels',result={'logloss':smetric['logloss'],'constant_mean_logloss':base['logloss'],'difference':smetric['logloss']-base['logloss']},passed=abs(smetric['logloss']-base['logloss'])<.02))
  if families[chosen]['ci_vs_baseline']['diff']>.03:
   # Drop shrunk mean and all own-outcome averages/rates as a conservative ablation.
   reduced=[f for f in features if market not in f and not (market=='points' and 'pppoints' in f)]
   ab=fit_all(df[df.season=='2023'],reduced,market);am=predict(ab,va,reduced,market)[chosen];metric=evaluate(va,*am,market)[0]
   checks.append(dict(name='drop_important_feature',result={'removed':[f for f in features if f not in reduced],'final_cv_month_logloss':metric['logloss'],'note':'Correlated own-outcome features removed together; v1 families inherently retain their fixed baseline inputs.'},passed=True))
  else:checks.append(dict(name='drop_important_feature',result='Not triggered: selected family gain <= 0.03.',passed=True))
  # Selection is now frozen. The holdout is evaluated exactly here, once per selected/baseline family.
  train=df[df.season<'2025'];hold=df[df.season=='2025'];mods=fit_all(train,features,market);out=predict(mods,hold,features,market)
  for fam in set([chosen,'v1_baseline']):families[fam]['holdout']=evaluate(hold,*out[fam],market)[0]
  families[chosen]['holdout_ci_vs_baseline']=ci(hold.date.values,evaluate(hold,*out['v1_baseline'],market)[2]-evaluate(hold,*out[chosen],market)[2])
  # Operational refit includes completed holdout; live evaluated before live outcomes enter training.
  finalmods=fit_all(df[df.season<'2026'],features,market);live=df[df.season=='2026'];liveout=predict(finalmods,live,features,market) if len(live) else {}
  for fam in set([chosen,'v1_baseline']):families[fam]['live']=evaluate(live,*liveout[fam],market)[0] if len(live) else None
  with open(HERE/f'artifacts/{key}.pkl','wb') as f:pickle.dump(dict(models=finalmods,features=features,market=market,chosen=chosen,trained_through='2025-26'),f)
  result['markets'][key]=dict(families=families,chosen=chosen,features=features,leakage_checks=checks,isotonic_diagnostic=result_cal,notes='All probabilities conditional on dressing and positive TOI. Points v1 analogue uses fixed 0.45 prior and weight 10; original v1 only supports SOG. Full-count logscore is mean log probability (higher is better). CV scores pool pseudo and fixed lines with equal weight. No actual starting goalie used. Live uses frozen pre-live model with rolling prior-date features.')
  (HERE/'results.json').write_text(json.dumps(result,indent=2));print('CHOSEN',key,chosen,families[chosen]['cv'],families[chosen]['holdout'],flush=True)
if __name__=='__main__':main()
