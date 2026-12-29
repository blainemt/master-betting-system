"""Sparse as-of game-line repair, separate preregistration. No live writes."""
import json,pickle
import numpy as np
from scipy.special import logit,expit
from b_run import *


def main():
 data=pickle.loads((OUT/'B_inputs.pkl').read_bytes());train=data['train'];pred=json.loads((OUT/'B_predictions.json').read_text());cal=data['cal'];cols=[9,10,11,12];params={};ex=Counter();variants=['game_lines_daily','combined_daily_lines']
 # Training game's start comes from immutable cached boxes/schedule metadata.
 _,games,_=load_boxes()
 for cut in sorted({r['cut'] for r in pred}):
  first=min(dt(r['first']) for r in pred if r['cut']==cut)
  tr=[r for r in train if r['date']<cut and r['known_lines'] and dt(games[r['event']]['start'])+timedelta(hours=4)<first]
  ng=len({r['event'] for r in tr})
  if len(tr)<200 or ng<10:params[cut]=dict(n=len(tr),games=ng,eligible=False);continue
  x=np.array([r['x'] for r in tr]);mu=np.array([r['mu'] for r in tr]);y=np.clip((np.array([r['actual'] for r in tr])-mu)/np.maximum(mu,1),-3,3);ws=[]
  for j in range(len(ST)):
   xx=x[:,j][:,cols];ws.append(np.linalg.solve(xx.T@xx+100*np.eye(len(cols)),xx.T@y[:,j]).tolist())
  params[cut]=dict(eligible=True,n=len(tr),games=ng,last_train=max(r['date'] for r in tr),earliest_test=first.isoformat(),weights=ws)
  assert params[cut]['last_train']<cut
 results={};allrows=[]
 for slate in sorted({r['slate'] for r in pred}):
  tests=[r for r in pred if r['slate']==slate];first=min(dt(r['first']) for r in tests);old=[r for r in cal if r['slate']<slate and r['graded_at'] and dt(r['graded_at'])<first];cp=fc.fit(old)
  for r in tests:
   par=params[r['cut']]
   if not par['eligible']:ex[r['source']+':insufficient_earlier_line_games']+=1;continue
   if not r['known_lines']:ex[r['source']+':missing_complete_asof_lines']+=1;continue
   j=r['j'];mu=r['mu'][j];delta=float(np.clip(np.dot(np.array(r['x'][j])[cols],par['weights'][j]),-.3,.3));a=binary(mu,r['line'],j);b=binary(mu*(1+delta),r['line'],j);shift=(logit(b)-logit(a))*(1 if r['side']=='over' else -1)
   for v in variants:
    total=shift+(r['shift']['combined'] if v=='combined_daily_lines' else 0.)
    raw=float(expit(logit(np.clip(r['p'],1e-6,1-1e-6))+total));r['candidate_raw'][v]=raw;r['candidate'][v]=fc.apply(cp,dict(r,p=raw));r['shift'][v]=float(total)
   allrows.append(r)
 def passes(z):return z['brier_ci'] is not None and z['logloss_ci'] is not None and z['brier_ci'][0]>0 and z['logloss_ci'][0]>0
 for v in variants:
  rs=[r for r in allrows if r['source']=='pick_log' and abs(r['candidate'][v]-r['model_incumbent'])>1e-10];cohorts={'affected_primary':rs};panels={}
  for side in ('over','under'):
   cohorts[side]=[r for r in rs if r['side']==side]
   for stat in ST:cohorts[side+'_'+stat]=[r for r in rs if r['side']==side and r['stat']==stat]
  for day_ in sorted({r['slate'] for r in rs}):cohorts['date_'+day_]=[r for r in rs if r['slate']==day_]
  for source in ('forecast_v1','forecast_v2','frozen_list'):cohorts[source]=[r for r in allrows if r['source']==source and abs(r['candidate'][v]-r['model_incumbent'])>1e-10]
  for label,rr in cohorts.items():
   if rr:panels[label]=score(rr,v)
  saved=[r for r in rs if r['saved_cal'] is not None]
  if saved:panels['saved_calibration_comparator']=score(saved,v,'saved_cal')
  if rs:panels['saved_raw_comparator']=score([dict(r,model_incumbent=r['p'],candidate=r['candidate_raw']) for r in rs],v)
  required=[k for k in panels if k=='affected_primary' or k in ('over','under') or k.startswith(('over_','under_','date_'))];z=panels.get('affected_primary');tc=z['top10']['hit_gain_ci'] if z else None
  results[v]=dict(promoted=False,primary_joint_loss_gate=bool(z and passes(z)),metric_gate=bool(required) and all(passes(panels[k]) for k in required),archived_current_incumbent_complete=bool(rs) and len(saved)==len(rs),top10_gate=tc is not None and tc[0]>=0,panels=panels,required_panels=required,reason='Separate preregistered sparse game-line coverage repair, daily earlier-only fits; original monthly game-line coefficients were unidentifiable zeros.')
  print(v,'rows',len(rs),'Brier',z['brier_gain'] if z else None,flush=True)
 base=json.loads((OUT/'B_results.json').read_text());base['features'].update(results);base['game_line_protocol']='B_GAME_LINES_PROTOCOL.md';(OUT/'B_results.json').write_text(json.dumps(base,indent=2))
 (OUT/'B_game_lines_parameters.json').write_text(json.dumps(dict(fits=params,exclusions=dict(ex)),indent=2));(OUT/'B_game_lines_predictions.json').write_text(json.dumps(allrows,indent=1))
if __name__=='__main__':main()
