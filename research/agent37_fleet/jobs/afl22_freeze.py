import ast,json,hashlib,collections,os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
F=Path('/workspace/master-betting/research/agent37_fleet')
J=F/'jobs';I=J/'afl22_inputs'
src=(J/'afl22_worker.py').read_text()
tree=ast.parse(src)
nodes=[]
for n in tree.body:
 if isinstance(n,ast.FunctionDef) and n.name in ['build_tests','assignments']:nodes.append(n)
 if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ['MODES','T1_SPREAD','T1_UNDER','MOVES','SPORTS'] for t in n.targets):nodes.append(n)
ns={'collections':collections}
exec(compile(ast.Module(body=nodes,type_ignores=[]),'tests','exec'),ns)
tests=ns['build_tests']();keys={t['key'] for t in tests}
assign=ns['assignments'](tests)
primary=[
('P01','T1','T1|forward|ALL|Spread|rest_diff_3|early|all_best'),
('P02','T1','T1|forward|ALL|Spread|rest_diff_2|early|all_best'),
('P03','T1','T1|forward|ALL|Total|road_b2b|early|all_best'),
('P04','T2','T2|forward|ALL|Total|sharp:prob3|delayed|all_best'),
('P05','T2','T2|forward|ALL|Total|consensus:line1|delayed|all_best'),
('P06','T2','T2|forward|ALL|Spread|sharp:prob3|delayed|all_best')]
for _,_,k in primary:assert k in keys,k
print(len(tests),collections.Counter(t['track'] for t in tests),[len(assign[i]) for i in range(36)])
if os.environ.get('FREEZE')!='1':raise SystemExit(0)
p=I/'preregistration.json'
assert not p.exists()
pre=dict(version='AFL-22',frozen_at_pt=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),
 cutoff='2026-12-26',research_only=True,odds_api_credits=0,sports=['NBA','NHL','NFL','MLB'],shadow=['NCAAB'],
 primary_hypotheses=[dict(id=a,track=b,label=c) for a,b,c in primary],
 planned_betting_tests=len(tests),planned_clv_diagnostics=6,
 split='Starting-year seasons <=2023 training; 2024-2026 chronological forward. All archives previously used; forward split is retrospective.',
 execution=dict(
  all_best='Best actual quote across all archived books, ranked by expected value under contemporaneous reference fair probability.',
  pinnacle_lowvig='Pinnacle when available; otherwise eligible sharp/low-vig book with lowest overround.',
  soft_median='Actual lower-middle US soft-book quote ranked by expected value.',
  soft_best='Best actual US soft-book quote.',
  constraints='One flat $1 paper bet per game and market; pushes refunded; exclude quotes more than 0.35 outcome standard deviations from reference line. NFL key-number tests require exact line.'),
 track1=dict(
  history='Union of staged NBA/NHL schedules; strictly earlier calendar dates within season.',
  rest='Calendar days between games capped at 7 for rest differences, matching AFL-21.',
  road_b2b='Road team played previous calendar day. Spread bet on home only if home is not also on back-to-back.',
  road_b2b_3in4='Road back-to-back and at least 3 road-team games in 4 calendar days including current game.',
  altitude_b2b='Road back-to-back at NBA Denver/Utah or NHL Colorado/Utah.',
  home_rested='Home team gap >=3 calendar days and more rest than road team; bet home.',
  road_tired='Road team on back-to-back, 3-in-4, or 4-in-6 while home team is not; bet home.',
  road_rested_2='Road team has >=2 days more rest; bet road.',
  totals='Under when specified road fatigue or both teams tired. Tired means back-to-back, 3-in-4, or 4-in-6.'),
 track2=dict(signals='Sharp: Pinnacle at both snapshots or identical sharp books. Consensus: identical set of all books at early and delayed snapshots.',
  timing='Signal updates strictly before delayed execution; early < delayed < close < start.',
  action='Bet opposite side of early-to-delayed movement at delayed price.',
  thresholds=[1,1.5,2,.03,.04,.05]),
 track3=dict(deciles='Per-sport 10th and 90th percentiles of early total lines in seasons <=2023; inclusive thresholds fixed for both phases and all seasons.',
  favorites='Bet either home or away favorite meeting threshold.',
  nfl_keys='Consensus line exactly at specified side line; execute only at that exact line.',
  classification='Alive requires positive forward and all-history ROI, positive forward CLV or positive closing EV, and full-ledger significance; otherwise positive but unconfirmed, or priced out if nonpositive.'),
 clv='Closing sharp fair probability minus entry sharp fair probability at entry line. Closing data never selects bets.',
 inference='Two-sided p-values; conservative p=max(game-clustered p,date-clustered p). BH and Bonferroni within primary family and full ledger. Missing p treated as 1.',
 promotion='Preregistered primary; non-shadow core sport; >=30 forward games; >=5 dates; game and date clustered t>=3; BH q<=.05 and Bonferroni p<=.05 in both families; positive net ROI; positive excluding single top payout. Exploratory rows also report whether they meet statistical bar.',
 shards={'T1':'0-15','T2':'16-27','T3':'28-35'},
 tests=[t['key'] for t in tests],
 input_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(I.iterdir()) if f.is_file()},
 worker_sha256=hashlib.sha256((J/'afl22_worker.py').read_bytes()).hexdigest())
p.write_text(json.dumps(pre,indent=2));p.chmod(0o444)
jobs=[]
for i in range(36):
 names=['preregistration.json','games21.parquet','quotes21.parquet']
 if i<16:names+=['public_scores.parquet','planned_scores.parquet','events.parquet','team_aliases.json','team_aliases18.json','schedule21.parquet']
 jobs.append(dict(name=f'afl22_shard_{i:02d}',script=str(J/'afl22_worker.py'),args=['--shard',str(i)],inputs=[str(I/n) for n in names]))
(J/'afl22_manifest.json').write_text(json.dumps(dict(jobs=jobs),indent=2))
print('frozen',pre['frozen_at_pt'])
