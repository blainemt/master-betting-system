#!/usr/bin/env python3
"""Write proposed append-only look ledger entries; never alter the shared ledger."""
import json
from pathlib import Path
O=Path(__file__).resolve().parent;read=lambda p:json.loads((O/p).read_text());rows=[]
def emit(sample,variant,n,effect,ci,scope):rows.append({'round':'nightly_deep_2026-12-04','sample_id':sample,'variant':variant,'n':n,'effect':effect,'ci':ci,'scope':scope})
t=read('ticket_results.json')
for k,v in t['dec03_unique_segments'].items():
 p=v.get('production');sample='dec03_final_ticket_sides_exp180_overlap_'+k.replace('|','_')
 if not p:continue
 for i,metric in enumerate(('brier','logloss')):emit(sample,'production_minus_ask_'+metric,p['n'],p[metric+'_minus_ask'],p['ci95'][i] if p['ci95'] else None,'selected, one date, game cluster, exposed')
s=read('snapshot_results.json')
for source in ('tracker','quote_logger'):
 for k,v in s[source]['segments'].items():
  for i,metric in enumerate(('brier','ll')):emit('dec03_'+source+'_'+k.replace('|','_'),'model_minus_ask_'+metric,v['n'],v[metric+'_minus_ask'],v['game_ci95'][i] if v['game_ci95'] else None,'one date, game cluster, overlap with tickets and shadow; exposed')
for k,v in read('tracker_live_mapping.json').items():
 for i,metric in enumerate(('brier','logloss')):emit('dec03_tracker_live_family_'+k.replace('|','_'),'promoted_mapping_minus_ask_'+metric,v['n'],v[metric+'_minus_ask'],v['game_ci95'][i] if v['game_ci95'] else None,'actual logged mapping, selected tracker, one date, game cluster')
a=read('analysis_results.json')
for k,v in a['health'].items():
 if not v.get('latest'):continue
 z=v['latest']
 for i,metric in enumerate(('brier','ll')):emit('nightly_rolling_'+k.replace('|','_')+'_'+z['dates'][0]+'_'+z['dates'][-1],'model_minus_ask_'+metric,z['n'],z[metric],z['ci95'][i] if z['ci95'] else None,'date-cluster; exposed replay')
for k,v in read('cbb_prereg_results.json')['sets'].items():
 for fam,z in v['segments'].items():
  for i,metric in enumerate(('brier','ll')):emit('cbb_shadow_20261203_'+fam,'candidate_'+k+'_minus_ask_'+metric,z['n'],z[metric],z['game_ci95'][i] if z['game_ci95'] else None,'one date, game cluster, unaudited matched-input candidate, exposed')
epath=O/'experiment_results.json'
if epath.exists():
 e=read('experiment_results.json')
 for market,v in e.get('price_comparison_2026',{}).items():
  z=v['vs_ask']
  if not z:continue
  for i,metric in enumerate(('brier','ll')):emit('nhl_regime_202627_recorder_'+market,'outcome_only_minus_ask_'+metric,z['n'],z[metric],z['date_ci95'][i] if z['date_ci95'] else None,'date cluster, previously exposed historical prices')
(O/'look_append.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows));print('proposed looks',len(rows))
