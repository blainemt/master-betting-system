#!/usr/bin/env python3
"""Recalculate saved shot corrections and box reconciliation independently."""
import collections, csv, gzip, json
from pathlib import Path
import pandas as pd
R=Path('research/model_continuous/round_157')
source=Path('research/model_continuous/round_153')
games=set(json.loads((source/'shot_crosscheck.json').read_text())['sample_game_ids'])
changes=collections.defaultdict(collections.Counter); count=collections.Counter()
with gzip.open(source/'shot_crosscheck_rows.jsonl.gz','rt') as f:
 for line in f:
  s=json.loads(line); assert s['gid'] in games
  count['made_shots']+=1
  if s['match_count']==1 and s.get('score_value') in (1,2,3):
   count['unique_structured']+=1; count['changed_shots']+=int(s['parser_value']!=s['score_value'])
   changes[(s['gid'],s['athlete'])]['pts']+=s['score_value']-s['parser_value']
   changes[(s['gid'],s['athlete'])]['tpm']+=int(s['score_value']==3)-int(s['parser_value']==3)
  else: count['unusable']+=1
prior={}
with gzip.open('research/model_continuous/round_151/reconciliation_rows.csv.gz','rt',newline='') as f:
 for r in csv.DictReader(f):
  if r['gid'] in games: prior[(r['gid'],r['pid'],r['market'])]=int(r['excluded'])
boxes=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','pts','reb','ast','tpm']]
boxes['gid']=boxes.gid.astype(str); boxes['pid']=boxes.pid.astype(str); boxes=boxes[boxes.gid.isin(games)].set_index(['gid','pid'],verify_integrity=True)
fields={'pts':['pts'],'reb':['reb'],'ast':['ast'],'tpm':['tpm'],'pra':['pts','reb','ast']}
c=collections.defaultdict(collections.Counter); keys=set()
with gzip.open(R/'structured_rows.csv.gz','rt',newline='') as f:
 for r in csv.DictReader(f):
  key=(r['gid'],r['pid'],r['market']); assert key not in keys; keys.add(key)
  player=key[:2]; box=boxes.loc[player]
  for col in ('pts','reb','ast','tpm'):
   assert float(r['box_'+col])==float(box[col])
   assert int(r['new_'+col])-int(r['old_'+col])==changes[player][col]
  before=int(any(float(r['box_'+col])!=int(r['old_'+col]) for col in fields[key[2]]))
  after=int(any(float(r['box_'+col])!=int(r['new_'+col]) for col in fields[key[2]]))
  assert before==int(r['before_excluded'])==prior[key] and after==int(r['after_excluded'])
  for m in ('all',key[2]):c[m][(before,after)]+=1
assert keys==set(prior)
report=json.loads((R/'structured_reconciliation.json').read_text())
assert all(report['coverage'][k]==count[k] for k in ('made_shots','unique_structured','changed_shots'))
for m,group in report['groups'].items():
 x=c[m]; expected={'n':sum(x.values()),'original_included':x[0,0]+x[0,1], 'original_excluded':x[1,0]+x[1,1], 'excluded_to_included':x[1,0], 'included_to_excluded':x[0,1], 'still_excluded':x[1,1], 'still_included':x[0,0], 'after_excluded':x[0,1]+x[1,1]}
 assert group==expected,(m,group,expected)
out={'verified_keys':len(keys),'games':len(games),'made_shots':count['made_shots'],'usable_shots':count['unique_structured'],'changed_shots':count['changed_shots'],'unusable_shots':count['unusable'],'method':'Independent per-player sum of structured shot deltas, direct box file and prior reconciliation-key matching; independently recalculated all transition counts.'}
(R/'structured_verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
