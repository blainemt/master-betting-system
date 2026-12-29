#!/usr/bin/env python3
import json,csv,math,hashlib,collections,subprocess,shutil
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
I=F/'jobs/afl20_inputs';O=F/'outputs/afl20_slate_caps_and_prop_fv'
def finite(x):
 try:return x is not None and math.isfinite(float(x))
 except:return False
def pct(x):return f'{100*float(x):+.1f}%' if finite(x) else '—'
def rate(x):return f'{100*float(x):.1f}%' if finite(x) else '—'
def num(x,d=2):return f'{float(x):+.{d}f}' if finite(x) else '—'
def pv(x):return f'{float(x):.4g}' if finite(x) else '—'
def usd(x):return ('-' if float(x)<0 else '')+f'${abs(float(x)):,.2f}' if finite(x) else '—'
def tt(r):return num(r.get('t_game'))+' / '+num(r.get('t_date'))
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,default=str,allow_nan=False))
def bh(p):
 n=len(p);order=sorted(range(n),key=lambda i:p[i]);q=[1.]*n;prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*n/(rank+1));q[i]=prev
 return q
def table(head,data):
 return ['| '+' | '.join(head)+' |','|'+'|'.join(['---']*len(head))+'|']+['| '+' | '.join(str(c).replace('|',' / ') for c in row)+' |' for row in data]

pre=json.load(open(I/'preregistration.json'));prehash=hashlib.sha256((I/'preregistration.json').read_bytes()).hexdigest()
for n,h in pre['input_sha256'].items():assert hashlib.sha256((I/n).read_bytes()).hexdigest()==h,n
R={};V={}
for b in [O/'batch_main']+sorted(O.glob('batch_retry*')):
 if not (b/'summary.json').exists():continue
 for j in json.load(open(b/'summary.json'))['jobs']:
  if j['status']!='succeeded':continue
  p=b/f"{j['index']:03d}"/'output'
  v=json.load(open(p/'verification.json'));s=int(v['shard'])
  assert v['preregistration_sha256']==prehash
  if s in R:continue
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
fullp=[pval(r) for r in rows];fq=bh(fullp);pri=bh([pval(r) for r in P])
padj={r['hypothesis']:(pri[i],min(1.,pval(r)*len(P))) for i,r in enumerate(P)}
for i,r in enumerate(rows):
 r['ledger_id']=f'AFL20-{i+1:05d}'
 r['bh_q_primary'],r['bonferroni_p_primary']=padj.get(r['hypothesis'],(None,None))
 r['bh_q_full']=fq[i];r['bonferroni_p_full']=min(1.,fullp[i]*len(rows))
 why=[]
 if r.get('shadow') or r.get('sport')=='NCAAB':why.append('NCAAB shadow')
 if (r.get('games') or 0)<30:why.append('<30 forward games')
 if (r.get('dates') or 0)<5:why.append('<5 forward dates')
 if not finite(r.get('effect')) or r['effect']<=0:why.append('effect not positive')
 if not finite(r.get('profit')) or r['profit']<=0:why.append('no positive profit or dollar savings')
 for k,msg in [('ex_top','not positive excluding top payout/ticket'),('ex_top_saving','not positive excluding largest contribution'),('lodo_min','LODO not uniformly positive')]:
  if not finite(r.get(k)) or r[k]<=0:why.append(msg)
 for k in ['t_game','t_date']:
  if not finite(r.get(k)) or r[k]<3:why.append(k+' < 3')
 if not r.get('forward'):why.append('not a designated forward evaluation')
 if r['kind']=='diagnostic':why.append('diagnostic only')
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
for p in sorted((F/'outputs').glob('afl20_staging*/summary.json'))+sorted(O.glob('batch_*/summary.json')):
 d=json.load(open(p));js=d['jobs']
 runs.append(dict(name=p.parent.name,batch_id=d['batch_id'],shards=len(js),succeeded=sum(j['status']=='succeeded' for j in js),
 deleted=sum(bool(j.get('deleted')) for j in js),runtime_seconds=d.get('runtime_seconds'),
 cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),cleanup_errors=d.get('cleanup_errors',[]),
 instance_ids=[j.get('instance_id') for j in js]))
ids={i for r in runs for i in r['instance_ids']}
telemetry=dict(batch_ids=[r['batch_id'] for r in runs],main_batch_id=next(r['batch_id'] for r in runs if r['name']=='batch_main'),
 final_succeeded=len(R),final_shards=36,runs=runs,total_cost_usd=sum(r['cost_usd'] for r in runs),
 cleanup_errors=[e for r in runs for e in (r['cleanup_errors'] or [])],
 afl20_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
 balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
stage=json.load(open(I/'stage_audit20.json'))
dates=[v['max_game_date'] for v in V.values() if v.get('max_game_date')]
bad=sum(v['rows_ge_2026_12_27'] for v in V.values())
for c in stage['checks'].values():
 bad+=int(c.get('rows_ge_2026_12_27',0))
 if c.get('max'):dates.append(c['max'])
verification=dict(shards_verified=len(V),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
 protected_databases_staged=0,odds_api_credits_used=0,preregistration_sha256=prehash)
assert verification['max_game_date']<='2026-12-26' and bad==0
T1=[r for r in rows if r['track']=='T1'];T2=[r for r in rows if r['track']=='T2']
promoted=[r for r in rows if r['promoted']]

reg=sorted([b for s in R for b in R[s]['details'].get('registry_batches',[])],key=lambda b:b['batch'])
assert [b['batch'] for b in reg]==list(range(1,20))
rt=R[35]['details']['registry_text']
totals={k:sum((b[k] or 0) for b in reg) for k in ['final_shards','launched_shards','cloud_runs','cost_usd','logged_hypotheses','unique_hypotheses','promoted']}
totals.update(batches=19,odds_api_credits_recorded=sum(b['odds_api_credits'] or 0 for b in reg),
 odds_api_batches_unrecorded=[b['batch'] for b in reg if b['odds_api_credits'] is None])
rm=['# Master registry — AFL-1 through AFL-19','','Research and paper trading only. Data cutoff: 2026-12-26. AFL-20 is excluded from these cumulative totals.','',
f"- Batches: **19**",
f"- Completed logical shards: **{totals['final_shards']:,}**; launched including retries and staging: **{totals['launched_shards']:,}**.",
f"- Estimated Agent37 spend: **${totals['cost_usd']:.6f}**.",
f"- Recorded Odds API credits: **{totals['odds_api_credits_recorded']:,}**. Earlier batches without a recorded credit figure are marked unknown, not assumed to be zero.",
f"- Hypotheses: **{totals['unique_hypotheses']:,}** unique within batch; **{totals['logged_hypotheses']:,}** logged records.",
f"- Promoted after review: **{totals['promoted']}**.",'']
rm+=table(['Batch','Study','Final shards','Launched','Agent37 USD','Odds API credits','Unique hypotheses','Promoted','Max date','Date evidence'],
 [[f"AFL-{b['batch']}",b['title'],b['final_shards'],b['launched_shards'],f"{b['cost_usd']:.6f}",
 b['odds_api_credits'] if b['odds_api_credits'] is not None else 'unknown',b['unique_hypotheses'],b['promoted'],b['max_game_date'] or '—',b['date_status']] for b in reg])
rm+=['','## Accounting notes','',
"- AFL-1 through AFL-12 preserve the counts in AFL-13's master registry. AFL-4 is stored in outputs/afl3_priced_tail_and_piecewise_cal.",
'- Spend includes main runs, retries, and recorded cloud staging, deduplicated by Agent37 batch ID.',
'- Hypotheses are counted within each batch; repeated ideas across batches are not removed.',
'- AFL-3 recorded 131 ungraded quote rows dated 2026-12-28 in an inventory and stated that those holdout rows were not used.',
'- No batch reports a violation of the 2026-12-26 cutoff. AFL-1 through AFL-4 did not all preserve a complete full-batch date audit.','',
rt['closed'],'',rt['spec'],'',rt['watchlists'],'',
'## Updated watchlist status','',
'- The NFL opening-total watchlist from AFL-12/13 is superseded by D9.',
'- The AFL-15 through AFL-19 bust veto remains a paper-only risk control.',
'- AFL-19 retained tickets still lost money; paper controls should not be interpreted as a positive-EV strategy.','']
(O/'master_afl1_to_19_registry.md').write_text('\n'.join(rm))

bestprops=[r for r in P if r['track']=='T2' and r['kind']=='prop_buy']
if promoted:
 recommendation='AFL-21 should freeze the promoted AFL-20 rule as a paper-only candidate and collect new prospective paper observations without opening the sealed final holdout early.'
elif any(finite(r.get('roi')) and r['roi']>0 for r in bestprops):
 recommendation='AFL-21 should freeze the positive primary player-prop fair-value rule and collect synchronized prospective paper quotes, because the existing causal sportsbook quotes are several hours old. Keep the AFL-19 ticket gate frozen as a paper-only risk control.'
else:
 recommendation='AFL-21 should stop searching this historical archive for ticket caps and prop-dislocation thresholds. Keep the frozen AFL-19 gate as a paper-only risk control and build a prospective paper evaluation with immutable pre-placement snapshots of Kalshi bid/ask, two-sided sportsbook props, injuries, and lineups.'

md=['# AFL-20 — Slate exposure caps and player-prop fair value','','Research/paper only. No live models, parlay builders, trading scripts, or bets were changed.','',
f"- Main batch: {telemetry['main_batch_id']}; {len(R)}/36 logical shards succeeded.",
f"- Total Agent37 cost including staging: ${telemetry['total_cost_usd']:.6f}; remaining balance ${telemetry['balance_usd']:.6f}.",
f"- Cleanup errors: {telemetry['cleanup_errors']}; remaining AFL-20 sandboxes: {len(telemetry['afl20_sandboxes_remaining'])}.",
f"- Maximum game date: {verification['max_game_date']}; rows on or after 2026-12-27: {bad}. Odds API credits: 0.",
f"- Tests: {len(rows)} ({len(P)} primary, {len(rows)-len(P)} exploratory). Promoted: {len(promoted)}.",
'- '+pre['limitation'],'','## Primary hypotheses','',
'P01–P03 test incremental savings over the frozen AFL-19 gate. P04–P05 test net ROI. P06 tests the difference in bust rates.','']
md+=table(['ID','Hypothesis','N','Games','Dates','Effect','t game / date','Primary BH q','Primary Bonferroni','Full BH q','Full Bonferroni','Promoted'],
 [[r['primary_id'],r['description'],r['n'],r['games'],r['dates'],num(r['effect'],4),tt(r),pv(r['bh_q_primary']),pv(r['bonferroni_p_primary']),pv(r['bh_q_full']),pv(r['bonferroni_p_full']),'yes' if r['promoted'] else 'no'] for r in P])
md+=['','## Track 1 — Chronological ticket caps','',
'Each policy processes tickets in placement order and resets on each Pacific placement date. Only earlier retained tickets consume exposure. A leg is identified by ticker and side. The same chronological decisions are reported for all 574 tickets, the 265 forward CORE5 tickets, and December 26.','',
'Net savings = gross losses prevented minus foregone profits. The t statistics for P01–P03 refer to incremental savings over the AFL-19 gate; other ticket tests compare against the ungated baseline.','']
for co,title in [('forward265','265 forward CORE5 tickets'),('all574','All 574 real tickets'),('dec26','December 26 standalone')]:
 md += [f'### {title}','']
 Z=[r for r in T1 if r['cohort']==co]
 md+=table(['Policy','Retained','Retained winners','Gross losses prevented','Net savings','Incremental vs gate','Retained P&L','Retained ROI','Worst day','Worst-day reduction','t game / date','Ex-top','LODO min'],
 [[r['policy'],f"{r['retained']}/{r['n']}",r['retained_winners'],usd(r['gross_losses_prevented_usd']),usd(r['profit']),usd(r['incremental_savings_usd']),usd(r['retained_pnl']),pct(r['retained_roi']),usd(r['worst_day_retained_usd']),usd(r['worst_day_reduction_usd']),tt(r),num(r['ex_top'],4),num(r['lodo_min'],4)] for r in Z])
 md+=['']
td=R[13]['details']
md += ['Ticket coverage: '+json.dumps(td.get('ticket_coverage')),'','December 26 reuse: '+json.dumps(td.get('dec26_reuse')),'',
'### Additional ticket diagnostics','']
md+=table(['Cohort','Policy','Retained','Net savings','Retained ROI','t game / date'],
 [[r['cohort'],r['policy'],f"{r['retained']}/{r['n']}",usd(r['profit']),pct(r['retained_roi']),tt(r)] for r in T1 if r['cohort'] in ['all_core5','ncaab']])
a=stage['audit'];pc=R[14]['details']['prop_coverage']
md+=['','## Track 2 — Two-sided sportsbook versus Kalshi player props','',
f"Reproduced {a['two_sided_prop_rows']:,} two-sided sportsbook rows and {a['matched_contract_sides']:,} matched Kalshi contract sides. {a['causal_contract_sides']:,} contract sides had causal quotes with canonical tipoffs; {pc['contract_sides']:,} settled contract sides were evaluated across {pc['player_games']:,} player-games, {pc['games']:,} games, and {pc['dates']} dates. Forward evaluation starts {pc['forward_start']}.",'',
f"The available sportsbook quotes are stale: across causal quote rows, the median age was {a['age_minutes_quantiles']['0.5']:.1f} minutes and the 10th percentile was {a['age_minutes_quantiles']['0.1']:.1f} minutes. This is therefore a test of the latest available prior sportsbook price, not a tightly synchronized comparison.",'',
'Each bet stakes $1 including the specified Kalshi fee and enters at the first qualifying quote. Fair values use proportional de-vigging.','',
'### Deduplicated forward buying tests','']
def prop_table(Z):
 return table(['Test','Bets','Games','Dates','Hit rate','Net ROI','Net $','t game / date','Ex-top ROI','LODO min'],
 [[r['description'],r['n'],r['games'],r['dates'],rate(r.get('hit_rate')),pct(r.get('roi')),usd(r.get('profit')),tt(r),pct(r.get('ex_top')),pct(r.get('lodo_min'))] for r in Z])
main=[r for r in T2 if r['kind']=='prop_buy' and r['description'].endswith('|one_per_player_game') and '|breakdown|' not in r['description'] and '|fresh' not in r['description']]
md+=prop_table(main)
md+=['','### All-contract diagnostics','']+prop_table([r for r in T2 if r['description'].endswith('|all_contracts') and r['kind']!='inverse_veto'])
md+=['','### Per-sport and per-stat breakdown','']+prop_table([r for r in T2 if '|breakdown|' in r['description']])
md+=['','### Baselines, freshness, and NCAAB shadow','']+prop_table([r for r in T2 if '|fresh' in r['description'] or '|unconditional|' in r['description'] or r['description'].startswith('all_history|')])
md+=['','### Inverse bust veto','',
'The inverse test observes the first eligible high-probability quote and compares flagged and unflagged props.','']
md+=table(['Test','Flagged','Unflagged','Flagged bust','Unflagged bust','Difference','Flagged excess vs ask','Flagged net ROI','t game / date','LODO min'],
 [[r['description'],r['flagged'],r['unflagged'],rate(r['flagged_bust_rate']),rate(r['unflagged_bust_rate']),pct(r['effect']),pct(r['flagged_excess_bust']),pct(r['flagged_roi']),tt(r),pct(r['lodo_min'])] for r in T2 if r['kind']=='inverse_veto'])
md+=['','## Track 3 — Master registry','',
f"AFL-1 through AFL-19: {totals['batches']} batches, {totals['final_shards']} completed shards, ${totals['cost_usd']:.6f} Agent37 spend, {totals['odds_api_credits_recorded']:,} recorded Odds API credits, {totals['unique_hypotheses']:,} unique within-batch hypotheses, and {totals['promoted']} promoted. See master_afl1_to_19_registry.md for D1–D10 and the paper-only risk-control spec.",'',
'## Limitations','',
'- Ticket results preserve recorded stakes and profit or loss. Caps skip whole tickets and do not reallocate the unspent money.',
'- The all-ticket and December 26 cohorts include NCAAB tickets, consistent with AFL-19; they are diagnostic only.',
'- Missing multipliers exclude tickets from multiplier-cap policies; reconstructed multipliers are identified in the staging audit.',
'- Sportsbook data contain snapshot times but no separate bookmaker update time for each player prop.',
'- NCAAB is shadow-only and excluded from promotion.','',
'## Recommendation for AFL-21','',recommendation,'']
(O/'summary.md').write_text('\n'.join(md))
if not (O/'preregistration.json').exists():shutil.copy2(I/'preregistration.json',O/'preregistration.json')
dump(O/'candidates.json',dict(version='AFL-20',promoted=promoted,primary=P,
 exploratory_full_ledger_passes=[r for r in rows if not r['primary'] and r['passes_full_ledger']]))
dump(O/'summary.json',dict(version='AFL-20',research_only=True,telemetry=telemetry,verification=verification,
 tests=dict(total=len(rows),primary=len(P),exploratory=len(rows)-len(P),promoted=len(promoted),
 primary_family_passes=sum(r['passes_primary_family'] for r in rows),full_ledger_passes=sum(r['passes_full_ledger'] for r in rows)),
 preregistration=pre,primary=P,track1=T1,track2=T2,track3=dict(totals=totals,batches=reg),
 staging=stage,details={str(s):R[s]['details'] for s in [13,14]},recommendation_afl21=recommendation))
print(json.dumps(dict(tests=len(rows),promoted=len(promoted),telemetry={k:v for k,v in telemetry.items() if k!='runs'},verification=verification),indent=2))
