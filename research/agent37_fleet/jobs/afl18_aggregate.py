import json,csv,shutil,subprocess,math,collections,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl18_unseen_sharpsoft_confirmation';I=F/'jobs/afl18_inputs'
A=Path('/workspace/master-betting/data/odds_api_historical/afl18_unseen')

def finite(x):
 try:return x is not None and math.isfinite(float(x))
 except:return False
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
SUP=O/'supplement_parlays'
if (SUP/'summary.json').exists():
 sv=json.load(open(SUP/'000/output/verification.json'))
 assert sv['preregistration_sha256']==prehash and sv['rows_ge_2026_12_27']==0
 rows.extend(json.load(open(SUP/'000/output/ledger.json')))

keys=[r['hypothesis'] for r in rows]
assert len(keys)==len(set(keys)),[k for k,v in collections.Counter(keys).items() if v>1][:10]
P=sorted([r for r in rows if r['primary']],key=lambda r:r['primary_id'])
assert [r['primary_id'] for r in P]==[h['id'] for h in pre['primary_hypotheses']]

fullp=[pval(r) for r in rows];fq=bh(fullp);pri=bh([pval(r) for r in P])
padj={r['hypothesis']:(pri[i],min(1.,pval(r)*6)) for i,r in enumerate(P)}
previous_tests=0
for p in sorted((F/'outputs').glob('afl*/multiple_testing_ledger.jsonl')):
 if p.parent==O:continue
 with open(p) as f:previous_tests+=sum(1 for l in f if l.strip())

for i,r in enumerate(rows):
 r['ledger_id']=f'AFL18-{i+1:05d}'
 r['bh_q_primary'],r['bonferroni_p_primary']=padj.get(r['hypothesis'],(None,None))
 r['bh_q_full']=fq[i];r['bonferroni_p_full']=min(1.,fullp[i]*len(rows))
 r['bonferroni_p_cumulative']=min(1.,fullp[i]*(len(rows)+previous_tests))
 why=[]
 if r.get('shadow') or r.get('sport')=='NCAAB':why.append('NCAAB shadow or mixed with NCAAB')
 if (r.get('games') or 0)<30:why.append('<30 games')
 if (r.get('dates') or 0)<5:why.append('<5 dates')
 if not finite(r.get('roi')) or r['roi']<=0:why.append('net ROI not positive')
 if not finite(r.get('t_game')) or r['t_game']<3:why.append('game t < 3')
 if not finite(r.get('t_date')) or r['t_date']<3:why.append('date t < 3')
 if not finite(r.get('ex_top')) or r['ex_top']<=0:why.append('not positive excluding top payout')
 if r.get('primary') and r.get('scope')=='pooled' and (not finite(r.get('unseen_roi')) or r['unseen_roi']<=0):
  why.append('unseen subset not positive')
 if r.get('kind')=='bankroll':why.append('bankroll simulation is diagnostic')
 base=list(why)
 r['passes_primary_family']=bool(r['primary'] and not base and r['bh_q_primary']<=.05 and r['bonferroni_p_primary']<=.05)
 r['passes_full_ledger']=bool(not base and r['bh_q_full']<=.05 and r['bonferroni_p_full']<=.05)
 if r['primary']:
  if r['bh_q_primary']>.05:why.append('primary BH q > 0.05')
  if r['bonferroni_p_primary']>.05:why.append('primary Bonferroni > 0.05')
 if r['bh_q_full']>.05:why.append('full BH q > 0.05')
 if r['bonferroni_p_full']>.05:why.append('full Bonferroni > 0.05')
 r['promoted']=bool(r['passes_primary_family'] and r['passes_full_ledger'])
 if not r['primary']:why.append('not in primary preregistered family')
 r['promotion_failure_reason']='; '.join(why)

cols=list(dict.fromkeys(k for r in rows for k in r))
with open(O/'multiple_testing_ledger.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
 for r in rows:w.writerow({k:json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in r.items()})
with open(O/'multiple_testing_ledger.jsonl','w') as f:
 for r in rows:f.write(json.dumps(r,allow_nan=False)+'\n')

status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
runs=[]
for p in sorted((F/'outputs').glob('afl18_staging*/summary.json'))+sorted(O.glob('batch_*/summary.json'))+sorted(O.glob('supplement_*/summary.json')):
 d=json.load(open(p));js=d['jobs']
 runs.append(dict(name=p.parent.name,batch_id=d['batch_id'],shards=len(js),
  succeeded=sum(j['status']=='succeeded' for j in js),deleted=sum(bool(j.get('deleted')) for j in js),
  runtime_seconds=d.get('runtime_seconds'),cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),
  cleanup_errors=d.get('cleanup_errors',[]),instance_ids=[j.get('instance_id') for j in js]))
ids={i for r in runs for i in r['instance_ids']}
telemetry=dict(batch_ids=[r['batch_id'] for r in runs],main_batch_id=next((r['batch_id'] for r in runs if r['name']=='batch_main'),None),
 final_succeeded=len(R),final_shards=36,runs=runs,total_cost_usd=sum(r['cost_usd'] for r in runs),
 cleanup_errors=[e for r in runs for e in (r['cleanup_errors'] or [])],
 afl18_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
 active_sandboxes=status['active_count'],balance_usd=status['billing']['balance_usd'],
 auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))

logs=[json.loads(l) for l in open(A/'credits_log.jsonl')]
remaining=[x['remaining'] for x in logs if x.get('remaining') is not None]
odds=dict(credits_used=sum(x['credits'] for x in logs),credits_remaining=min(remaining) if remaining else None,
 requests=len(logs),successful_requests=sum(x['status']==200 for x in logs),hard_cap=120000,
 saved_snapshots=len(list(A.glob('*.json.gz'))),directory=str(A))
assert odds['credits_used']<=120000

stage=json.load(open(I/'stage18_audit.json'));inv=json.load(open(I/'inventory18.json'))
dates=[v['max_game_date'] for v in V.values() if v.get('max_game_date')]+[stage['max_game_date']]
bad=sum(v['rows_ge_2026_12_27'] for v in V.values())+stage['rows_ge_2026_12_27']
verification=dict(shards_verified=len(V),max_game_date=max(dates),unseen_max_game_date=stage['unseen_max_game_date'],
 rows_ge_2026_12_27=bad,final_holdout_rows=bad,protected_databases_staged=0,preregistration_sha256=prehash,
 overlap_with_previous_games=stage['overlap_rows'])
assert verification['max_game_date']<='2026-12-26' and bad==0

promoted=[r for r in rows if r['promoted']]
T2=[r for r in rows if r['track']=='T2']
bank=[b for s in sorted(R) for b in R[s]['details'].get('bankroll',[])]
if (SUP/'summary.json').exists():bank.extend(json.load(open(SUP/'000/output/details.json'))['bankroll'])
p2=P[1]
if promoted:
 rec='AFL-19: prospectively paper-track the promoted frozen rule on newly collected pregame quotes, measuring actual sportsbook limits and fill availability, while keeping the sealed final holdout untouched.'
elif finite(p2.get('roi')) and p2['roi']>0:
 rec='AFL-19: keep the frozen line-lag rule unchanged in a prospective paper log, and prioritize a preregistered study of pre-placement predictors of high-probability Kalshi leg busts (injuries, minutes, role changes, and correlated ticket losses) using real Kalshi prices. Keep the final holdout sealed.'
else:
 rec='AFL-19: close the >=1.0 point sharp-versus-soft line-lag rule as unconfirmed and prioritize pre-placement prediction of high-probability Kalshi leg busts (injuries, minutes, role changes, and correlated ticket losses), using real Kalshi prices and paper-only tests.'

summary=dict(version='AFL-18',research_only=True,telemetry=telemetry,odds_api=odds,verification=verification,
 inventory=inv,staging=stage,tests=len(rows),primary_tests=len(P),previous_ledger_tests=previous_tests,
 primary=P,promoted=[r['primary_id'] for r in promoted],
 primary_family_passes=[r['primary_id'] for r in P if r['passes_primary_family']],
 full_ledger_passes=[r['hypothesis'] for r in rows if r['passes_full_ledger']],
 track2=T2,track3=bank,recommendation_afl19=rec)
dump(O/'summary.json',summary)
dump(O/'candidates.json',dict(version='AFL-18',paper_only=True,promoted=promoted,
 candidates=[dict(primary_id=r['primary_id'],description=r['description'],promoted=r['promoted'],
 n=r['n'],games=r['games'],dates=r['dates'],roi=r['roi'],t_game=r['t_game'],t_date=r['t_date'],
 bh_q_primary=r['bh_q_primary'],bonferroni_p_primary=r['bonferroni_p_primary'],
 bh_q_full=r['bh_q_full'],bonferroni_p_full=r['bonferroni_p_full'],reason=r['promotion_failure_reason']) for r in P]))

md=['# AFL-18 — Unseen-season confirmation of sharp-versus-soft line lag','',
 'Research and paper trading only. No live models or trading scripts were changed, no protected databases were opened, and no real bets were placed.','',
 f"- Main batch: {telemetry['main_batch_id']}; successful shards: {len(R)}/36.",
 f"- Agent37 estimated cost: {telemetry['total_cost_usd']:.6f} USD; remaining balance: {telemetry['balance_usd']:.6f} USD.",
 f"- Odds API credits used: {odds['credits_used']:,}; remaining: {odds['credits_remaining']:,}.",
 f"- Cleanup errors: {telemetry['cleanup_errors']}; AFL-18 sandboxes remaining: {telemetry['afl18_sandboxes_remaining']}.",
 f"- Maximum game date: {verification['max_game_date']}; unseen maximum: {verification['unseen_max_game_date']}; rows on or after 2026-12-27: {bad}.",
 f"- Tests: {len(rows)} (6 primary). Promoted: {len(promoted)}.",'',
 '## Data','',
 'Previous Odds API game snapshots covered NBA from 2024-10-22 and NHL from 2024-10-04; there was no MLB historical game-snapshot archive. AFL-18 tested NBA and NHL 2021-22 through 2023-24 and MLB 2022–2026. The 2024-25 NBA and NHL seasons were already seen and remain only in the pooled comparison.','',
 f"Sampled {inv['selected_slates']:,} unseen sport-slate days containing {inv['selected_games']:,} games with verified final scores, at three snapshots per day. Requests used ten bookmakers, equivalent to one billing region (20 credits per snapshot).",'',
 'Local score files covered part of the period. Free public ESPN and MLB StatsAPI data supplied complete final scores and start times, including NBA/NHL 2022 and MLB 2022/2026. Local MLB files previously contained some soft-book totals for 2023–2025; those games had not been tested with this sharp-versus-soft rule.','',
 'Staging audit: '+json.dumps(stage),'',
 '## Batch telemetry','',
 '| Run | Batch ID | Succeeded | Deleted | Cost | Cleanup errors |','|---|---|---:|---:|---:|---|']
for r in runs:md.append(f"| {r['name']} | {r['batch_id']} | {r['succeeded']}/{r['shards']} | {r['deleted']}/{r['shards']} | {r['cost_usd']:.6f} USD | {r['cleanup_errors']} |")

def table(title,rs):
 md.extend(['',title,'','| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|'])
 for r in rs:
  md.append(f"| {r.get('primary_id') or ''} | {cl(r['description'])} | {r['n']} | {r['games']} | {r['dates']} | {pct(r.get('hit_rate'))} | {pct(r.get('roi'))} | {usd(r.get('profit'))} | {num(r.get('t_game'))} / {num(r.get('t_date'))} | {pct(r.get('lodo_min'))} / {pct(r.get('lodo_max'))} | {pct(r.get('ex_top'))} | {num(r.get('clv_pp'))} | {pct(r.get('close_ev'))} |")

table('## Track 1 — Primary preregistered hypotheses',P)
md.extend(['','| ID | Primary BH q | Primary Bonferroni | Full BH q | Full Bonferroni | Cumulative Bonferroni | Promoted |','|---|---:|---:|---:|---:|---:|---|'])
for r in P:
 md.append(f"| {r['primary_id']} | {pv(r['bh_q_primary'])} | {pv(r['bonferroni_p_primary'])} | {pv(r['bh_q_full'])} | {pv(r['bonferroni_p_full'])} | {pv(r['bonferroni_p_cumulative'])} | {'yes' if r['promoted'] else 'no'} |")
md.extend(['',f"Primary-family passes: {sum(r['passes_primary_family'] for r in P)}. Full-ledger passes: {sum(r['passes_full_ledger'] for r in rows)}. Promotion requires both.",'',
 'CLV is the change from the entry bookmaker’s de-vigged probability to the closing de-vigged probability, as in AFL-17. Hit rate counts wins divided by all bets, including pushes.','',
 f'Cumulative Bonferroni additionally counts {previous_tests:,} tests in earlier saved AFL ledgers; it is an extra diagnostic.'])
table('### Track 1 diagnostics',[r for r in rows if r['track']=='T1' and not r['primary']])
md.extend(['','## Track 2 — Decay and market structure'])
groups=[
 ('### Seasons',lambda r:r['description'].split('|')[-1].startswith('season=') and r['sport']=='CORE5'),
 ('### Sports',lambda r:'|sport=' in r['description'] and len(r['description'].split('|'))==5),
 ('### Sport by season',lambda r:'|sport=' in r['description'] and '|season=' in r['description']),
 ('### Sport by market',lambda r:'|sport=' in r['description'] and r['market']!='Total+Spread'),
 ('### Books',lambda r:'book' in r['description']),
 ('### Sides',lambda r:'|side=' in r['description']),
 ('### Time to start',lambda r:'|time_to_start=' in r['description']),
 ('### Eras',lambda r:'|era=' in r['description'])]
seen=set()
for title,fn in groups:
 rs=[r for r in T2 if fn(r) and r['hypothesis'] not in seen]
 seen.update(r['hypothesis'] for r in rs)
 table(title,rs)
rest=[r for r in T2 if r['hypothesis'] not in seen]
if rest:table('### Other',rest)

md.extend(['','## Track 3 — Paper bankroll simulations','',
 'Flat and Kelly simulations start with $100. Daily stakes use the start-of-day bankroll. Rollover simulations start with $1 and reinvest the full amount; after a net losing day, any remainder is retained separately and the next day starts with a new $1. Rollover profit subtracts all contributed capital. Bootstrap uses 1,000 resamples of betting dates. Sharpe and Sortino are annualized by the observed number of betting days per year.','',
 '| Portfolio | Strategy | N | Terminal | Contributed | Net profit | ROI | CAGR | Max DD | Longest losing streak (bets / days) | Sharpe | Sortino | Bootstrap p05 / p50 / p95 |',
 '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|'])
for b in bank:
 if not b.get('n'):continue
 md.append(f"| {cl(b['portfolio'])} | {b['strategy_name']} | {b['n']} | {usd(b['terminal_usd'])} | {usd(b['contributed_usd'])} | {usd(b['profit'])} | {pct(b['roi'])} | {pct(b.get('cagr'))} | {100*b['max_drawdown']:.1f}% | {b['longest_losing_streak_bets']} / {b['longest_losing_streak_days']} | {num(b.get('sharpe'))} | {num(b.get('sortino'))} | {usd(b['bootstrap_p05'])} / {usd(b['bootstrap_p50'])} / {usd(b['bootstrap_p95'])} |")
md.extend(['','## Limitations','',
 '- The early snapshot is seven hours before the slate anchor, not necessarily the true market opening. One near-close snapshot covers the slate, so later games are observed somewhat earlier than their actual close.',
 '- If a signal first appeared at the delayed snapshot, its next available fill could be the near-close snapshot. A diagnostic excludes delayed fills at the recorded close.',
 '- Ten bookmakers were requested to keep each call at 20 credits. This includes every requested book; AFL-17 also had access to a few additional books.',
 '- As in AFL-17, Bovada contributes to closing consensus but is not part of the primary selectable soft-book set. Independent Bovada bets are exploratory.',
 '- Parlays multiply the actual decimal odds of two distinct games at the same book; historical sportsbook parlay quotes and limits were not recorded.',
 '- The preregistered parlay required two distinct games at the same book and the same signal time, which produced no unseen parlays. Supplemental exploratory parlays pair the first two distinct games of the day, either at the same book or across books, using each leg’s recorded execution price. Cross-book parlays are synthetic.',
 '- The frozen AFL-17 anomaly filter classifies any line difference greater than 0.35 standard deviations as anomalous. For NHL, sigma is 2.3, so every NHL difference of at least 1 point is excluded. This also applied to the previous AFL-17 data. MLB run lines are usually identical across books, producing very few MLB signals.',
 '- Of 93 unseen contemporaneous signals, 39 first appeared in the near-close snapshot and therefore had no later delayed fill. The unseen sample contains 93 bets; three snapshots per slate were collected.',
 '- The local fetcher used about 38 MB of RAM. Other processes on the shared box sometimes left less than 3 GiB available; fetching paused when available memory fell below 1 GiB and resumed without refetching saved snapshots.',
 '- NCAAB is shadow-only. Pooled results include previously examined data.',
 '- Historical backtests, even on previously unseen seasons, are not a prospective test on games played after preregistration.',
 '','## Recommendation for AFL-19','',rec,'','AFL-19 was not launched.',''])
(O/'summary.md').write_text('\n'.join(md))
print(json.dumps(dict(tests=len(rows),promoted=summary['promoted'],telemetry={k:v for k,v in telemetry.items() if k!='runs'},odds=odds),indent=2))
