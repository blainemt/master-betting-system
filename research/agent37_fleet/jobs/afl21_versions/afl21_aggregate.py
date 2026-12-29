#!/usr/bin/env python3
"""Aggregate AFL-21 research outputs. Lightweight local orchestration only."""
import json,csv,shutil,math,collections,hashlib,subprocess
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl21_multiszn_microstructure';I=F/'jobs/afl21_inputs'

def finite(x):
 try:return x is not None and math.isclose(float(x),float(x)) and math.isfinite(float(x))
 except (TypeError,ValueError):return False
def pct(x):return '—' if not finite(x) else f'{100*float(x):+.1f}%'
def num(x,d=2):return '—' if not finite(x) else f'{float(x):+.{d}f}'
def pv(x):return '—' if not finite(x) else f'{float(x):.4g}'
def usd(x):
 if not finite(x):return '—'
 return ('-$' if float(x)<0 else '$')+f'{abs(float(x)):,.2f}'
def cl(s):return str(s).replace('|',' / ')
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,default=str,allow_nan=False))
def bh(p):
 n=len(p);order=sorted(range(n),key=lambda i:p[i]);q=[1.]*n;prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*n/(rank+1));q[i]=prev
 return q
def pval(r):return float(r['p_conservative']) if finite(r.get('p_conservative')) else 1.

pre=json.load(open(I/'preregistration.json'))
prehash=hashlib.sha256((I/'preregistration.json').read_bytes()).hexdigest()
R={};V={}
for b in [O/'batch_main']+sorted(O.glob('batch_retry*')):
 if not (b/'summary.json').exists():continue
 for j in json.load(open(b/'summary.json'))['jobs']:
  if j['status']!='succeeded':continue
  p=b/f"{j['index']:03d}"/'output'
  v=json.load(open(p/'verification.json'));s=int(v['shard'])
  assert v['preregistration_sha256']==prehash
  if s in R:raise RuntimeError(f'Duplicate successful shard {s}')
  V[s]=v;R[s]=dict(ledger=json.load(open(p/'ledger.json')),details=json.load(open(p/'details.json')))
  dest=O/'shards'/f'{s:03d}';dest.mkdir(parents=True,exist_ok=True)
  for e in p.iterdir():
   if e.is_file():shutil.copy2(e,dest/e.name)
assert set(R)==set(range(36)),sorted(set(range(36))-set(R))
rows=[r for s in sorted(R) for r in R[s]['ledger']]
keys=[r['hypothesis'] for r in rows]
assert len(keys)==len(set(keys)),[k for k,v in collections.Counter(keys).items() if v>1][:10]
P=sorted([r for r in rows if r['primary']],key=lambda r:r['primary_id'])
assert [r['primary_id'] for r in P]==[h['id'] for h in pre['primary_hypotheses']]
fullp=[pval(r) for r in rows];fq=bh(fullp);pri=bh([pval(r) for r in P])
padj={r['hypothesis']:(pri[i],min(1.,pval(r)*len(P))) for i,r in enumerate(P)}
previous_tests=0
for p in sorted((F/'outputs').glob('afl*/multiple_testing_ledger.jsonl')):
 if p.parent==O:continue
 with open(p) as f:previous_tests+=sum(1 for l in f if l.strip())

for i,r in enumerate(rows):
 r['ledger_id']=f'AFL21-{i+1:05d}'
 r['bh_q_primary'],r['bonferroni_p_primary']=padj.get(r['hypothesis'],(None,None))
 r['bh_q_full']=fq[i];r['bonferroni_p_full']=min(1.,fullp[i]*len(rows))
 r['bonferroni_p_cumulative']=min(1.,fullp[i]*(len(rows)+previous_tests))
 why=[]
 if not r['primary']:why.append('not preregistered primary')
 if r.get('shadow') or r.get('sport')=='NCAAB':why.append('NCAAB shadow')
 if not r.get('forward'):why.append('not forward')
 if (r.get('games') or 0)<30:why.append('<30 forward games')
 if (r.get('dates') or 0)<5:why.append('<5 dates')
 if not finite(r.get('roi')) or r['roi']<=0:why.append('net ROI not positive')
 if not finite(r.get('t_game')) or r['t_game']<3:why.append('game t < 3')
 if not finite(r.get('t_date')) or r['t_date']<3:why.append('date t < 3')
 if not finite(r.get('ex_top')) or r['ex_top']<=0:why.append('not positive excluding top payout')
 if r['primary'] and not(r['bh_q_primary']<=.05 and r['bonferroni_p_primary']<=.05):why.append('primary multiple-testing bar')
 if not(r['bh_q_full']<=.05 and r['bonferroni_p_full']<=.05):why.append('full-ledger multiple-testing bar')
 if r['track']=='T3':why.append('paper risk-control replay only')
 r['promoted']=not why;r['promotion_failures']='; '.join(why)
 if r.get('max_game_date'):assert str(r['max_game_date'])<='2026-12-26'

with open(O/'multiple_testing_ledger.jsonl','w') as f:
 for r in rows:f.write(json.dumps(r,allow_nan=False)+'\n')
fields=list(dict.fromkeys(k for r in rows for k in r))
with open(O/'multiple_testing_ledger.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

runs=[]
paths=[F/'outputs/afl21_staging']+sorted((F/'outputs').glob('afl21_staging_retry*'))+[O/'batch_main']+sorted(O.glob('batch_retry*'))
for p in paths:
 if not (p/'summary.json').exists():continue
 s=json.load(open(p/'summary.json'))
 cost=sum(float(j.get('estimated_cost_usd') or 0) for j in s.get('jobs',[]))
 runs.append(dict(path=str(p),batch_id=s.get('batch_id') or s.get('id'),
   jobs=len(s.get('jobs',[])),succeeded=sum(j['status']=='succeeded' for j in s.get('jobs',[])),
   estimated_cost_usd=cost,cleanup_errors=s.get('cleanup_errors'),
   all_deleted=all(j.get('deleted') for j in s.get('jobs',[]))))
status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
telemetry=dict(runs=runs,total_estimated_cost_usd=sum(r['estimated_cost_usd'] for r in runs),
 cleanup_errors=[e for r in runs for e in (r['cleanup_errors'] or [])],
 active_sandboxes=status.get('instances',[]),remaining_balance_usd=status['billing']['balance_usd'],
 odds_api_credits=0)

checks={}
for v in V.values():
 assert v['rows_ge_2026_12_27']==0
 for k,c in v['checks'].items():
  if k not in checks:checks[k]=c
  else:assert checks[k]==c,(k,checks[k],c)
stage=json.load(open(I/'stage21_audit.json'))
for k,c in stage['checks'].items():checks.setdefault('stage/'+k,c)
assert all(c['rows_ge_2026_12_27']==0 for c in checks.values())
maxdate=max(c['max'] for c in checks.values() if c['max'])
assert maxdate<='2026-12-26'

replay={}
for s in range(30,36):replay.update(R[s]['details']['replay'])
comparisons=[v for v in replay.values() if v['discrepancies'] is not None]
discrepancies=sum(v['discrepancies'] for v in comparisons)
assert len(comparisons)==34,len(comparisons)

promoted=[r for r in rows if r['promoted']]
exploratory=sorted([r for r in rows if r['track'] in ['T1','T2'] and not r['primary'] and r['forward']
 and (r.get('games') or 0)>=30 and finite(r.get('roi')) and r['roi']>0],
 key=lambda r:min(r['t_game'] if finite(r.get('t_game')) else -99,r['t_date'] if finite(r.get('t_date')) else -99),reverse=True)
walk={}
for s in R:
 for k,v in R[s]['details'].items():
  if k.startswith('walk_forward_'):walk[k]=v
coverage=next((R[s]['details']['track1_coverage'] for s in range(16) if 'track1_coverage' in R[s]['details']),{})
rec=("AFL-22 should build a prospective, paper-only evaluation with immutable pre-placement snapshots, "
     "or test a single frozen mechanism on genuinely unused data. Keep the AFL-19/20 risk gate paper-only.")
summary=dict(version='AFL-21',research_only=True,shards_succeeded=len(R),shards_expected=36,
 tests=len(rows),primary_tests=len(P),promoted=len(promoted),max_game_date=maxdate,rows_ge_2026_12_27=0,
 preregistration_sha256=prehash,telemetry=telemetry,primary=P,
 track1=[r for r in rows if r['track']=='T1'],track2=[r for r in rows if r['track']=='T2'],
 track3=dict(policies=replay,compatibility_policies=len(comparisons),
   compared_ticket_decisions=574*len(comparisons),discrepancies=discrepancies,
   liquidity_coverage=R[30]['details']['liquidity_coverage']),
 walk_forward=walk,track1_coverage=coverage,data_coverage=stage,date_checks=checks,
 recommendation_afl22=rec,afl22_launched=False)
dump(O/'summary.json',summary)
dump(O/'candidates.json',dict(version='AFL-21',paper_only=True,promoted=promoted,primary=P,
 exploratory_watchlist=exploratory[:10],note='No live promotion. Watchlist entries did not clear the full promotion bar.'))

def table(rs):
 out=['| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 for r in rs:
  name=(r['primary_id']+' ' if r['primary'] else '')+cl(r['description'])
  out.append(f"| {name} | {r['n']} | {r['games']} | {r['dates']} | {pct(r.get('roi'))} | {usd(r.get('profit'))} | "
   f"{num(r.get('t_game'))} / {num(r.get('t_date'))} | {num(r.get('clv_pp'))} | {pct(r.get('close_ev'))} | {pct(r.get('ex_top'))} | "
   f"{pv(r.get('bh_q_primary'))} / {pv(r.get('bonferroni_p_primary'))} | {pv(r.get('bh_q_full'))} / {pv(r.get('bonferroni_p_full'))} |")
 return out

md=['# AFL-21 — Multi-season sharp steam, schedule effects, and paper risk-gate replay','',
 f"Research/paper only. {len(R)}/36 shards succeeded. {len(rows)} logged tests, including {len(P)} preregistered primary hypotheses. **{len(promoted)} promoted.**",
 f"Maximum game date: {maxdate}; rows dated 2026-12-27 or later: 0. New Odds API credits: 0.",
 "Estimated Agent37 cost: $%.4f. Remaining balance: $%.6f. Cleanup errors: %s." % (telemetry['total_estimated_cost_usd'],telemetry['remaining_balance_usd'],telemetry['cleanup_errors']),'',
 '## Data and method','']
cov=collections.defaultdict(lambda:collections.Counter())
for c in stage['coverage']:cov[c['sport']][c['season']]+=c['games']
md+=['| Sport | Games by starting-year season | Total |','|---|---|---:|']
for sp in ['NBA','NHL','MLB','NFL']:
 md.append(f"| {sp} | "+', '.join(f'{se}: {n}' for se,n in sorted(cov[sp].items()))+f" | {sum(cov[sp].values())} |")
md+=['',
 '- Training uses seasons starting in 2023 or earlier; forward evaluation uses seasons starting in 2024–2026. These archives were used in earlier batches, so the forward split is retrospective.',
 '- AFL-18 supplies explicit early, delayed, and closing snapshots. For AFL-14, early is the first multi-book snapshot at least six hours before start (or the first early snapshot), delayed is the first archived snapshot at least 60 minutes later, and close is the last recorded pregame snapshot.',
 '- Sharp movement compares Pinnacle at both times when available; otherwise it compares the same available sharp books. Probability movement adjusts for line changes.',
 '- Best execution selects the actual soft-book quote with the highest expected value under the contemporaneous sharp probability. Median execution uses an actual middle-ranked soft-book quote. Non-DraftKings excludes DraftKings.',
 '- CLV is the change in sharp fair probability from entry to close, evaluated at the entry line. Close EV is closing fair probability divided by entry price, minus one.',
 '- Schedule features use only prior calendar dates. Rest is measured as calendar days between games. MLB bullpen depletion is represented by a schedule proxy; no actual bullpen usage data were used.',
 '- All bets are flat $1 paper bets at recorded two-sided prices, with pushes refunded.','',
 '## Primary hypotheses','']+table(P)
md+=['','## Track 1 — Early-to-mid sharp steam','']
t1=[r for r in rows if r['track']=='T1']
md+=['### Pooled thresholds and execution','']+table([r for r in t1 if r['sport']=='ALL' and '|season=' not in r['description']])
md+=['','### Forward results by sport','']+table([r for r in t1 if r['sport']!='ALL' and '|season=' not in r['description']])
md+=['','### Seasons','']+table([r for r in t1 if '|season=' in r['description']])
md+=['','## Track 2 — Schedule, rest, and fatigue','']
t2=[r for r in rows if r['track']=='T2']
md+=['### Forward early-price results','']+table([r for r in t2 if r['scope']=='forward' and ('|early|' in r['description'] or 'expanding_selected' in r['description'])])
md+=['','### Training results','']+table([r for r in t2 if r['scope']=='train'])
md+=['','### Closing-price benchmark','']+table([r for r in t2 if '|close|' in r['description']])
md+=['','### Seasons','']+table([r for r in t2 if '|season=' in r['description']])
md+=['','## Track 3 — Paper risk-gate replay','',
 f"Replayed all 574 tickets. Compared {len(comparisons)} AFL-20 policies ({574*len(comparisons):,} ticket decisions): **{discrepancies} discrepancies**.",'',
 '| Policy | Cohort | Retained | Skipped | Retained P&L | Retained ROI | Net savings | Discrepancies |',
 '|---|---|---:|---:|---:|---:|---:|---:|']
for name in ['baseline','gate','gate+game2','gate+mult10','gate+mult25','combined_10x','combined_25x','combined_25x_strict_liquidity']:
 v=replay[name]
 for co in ['all574','forward265','dec26']:
  c=v['cohorts'][co]
  md.append(f"| {name} | {co} | {c['retained']} | {c['skipped']} | {usd(c['retained_pnl'])} | {pct(c['retained_roi'])} | {usd(c['net_savings'])} | {v['discrepancies'] if v['discrepancies'] is not None else 'new combined policy'} |")
md+=['','### Trigger counts across all 574 tickets','',
 'Triggers overlap; exclusive counts assign each skipped ticket to its first trigger.','',
 '| Rule | Frozen AFL-19 tickets | Combined 10x tickets | Combined 25x tickets | Combined 25x exclusive |',
 '|---|---:|---:|---:|---:|']
g=replay['gate'];a=replay['combined_10x'];b=replay['combined_25x']
for k in sorted(set(g['ticket_trigger_counts'])|set(a['ticket_trigger_counts'])|set(b['ticket_trigger_counts'])):
 md.append(f"| {k} | {g['ticket_trigger_counts'].get(k,0)} | {a['ticket_trigger_counts'].get(k,0)} | {b['ticket_trigger_counts'].get(k,0)} | {b['exclusive_first_trigger_counts'].get(k,0)} |")
lc=summary['track3']['liquidity_coverage']
md+=['',f"Bid-ask spread was recorded for {lc['known_bid_ask']:,} of {lc['legs']:,} ticket legs. The default combined policy rejects known spreads above $0.03 on high-probability legs and reports unknown spreads separately; strict liquidity mode also rejects unknown spreads.",
 'The frozen AFL-19 gate did not universally reject in-game tickets or apply liquidity, fixed volatility, game-count, or multiplier limits. Those controls are additional in the combined paper policies.','',
 '## Expanding walk-forward folds','',json.dumps(walk),'',
 '## Recommendation for AFL-22','',rec,'','AFL-22 was not launched.','']
(O/'summary.md').write_text('\n'.join(md))
print(json.dumps(dict(tests=len(rows),promoted=len(promoted),discrepancies=discrepancies,telemetry=telemetry),indent=2))
