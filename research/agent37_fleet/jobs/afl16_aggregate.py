
import json,csv,shutil,subprocess,math,collections,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl16_bust_veto_and_steam_lag';I=F/'jobs/afl16_inputs'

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
 r['ledger_id']=f'AFL16-{i+1:05d}'
 r['bh_q_primary'],r['bonferroni_p_primary']=padj.get(r['hypothesis'],(None,None))
 r['bh_q_full']=fq[i];r['bonferroni_p_full']=min(1.,fullp[i]*len(rows))
 why=[]
 if r.get('shadow') or r.get('sport')=='NCAAB':why.append('NCAAB shadow or mixed with NCAAB')
 if (r.get('games') or 0)<30:why.append('<30 forward games')
 if (r.get('dates') or 0)<5:why.append('<5 forward dates')
 if r['kind']=='veto':
  if not finite(r.get('effect')) or r['effect']<=0:why.append('veto savings not positive')
  if not finite(r.get('retained_roi')) or r['retained_roi']<=0:why.append('retained net ROI not positive')
 elif not finite(r.get('roi')) or r['roi']<=0:why.append('net ROI not positive')
 if not finite(r.get('t_game')) or r['t_game']<3:why.append('game t < 3')
 if not finite(r.get('t_date')) or r['t_date']<3:why.append('date t < 3')
 if not finite(r.get('ex_top')) or r['ex_top']<=0:why.append('not positive excluding top payout')
 if not finite(r.get('lodo_min')) or r['lodo_min']<=0:why.append('LODO not positive')
 if not (r['primary'] or '|forward|' in r['hypothesis']):why.append('not a designated forward evaluation')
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
for p in sorted((F/'outputs').glob('afl16_staging_*/summary.json'))+sorted(O.glob('batch_*/summary.json')):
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
 afl16_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
 balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
dates=[v['max_game_date'] for v in V.values() if v.get('max_game_date')]
bad=sum(v['rows_ge_2026_12_27'] for v in V.values())
stage={}
for n in ['sports_stage_audit.json','kalshi_stage_audit.json']:
 if (I/n).exists():stage[n]=json.load(open(I/n))
for a in stage.values():
 for c in a.get('checks',{}).values():
  bad+=int(c.get('rows_ge_2026_12_27',0))
  if c.get('max'):dates.append(c['max'])
wf=R[5]['details'].get('walkforward',{})
verification=dict(shards_verified=len(V),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
 walk_forward_daily_folds=len(wf.get('daily',[])),game_overlap=sum(f['game_overlap'] for f in wf.get('daily',[])),
 protected_databases_staged=0,odds_api_credits_used=0,preregistration_sha256=prehash)
assert verification['max_game_date']<='2026-12-26' and bad==0
promoted=[r for r in rows if r['promoted']]
def rank(r):
 return min(r['t_game'],r['t_date']) if finite(r.get('t_game')) and finite(r.get('t_date')) else -999
watch=sorted([r for r in rows if not r['shadow'] and not r['promoted'] and finite(r.get('effect')) and r['effect']>0 and r['games']>=30],key=rank,reverse=True)
dump(O/'candidates.json',dict(version='AFL-16',promoted=promoted,primary=P,watchlist=watch[:30]))

md=['# AFL-16 — Kalshi bust vetoes, intraday sharp-to-soft lag, and with-steam trades','','Research and paper trading only.','',
 f"- Main batch: {telemetry['main_batch_id']}; successful shards: {len(R)}/36.",
 f"- Estimated Agent37 cost including staging and retries: {usd(telemetry['total_cost_usd'])}; remaining balance: USD {telemetry['balance_usd']:.6f}.",
 f"- Cleanup errors: {telemetry['cleanup_errors']}; AFL-16 sandboxes remaining: {telemetry['afl16_sandboxes_remaining']}.",
 f"- Maximum game date: {verification['max_game_date']}; rows on or after 2026-12-27: {bad}. No Odds API credits used.",
 f"- Tests: {len(rows)} ({len(P)} primary, {len(rows)-len(P)} exploratory). Promoted: {len(promoted)}.",'',
 '## Definitions','',
 '- Track 1: a veto skips the entire original ticket. Dollar savings are the negative of the actual profit or loss of skipped tickets. No replacement ticket price is assumed. Ticket tests cluster tickets connected by shared games.',
 '- A: adverse sharp steam; B: at most one leg per player; C: player YES with absolute pregame spread >=10; D: player YES for a bench/rotation player (starter rate <0.5) or a back-to-back. A, C and D apply to legs with ask >=0.80.',
 '- Excess bust = actual bust minus (1 - Kalshi ask). Reduction = original excess-bust rate minus retained excess-bust rate.',
 '- Track 2: flat USD 1 sportsbook paper bets, one per game and market for each strategy. CLV is closing de-vigged probability minus entry de-vigged probability at the entry line. EV at close uses the closing fair probability and the price paid.',
 '- Track 3: flat paper bets costing USD 1 including the Kalshi taker fee 0.07 × ask × (1 − ask). CLV is the later closing Kalshi midpoint minus the entry midpoint.',
 '- Primary tests use chronological forward periods. The historical data were previously examined in AFL-15, so these are not untouched prospective results. NCAAB is shadow-only.','',
 '## Primary preregistered hypotheses','']

def table(title,headers,body):
 md.extend(['',f'### {title}','','| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|'])
 for b in body:md.append('| '+' | '.join(str(x) for x in b)+' |')
table('Primary results',['ID','Test','N','Games','Dates','Effect','Retained / net ROI','t game / date','Primary BH q','Primary Bonferroni','Full BH q','Full Bonferroni','Promoted'],
 [[r['primary_id'],cl(r['description']),r['n'],r['games'],r['dates'],pct(r.get('effect')),pct(r.get('roi')),
 num(r.get('t_game'))+' / '+num(r.get('t_date')),pv(r['bh_q_primary']),pv(r['bonferroni_p_primary']),
 pv(r['bh_q_full']),pv(r['bonferroni_p_full']),'yes' if r['promoted'] else 'no'] for r in P])
md+=['','For Track 1, effect is the incremental saving per original dollar; for Tracks 2 and 3, effect is net ROI.','',
 '## Track 1 — Composite pre-placement bust veto','',
 'Board coverage: '+json.dumps(R[0]['details']),'',
 'Ticket coverage: '+json.dumps(R[4]['details']),'',
 'Pregame ticket-leg coverage: '+json.dumps(R[7]['details']),'']

def legtable(title,prefix):
 rs=[r for r in rows if r['track']=='T1' and r['description'].startswith(prefix) and r['market']=='Legs']
 table(title,['Test','Legs','Flagged','Flagged bust','Flagged excess (pp)','Excess reduction (pp)','Retained ROI','Savings / original USD 1','t game / date','Savings excl. top','LODO min'],
 [[cl(r['description']),r['n'],r.get('flagged',0),pct(r.get('flagged_bust_rate')),num(r.get('flagged_excess_bust_pp')),
 num(r.get('excess_bust_reduction_pp')),pct(r.get('retained_roi')),pct(r.get('effect')),
 num(r.get('t_game'))+' / '+num(r.get('t_date')),pct(r.get('ex_top')),pct(r.get('lodo_min'))] for r in rs])
def ticktable(title,prefix):
 rs=[r for r in rows if r['track']=='T1' and r['description'].startswith(prefix) and r['market']=='Tickets']
 table(title,['Test','Tickets','Vetoed','Baseline P/L','Savings','Retained P/L','Baseline ROI','Retained ROI','t game / date','Savings excl. top','LODO min'],
 [[cl(r['description']),r['n'],r.get('flagged',0),usd(r.get('baseline_pnl')),usd(r.get('profit')),usd(r.get('retained_pnl')),
 pct(r.get('baseline_roi')),pct(r.get('retained_roi')),num(r.get('t_game'))+' / '+num(r.get('t_date')),
 pct(r.get('ex_top')),pct(r.get('lodo_min'))] for r in rs])

legtable('Full high-probability board','board|CORE5|all|')
legtable('Forward high-probability board','board|CORE5|forward|')
ticktable('Walk-forward tickets','tickets|CORE5|forward|')
ticktable('All non-NCAAB tickets','tickets|CORE5|all574scope|')
ticktable('Confirmed all-pregame tickets','tickets|CORE5|confirmed_pregame|')
md+=['','December 26 coverage: '+json.dumps(R[6]['details'])]
ticktable('December 26 tickets','tickets|Dec26|')
legtable('December 26 ticket legs','ticket_legs|Dec26|')
legtable('Real-ticket legs','ticket_legs|CORE5|')
ticktable('Chronological folds','tickets|CORE5|fold')
ticktable('NCAAB shadow tickets','tickets|NCAAB|')
ticktable('All 574 tickets, including NCAAB shadow','tickets|ALL574')
for sp in ['NBA','NFL','NHL','NCAAF','MLB','NCAAB']:legtable('Board — '+sp,'board|'+sp+'|')
legtable('Board liquidity sensitivity','board|CORE5|spread<=')
for typ in ['player_yes','player_no','game_team','game_total']:legtable('Board — '+typ,'board|CORE5|'+typ+'|')
md+=['',f"Walk-forward daily folds: {len(wf.get('daily',[]))}; training/test game overlap: {verification['game_overlap']}; later tickets purged for cross-date game overlap: {wf.get('purged_cross_date_tickets',0)}.",'']

def sportstable(title,rs):
 table(title,['Test','Bets','Signals','Fill rate','ROI','t game / date','ROI excl. top','LODO min','CLV (pp)','EV at close'],
 [[cl(r['description']),r['n'],r.get('signals','—'),pct(r.get('fill_rate')),pct(r.get('roi')),
 num(r.get('t_game'))+' / '+num(r.get('t_date')),pct(r.get('ex_top')),pct(r.get('lodo_min')),
 num(r.get('clv_pp')),pct(r.get('close_ev'))] for r in rs])
T2=[r for r in rows if r['track']=='T2']
md+=['## Track 2 — Intraday pregame sharp-to-soft lag','']
for mk in ['Total','Spread','Total+Spread']:
 sportstable(mk+' — pooled',[r for r in T2 if r['description'].startswith(f'CORE5|{mk}|') and ('|all|' in r['description'] or '|forward|' in r['description'])])
for title,token in [
 ('Line-lag decomposition','|lag_'),('First dislocation within each line-lag category','|first_within_lag|'),
 ('Soft-book attribution','|book_partition|'),('First dislocation within each soft book','|first_within_book|'),
 ('Seasons','|season='),('Sensitivity','|after_first_snapshot|'),('Five-minute freshness','|fresh5|'),
 ('Sharp anchors','|anchor='),('Delayed fills excluding close','|exclude_closing_fill|')]:
 sportstable(title,[r for r in T2 if token in r['description']])
sportstable('Sports',[r for r in T2 if r['sport']!='CORE5' and '|lag_' not in r['description']])

T3=[r for r in rows if r['track']=='T3']
md+=['','## Track 3 — Buying the with-steam Kalshi side','']
sportstable('All history',[r for r in T3 if r['description'].startswith('CORE5|all|')])
sportstable('Forward period',[r for r in T3 if r['description'].startswith('CORE5|forward|')])
for sp in ['NBA','NFL','NHL','NCAAF','MLB','NCAAB']:
 sportstable(sp+(' — shadow' if sp=='NCAAB' else ''),[r for r in T3 if r['sport']==sp])
sportstable('One contract per game',[r for r in T3 if '|one_per_game|' in r['description']])
sportstable('Market families, sides and months',[r for r in T3 if any(x in r['description'] for x in ['|family=','|side=','|month='])])

props=stage.get('kalshi_stage_audit.json',{}).get('audit',{}).get('props',{})
limitations=[
 'Historical quotes do not prove that the recorded price was fillable for a given size. Delayed fills use only recorded later quotes.',
 'Player-prop coverage is limited to existing timestamped files and exact player and line matches. Missing steam is treated as unknown, not as evidence of no movement.',
 'The full board uses the latest confirmed pregame quote for each contract, matching AFL-15. Track 3 instead enters at the first quote after favorable steam.',
 'Ticket dollars retain recorded stakes and profit or loss, including previously noted tickets whose recorded losses exceeded their stakes.',
 'All periods are retrospective and end on 2026-12-26. December 27 onward and the final holdout were not used.'
]
md+=['','## Player-prop data inventory','',json.dumps(props),'','## Limitations','']+['- '+x for x in limitations]
md+=['','## Promotion','',f"**{len(promoted)} candidate(s) cleared the full promotion bar.**",
 f"Primary-family passes: {sum(r['passes_primary_family'] for r in rows)}. Full-ledger passes: {sum(r['passes_full_ledger'] for r in rows)}."]
lead=next((r for r in watch if r['track'] in ['T2','T3'] and ('|forward|' in r['description'])),None)
if lead is None:lead=watch[0] if watch else None
if lead:
 recommendation=(f"AFL-17: run a narrow paper-only confirmation of {lead['description']}, "
  "with emphasis on delayed executable prices and one position per game. In parallel, improve timestamped pre-placement player-prop, injury and minutes coverage for high-probability Kalshi legs. "
  "Keep December 27 onward and the final holdout sealed unless a separate prospective evaluation is authorized.")
else:
 recommendation=("AFL-17: focus on auditing timestamped pre-placement player-prop, injury and minutes data to explain high-probability Kalshi busts, "
 "and test a small frozen set of paper-only ticket vetoes. Keep the final holdout sealed.")
md+=['','## Recommendation for AFL-17','',recommendation,'','AFL-17 was not launched.','']
(O/'summary.md').write_text('\n'.join(md))
dump(O/'summary.json',dict(version='AFL-16',telemetry=telemetry,verification=verification,
 multiple_testing=dict(tests=len(rows),primary=len(P),exploratory=len(rows)-len(P),
 primary_family_passes=sum(r['passes_primary_family'] for r in rows),
 full_ledger_passes=sum(r['passes_full_ledger'] for r in rows),promoted=len(promoted)),
 preregistration=pre,primary=P,tracks={f'track{i}':[r for r in rows if r['track']==f'T{i}'] for i in [1,2,3]},
 details={str(s):R[s]['details'] for s in sorted(R)},staging=stage,limitations=limitations,recommendation=recommendation))
shutil.copy2(I/'preregistration.json',O/'preregistration.json')
print(json.dumps(dict(telemetry={k:v for k,v in telemetry.items() if k!='runs'},verification=verification,tests=len(rows),promoted=len(promoted)),indent=2))
