#!/usr/bin/env python3
import json,shutil
from pathlib import Path
import pandas as pd,numpy as np
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl7_rfq_curve_and_stress'
S=json.load(open(O/'summary.json'))
L=pd.read_csv(O/'multiple_testing_ledger.csv')
def R(i):return json.load(open(O/'shards'/f'{i:03d}'/'result.json'))['result']
def pc(x):return '—' if x is None else f'{100*x:+.1f}%'
def pp(x):return '—' if x is None else f'{100*x:+.1f}'
def n(x,d=3):return '—' if x is None else f'{x:.{d}f}'
def ci(x,percent=False):
 if not x or x[0] is None:return '—'
 return f'{pc(x[0])} to {pc(x[1])}' if percent else f'{x[0]:.3f}–{x[1]:.3f}'
def money(x):return ('-$' if x<0 else '$')+f'{abs(x):.2f}'
def table(head,rows):
 return '\n'.join(['| '+' | '.join(head)+' |','|'+'|'.join(['---']*len(head))+'|']+['| '+' | '.join(str(c) for c in r)+' |' for r in rows])

status=json.load(open('/tmp/afl7_status.json'))
b=S['batch'];cost=sum(j.get('estimated_cost_usd',0) for j in b['jobs'])
telemetry=dict(batch_id=b['batch_id'],shards_ok=sum(j.get('exit_code')==0 for j in b['jobs']),shards=len(b['jobs']),
 parallel=36,resources='2 vCPU / 4 GB',runtime_seconds=b['runtime_seconds'],estimated_cost_usd=cost,
 deleted=sum(bool(j.get('deleted')) for j in b['jobs']),cleanup_errors=b['cleanup_errors'],
 remaining_balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing']['auto_top_up_enabled'],
 other_active_sandboxes=[x['id'] for x in status['instances']])
S['telemetry']=telemetry

mask=L.hypothesis.str.contains('confirmed timing.*filtered 3-leg',regex=True)&(L.promotion_failure_reason=='forward sample insufficient or unverified')
L.loc[mask,'promotion_failure_reason']='only 10 tickets, all wins; parametric curve exceeds 1; fewer than 30 forward games'
L.to_csv(O/'multiple_testing_ledger.csv',index=False)
with open(O/'multiple_testing_ledger.jsonl','w') as f:
 for rec in L.to_dict('records'):
  rec={k:(None if isinstance(v,float) and not np.isfinite(v) else v) for k,v in rec.items()}
  f.write(json.dumps(rec,default=str)+'\n')

md=[]
def A(x=''):md.append(x)
mt=S['multiple_testing'];t=R(0)
A('# AFL-7 — RFQ fill curve, preregistered stress tests, and pregame bust drivers\n')
A('Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.\n')
A('## Verdict\n')
A(f"**{mt['promoted']} candidates promoted.** The ledger contains {mt['tests']} tests ({mt['computable']} with computable p-values). "
  f"{mt['bh_pass']} pass global BH and {mt['bonferroni_pass']} pass global Bonferroni, but none is a robust standalone profitable strategy.\n")
A('Short combos fill much closer to posted prices than AFL-6 assumed. The 3-leg highest-ask rollover changes from −7.4% under the AFL-6 coarse haircut to '
  +pc(t['rollovers']['3']['ev'])+' under the fine actual-fill curve, but this remains statistically weak.\n')
A('## Batch telemetry\n')
A(table(['Batch ID','Shards','Wall time','Estimated cost','Deleted','cleanup_errors','Remaining balance'],
 [[f"\`{b['batch_id']}\`",f"{telemetry['shards_ok']}/36",f"{b['runtime_seconds']:.1f} s",f"{cost:.5f} USD",f"{telemetry['deleted']}/36",'[]',money(telemetry['remaining_balance_usd'])]]))
A('\nEach sandbox used 2 vCPU / 4 GB. Other bots’ sandboxes were left untouched. Auto top-up remains off.\n')
v=S['verification'];meta=S['inputs']
A('## Data and cutoff\n')
A(f"All 36 shards verified every staged parquet date: maximum game date **{v['max_game_date']}**, rows dated ≥ 2026-12-27 = **{v['rows_ge_2026_12_27']}**, final-holdout rows = **0**. "
  f"Games spanning multiple dates: {v['games_spanning_dates']}. Only the core six sports were retained; NCAAB remains shadow-only.\n")
A('“Pregame” follows AFL-6: legs not flagged as in-game. This includes legs with unknown timing. A separate confirmed-pregame sensitivity excludes unknown timing.\n')

A('## Track 1 — RFQ fill ratio and combo fees\n')
A(f"Inventory: {meta['rfq']['inventory_files']} safe candidate files, listed in \`rfq_inventory.csv\`. "
  f"Deduplicated usable data: **{meta['rfq']['fills']} actual fills across {meta['rfq']['fill_dates']} dates** and **{meta['rfq']['quotes']} quote-only RFQs across {meta['rfq']['quote_dates']} dates**. "
  "AFL-6 used 182 rows because it required both multipliers on a single row and lost many records without a slate date. "
  "AFL-7 merges records for the same combo, accepts equivalent all-in fields, and reconstructs missing posted prices from leg asks. The primary curve uses actual fills only.\n")
rows=[]
for x in t['bins']:
 rows.append([x['bin'],x['n'],x['dates'],n(x['median']),ci(x['empirical_ci95']),n(x['isotonic']),n(x['loglinear']),n(x['loglog'])])
A(table(['Posted multiplier','Fills','Dates','Median all-in ratio','95% date-bootstrap CI','Isotonic','Log-linear','Log-log'],rows))
lo=t['low_multiplier']
A(f"\nPooled 1.1–5x: {lo['n']} fills on {lo['dates']} dates, median **{lo['median']:.3f}**, 95% CI **{ci(lo['median_ci95'])}**. "
  "Each dataset used 5,000 date-clustered bootstrap draws. The parametric fits exceed 1 at the shortest multipliers, which is not supported by the observed fills; empirical and isotonic curves are preferred.\n")
rows=[]
for i in range(9):
 q=R(i);l=q['low_multiplier']
 rows.append([q['dataset'],q['n'],l['n'],n(l['median']),ci(l['median_ci95']),pc(q['rollovers']['3']['ev'])])
A(table(['RFQ dataset','Rows','1.1–5x rows','1.1–5x median','95% CI','3-leg rollover ROI'],rows))

fe=t['fees']
A(f"\n**Fees.** Across {fe['unique_fills']} distinct exchange fill records ({fe['combos']} combos), all {fe['taker_fills']} were taker fills. "
  f"Recorded fees total {money(fe['total_fee'])}, versus {money(fe['total_formula'])} from 0.07 × contracts × price × (1 − price); maximum absolute difference per fill was {fe['max_abs_fee_error']:.5f} USD. "
  f"{fe['receipts_matching_allin_1pct']} of {fe['matched_receipts']} matched receipts agree within 1% with the fee-inclusive multiplier, and none agree with the pre-fee multiplier. "
  "Therefore all-in fill ratios already include the taker fee. Pre-fee quotes were converted to all-in exactly once. Adding another fee would double count it.\n")

rows=[]
for k,e in t['rollovers'].items():
 if k=='1':
  rows.append([k,e['tickets'],f"{100*e['win_rate']:.1f}%",pc(e['ev_posted']),pc(e['ev']),'—','—','—','—',n(e['breakeven_fill_ratio']),'single leg'])
 else:
  m=e['models']
  rows.append([k,e['tickets'],f"{100*e['win_rate']:.1f}%",pc(e['ev_posted']),pc(m['empirical']['ev']),pc(m['isotonic']['ev']),
    pc(m['loglinear']['ev']),pc(m['loglog']['ev']),ci(m['empirical']['rfq_bootstrap_ci95'],True),n(e['breakeven_fill_ratio']),e['breakeven_vs_low_ci'].replace('_',' ')])
A(table(['K','Slates','Hit rate','Posted ROI','Empirical ROI','Isotonic','Log-linear','Log-log','RFQ-bootstrap ROI 95% CI','Break-even ratio','Break-even vs 1.1–5x CI'],rows))
A('\nK=1 is a direct single-leg purchase with the Kalshi taker fee. Break-even ratio = number of tickets / sum of winning posted multipliers. '
  'The RFQ-bootstrap interval reflects pricing uncertainty only; outcome uncertainty is larger.\n')
rows=[]
for k,e in t['rollovers'].items():
 wf=R(8)['rollovers'][k].get('walk_forward',{})
 rows.append([k,ci(e['date_bootstrap_ci95'],True),n(e['t_game'],2),n(e['t_date'],2),pc(e['ex_top1']),pc(e['ex_top3']),pc(wf.get('ev')) if wf else '—'])
A(table(['K','Date-bootstrap ROI 95% CI','t game','t date','Excl. top 1','Excl. top 3','Walk-forward RFQ ROI'],rows))

A('\n## Track 2 — Preregistered stress tests\n')
A('Structure A retains the AFL-6 construction: highest ask, ask ≥ 0.80, pregame, maximum one leg per game, player, and team, up to ten tickets per slate. '
  'Structure B removes legs from real tickets and keeps tickets with at least two remaining legs. Structure C uses the AFL-6 distinct-leg baseline with ask ≥ 0.80. '
  'The primary Track 2 family contains 14 tests.\n')
rows=[];sens=[]
for i in range(9,17):
 for name,e in R(i)['structures'].items():
  rows.append([name,e['tickets'],e['dates'],pc(e['ev']),ci(e['date_bootstrap_ci95'],True),pc(e['first_half'].get('ev')),pc(e['second_half'].get('ev')),
    f"{pc(e['lodo']['min'])} to {pc(e['lodo']['max'])}",pc(e['ex_top1']),pc(e['ex_top3']),f"{n(e['t_game'],2)} / {n(e['t_date'],2)}"])
  rs=e['rfq_sensitivity']
  if name.startswith('C'):
   sens.append([name,'single: '+pc(e['ev']),pc(rs['filtered_3leg_empirical']['ev']),pc(rs['filtered_3leg_isotonic']['ev']),pc(rs['filtered_3leg_loglinear']['ev']),'—'])
  else:
   sens.append([name,pc(rs['afl6_coarse']['ev']),pc(rs['fine_empirical']['ev']),pc(rs['isotonic']['ev']),pc(rs['loglinear']['ev']),pc(rs['extra_fee_double_count']['ev'])])
A(table(['Structure','N','Dates','Net ROI','Date-bootstrap 95% CI','First half','Second half','LODO range','Excl. top 1','Excl. top 3','t game / date'],rows))
A('\n'+table(['Structure','AFL-6 coarse / single','Fine empirical','Isotonic','Log-linear','Extra fee (double count)'],sens))
A('\nFor C, the RFQ columns are a separate daily 3-leg combo built from the filtered legs; standalone single legs pay only the direct taker fee.\n')
rows=[]
for _,r in L[(L.track=='T2')&L.primary&(L.kind=='improvement')].iterrows():
 rows.append([r.hypothesis,pp(r.effect),pc(r.level_effect),n(r.t_game,2),n(r.t_date,2),n(r.bh_q,4),n(r.t2_preregistered_bonferroni_p,4),n(r.bonferroni_p,4)])
A(table(['Improvement test','Improvement (pp)','Resulting net ROI','t game','t date','Global BH q','Bonferroni within Track 2','Global Bonferroni'],rows))

A('\n## Track 3 — Pregame bust drivers and closing lines\n')
c=meta['closing']
A(f"Closing lines were read from data/odds_api_historical/event_odds/ (close and close_alts) and joined by sport, date, and team using AFL-4’s team mapping and aliases. "
  f"Matched {c['joined_games']} of {c['ticket_games']} games: "
  +', '.join(f"{sp} {x['joined']}/{x['games']}" for sp,x in c['by_sport'].items())+'. '
  "Where available, previously extracted direct main closing lines were used; otherwise the main line was derived from two-sided de-vigged alternate closing lines. "
  "College coverage is limited because NCAAB and NCAAF closing exports begin December 15. No MLB closing lines were available.\n")
rows=[]
for i,th in [(18,'0.80'),(19,'0.85')]:
 for lab,e in R(i)['blowout']['tests'].items():
  a=e['exposed'];bb=e['comparison'];d=e.get('excess_bust_difference',{})
  rows.append([th,lab,a.get('n',0),f"{100*a['bust_rate']:.1f}%" if a.get('n') else '—',bb.get('n',0),
    f"{100*bb['bust_rate']:.1f}%" if bb.get('n') else '—',pp(d.get('effect')),f"{n(d.get('t_game'),2)} / {n(d.get('t_date'),2)}"])
A(table(['Ask ≥','Player-prop contrast','Exposed n','Exposed bust','Comparison n','Comparison bust','Ask-adjusted difference (pp)','t game / date'],rows))
A('\nSpread thresholds apply to NBA, NFL, and NCAAB. High and low totals are relative to the median of earlier closing totals in the same sport. Sport-specific results are in summary.json.\n')

rows=[]
for col,vv in [('family',R(24)['microstructure']['family']),('ask_band',R(25)['microstructure']['ask_band']),('side',R(25)['microstructure']['side'])]:
 for k,e in vv.items():
  rows.append([col,k,e['n'],f"{100*e['bust_rate']:.1f}%",n(e['mean_ask']),pp(e['excess_bust']),pc(e['roi_net']),f"{n(e.get('excess_t_game'),2)} / {n(e.get('excess_t_date'),2)}"])
A(table(['Dimension','Group','Legs','Bust rate','Mean ask','Bust − implied (pp)','Net ROI','t game / date'],rows))
A('\nNo NHL shots-on-goal (SOG) legs were present in the staged real-Kalshi ticket data or the supplemental forward Kalshi export, so SOG could not be estimated.\n')

rows=[]
for i,th in [(26,'0.80'),(27,'0.85')]:
 for k,e in R(i)['cobust']['groups'].items():
  if not e.get('pairs'):continue
  rows.append([th,k,e['pairs'],e['games'],f"{100*e['joint_bust']:.2f}%",f"{100*e['expected_joint']:.2f}%",n(e['lift'],2),f"{n(e.get('t_game'),2)} / {n(e.get('t_date'),2)}"])
A(table(['Ask ≥','YES-floor pairs','Pairs','Games','Both bust','Independent expectation','Lift','Covariance t game / date'],rows))
A('\nPairs use one YES floor per player per game and exclude same-player pairs. Final-margin results are postgame diagnostics only; final blowout thresholds were NBA 20, NFL 17, NCAAB 20, NCAAF 21, NHL 3, and MLB 5.\n')
w=R(28)
for key,label in [('walkforward','Pregame props'),('walkforward_filtered','Track 2 filtered legs')]:
 e=w[key];tt=e.get('test',{})
 A(f"- Walk-forward blowout veto, {label}: {e['vetoed'].get('n',0)} of {e['baseline'].get('n',0)} forward legs vetoed; "
   f"ROI {pc(e['baseline'].get('roi_net'))} → {pc(e['kept'].get('roi_net'))} ({pp(e['delta_roi'])} pp), "
   f"t game/date {n(tt.get('t_game'),2)} / {n(tt.get('t_date'),2)}; clears walk-forward gate: **{e['clears']}**.")
A('')

A('## Track 4 — Walk-forward portfolio synthesis\n')
t4={}
for i in range(30,36):t4.update(R(i)['K'])
A('Each evaluated slate uses an RFQ curve fitted only on earlier dates. All bankroll strategies start with $1. '
  'Quarter-Kelly is capped at 25% of bankroll and uses only prior outcomes. bank_50c withdraws up to $0.50 of profit after each win. '
  'Flat betting contributes $1 per slate; its ending value is $1 plus cumulative profit. '
  +('The blowout veto cleared its gate and was included.' if R(30)['veto']['filtered_clears'] else 'The blowout veto did not clear its walk-forward gate, so it was not applied.')+'\n')
rows=[]
for k,v in t4.items():
 for pn,e in v.items():
  if not e.get('walkforward'):continue
  q=e['walkforward'];p=e['portfolios']
  rows.append([k,pn,q['tickets'],f"{100*q['win_rate']:.1f}%",pc(q['ev']),ci(q['date_bootstrap_ci95'],True)]+
    [money(p[m]['ending_total']) for m in ['flat','quarter_kelly','bank_50c','stop_2','stop_3','stop_5','compound']])
A(table(['K','Pool','Slates','Hit','Flat ROI','95% CI','Flat','¼ Kelly','Bank $0.50','Stop 2x','Stop 3x','Stop 5x','Compound'],rows))

def edge(e):
 if not e:return '—'
 if e.get('status')!='ok':return 'impossible'
 return f"{e['edge_pp']:+.2f}"
A('\n**Break-even leg calibration edge**, in percentage points added uniformly to every leg’s ask, assuming independent legs. Negative values mean the ticket can tolerate some underperformance.\n')
rows=[]
for k,v in t4.items():
 for pn,e in v.items():
  if 'breakeven_edge' not in e:continue
  ed=e['breakeven_edge']
  rows.append([k,pn,n(e['mean_ask']),edge(ed.get('posted')),edge(ed.get('allin')),edge(ed.get('rfq_lower_band')),edge(ed.get('rfq_upper_band')),edge(ed.get('extra_fee_double_count'))])
A(table(['K','Pool','Mean ask','Posted','All-in empirical','RFQ lower band','RFQ upper band','Extra fee (double count)'],rows))

A('\n## Promotion and limitations\n')
A('Promotion required a non-shadow core-sport strategy, at least 30 forward games and 5 forward dates, game- and date-clustered t ≥ 3, global BH q ≤ 0.05, global Bonferroni p ≤ 0.05, positive net ROI, and positive ROI after removing the top payout. '
  'Three Track 2 improvement tests pass Bonferroni within the 14-test preregistered family, but they measure improvement over a losing baseline rather than significant standalone profit.\n')
A('Two secondary tests passed global Bonferroni only because a confirmed-pregame 3-leg combination won all 10 of its tickets and the parametric curves priced those tickets above the posted multiplier. They have fewer than 30 forward games and were not promoted.\n')
A('All historical dates through December 26 were already examined in AFL-6, so the internal forward splits are not an untouched holdout. The leg universe also contains only legs selected for real tickets.\n')
rec=('For AFL-8, freeze the 3-leg highest-ask pregame rollover and the filtered-leg rule as paper candidates. '
     'Use additional safe historical RFQ data to evaluate a single preregistered 3-leg, cross-game structure excluding NCAAB, with contemporaneous all-in quotes, '
     'and compare flat staking with stopping at a fixed profit target. Keep December 27 onward and the final holdout untouched.')
A('## Recommendation for AFL-8\n')
A(rec+'\n')
A('AFL-8 was not launched.\n')
A('## Files\n')
A(f"- Output directory: {O}\n- Worker: {F/'jobs/afl7_worker.py'}\n- Inputs: {F/'jobs/afl7_inputs'}\n- Preregistration: {F/'jobs/afl7_preregistration.json'}")
S['recommendation_afl8']=rec
json.dump(S,open(O/'summary.json','w'),indent=1)
(O/'summary.md').write_text('\n'.join(md).replace(chr(92)+chr(96),chr(96))+'\n')
shutil.copy2(F/'jobs/afl7_inputs/rfq_inventory.csv',O/'rfq_inventory.csv')
shutil.copy2(F/'jobs/afl7_preregistration.json',O/'preregistration.json')
print('written',len('\n'.join(md)))
