#!/usr/bin/env python3
"""Audit reconciliation selection in the already-scored historical clock replay."""
import collections, csv, gzip, json
from pathlib import Path
root=Path('research/model_continuous/round_125')
prior=json.loads((root/'live_clock_results.json').read_text())
seen=collections.defaultdict(set)
with gzip.open(root/'live_clock_rows.csv.gz','rt',newline='') as f:
 for r in csv.DictReader(f):
  k=(r['gid'],r['pid'],r['market'])
  assert r['bucket'] not in seen[k]
  seen[k].add(r['bucket'])
assert all(v=={'Q1','Q2','Q3','Q4_last6'} for v in seen.values())
retained=collections.Counter(k[2] for k in seen)
c=prior['counts']; result={}
for m in ('ast','reb','pts','tpm','pra'):
 mismatch=c.get('mismatch_'+m,0); zero=c.get('zero_prior_'+m,0); included=retained[m]
 assert 4*included==prior['by_market'][m]['n']
 denominator=included+mismatch+zero
 result[m]={'eligible_positive_minute_player_games_with_5_prior_games':denominator,'included':included,'excluded_final_pbp_box_mismatch':mismatch,'excluded_zero_prior_mean':zero,'mismatch_fraction':mismatch/denominator}
assert len({v['eligible_positive_minute_player_games_with_5_prior_games'] for v in result.values()})==1
out={'scope':'Prior round 125 historical replay; no new observations or live asks. Market mismatch is checked against final box before the zero-prior exclusion; excludes players without positive final minutes and fewer than five prior games before this denominator. These categories are selection counts, not estimates of future error or an ask edge.','markets':result,'prior_replay_rows':sum(4*x for x in retained.values()),'new_scored_snapshots':0,'new_timed_live_ask_comparisons':0}
Path('research/model_continuous/round_130/clock_selection_audit.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
