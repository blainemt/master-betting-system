#!/usr/bin/env python3
"""Independent checks of fixed origin population, prior raw scores and 403 accounting."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
from collections import defaultdict
from pathlib import Path
import hashlib,json,subprocess
import pandas as pd
from scipy.stats import beta
P=Path(__file__).resolve().parent;ROOT=P.parents[4]
r=json.loads((P/'results.json').read_text());old=json.loads((P.parent/'round_133/results.json').read_text())
for fn,digest in old['source_hashes'].items():
 with (ROOT/fn).open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==digest
reg='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_134/PREREG.md'
assert subprocess.check_output(['git','show','0873277b2:'+reg])==(P/'PREREG.md').read_bytes()
d=pd.read_csv(P.parent/'round_133/attribution.csv.gz',dtype={'gid':str},keep_default_na=False)
d=d.loc[d.season.isin(['2024-25','2025-26'])]
expected=defaultdict(set)
for target,values in zip(d.gid,d.source_ids):
 for item in filter(None,values.split('|')):expected[item.split('~')[0]].add(target)
assert len(expected)==9
assert {x['gid'] for x in r['rows']}==set(expected)
for x in r['rows']: assert x['affected_targets']==len(expected[x['gid']])
assert sum(x['reason']=='A' for x in r['rows'])==7 and sum(x['reason']=='S' for x in r['rows'])==2
assert all(x.get('http_status')==403 and not x['usable'] for x in r['rows'])
assert r['absent']['retrieved']==0 and r['absent']['usable']==0 and r['completed_hypothesis_tests']==0
upper=beta.ppf(.975,1,7);assert abs(upper-r['absent']['ci95_exact'][1])<1e-10
for x in r['rows']:
 if x['reason']=='S':
  delta={s:x['box_scores'][s]-x['period_scores'][s] for s in ('home','away')}
  assert sorted(delta.values())==[0.,1.] and x['max_period']==4
out={'checks_passed':True,'validated_origins':9,'distinct_absent':7,'distinct_conflict':2,'http_403':9,'conflict_box_minus_period_deltas':'one point for one side, zero for the other in each case','zero_of_seven_exact_ci':[0,upper], 'scope':'Hashes, origin sets and counts, arithmetic and the recorded HTTP status accounting; does not independently retry network calls, establish source truth, prove absence, infer availability dates, or independently rebuild source propagation.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
