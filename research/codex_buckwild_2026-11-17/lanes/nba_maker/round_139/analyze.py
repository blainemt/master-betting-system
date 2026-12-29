#!/usr/bin/env python3
"""Summarize registered quote metrics; no outcomes or protected inputs."""
import collections,json,random,statistics
from pathlib import Path
P=Path(__file__).resolve().parent
cohort=json.loads((P/'cohort.json').read_text());rows=cohort['intentions'];out=[]
for side in ('yes','no'):
 for rule in ('mid','mid-1','mid-2','bid+1'):
  subset=[r for r in rows if r['side']==side and r['rule']==rule]
  by=collections.defaultdict(list)
  for r in subset:by[r['game']].append(r['saving'])
  ci=None
  if len(by)>=2:
   groups=list(by.values());rng=random.Random(139139);samples=[]
   for _ in range(10000):
    draw=[rng.choice(groups) for _ in groups]; samples.append(sum(map(sum,draw))/sum(map(len,draw)))
   samples.sort();ci=[samples[249],samples[9749]]
  mean=lambda x:statistics.mean(x) if x else None
  paired=[r for r in subset if r.get('second_end')]
  stresses=[r['plus1_saving'] for r in subset if r['plus1_saving'] is not None]
  out.append({'side':side,'rule':rule,'n':len(subset),'games':len(by),'mean_saving':mean([r['saving'] for r in subset]),'saving_ci':ci,'mean_fee_stress_saving':mean([r['fee_stress_saving'] for r in subset]),'plus1_n':len(stresses),'mean_plus1_saving':mean(stresses),'paired':len(paired),'ask_down':sum(r['ask_change_cents']<0 for r in paired),'ask_up':sum(r['ask_change_cents']>0 for r in paired),'ask_unchanged':sum(r['ask_change_cents']==0 for r in paired),'strict_through':sum(r['strict_through'] for r in paired),'mean_elapsed_seconds':mean([r['elapsed_seconds'] for r in paired])})
summary={'counts':cohort['counts'],'errors':cohort['errors'],'cells':out,'economic_tests_run':0,'economic_test_slots':8,'outcomes_accessed':False}
with (P/'summary.json').open('x') as f:json.dump(summary,f,indent=2,sort_keys=True,allow_nan=False)
print(json.dumps(summary,indent=2))
