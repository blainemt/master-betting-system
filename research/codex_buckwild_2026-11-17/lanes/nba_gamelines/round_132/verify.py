from pathlib import Path
import csv,gzip,json,subprocess
from collections import Counter
p=Path(__file__).resolve().parent
r=json.loads((p/'results.json').read_text())
path='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_132/PREREG.md'
assert subprocess.check_output(['git','show','54d48ec5e:'+path])==(p/'PREREG.md').read_bytes()
with gzip.open(p/'attribution.csv.gz','rt',newline='') as f: rows=list(csv.DictReader(f))
assert len({x['gid'] for x in rows})==len(rows)
for name,v in r['cells'].items():
 s=[x for x in rows if (x['season'] in ('2024-25','2025-26') if name=='validation_pooled' else x['season']==name)]
 c=Counter((int(x['warm']),int(x['gap']),int(x['retained'])) for x in s)
 assert c[(0,0,1)]==v['retained'] and c[(1,0,0)]==v['warm_only'] and c[(0,1,0)]==v['gap_only'] and c[(1,1,0)]==v['both'] and sum(c.values())==len(s)==v['n']
 assert abs(sum(int(x['warm'])-int(x['gap']) for x in s)/len(s)-v['difference'])<1e-12
 assert sum(int(x['retained'])==0 and int(x['elapsed'])<45 for x in s)==v['excluded_before_day45']
 assert sum(int(x['retained'])==0 and int(x['elapsed'])>=45 for x in s)==v['excluded_from_day45']
assert r['planned_tests']==3 and r['completed_diagnostic_tests']==1 and r['completed_economic_tests']==0
(p/'verification.json').write_text(json.dumps({'status':'pass','rows':len(rows),'checks':['committed prereg bytes','unique game ids','per-cell attribution counts, proportions, elapsed-day counts','test counts'],'limits':'Does not independently reconstruct inputs or validate resampling, provenance or quote eligibility.'},indent=2)+'\n')
print('Verification passed for',len(rows),'rows')
