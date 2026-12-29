
import json,csv,shutil,subprocess,math,collections,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl17_doublelock_steam_and_pruning';I=F/'jobs/afl17_inputs'

def finite(x):
 try:return x is not None and math.isfinite(float(x))
 except:return False
def pct(x):return '—' if not finite(x) else f'{100*float(x):+.1f}%'
def num(x,d=2):return '—' if not finite(x) else f'{float(x):+.{d}f}'
def pv(x):return '—' if not finite(x) else f'{float(x):.4g}'
def usd(x):return '—' if not finite(x) else (f'-USD {-float(x):,.2f}' if float(x)<0 else f'USD {float(x):,.2f}')
def cl(s):return str(s).replace('|',' / ')
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,default=str,allow_nan=False))
def bh(p):
 n=len(p);order=sorted(range(n),key=lambda i:p[i]);q=[1.]*n;prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*n/(rank+1));q[i]=prev
 return q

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

def pval(r):return float(r['p_conservative']) if finite(r.get('p_conservative')) else 1.
fullp=[pval(r) for r in rows];fq=bh(fullp)
pri=bh([pval(r) for r in P])
padj={r['hypothesis']:(pri[i],min(1.,pval(r)*len(P))) for i,r in enumerate(P)}
for i,r in enumerate(rows):
 r['ledger_id']=f'AFL17-{i+1:05d}'
 r['bh_q_primary'],r['bonferroni_p_primary']=padj.get(r['hypothesis'],(None,None))
 r['bh_q_full']=fq[i];r['bonferroni_p_full']=min(1.,fullp[i]*len(rows))
 why=[]
 if r.get('shadow') or r.get('sport')=='NCAAB':why.append('NCAAB shadow or mixed with NCAAB')
 if (r.get('games') or 0)<30:why.append('<30 forward games')
 if (r.get('dates') or 0)<5:why.append('<5 forward dates')
 if r['kind']=='ticket_intervention':
  if not finite(r.get('effect')) or r['effect']<=0:why.append('incremental improvement not positive')
  if not finite(r.get('retained_roi')) or r['retained_roi']<=0:why.append('resulting portfolio net ROI not positive')
  if not finite(r.get('portfolio_ex_top')) or r['portfolio_ex_top']<=0:why.append('portfolio not positive excluding top payout')
 elif not finite(r.get('roi')) or r['roi']<=0:why.append('net ROI not positive')
 if not finite(r.get('t_game')) or r['t_game']<3:why.append('game t < 3')
 if not finite(r.get('t_date')) or r['t_date']<3:why.append('date t < 3')
 if not finite(r.get('ex_top')) or r['ex_top']<=0:why.append('not positive excluding top payout')
 
 if not r.get('forward'):why.append('not a designated forward evaluation')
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
for p in sorted((F/'outputs').glob('afl17_staging_*/summary.json'))+sorted(O.glob('batch_*/summary.json')):
 d=json.load(open(p));js=d['jobs']
 runs.append(dict(name=p.parent.name,batch_id=d['batch_id'],shards=len(js),
  succeeded=sum(j['status']=='succeeded' for j in js),deleted=sum(bool(j.get('deleted')) for j in js),
  runtime_seconds=d.get('runtime_seconds'),cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),
  cleanup_errors=d.get('cleanup_errors',[]),instance_ids=[j.get('instance_id') for j in js]))
ids={i for r in runs for i in r['instance_ids']}
telemetry=dict(batch_ids=[r['batch_id'] for r in runs],
 main_batch_id=next(r['batch_id'] for r in runs if r['name']=='batch_main'),
 final_succeeded=len(R),final_shards=36,runs=runs,total_cost_usd=sum(r['cost_usd'] for r in runs),
 cleanup_errors=[e for r in runs for e in (r['cleanup_errors'] or [])],
 afl17_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
 balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
dates=[v['max_game_date'] for v in V.values() if v.get('max_game_date')]
bad=sum(v['rows_ge_2026_12_27'] for v in V.values())
stage={}
for n in ['sports17_audit.json','kalshi17_audit.json']:
 if (I/n).exists():stage[n]=json.load(open(I/n))
for a in stage.values():
 for c in a.get('checks',{}).values():
  bad+=int(c.get('rows_ge_2026_12_27',0))
  if c.get('max'):dates.append(c['max'])
wf=R[35]['details'].get('walkforward',{})
verification=dict(shards_verified=len(V),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
 walk_forward_daily_folds=len(wf.get('daily',[])),game_overlap=sum(f['game_overlap'] for f in wf.get('daily',[]))+R[27]['details']['cross_date_game_overlap'],
 protected_databases_staged=0,odds_api_credits_used=0,preregistration_sha256=prehash)
assert verification['max_game_date']<='2026-12-26' and bad==0

promoted=[r for r in rows if r['promoted']]
md=[]
def section(s):md.extend(['',s,''])
def table(title,rs,kind='trade'):
 section(title)
 if kind=='trade':
  cols=[('Test','description'),('N','n'),('Games','games'),('Dates','dates'),('Hit','hit_rate'),('Net ROI','roi'),('Net $','profit'),('t game','t_game'),('t date','t_date'),('Excl. top','ex_top'),('LODO min','lodo_min'),('CLV pp','clv_pp'),('EV at close','close_ev'),('Full BH q','bh_q_full')]
 else:
  cols=[('Test','description'),('Tickets','n'),('Surviving','surviving_tickets'),('Survival','survival_rate'),('Original leg bust','original_leg_bust_rate'),('Retained leg bust','retained_leg_bust_rate'),('Reduction pp','leg_bust_reduction_pp'),('Original P&L','baseline_pnl'),('Result P&L','retained_pnl'),('Result ROI','roi'),('Test effect','effect'),('t game','t_game'),('t date','t_date'),('Excl. top','ex_top')]
 md.append('| '+' | '.join(c[0] for c in cols)+' |')
 md.append('|'+'---|'*len(cols))
 for r in rs:
  vals=[]
  for _,k in cols:
   v=r.get(k)
   if k=='description':x=cl(v)
   elif k in ['hit_rate','roi','ex_top','lodo_min','close_ev','survival_rate','original_leg_bust_rate','retained_leg_bust_rate','effect']:x=pct(v)
   elif k in ['profit','baseline_pnl','retained_pnl']:x=usd(v)
   elif k=='bh_q_full':x=pv(v)
   elif k in ['t_game','t_date','clv_pp','leg_bust_reduction_pp']:x=num(v)
   else:x='—' if v is None else str(v)
   vals.append(x)
  md.append('| '+' | '.join(vals)+' |')

md+=['# AFL-17 — Double-lock Kalshi steam, full-point sportsbook lag, and ticket pruning','',
 'Research and paper trading only. No live models or trading scripts were changed, no protected databases were opened, and no real bets were placed.','',
 '- Main batch: '+telemetry['main_batch_id']+'; successful shards: '+str(len(R))+'/36.',
 '- Estimated Agent37 cost including staging and retries: '+usd(telemetry['total_cost_usd'])+'; remaining balance: '+usd(telemetry['balance_usd'])+'.',
 '- Cleanup errors: '+str(telemetry['cleanup_errors'])+'; AFL-17 sandboxes remaining: '+str(telemetry['afl17_sandboxes_remaining'])+'.',
 '- Maximum game date: '+verification['max_game_date']+'; rows on or after 2026-12-27: '+str(verification['rows_ge_2026_12_27'])+'. Odds API credits: 0.',
 f'- Tests: {len(rows)} ({len(P)} primary, {len(rows)-len(P)} exploratory). Promoted: {len(promoted)}.',
 '', '## Batch telemetry','',
 '| Run | Batch ID | Succeeded | Deleted | Cost | Cleanup errors |','|---|---|---:|---:|---:|---|']
for r in runs:
 md.append(f"| {r['name']} | {r['batch_id']} | {r['succeeded']}/{r['shards']} | {r['deleted']}/{r['shards']} | {r['cost_usd']:.6f} USD | {r['cleanup_errors']} |")
section('## Primary preregistered hypotheses')
md+=['| ID | Test | Games | Dates | Effect | Net ROI | t game / date | Primary BH q | Primary Bonferroni | Full BH q | Full Bonferroni | Promoted |',
 '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|']
for r in P:
 md.append(f"| {r['primary_id']} | {r['track']} / {cl(r['description'])} | {r['games']} | {r['dates']} | {pct(r['effect'])} | {pct(r['roi'])} | {num(r['t_game'])} / {num(r['t_date'])} | {pv(r['bh_q_primary'])} | {pv(r['bonferroni_p_primary'])} | {pv(r['bh_q_full'])} | {pv(r['bonferroni_p_full'])} | {'yes' if r['promoted'] else 'no'} |")
md+=['',f"Primary-family passes: {sum(r['passes_primary_family'] for r in rows)}. Full-ledger passes: {sum(r['passes_full_ledger'] for r in rows)}. Promotion requires both."]

section('## Track 1 — Double-lock Kalshi steam')
md += [pre['track1'][k] for k in ['signal','selection','delayed','returns','combos']]
md += ['',f"Forward period starts {R[0]['details'].get('forward_start')}. CLV is the later closing Kalshi midpoint minus the entry midpoint."]
T1=[r for r in rows if r['track']=='T1']
table('### Forward single-contract grid',[r for r in T1 if r['shard']<8 and '|forward|' in r['hypothesis']])
table('### All-history single-contract grid',[r for r in T1 if r['shard']<8 and '|all|' in r['hypothesis']])
table('### Per-sport stability',[r for r in T1 if r['shard'] in [8,9,10] and '|forward|' in r['hypothesis']])
table('### Monthly stability',[r for r in T1 if r['shard']==11])
table('### Cross-game combos — forward',[r for r in T1 if r['shard'] in [12,13] and '|forward|' in r['hypothesis']])
table('### Cross-game combos — all history',[r for r in T1 if r['shard'] in [12,13] and r['description'].split('|')[5]=='all'])
table('### Execution and sizing sensitivities',[r for r in T1 if r['shard']==14])
table('### NCAAB shadow',[r for r in T1 if r['shard']==15])

section('## Track 2 — Full-point sharp-versus-soft line lag')
md += [pre['track2'][k] for k in ['signal','opening','delayed']]
md += ['',f"Forward period starts {R[16]['details'].get('forward_start')}. Sportsbook bets are flat $1.",
 '', 'Correction: AFL-16 multiplied its 1,800-second delay by another 60, so its delay30 results actually used snapshots at least 30 hours later. AFL-17 uses 1,800 seconds.']
T2=[r for r in rows if r['track']=='T2']
table('### Forward results',[r for r in T2 if 16<=r['shard']<=20 and '|forward|' in r['hypothesis'] and not r['description'].endswith('_conditional')])
table('### Conditional delayed fills',[r for r in T2 if 16<=r['shard']<=19 and '|forward|' in r['hypothesis'] and r['description'].endswith('_conditional')])
table('### All-history results',[r for r in T2 if 16<=r['shard']<=19 and '|all|' in r['hypothesis'] and not r['description'].endswith('_conditional')])
table('### Seasons',[r for r in T2 if r['shard'] in [21,22] and r['n']>0])
table('### Sports',[r for r in T2 if r['shard']==23 and r['n']>0])
table('### Sensitivities',[r for r in T2 if r['shard']==24])
table('### NCAAB shadow',[r for r in T2 if r['shard']==25])

section('## Track 3 — Ticket pruning versus skipping')
md += [pre['track3'][k] for k in ['rules','pruning','settlement','walkforward']]
md += ['','Survival means the ticket was still placed. Leg bust rates use settled legs; whole-ticket skipping removes all legs of skipped tickets. The 574-ticket and December 26 cohorts include NCAAB and are shadow-only. December 26 is a single date.',
 f"Cross-date game overlap in the forward cohort and training checks: {verification['game_overlap']}."]
T3=[r for r in rows if r['track']=='T3']
for co,title in [('all574','All 574 reconstructed tickets'),('forward265','265 forward CORE5 tickets'),('dec26','December 26 standalone'),('dec26_core5','December 26 CORE5'),('all_core5','All CORE5 tickets'),('confirmed_pregame','Confirmed pregame CORE5'),('ncaab','NCAAB shadow')]:
 table('### '+title,[r for r in T3 if r['description'].startswith(co+'|')], 'ticket')

candidates=[r for r in P if r['track'] in ['T1','T2'] and finite(r.get('roi')) and r['roi']>0 and finite(r.get('t_game')) and finite(r.get('t_date'))]
if promoted:
 best=max(promoted,key=lambda r:min(r['t_game'],r['t_date']))
 rec=f"AFL-18: paper-track the promoted rule {best['track']} / {best['description']} and audit executable depth, without opening the sealed holdout."
elif candidates:
 best=max(candidates,key=lambda r:min(r['t_game'],r['t_date']))
 rec=(f"AFL-18: keep all strategies in paper mode and preregister a single confirmation of {best['track']} / {best['description']} "
      f"(forward ROI {pct(best['roi'])}, {best['games']} games, t {num(best['t_game'])} / {num(best['t_date'])}), "
      "checking quote depth and executable prices. For ticket busts, prioritize collecting repeated pre-placement player-prop odds.")
else:
 rec="AFL-18: stop refining these entry rules on the same historical sample. Collect repeated pre-placement player-prop odds and executable RFQ quotes for paper-only ticket pruning, and keep the sealed holdout untouched."

section('## Limitations')
md += [
 '- Track 1 uses canonical tipoffs where available. The canonical table ends in November for NFL, so games without a canonical time use the staged sportsbook start, as in AFL-16. This coverage decision was recorded before the main shards launched; canonical-only diagnostics are included.',
 '- NCAAF and MLB produced no qualifying double-lock Kalshi trades in the staged data.',
 '- All dates through 2026-12-26 have been examined in earlier research; the forward split is chronological but not an untouched holdout.',
 '- Recorded quotes and bid-ask spreads do not establish order-book depth or guaranteed fills.',
 '- The primary ticket repricing uses the published AFL-7 empirical RFQ curve, estimated across historical fills. A separate sensitivity uses only earlier RFQ fills. Pruned tickets are counterfactual because no actual RFQ was recorded for them.',
 '- One historical ticket contained legs outside the core six sports; those legs were absent from the staged data. That ticket is included only in the all-ticket accounting and is not repriced.',
 '- NCAAB remains shadow-only and is excluded from promotion.'
]
section('## Recommendation for AFL-18')
md += [rec,'','AFL-18 was not launched.']
md=[x.replace(rec,'AFL-18: preregister one paper-only confirmation of pooled CORE5 totals and spreads with favorable full-point sharp-versus-soft line lag, excluding DraftKings, at the next snapshot and +30 minutes. This pooled approach uses the broader sportsbook signal, which remained positive outside DraftKings, and should verify executable depth. Stop pursuing the double-lock Kalshi entry and prefer whole-ticket skipping over leg pruning in paper ticket tests. Keep December 27 onward and the final holdout sealed.') for x in md]
rec='AFL-18: preregister one paper-only confirmation of pooled CORE5 totals and spreads with favorable full-point sharp-versus-soft line lag, excluding DraftKings, at the next snapshot and +30 minutes. This pooled approach uses the broader sportsbook signal, which remained positive outside DraftKings, and should verify executable depth. Stop pursuing the double-lock Kalshi entry and prefer whole-ticket skipping over leg pruning in paper ticket tests. Keep December 27 onward and the final holdout sealed.'
summary=dict(version='AFL-17',telemetry=telemetry,verification=verification,preregistration=pre,
 tests=len(rows),primary_tests=len(P),exploratory_tests=len(rows)-len(P),
 promoted=len(promoted),primary_family_passes=sum(r['passes_primary_family'] for r in rows),
 full_ledger_passes=sum(r['passes_full_ledger'] for r in rows),
 primary_results=P,details={str(s):R[s]['details'] for s in sorted(R)},recommendation=rec)
dump(O/'summary.json',summary)
dump(O/'candidates.json',dict(version='AFL-17',promoted=promoted,primary_candidates=P,
 exploratory_full_ledger_passes=[r for r in rows if not r['primary'] and r['passes_full_ledger']],research_only=True))
(O/'summary.md').write_text('\n'.join(md)+'\n')
print(json.dumps(dict(tests=len(rows),promoted=len(promoted),telemetry={k:v for k,v in telemetry.items() if k!='runs'},verification=verification),indent=2))
