import json,subprocess,shutil,csv,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl22_rest_fade_and_biases'
s=json.load(open(O/'summary.json'))
st=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
s['telemetry']['active_sandboxes']=st['instances']
s['telemetry']['remaining_balance_usd']=st['billing']['balance_usd']
s['telemetry']['balance_change_usd']=55.355214-st['billing']['balance_usd']
rec=('AFL-23 should return to pre-placement prediction of high-probability Kalshi leg busts and correlated ticket exposure, '
     'using real Kalshi prices and strictly causal player-availability data. Close the contrarian-fade branch and broad structural-bias sweeps. '
     'Retain the NBA/NHL >=3-day rest-advantage spread only as a frozen prospective paper watchlist rule, because it lost in both 2025 and 2026.')
s['recommendation_afl23']=rec
findings=[
"Track 1: Rest advantage remains a weak paper lead. Forward spread bets on teams with >=3 days more rest returned +14.1% on 126 bets (t 1.43/1.41), mostly NHL (+17.8%, 95 bets); NBA returned +2.5% (31). The pooled rule lost in 2025 (-9.7%) and 2026 (-5.7%). NBA >=2-day rest advantage returned +10.1% forward (198 bets). Fatigue unders generally did not clear the margin.",
"Track 2: All 48 pooled forward fade tests, across both best-available and median soft-book prices, lost money. Best-available pooled forward ROI ranged from -23.8% to -0.5%. AFL-21's reversal frequency did not translate into a profitable fade.",
"Track 3: None of 94 forward structural-bias baselines at best available prices was confirmed. Pooled forward home underdogs returned -1.7% early (3,694 bets) and -0.3% at close (2,628).",
"Promotion: 0 of 6 primary hypotheses and 0 of 916 total ledger tests cleared the full bar."
]
s['findings']=findings
(O/'summary.json').write_text(json.dumps(s,indent=2,allow_nan=False))
md=(O/'summary.md').read_text()
md=md.replace('## Method','## Findings\n\n'+'\n'.join('- '+x for x in findings)+'\n\n## Method',1)
md=md[:md.index('## Recommendation for AFL-23')]+'## Recommendation for AFL-23\n\n'+rec+'\n\nAFL-23 was not launched.\n'
(O/'summary.md').write_text(md)
for n in ['summary.md','summary.json','candidates.json','multiple_testing_ledger.csv','multiple_testing_ledger.jsonl']:
 p=O/n;assert p.exists() and p.stat().st_size>0
 print(n,p.stat().st_size)
jl=[json.loads(l) for l in open(O/'multiple_testing_ledger.jsonl')]
cs=list(csv.DictReader(open(O/'multiple_testing_ledger.csv')))
assert len(jl)==len(cs)==916
assert all(not r['max_game_date'] or r['max_game_date']<='2026-12-26' for r in jl)
for n in ['afl22_worker.py','afl22_aggregate.py','afl22_manifest.json']:
 shutil.copy2(F/'jobs'/n,F/'jobs/afl22_versions'/n)
b=json.load(open(O/'batch_main/summary.json'))
print('batch',b['batch_id'],len(b['jobs']),sum(j['status']=='succeeded' for j in b['jobs']),all(j['deleted'] for j in b['jobs']),b['cleanup_errors'])
print('status',json.dumps(st))
import pyarrow.parquet as pq
for p in sorted((O/'shards').glob('*/primary_bets.parquet')):
 d=pq.read_table(p,columns=['primary_id','uid','market','game_date','profit']).to_pylist()
 groups={}
 for r in d:groups.setdefault(r['primary_id'],[]).append(r)
 for k,v in groups.items():
  assert len(v)==len({(r['uid'],r['market']) for r in v})
  pr=next(r for r in s['primary'] if r['primary_id']==k)
  assert len(v)==pr['n'] and abs(sum(r['profit'] for r in v)-pr['profit'])<1e-6
  print('verified',k,len(v),max(r['game_date'] for r in v))
