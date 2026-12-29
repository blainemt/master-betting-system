from pathlib import Path
p=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl18_aggregate.py')
s=p.read_text()
def rep(old,new):
 global s
 assert old in s,old
 s=s.replace(old,new,1)

old="rows=[r for s in sorted(R) for r in R[s]['ledger']]"
rep(old,old+"""
SUP=O/'supplement_parlays'
if (SUP/'summary.json').exists():
 sv=json.load(open(SUP/'000/output/verification.json'))
 assert sv['preregistration_sha256']==prehash and sv['rows_ge_2026_12_27']==0
 rows.extend(json.load(open(SUP/'000/output/ledger.json')))
""")
rep("sorted(O.glob('batch_*/summary.json')):","sorted(O.glob('batch_*/summary.json'))+sorted(O.glob('supplement_*/summary.json')):")
old="bank=[b for s in sorted(R) for b in R[s]['details'].get('bankroll',[])]"
rep(old,old+"\nif (SUP/'summary.json').exists():bank.extend(json.load(open(SUP/'000/output/details.json'))['bankroll'])")
old=" '- NCAAB is shadow-only. Pooled results include previously examined data.',"
rep(old,""" '- The preregistered parlay required two distinct games at the same book and the same signal time, which produced no unseen parlays. Supplemental exploratory parlays pair the first two distinct games of the day, either at the same book or across books, using each leg’s recorded execution price. Cross-book parlays are synthetic.',
 '- The frozen AFL-17 anomaly filter classifies any line difference greater than 0.35 standard deviations as anomalous. For NHL, sigma is 2.3, so every NHL difference of at least 1 point is excluded. This also applied to the previous AFL-17 data. MLB run lines are usually identical across books, producing very few MLB signals.',
 '- Of 93 unseen contemporaneous signals, 39 first appeared in the near-close snapshot and therefore had no later delayed fill. The unseen sample contains 93 bets; three snapshots per slate were collected.',
 '- The local fetcher used about 38 MB of RAM. Other processes on the shared box sometimes left less than 3 GiB available; fetching paused when available memory fell below 1 GiB and resumed without refetching saved snapshots.',
"""+old)
p.write_text(s)
