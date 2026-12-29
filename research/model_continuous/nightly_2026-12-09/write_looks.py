import json,os
from pathlib import Path
O=Path(__file__).resolve().parent;R=Path('/workspace/master-betting');look=[]
def add(sample,variant,n,datum):
 if datum is None:return
 look.append({'round':'nightly_2026-12-09','sample_id':sample,'variant':variant,'n':n,'effect':datum.get('mean',datum.get('value')),'ci':datum.get('ci95')})
f=json.loads((O/'fatigue_results.json').read_text())
for k,r in f['closing'].items():add('cbb_2027_close_residual_'+k,'fatigue_minus_close_mse',r['n'],r['delta_mse_date'])
for k,r in f['quotes'].items():
 for metric in ('brier','log_loss'):add('cbb_2027_shadow_ladders_'+k,'fatigue_minus_anchor_'+metric,r['n'],r[metric]['date'])
h=json.loads((O/'health_results_refreshed.json').read_text())
for k,v in h['segments'].items():
 for metric in ('brier_delta','log_loss_delta'):add('tracker_selected_dec03_08_'+k,metric,v['latest']['n'],v['latest'][metric])
 for metric,d in v.get('change_latest_minus_prior',{}).items():add('tracker_latest_prior_'+k,metric,v['latest']['n'],d)
g=json.loads((O/'recorder_health.json').read_text())
for k,v in g['segments'].items():
 for metric in ('bd','ld'):
  add('reconstructed_dec02_08_'+k,metric+'_model_minus_ask',v['latest']['n'],v['latest'][metric]);add('reconstructed_latest_prior_'+k,metric+'_change',v['latest']['n'],v['latest_minus_prior'][metric])
a=json.loads((O/'prior_calibration_results_refreshed.json').read_text())
for name,z in a.items():
 for k,v in z['input_increment_dec04_to_dec08'].items():
  if v:
   for met in ('bd','ld'):add('calibration_'+name+'_matched_increment_'+k,met+'_candidate_minus_ask',v['n'],v[met])
n=json.loads((O/'nhl_forward_result.json').read_text())
for k,v in n['selected'].items():
 add('nhl_regime_2026020460_'+k,'forward_brier_candidate_minus_ask',1,{'mean':v['brier_delta'],'ci95':None});add('nhl_regime_2026020460_'+k,'forward_logloss_candidate_minus_ask',1,{'mean':v['log_loss_candidate']-v['log_loss_ask'],'ci95':None})
blob=''.join(json.dumps(x,sort_keys=True,allow_nan=False)+'\n' for x in look);(O/'look_append.jsonl').write_text(blob)
print('rendered',len(look),'look records; prior run already appended to shared ledger')
