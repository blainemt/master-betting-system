"""Validate frozen replay chronology, grades, coverage, null fit and stage parity."""
import json
import os
from pathlib import Path
import pickle
import resource
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.matchup_N_run import OUT,fit,loss,stamp
from engine.matchup.nba_granular import STATS,GROUPS,shifted_probability


def run():
    with (OUT/'N_INPUTS.pkl').open('rb') as file:data=pickle.load(file)
    pred=json.loads((OUT/'N_PREDICTIONS.json').read_text());fits=json.loads((OUT/'N_FITS.json').read_text())
    assertions={}
    assertions['all_features_strictly_earlier_pt']=all(r['features']['asof']<r['cut'] and r['features']['prior_date']<r['cut'] for r in pred)
    assertions['all_training_features_earlier']=all(r['features']['asof']<r['date'] and r['features']['prior_date']<r['date'] for r in data['train'])
    assertions['fit_cutoffs_strict']=all(v['last_train']<cut for cut,v in fits['count_fits'].items())
    assertions['calibration_date_and_grade_embargo']=all((not f['max_date'] or f['max_date']<f['date']) and (not f['max_grade'] or stamp(f['max_grade'])<stamp(f['capture'])) for f in fits['calibration'])
    starts={r['event']:r['start'] for r in data['train']}
    assertions['all_receipts_pregame']=all(r['event_id'] in starts and stamp(r['capture'])<stamp(starts[r['event_id']]) for r in pred)
    assertions['no_final_box_grades_in_earlier_fits']=all(stamp(f['capture'])<stamp(data['inventory']['extracted_at']) for f in fits['calibration'])
    assertions['no_grade_conflicts_admitted']=all((r['actual']>r['line'] if r['side']=='over' else r['actual']<r['line'])==bool(r['y']) for r in pred)
    # Replaying the same common contracts must leave original-group raw probabilities unchanged.
    old=json.loads((OUT/'N_STAGE1/N_PREDICTIONS.json').read_text())
    def key(r):return (r['route'],r['event_id'],r['player'],r['market'],r['line'],r['side'])
    lookup={key(r):r for r in pred};original=('role_defense','style_interaction','opportunity','foul_exposure','rotation_distribution','schedule_interaction','archetype_history','combined','minutes_mixture')
    diffs=[abs(a['candidate_raw'][g]-lookup[key(a)]['candidate_raw'][g]) for a in old if key(a) in lookup for g in original]
    assertions['original_candidates_not_retuned']=max(diffs,default=0)<1e-12
    cutoff=max(fits['count_fits']);shuffled=fit(data['train'],[cutoff],shuffle=True)[cutoff]
    rows=[r for r in pred if r['route']=='pick_log_raw' and r['cut'][:7]+'-01'==cutoff]
    a=[];b=[];y=[]
    os.environ['NBA_MATCHUP_N_COMBINED']='1'
    for r in rows:
        j=STATS.index(r['stat']);f=r['features'];cols=list(GROUPS['combined']);delta=float(np.dot(np.array(f['x'][j])[cols],shuffled['weights']['combined'][j]))
        a.append(r['p']);b.append(shifted_probability(r['p'],f['mu'][j],r['line'],r['stat'],r['side'],'combined',delta));y.append(r['y'])
    a,b,y=map(np.array,(a,b,y))
    null=dict(n=len(y),brier_gain=float(np.mean((a-y)**2-(b-y)**2)),logloss_gain=float(np.mean(loss(y,a)-loss(y,b))),
              note='Permutation of earlier count residual labels only; anchored saved probabilities remain informative. This null is not expected to become a .693 probability forecast. No parameters selected from it.')
    q1=json.loads((OUT/'N_INVENTORY.json').read_text())['pbp'];pair_games=0;pair_rows=0;violations=0;max_team_minute_error=0.
    for line in (OUT/'N_Q1_STINTS.jsonl').open():
        game=json.loads(line);pair_games+=1
        totals={};mates={};graph={}
        for p in game['pairs']:
            pair_rows+=1
            if not 0<p['minutes']<=12+1e-8 or any(v<0 for v in p['stats']):violations+=1
            pid=p['pid'];mate=p['teammate'];totals[pid]=totals.get(pid,0)+p['minutes'];mates.setdefault(pid,set()).add(mate)
            graph.setdefault(pid,set()).add(mate);graph.setdefault(mate,set()).add(pid)
        nodes=set(graph);components=[]
        while nodes:
            todo=[nodes.pop()];component=set(todo)
            while todo:
                current=todo.pop()
                for nxt in graph[current]&nodes:
                    nodes.remove(nxt);component.add(nxt);todo.append(nxt)
            components.append(component)
        if len(components)!=2:violations+=1
        for component in components:
            mins=sum(totals.get(pid,0)/max(1,len(mates.get(pid,set()))) for pid in component)
            max_team_minute_error=max(max_team_minute_error,abs(mins-60))
        if game.get('scoreboard_checks')!=2:violations+=1
    assertions['q1_exposure_bounds']=violations==0
    assertions['q1_sixty_minutes_per_team']=max_team_minute_error<1e-6
    result=dict(assertions=assertions,all_passed=all(assertions.values()),matched_stage1_rows=sum(key(r) in lookup for r in old),
                original_raw_max_abs_change=max(diffs,default=0),n_test_rows=len(pred),n_train_rows=len(data['train']),
                shuffle_null=null,q1=dict(valid_games=pair_games,pair_rows=pair_rows,violations=violations,max_team_minute_error=max_team_minute_error,reasons=q1),
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                limitations=['Source correction publication timestamps absent.','4h box embargo is conservative proxy, not archived publication proof.','Current exact live serving-artifact parity is not certified.','October outcomes reused; extension exploratory.'])
    (OUT/'N_VALIDATION.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
    if not result['all_passed']:raise AssertionError('N validation failed')


if __name__=='__main__':run()
