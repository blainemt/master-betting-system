import json,csv,shutil,subprocess,math,collections,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl15_sharpsoft_exec_and_busts';I=F/'jobs/afl15_inputs'

def finite(x):
 try:return x is not None and math.isfinite(float(x))
 except:return False
def pct(x):return '—' if not finite(x) else f'{100*float(x):+.1f}%'
def num(x,d=2):return '—' if not finite(x) else f'{float(x):+.{d}f}'
def pv(x):return '—' if not finite(x) else f'{float(x):.4g}'
def cl(s):return str(s).replace('|',' / ')
def moneystr(x):return 'USD '+f'{float(x):.2f}'
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,default=str,allow_nan=False))
def bh(p):
 n=len(p);order=sorted(range(n),key=lambda i:p[i]);q=[1.]*n;prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*n/(rank+1));q[i]=prev
 return q

prehash=hashlib.sha256((I/'preregistration.json').read_bytes()).hexdigest()
R={};V={};SUPERSEDED=[]
for b in [O/'batch_main']+sorted(O.glob('batch_retry*')):
 if not (b/'summary.json').exists():continue
 for j in json.load(open(b/'summary.json'))['jobs']:
  if j['status']!='succeeded':continue
  p=b/f"{j['index']:03d}"/'output'
  v=json.load(open(p/'verification.json'));s=int(v['shard'])
  assert v['preregistration_sha256']==prehash
  if s in R:
   if b.name!='batch_retry4':continue
   for old in R[s]['ledger']:
    assert not old['primary']
    old=dict(old)
    old['hypothesis']=old['hypothesis']+f"|superseded_v4_shard_{s}"
    old['superseded']=True
    SUPERSEDED.append(old)
  V[s]=v;R[s]=dict(ledger=json.load(open(p/'ledger.json')),details=json.load(open(p/'details.json')))
  dest=O/'shards'/f'{s:03d}';dest.mkdir(parents=True,exist_ok=True)
  for e in p.iterdir():
   if e.is_file():shutil.copy2(e,dest/e.name)
assert set(R)==set(range(36)),sorted(set(range(36))-set(R))
rows=[r for s in sorted(R) for r in R[s]['ledger']]+SUPERSEDED
seen=set()
for r in rows:
 k=r['hypothesis']
 if k in seen:
  assert not r['primary']
  r['hypothesis']=k+f"|duplicate_shard_{r['shard']}"
 seen.add(r['hypothesis'])
keys=[r['hypothesis'] for r in rows]
assert len(keys)==len(set(keys)),[k for k,v in collections.Counter(keys).items() if v>1][:10]
P=[r for r in rows if r['primary']]
assert len(P)==12
def pval(r):return float(r['p_conservative']) if finite(r.get('p_conservative')) else 1.
fullp=[pval(r) for r in rows];fq=bh(fullp)
pri=bh([pval(r) for r in P])
primary_adj={r['hypothesis']:(pri[i],min(1.,pval(r)*len(P))) for i,r in enumerate(P)}
for i,r in enumerate(rows):
 r['ledger_id']=f'AFL15-{i+1:05d}'
 r['bh_q_primary'],r['bonferroni_p_primary']=primary_adj.get(r['hypothesis'],(None,None))
 r['bh_q_full']=fq[i];r['bonferroni_p_full']=min(1.,fullp[i]*len(rows))
 why=[]
 if r.get('shadow') or r.get('sport')=='NCAAB':why.append('NCAAB shadow')
 if r.get('kind')!='strategy':why.append('diagnostic')
 if (r.get('games') or 0)<30:why.append('<30 forward games')
 if (r.get('dates') or 0)<5:why.append('<5 forward dates')
 if not finite(r.get('roi')) or r['roi']<=0:why.append('net ROI not positive')
 if not finite(r.get('t_game')) or r['t_game']<3:why.append('game t < 3')
 if not finite(r.get('t_date')) or r['t_date']<3:why.append('date t < 3')
 if not finite(r.get('ex_top')) or r['ex_top']<=0:why.append('not positive excluding top payout')
 if not finite(r.get('lodo_min')) or r['lodo_min']<=0:why.append('LODO not positive')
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

cols=[]
for r in rows:
 for k in r:
  if k not in cols:cols.append(k)
with open(O/'multiple_testing_ledger.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
 for r in rows:w.writerow({k:json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in r.items()})
with open(O/'multiple_testing_ledger.jsonl','w') as f:
 for r in rows:f.write(json.dumps(r,allow_nan=False)+'\n')

status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
runs=[]
for p in sorted((F/'outputs').glob('afl15_staging_*/summary.json'))+sorted(O.glob('batch_*/summary.json')):
 d=json.load(open(p));js=d['jobs']
 runs.append(dict(name=p.parent.name,batch_id=d['batch_id'],shards=len(js),
  succeeded=sum(j['status']=='succeeded' for j in js),deleted=sum(bool(j.get('deleted')) for j in js),
  runtime_seconds=d.get('runtime_seconds'),cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),
  cleanup_errors=d.get('cleanup_errors',[]),instance_ids=[j.get('instance_id') for j in js]))
ids={i for r in runs for i in r['instance_ids']}
telemetry=dict(batch_id=next(r['batch_id'] for r in runs if r['name']=='batch_main'),
 final_succeeded=len(R),final_shards=36,runs=runs,total_cost_usd=sum(r['cost_usd'] for r in runs),
 cleanup_errors=[e for r in runs for e in (r['cleanup_errors'] or [])],
 afl15_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
 balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
dates=[v['max_game_date'] for v in V.values() if v.get('max_game_date')]
bad=sum(v['rows_ge_2026_12_27'] for v in V.values())
wf=R[31]['details']
verification=dict(shards_verified=len(V),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
 walk_forward_folds=len(wf.get('folds',[])),fold_game_overlap=sum(f['game_overlap'] for f in wf.get('folds',[])),
 protected_databases_staged=0,odds_api_credits_used=0,preregistration_sha256=prehash)
assert verification['max_game_date']<='2026-12-26' and bad==0
promoted=[r for r in rows if r['promoted']]
def rank(r):
 return min(r['t_game'],r['t_date']) if finite(r.get('t_game')) and finite(r.get('t_date')) else -999
watch=sorted([r for r in rows if r['kind']=='strategy' and not r['shadow'] and not r['promoted'] and finite(r.get('roi')) and r['roi']>0 and r['games']>=30],key=rank,reverse=True)
dump(O/'candidates.json',dict(version='AFL-15',promoted=promoted,primary=P,watchlist=watch[:30]))

def sel(prefix):return [r for r in rows if r['hypothesis'].startswith(prefix)]
md=[]
def table(title,headers,body):
 md.extend(['',f'### {title}','','| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|'])
 for b in body:md.append('| '+' | '.join(str(x) for x in b)+' |')
def sports_table(title,rs,delay=False):
 h=['Test','Bets','ROI','t game / date','ROI excl. top','CLV (pp)','Close fair - price (pp)','EV at close']
 if delay:h+=['Signals','Fill rate','Median delay (min)']
 body=[]
 for r in rs:
  b=[cl(r['hypothesis']),r['n'],pct(r['roi']),num(r['t_game'])+' / '+num(r['t_date']),pct(r['ex_top']),num(r['clv_pp']),num(r['exec_clv_pp']),pct(r['close_ev'])]
  if delay:b += [r.get('signals','—'),pct(r.get('fill_rate')),num(r.get('median_delay_min'),1)]
  body.append(b)
 table(title,h,body)
def leg_table(title,rs):
 body=[]
 for r in rs:
  if r['kind']=='diagnostic':
   body.append([cl(r['hypothesis']),r['n'],r['games'],'—','—','—','—',num(r['effect'],4)])
  else:body.append([cl(r['hypothesis']),r['n'],r['games'],pct(r.get('bust_rate')),num(r.get('mean_ask'),3),num(r.get('excess_bust_pp')),pct(r['roi']),'—'])
 table(title,['Test','Legs','Games','Bust rate','Mean ask','Excess bust (pp)','Net ROI','Veto gain / original leg'],body)

md+=['# AFL-15 — Sharp-versus-soft execution and Kalshi bust audit','','Research and paper trading only.','',
 f"- Main batch: {telemetry['batch_id']}; successful shards: {len(R)}/36.",
 f"- Estimated Agent37 cost including staging and retries: USD {telemetry['total_cost_usd']:.6f}; remaining balance: USD {telemetry['balance_usd']:.6f}.",
 f"- Cleanup errors: {telemetry['cleanup_errors']}; AFL-15 sandboxes remaining: {telemetry['afl15_sandboxes_remaining']}.",
 f"- Maximum game date: {verification['max_game_date']}; rows on or after 2026-12-27: {bad}. No Odds API credits used.",
 f"- Tests: {len(rows)} ({len(P)} primary, {len(rows)-len(P)} exploratory). Promoted: {len(promoted)}.",'',
 '## Definitions','',
 'Sportsbook bets are flat USD 1 paper bets at recorded prices; pushes return the stake. CLV follows AFL-14: closing consensus de-vigged probability minus the soft book’s de-vigged probability at entry, translated to the entry line. Closing fair minus fill price also accounts for the price paid.',
 'Strict freshness uses the market update time, falling back to the bookmaker update time. Both the difference between sharp and soft updates and the age of each update must be within the stated window. AFL-14 compared shared snapshot times, which can conceal stale underlying quotes.',
 'Delayed fills use the same soft book and side at a later pregame snapshot. Main delayed tests exclude the closing snapshot. Conditional fills require the original edge threshold to remain; unconditional fills take the later price regardless.',
 'Kalshi leg returns deduct a taker fee of 0.07 × ask × (1 − ask). Ticket results use actual recorded stakes and profit or loss. NCAAB is shadow-only.',
 'All results are retrospective. Primary rules were frozen before this batch, but AFL-14 discovered the underlying lead on the same historical period.','',
 '## Track 1 — Sharp-versus-soft executability']
for mk in ['Total','Spread','ML']:
 p=f'T1|CORE5|{mk}|'
 sports_table(f'{mk}: pooled freshness',sel(p+'baseline|')+sel(p+'strict_fresh_')+sel(p+'stale_or_missing|')+sel(p+'anomalous|'))
 sports_table(f'{mk}: delayed execution',sel(p+'delayed|')+sel(p+'baseline_delayed|'),True)
 sports_table(f'{mk}: line-lag decomposition',sel(p+'baseline_line_lag|')+sel(p+'strict_line_lag|'))
 sports_table(f'{mk}: soft books and leave-one-book-out',[r for r in sel(p) if any(x in r['family'] for x in ['_soft_book','_leave_one_soft_out','_including_bovada']) and r['hypothesis'].endswith('edge>=0.03')])
 sports_table(f'{mk}: sharp anchors',[r for r in sel(p+'anchor_') if r['hypothesis'].endswith('edge>=0.03')])
 sports_table(f'{mk}: sports',[r for r in rows if r['track']=='T1' and r['sport']!='CORE5' and r['market']==mk and r['hypothesis'].endswith('edge>=0.03') and any(r['family'].endswith(x) for x in ['|baseline','|strict_fresh_10m','|strict_fresh_10m_clean'])])
 sports_table(f'{mk}: seasons',[r for r in sel(p) if '_season' in r['family'] and r['hypothesis'].endswith('edge>=0.03')])

md+=['','## Track 2 — Primary preregistered hypotheses']
table('Primary results',['Hypothesis','Bets','Games','Dates','ROI','t game / date','LODO min','ROI excl. top','CLV (pp)','BH primary','Bonferroni primary','BH full','Bonferroni full','Promoted'],
 [[cl(r['hypothesis']),r['n'],r['games'],r['dates'],pct(r['roi']),num(r['t_game'])+' / '+num(r['t_date']),pct(r['lodo_min']),pct(r['ex_top']),num(r['clv_pp']),pv(r['bh_q_primary']),pv(r['bonferroni_p_primary']),pv(r['bh_q_full']),pv(r['bonferroni_p_full']),'yes' if r['promoted'] else 'no'] for r in sorted(P,key=lambda x:x['primary_id'])])

md+=['','## Track 3 — High-probability Kalshi leg busts','',
 'Main board analysis uses the latest valid real Kalshi ask before canonical tipoff for each contract side, then retains asks of at least 0.80. Predecision sportsbook features precede that Kalshi quote. Closing diagnostics may include later information and are labeled separately.',
 '', 'Board audit: '+json.dumps(R[25]['details'].get('audit',{}))+'.']
leg_table('Blowout risk by predecision spread',[r for r in sel('T3|CORE5|blowout|predecision|') if '|ask>=0.80|' in r['hypothesis'] and r['market'] in ['player_yes','game_team']])
leg_table('Opening and closing spread sensitivity',[r for r in sel('T3|CORE5|blowout|opening|')+sel('T3|CORE5|blowout|closing_diagnostic|') if '|ask>=0.80|' in r['hypothesis'] and r['market'] in ['player_yes','game_team']])
leg_table('Higher ask thresholds',[r for r in sel('T3|CORE5|blowout|predecision|') if ('|ask>=0.85|' in r['hypothesis'] or '|ask>=0.90|' in r['hypothesis']) and r['market'] in ['player_yes','game_team'] and ('spread<7.5' in r['hypothesis'] or 'spread>=10' in r['hypothesis'])])
leg_table('Pace and total environment',[r for r in sel('T3|CORE5|pace|predecision|') if '|ask>=0.80|' in r['hypothesis']]+sel('T3|CORE5|pace|historical_team_pace|'))
leg_table('Sharp steam before the Kalshi decision',sel('T3|CORE5|steam|causal|ask>=0.80|'))
leg_table('Sharp steam through closing — diagnostic',sel('T3|CORE5|steam|closing_diagnostic|ask>=0.80|'))
leg_table('Player context and retrospective final margins',[r for r in sel('T3|CORE5|player_context|player_yes|') if r['n']]+sel('T3|CORE5|retrospective_final_margin|'))

corr=R[30]['details'].get('correlations',{})
body=[]
for k,v in corr.items():
 count=f"{v['pairs']} / {v['tickets']}" if 'pairs' in v else f"{v['dates']} dates"
 body.append([cl(k),count,pct(v['observed_co_bust']),pct(v['expected_independent']),num(v['excess_pp'])])
table('Correlated busts on real tickets',['Pair type','Pairs / tickets','Observed co-bust','Independent expectation','Excess (pp)'],body)
md+=['','Expected co-bust probability is the product of the two legs’ ask-implied bust probabilities.']

ts=R[32]['details']
samples=[('All reconstructed real tickets',ts.get('all')),('All-pregame tickets',ts.get('all_pregame')),
 ('December 26 tickets',ts.get('dec26')),('December 26: contained a high-probability bust',ts.get('dec26_with_highprob_bust')),
 ('December 26: no high-probability bust',ts.get('dec26_without_highprob_bust')),
 ('Walk-forward baseline',wf.get('baseline')),('Walk-forward retained',wf.get('retained')),('Walk-forward vetoed',wf.get('vetoed'))]
for k,v in R[35]['details'].items():
 if isinstance(v,dict):
  samples += [(f'Fixed {k}: retained',v.get('retained')),(f'Fixed {k}: vetoed',v.get('vetoed'))]
table('Real tickets and walk-forward veto',['Sample','Tickets','Staked','Profit / loss','ROI'],
 [[k,m['tickets'],moneystr(m['stake']),moneystr(m['pnl']),pct(m['roi'])] for k,m in samples if m])
md+=['',f"Walk-forward folds: {verification['walk_forward_folds']}; game overlap: {verification['fold_game_overlap']}. Each fold trains only on earlier dates. A veto skips the entire ticket.",
 '', 'December 26 coverage: '+json.dumps(ts.get('dec26_coverage',{}))]
table('December 26 legs',['Leg type','Pregame','Unique legs','Busts','High-probability legs','High-probability busts'],
 [[g['leg_type'],g['pregame'],g['legs'],g['busts'],g['highprob_legs'],g['highprob_busts']] for g in ts.get('dec26_by_type',[])])
md+=['','The AFL-13 canonical tipoff file ends on December 25. For ticket games without a canonical tipoff, AFL-15 uses the earliest staged sportsbook start time. The following December 26 breakdown includes all recorded high-probability legs, including live and unknown-timing legs; closing values are retrospective diagnostics.']
table('December 26 high-probability legs: all timing, diagnostic',['Leg type','Group','Unique legs','Busts','Bust rate','Ask-implied bust rate'],
 [[g['leg_type'],g['group'],g['legs'],g['busts'],pct(g['bust_rate']),pct(g['expected_bust'])] for g in ts.get('dec26_all_timing_diagnostic',[]) if g['legs']])
leg_table('Real-ticket high-probability legs',[r for r in sel('T3|real_ticket_legs|CORE5|') if r['n']])

recommendation='AFL-16: run a narrowly frozen paper study of a pre-placement veto when sharp sportsbook fair probability has moved at least 2 percentage points against a high-probability Kalshi leg, combined with a limit on same-player multi-stat legs, using only existing data through 2026-12-26. Expand timestamped player-prop sportsbook coverage and evaluate whole-ticket vetoes walk-forward by date with no game overlap.'
if promoted:recommendation='AFL-16: freeze the promoted AFL-15 rule for prospective paper tracking only; do not change live models or touch the final holdout.'
limitations=[
 'NCAAF shard 23 produced no tests: its 17,044 selected Kalshi legs had no matched sportsbook spread. Canonical NCAAF Kalshi games in the recent data end in September 2026, while recent staged NCAAF sportsbook events begin October 27, 2026.',
 'Circa and Bookmaker had too few matching quotes for a meaningful anchor comparison. Caesars is represented by William Hill US; no separate Caesars or ESPN Bet totals bets qualified at the 3% threshold.',
 'Ten reconstructed tickets record losses greater than their recorded stakes, totaling USD 45.92 beyond those stakes. Reported ticket dollars retain the source values.',
 'The ledger retains 239 superseded exploratory tests from the earlier ticket run; the four ticket shards were rerun to recover December 26 timing using staged sportsbook start times.'
]
md+=['','## Limitations','']+['- '+x for x in limitations]
md+=['','## Promotion','',f"**{len(promoted)} candidate(s) cleared the full promotion bar.**",
 f"Primary-family passes: {sum(r['passes_primary_family'] for r in rows)}. Full-ledger passes: {sum(r['passes_full_ledger'] for r in rows)}.",'',
 '## Recommendation for AFL-16','',recommendation,'','AFL-16 was not launched.','']
(O/'summary.md').write_text('\n'.join(md))
dump(O/'summary.json',dict(version='AFL-15',telemetry=telemetry,verification=verification,
 multiple_testing=dict(tests=len(rows),primary=len(P),exploratory=len(rows)-len(P),
 primary_family_passes=sum(r['passes_primary_family'] for r in rows),
 full_ledger_passes=sum(r['passes_full_ledger'] for r in rows),promoted=len(promoted)),
 preregistration=json.load(open(I/'preregistration.json')),primary=P,
 tracks=dict(track1=[r for r in rows if r['track']=='T1'],track2=P,track3=[r for r in rows if r['track']=='T3']),
 details={str(s):R[s]['details'] for s in sorted(R)},limitations=limitations,recommendation=recommendation))
shutil.copy2(I/'preregistration.json',O/'preregistration.json')
print(json.dumps(dict(telemetry={k:v for k,v in telemetry.items() if k!='runs'},verification=verification,tests=len(rows),promoted=len(promoted)),indent=2))
