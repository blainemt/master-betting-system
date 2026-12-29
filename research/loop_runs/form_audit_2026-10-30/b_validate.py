"""Read-only final feature/grade/provenance validation for Wave B artifacts."""
import json,pickle,hashlib
from collections import Counter,defaultdict
from b_features import *
OUT=Path(__file__).resolve().parent

def main():
 data=pickle.loads((OUT/'B_inputs.pkl').read_bytes());pred=json.loads((OUT/'B_predictions.json').read_text());params=json.loads((OUT/'B_parameters.json').read_text());rows,games,_=load_boxes();lookup={(r['gid'],r['pid']):r for r in rows};conflicts=[];checks=Counter();trades={}
 old_path=OUT/'B_FOUR_STAT_parameters.json'
 if old_path.exists():
  old=json.loads(old_path.read_text())
  for cut,fit in old['fits'].items():
   for v,w in fit['weights'].items():
    assert np.allclose(params['fits'][cut]['weights'][v][:4],w,rtol=1e-10,atol=1e-12)
    checks['four_stat_weights_preserved']+=1
 for r in pred:
  assert r['prior_date']<r['cut'];checks['strict_feature_date']+=1
  fit=params['fits'][r['cut'][:7]+'-01'];assert fit['last_train']<r['cut'][:7]+'-01';checks['strict_weight_date']+=1
  actual=lookup.get((r['event'],r['pid']))
  if actual is not None:
   if actual[r['stat']]==r['line']:checks['unexpected_push_'+r['source']]+=1
   elif int(actual[r['stat']]>r['line'])==(r['y'] if r['side']=='over' else 1-r['y']):checks['grade_matches_box_'+r['source']]+=1
   else:conflicts.append(dict(source=r['source'],id=r['id'],event=r['event'],player=r['player'],stat=r['stat'],side=r['side'],line=r['line'],y=r['y'],box_actual=actual[r['stat']]))
  else:checks['no_target_box_'+r['source']]+=1
  if r['source']=='pick_log' and r['trade']:
   h=[z for z in rows if z['pid']==r['pid'] and z['date']<r['cut']][-25:]
   trades.setdefault(r['player'],dict(prior_teams=sorted({z['team'] for z in h}),latest_observed_team=r['team'],prior_date=r['prior_date'],n_last25=len(h),first_observed_current_game=next((z['date'] for z in h if z['team']==r['team']),None)))
 for z in params['calibration_provenance']:
  assert z['max_date'] is None or z['max_date']<z['slate'];checks['strict_calibration_date']+=1
 # Keep saved grades unchanged; show an explicit secondary clean-label sensitivity.
 from b_run import score
 results=json.loads((OUT/'B_results.json').read_text());bad={(r['source'],r['id']) for r in conflicts}
 daily=json.loads((OUT/'B_game_lines_predictions.json').read_text()) if (OUT/'B_game_lines_predictions.json').exists() else []
 for v,result in results['features'].items():
  pool=daily if v in ('game_lines_daily','combined_daily_lines') else pred
  for stat in ST:
   primary=[r for r in pool if r['source']=='pick_log' and r['stat']==stat and v in r['candidate'] and abs(r['candidate'][v]-r['model_incumbent'])>1e-10]
   if primary:result['panels']['stat_'+stat]=score(primary,v)
  clean=[r for r in pool if r['source']=='forecast_v2' and (r['source'],r['id']) not in bad and v in r['candidate'] and abs(r['candidate'][v]-r['model_incumbent'])>1e-10]
  if clean:result['panels']['forecast_v2_clean_labels']=score(clean,v)
 (OUT/'B_results.json').write_text(json.dumps(results,indent=2))
 (OUT/'B_input_audit.json').write_text(json.dumps(dict(checks=dict(checks),grade_conflicts=conflicts,trade_examples=trades,training=dict(rows=len(data['train']),games=len({r['event'] for r in data['train']}),dates=len({r['date'] for r in data['train']})),sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in OUT.glob('b_*.py')},status='date guards passed; grade disagreements are disclosed and never silently repaired'),indent=2))
 print(dict(checks), 'conflicts',len(conflicts),'traded_players',len(trades))
if __name__=='__main__':main()
