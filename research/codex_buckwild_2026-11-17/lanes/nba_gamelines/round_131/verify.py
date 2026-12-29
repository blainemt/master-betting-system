import csv,gzip,json,hashlib,subprocess
from collections import defaultdict
from pathlib import Path
p=Path(__file__).resolve().parent
r=json.loads((p/'results.json').read_text())
rows=list(csv.DictReader(gzip.open(p/'coverage.csv.gz','rt')))
assert len({x['gid'] for x in rows})==len(rows)
groups=defaultdict(list)
for x in rows:
 assert x['season'] in ('2022-23','2023-24','2024-25','2025-26')
 assert x['retained'] in ('0','1') and x['compression'] in ('0','1','2')
 groups[x['season']].append(x)
 if x['season'] in ('2024-25','2025-26'):groups['validation_pooled'].append(x)
checks={}
for season,items in groups.items():
 kept=[x for x in items if x['retained']=='1'];lost=[x for x in items if x['retained']=='0']
 c=lambda z:sum(int(x['compression']) for x in z)/len(z)
 v=r['cells'][season]
 assert len(items)==v['n'] and len(kept)==v['retained'] and len(lost)==v['excluded']
 assert abs(-len(lost)/len(items)-v['coverage_difference'])<1e-12
 assert abs(c(kept)-c(lost)-v['compression_difference'])<1e-12
 assert v['bootstrap_zero_group_date']==0 and v['bootstrap_zero_group_game']==0
 checks[season]={'n':len(items),'retained':len(kept),'excluded':len(lost),'mean_difference':c(kept)-c(lost)}
reg='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_131/PREREG.md'
assert subprocess.check_output(['git','show','74fec9b6d:'+reg])==(p/'PREREG.md').read_bytes()
assert r['completed_diagnostic_tests']==2 and r['completed_economic_tests']==0 and len(r['p_values'])==4
(p/'verification.json').write_text(json.dumps({'ok':True,'scope':'Independent CSV aggregation and fixed prereg bytes; no source-independent reconstruction, timing authentication, or resampling verification.', 'sha256_coverage':hashlib.sha256((p/'coverage.csv.gz').read_bytes()).hexdigest(),'checks':checks},indent=2)+'\n')
print('CSV aggregation and prereg integrity checks passed')
