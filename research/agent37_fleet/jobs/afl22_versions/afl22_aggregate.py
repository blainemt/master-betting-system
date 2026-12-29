#!/usr/bin/env python3
"""Aggregate AFL-22 research outputs. Lightweight local orchestration only."""
import json,csv,shutil,math,collections,hashlib,subprocess
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl22_rest_fade_and_biases';I=F/'jobs/afl22_inputs'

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
 r['ledger_id']=f'AFL22-{i+1:05d}'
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
 if r['kind']!='strategy':why.append('diagnostic only')
 if r.get('sport') not in ['ALL','NBA','NFL','NHL','MLB','NCAAF']:why.append('ineligible sport')
 r['meets_statistical_bar']=not [w for w in why if w!='not preregistered primary']
 r['meets_primary_family_bar']=bool(r['primary'] and not [w for w in why if w not in ['full-ledger multiple-testing bar']])
 r['promoted']=not why;r['promotion_failures']='; '.join(why)
 if r.get('max_game_date'):assert str(r['max_game_date'])<='2026-12-26'

with open(O/'multiple_testing_ledger.jsonl','w') as f:
 for r in rows:f.write(json.dumps(r,allow_nan=False)+'\n')
fields=list(dict.fromkeys(k for r in rows for k in r))
with open(O/'multiple_testing_ledger.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows([{k:(json.dumps(v) if isinstance(v,(dict,list)) else v) for k,v in r.items()} for r in rows])

runs=[]
paths=[F/'outputs/afl22_staging']+sorted((F/'outputs').glob('afl22_staging_retry*'))+[O/'batch_main']+sorted(O.glob('batch_retry*'))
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
  k=v['track']+'/'+k
  if k not in checks:checks[k]=c
  else:assert checks[k]==c,(k,checks[k],c)

for v in V.values():
 assert v['worker_sha256']==pre['worker_sha256']
 for k,c in v['full_file_date_checks'].items():
  assert c['rows_ge_2026_12_27']==0
  checks['full/'+k]=c
maxdate=max(c['max'] for c in checks.values() if c['max'])
assert maxdate<='2026-12-26'
assert len(rows)==pre['planned_betting_tests']+pre['planned_clv_diagnostics']
assert set(pre['tests'])=={r['hypothesis'] for r in rows if r['kind']=='strategy'}

ids=set()
for p in paths:
 if (p/'summary.json').exists():
  for j in json.load(open(p/'summary.json'))['jobs']:
   if j.get('instance_id'):ids.add(j['instance_id'])
orphans=[i for i in status.get('instances',[]) if any(x in json.dumps(i) for x in ids) or 'afl22' in json.dumps(i).lower()]
telemetry['orphaned_afl22_sandboxes']=orphans
telemetry['initial_balance_usd']=55.355214
telemetry['balance_change_usd']=55.355214-status['billing']['balance_usd']

L={r['hypothesis']:r for r in rows}
def get(tr,scope,sp,mk,sig,phase,mode='all_best'):
 return L.get(f'{tr}|{scope}|{sp}|{mk}|{sig}|{phase}|{mode}')
def parts(r):return r['description'].split('|')
def short(r):
 if not r:return '—'
 return f"{pct(r.get('roi'))} (n={r['n']})"

promoted=[r for r in rows if r['promoted']]
statistical=[r for r in rows if r['meets_statistical_bar']]
def score(r):
 a=r.get('t_game');b=r.get('t_date')
 return min(a if finite(a) else -99,b if finite(b) else -99)
exploratory=sorted([r for r in rows if r['kind']=='strategy' and not r['primary'] and r['forward']
 and (r.get('games') or 0)>=30 and finite(r.get('roi')) and r['roi']>0],key=score,reverse=True)

bias=[]
for r in rows:
 if r['track']!='T3' or r['scope']!='forward' or '|season=' in r['description']:continue
 _,sp,mk,sig,phase,mode=parts(r)
 if mode!='all_best':continue
 a=get('T3','all',sp,mk,sig,phase,mode)
 fr=r.get('roi');ar=a.get('roi') if a else None
 if r['n']<30 or r['dates']<5:status_b='insufficient sample'
 elif finite(fr) and fr>0 and finite(ar) and ar>0:
  status_b='alive' if r['meets_statistical_bar'] else 'positive, unconfirmed'
 elif finite(fr) and fr>0:status_b='forward-only positive, unconfirmed'
 elif finite(ar) and ar>0:status_b='not persistent forward'
 else:status_b='priced out'
 bias.append(dict(sport=sp,market=mk,signal=sig,phase=phase,forward_n=r['n'],forward_roi=fr,
   all_n=a['n'] if a else None,all_roi=ar,forward_clv_pp=r.get('clv_pp'),
   forward_t_game=r.get('t_game'),forward_t_date=r.get('t_date'),
   forward_hit_rate=r.get('hit_rate'),forward_implied=r.get('mean_implied_probability'),
   classification=status_b))

details={}
for s in sorted(R):
 for k in ['schedule','movement_coverage','deciles']:
  if k in R[s]['details']:details.setdefault(k,R[s]['details'][k])

def counts(tr):
 z=[r for r in rows if r['track']==tr and r['kind']=='strategy' and r['forward'] and '|season=' not in r['description']]
 return dict(forward_tests=len(z),positive_roi=sum(finite(r.get('roi')) and r['roi']>0 for r in z),
             positive_clv=sum(finite(r.get('clv_pp')) and r['clv_pp']>0 for r in z))
tc={tr:counts(tr) for tr in ['T1','T2','T3']}

rest=get('T1','forward','ALL','Spread','rest_diff_3','early')
if promoted:
 rec='AFL-23 should freeze the promoted AFL-22 rule for prospective paper evaluation only; do not change live models without approval.'
elif rest and finite(rest.get('roi')) and rest['roi']>0:
 rec=('AFL-23 should freeze the NBA/NHL rest-advantage rule (rest difference >=3 days, best available early spread) '
      'for prospective paper logging with immutable pre-placement prices, and return the main research effort to '
      'pre-placement prediction of high-probability Kalshi leg busts and correlated ticket exposure. '
      'Avoid further broad sweeps of this already-seen sportsbook archive.')
else:
 rec=('AFL-23 should return to pre-placement prediction of high-probability Kalshi leg busts and correlated ticket exposure, '
      'using real Kalshi prices and strictly causal player-availability data. Close broad rest, contrarian-fade, and '
      'structural-bias sweeps on this already-seen sportsbook archive.')

summary=dict(version='AFL-22',research_only=True,shards_succeeded=len(R),shards_expected=36,
 tests=len(rows),primary_tests=len(P),promoted=len(promoted),statistical_bar_passes=len(statistical),
 primary_family_statistical_passes=sum(r['meets_primary_family_bar'] for r in P),
 max_game_date=maxdate,rows_ge_2026_12_27=0,preregistration_sha256=prehash,
 telemetry=telemetry,primary=P,track_counts=tc,details=details,
 track1=[r for r in rows if r['track']=='T1'],track2=[r for r in rows if r['track']=='T2'],
 track3=[r for r in rows if r['track']=='T3'],structural_bias_classification=bias,
 date_checks=checks,previous_ledger_tests=previous_tests,recommendation_afl23=rec,afl23_launched=False)
dump(O/'summary.json',summary)
dump(O/'candidates.json',dict(version='AFL-22',paper_only=True,promoted=promoted,primary=P,
 statistical_bar_passes=statistical,exploratory_watchlist=exploratory[:10],
 note='No live changes. Exploratory watchlist entries are not promoted.'))

def table(rs):
 out=['| Test | Bets | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | LODO min | Primary BH q / Bonf. | Full BH q / Bonf. |',
      '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
 for r in rs:
  name=(r['primary_id']+' ' if r['primary'] else '')+cl(r['description'])
  out.append(f"| {name} | {r['n']} | {r['dates']} | {pct(r.get('roi'))} | {usd(r.get('profit'))} | "
   f"{num(r.get('t_game'))} / {num(r.get('t_date'))} | {num(r.get('clv_pp'))} | {pct(r.get('close_ev'))} | {pct(r.get('ex_top'))} | {pct(r.get('lodo_min'))} | "
   f"{pv(r.get('bh_q_primary'))} / {pv(r.get('bonferroni_p_primary'))} | {pv(r.get('bh_q_full'))} / {pv(r.get('bonferroni_p_full'))} |")
 return out

md=['# AFL-22 — Rest, fatigue, contrarian fades, and structural sportsbook biases','',
 f"Research/paper only. {len(R)}/36 shards succeeded. {len(rows)} logged tests: {pre['planned_betting_tests']} betting tests (including {len(P)} preregistered primary hypotheses) and {pre['planned_clv_diagnostics']} CLV diagnostics. **{len(promoted)} promoted.**",
 f"Maximum game date: {maxdate}; rows dated 2026-12-27 or later: 0. New Odds API credits: 0.",
 'Estimated Agent37 cost: $%.6f. Remaining balance: $%.6f. Cleanup errors: %s. Orphaned AFL-22 sandboxes: %d.'%(telemetry['total_estimated_cost_usd'],telemetry['remaining_balance_usd'],telemetry['cleanup_errors'],len(orphans)),
 'Batches: '+', '.join(str(r['batch_id']) for r in runs)+'.','',
 '## Method','',
 '- Reused the AFL-21 staged real-price archive: NBA/NHL 2021–2026, MLB 2022–2026, NFL 2020–2026. Forward means starting-year seasons 2024–2026. These archives were used previously, so the forward split is retrospective, not an untouched holdout.',
 '- All bets are flat $1 paper bets at recorded two-sided prices; pushes are refunded. Each test places at most one bet per game and market.',
 '- all_best shops every archived book; pinnacle_lowvig uses Pinnacle, falling back to the lowest-vig sharp book; soft_best and soft_median use actual US soft-book quotes. Best means highest expected value under the contemporaneous reference probability.',
 '- CLV is closing sharp fair probability minus entry sharp fair probability, adjusted to the entry line. Close EV is closing fair probability divided by the entry price, minus one. Closing prices never determine entry.',
 '- Fatigue uses the union of staged schedules and only strictly earlier dates. road_b2b means the visiting team played the previous day; its spread bet is skipped if the home team is also on a back-to-back. home_rested means the home team has at least two full days off and more rest than the visitor. road_tired means only the visitor is on a back-to-back, 3-in-4, or 4-in-6.',
 '- Total deciles are fixed per sport from early totals in seasons through 2023. NFL key-number tests use the exact consensus line and execute at that same line.',
 '- Multiple-testing correction uses the larger of the game-clustered and date-clustered two-sided p-values. Seasonal figures embedded in all-history ledger rows are descriptive; selected seasonal tests are separately logged.',
 '- Promotion requires a preregistered primary hypothesis and passage in both correction families. Every row is also checked against the statistical bar.',
 '', '## Primary hypotheses','']+table(P)
md+=['','### Primary CLV diagnostics','','| Test | Bets | CLV (pp) | t game / date | Full BH q | Full Bonferroni |','|---|---:|---:|---:|---:|---:|']
for r in rows:
 if r['kind']=='clv_diagnostic':
  md.append(f"| {cl(r['description'])} | {r['n']} | {num(r.get('clv_pp'))} | {num(r.get('t_game'))} / {num(r.get('t_date'))} | {pv(r['bh_q_full'])} | {pv(r['bonferroni_p_full'])} |")

modes=['all_best','pinnacle_lowvig','soft_median','soft_best']
md+=['','## Track 1 — NBA and NHL rest and fatigue','',
 f"Forward tests with positive ROI: {tc['T1']['positive_roi']}/{tc['T1']['forward_tests']}; positive CLV: {tc['T1']['positive_clv']}/{tc['T1']['forward_tests']}. Tests overlap substantially.",'']
for scope in ['forward','all']:
 md += [f"### {'Forward 2024–2026' if scope=='forward' else 'All history 2021–2026'}: execution comparison",'',
 'Cells show net ROI (bets), followed by CLV in percentage points.','',
 '| Sport | Market | Signal | All books best | Pinnacle / low-vig | US soft median | US soft best |','|---|---|---|---:|---:|---:|---:|']
 groups=[]
 for r in rows:
  if r['track']=='T1' and r['scope']==scope and r['kind']=='strategy' and '|season=' not in r['description']:
   _,sp,mk,sig,phase,mode=parts(r)
   if (sp,mk,sig,phase) not in groups:groups.append((sp,mk,sig,phase))
 for sp,mk,sig,phase in groups:
  cells=[]
  for mode in modes:
   r=get('T1',scope,sp,mk,sig,phase,mode)
   cells.append(f"{short(r)}; {num(r.get('clv_pp'))}" if r else '—')
  md.append(f"| {sp} | {mk if mk=='Spread' else 'Total Under'} | {sig} | "+' | '.join(cells)+' |')
 md.append('')
md+=['### Forward best-available-price inference','']+table([r for r in rows if r['track']=='T1' and r['kind']=='strategy' and r['forward'] and parts(r)[5]=='all_best'])

md+=['','## Track 2 — Contrarian fade of extreme early-to-mid moves','',
 f"Forward tests with positive ROI: {tc['T2']['positive_roi']}/{tc['T2']['forward_tests']}; positive CLV: {tc['T2']['positive_clv']}/{tc['T2']['forward_tests']}.",'']
for scope in ['forward','all']:
 md += [f"### {'Forward 2024–2026' if scope=='forward' else 'All history 2020–2026'}: pooled",'']
 md += table([r for r in rows if r['track']=='T2' and r['kind']=='strategy' and r['scope']==scope and r['sport']=='ALL' and '|season=' not in r['description']])+['']
md+=['### Fade movement rates, pooled forward, best available price','',
 '| Test | Bets with close | Market reverted toward fade | Market continued original move | Unchanged | CLV t game / date |','|---|---:|---:|---:|---:|---:|']
for r in rows:
 if r['track']=='T2' and r['kind']=='strategy' and r['forward'] and r['sport']=='ALL' and parts(r)[5]=='all_best':
  md.append(f"| {cl(r['description'])} | {r.get('clv_n',0)} | {pct(r.get('continuation_rate'))} | {pct(r.get('reversion_rate'))} | {pct(r.get('unchanged_rate'))} | {num(r.get('clv_t_game'))} / {num(r.get('clv_t_date'))} |")
md+=['','In the ledger, continuation_rate is the share of bets with positive CLV and reversion_rate is the share with negative CLV, inherited from AFL-21. For a fade bet, positive CLV means the market reverted toward the fade side.','']
for scope in ['forward','all']:
 md += [f'### Per sport: {scope}','']+table([r for r in rows if r['track']=='T2' and r['kind']=='strategy' and r['scope']==scope and r['sport']!='ALL' and '|season=' not in r['description']])+['']

md+=['## Track 3 — Structural sportsbook biases','',
 'Total decile thresholds: '+json.dumps(details.get('deciles',{}))+'.','',
 '| Sport | Market | Bias | Phase | Forward ROI (bets) | Forward t game / date | Forward CLV (pp) | All-history ROI (bets) | Classification |',
 '|---|---|---|---|---:|---:|---:|---:|---|']
for b in bias:
 md.append(f"| {b['sport']} | {b['market']} | {b['signal']} | {b['phase']} | {pct(b['forward_roi'])} ({b['forward_n']}) | {num(b['forward_t_game'])} / {num(b['forward_t_date'])} | {num(b['forward_clv_pp'])} | {pct(b['all_roi'])} ({b['all_n']}) | {b['classification']} |")
md+=['','### Forward median soft-book benchmarks','']+table([r for r in rows if r['track']=='T3' and r['forward'] and parts(r)[5]=='soft_median'])

md+=['','## Seasonal breakdown','',
 'Descriptive net ROI (bets) by starting-year season at the best available price.','',
 '| Track | Sport | Market | Signal | Phase | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |',
 '|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
for r in rows:
 if r['kind']!='strategy' or r['scope']!='all' or '|season=' in r['description']:continue
 _,sp,mk,sig,phase,mode=parts(r)
 if mode!='all_best':continue
 if r['track']=='T2' and sp!='ALL':continue
 if r['track']=='T3' and sp=='ALL':continue
 se=r.get('seasonal',{})
 cells=[]
 for y in range(2020,2027):
  v=se.get(str(y));cells.append(f"{pct(v['roi'])} ({v['n']})" if v else '—')
 md.append(f"| {r['track']} | {sp} | {mk} | {sig} | {phase} | "+' | '.join(cells)+' |')

md+=['','## Verification and coverage','',
 json.dumps(dict(details=details,full_file_date_checks={k:v for k,v in checks.items() if k.startswith('full/')}),indent=2),'',
 'Protected live databases and services were not accessed. No live models were edited, no bets were placed, and nothing was pushed to git.','',
 '## Recommendation for AFL-23','',rec,'','AFL-23 was not launched.','']
(O/'summary.md').write_text('\n'.join(md))
shutil.copy2(I/'preregistration.json',O/'preregistration.json')
print(json.dumps(dict(tests=len(rows),promoted=len(promoted),statistical=len(statistical),telemetry=telemetry),indent=2))
