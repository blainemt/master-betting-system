#!/usr/bin/env python3
import json
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl11_maker_fills_and_steam'
d=json.load(open(O/'summary.json'));T=d['tracks'];B=d['batch'];V=d['verification'];M=d['multiple_testing'];I=d['inputs']
def pc(x):return '—' if x is None else f'{100*x:+.1f}%'
def rt(x):return '—' if x is None else f'{100*x:.1f}%'
def f(x,n=2):return '—' if x is None else f'{x:.{n}f}'
def tt(x):return f"{f(x.get('t_game'))} / {f(x.get('t_date'))}"
L=[]
def w(s=''):L.append(s)
def table(head,rows):
 w('| '+' | '.join(head)+' |');w('|'+'|'.join(['---']*len(head))+'|')
 for r in rows:w('| '+' | '.join(str(x) for x in r)+' |')
 w()

w('# AFL-11 — Passive maker fills, structural pockets, pregame steam, and Dabble payouts')
w()
w('Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.')
w()
w(f"**{M['promoted']} candidates cleared the full promotion bar.** {M['tests']:,} tests are logged ({M['computable']:,} with computable p-values); {M['bh_pass']:,} passed BH and {M['bonferroni_pass']:,} passed Bonferroni, including negative, diagnostic, and all-win results.")
w()
w('## Batch telemetry')
w()
table(['Batch','Succeeded','Wall time','Estimated cost','Deleted','Cleanup errors'],[[B['batch_id'],f"{B['succeeded']}/{B['shards']}",f"{B['runtime_seconds']:.1f} s",f"USD {B['estimated_cost_usd']:.5f}",f"{B['deleted']}/{B['shards']}",json.dumps(B['cleanup_errors'])]])
w(f"Remaining Agent37 balance after the batch: **USD {B['balance_usd']:.6f}**. Auto top-up: {'on' if B['auto_top_up_enabled'] else 'off'}. AFL-11 sandboxes remaining: {len(B['afl11_sandboxes_remaining'])}.")
w()
w(f"Maximum date across all staged inputs: **{V['max_game_date']}**. Rows dated December 27 or later, including the final holdout: **{V['rows_ge_2026_12_27']}**. Walk-forward folds: {V['walk_forward_folds']}; overlapping training/test games: **{V['fold_game_overlap']}**. NCAAB is shadow-only and excluded from pooled results. No settled multi-timestamp MLB sequence was available.")
w()
w('All dates through December 26 were available to earlier batches, so forward splits are internal chronological evaluations, not an untouched holdout.')
w()
q=I['quotes_final']
w(f"Staged quote data: **{q['events']:,}** pregame observations on **{q['contracts']:,}** contract sides and **{q['games']:,}** games, from {q['min_date']} to {q['max_date']}. Both sides of a binary contract are included and clustered by game and date. The main candle exports do not contain trade lows; {q['trade_events']:,} side-specific trade observations were added from a small trade export. Sportsbook game snapshots are staged separately because they are not Kalshi order books.")
w()

w('## Track 1 — Passive maker fills and adverse selection')
w()
w('Orders are posted at the earliest valid quote in each entry window and remain active only before tipoff. Cross-through: a later ask is at or below the limit. Strict: cross-through or a later observed trade low at or below the limit. Touch: a later bid falls below the limit, or a later trade low or college last-trade price is at or below the limit. Touch is an optimistic diagnostic. Non-passive initial limits are excluded.')
w()
w('Adverse selection = [hit rate − initial midpoint] for filled orders minus the same residual for unfilled orders, in percentage points. Winner/loser fill ratio = fill rate among winners divided by fill rate among losers. ROI is per filled contract.')
w()
idx={(c['window'],c['placement'],c['guard'],c['rule']):c for c in T['T1'] if c['scope']=='POOLED' and c['period']=='forward'}
def cell(window,pl,g,rule):return idx[(window,pl,g,rule)]
rows=[]
for window in ['180-60m','90-30m','60-15m']:
 for pl in ['bid','bid+0.01','mid']:
  for rule in ['cross','strict','touch']:
   o=cell(window,pl,'tipoff',rule)['overall']
   rows.append([window,pl,rule,f"{o['posted']:,}",rt(o['fill_rate']),f(o['residual_filled_pp']),f(o['residual_unfilled_pp']),f(o['adverse_selection_pp']),f(o['winner_loser_fill_ratio']),pc(o['maker'].get('roi')),pc(o['zero'].get('roi')),tt(o['maker'])])
table(['Window','Limit','Fill rule','Posted','Fill rate','Filled residual pp','Unfilled residual pp','Adverse selection pp','Win/loss fill ratio','ROI maker fee','ROI zero fee','t game / date'],rows)
base=cell('180-60m','bid','tipoff','cross')
o=base['overall']
w(f"Quote coverage is sparse: {o['no_subsequent_observation']:,} of {o['posted']:,} orders posted at the bid in the 180–60m window had no subsequent observation. Unfilled orders therefore include orders whose later price path was not recorded.")
w()
w('### Cancellation and replacement guards')
w()
w('If the same observation both crosses the limit and triggers a midpoint-drop guard, the simulation counts a fill first. Discrete snapshots cannot show whether a cancellation would have occurred before the price crossed.')
w()
rows=[]
for window in ['180-60m','90-30m','60-15m']:
 for pl in ['bid','bid+0.01','mid']:
  row=[window,pl]
  for g in ['tipoff','cancel3c','cancel5c','replace3c','replace5c']:
   o=cell(window,pl,g,'cross')['overall'];row.append(f"{pc(o['maker'].get('roi'))} ({rt(o['fill_rate'])})")
  rows.append(row)
table(['Window','Limit','Cancel at tipoff','Cancel −3c','Cancel −5c','Replace −3c','Replace −5c'],rows)
w('Cells show cross-through ROI after maker fees, with fill rate in parentheses.')
w()

for key,title in [('spread_tiers','Spread tiers'),('ask_bands','Ask bands')]:
 w(f'### {title}: 180–60m, rest at bid, cancel at tipoff')
 w()
 rows=[]
 for k,o in base[key].items():
  touch=cell('180-60m','bid','tipoff','touch')[key].get(k,{})
  rows.append([k,f"{o['posted']:,}",rt(o.get('fill_rate')),f(o.get('adverse_selection_pp')),f(o.get('winner_loser_fill_ratio')),pc(o.get('maker',{}).get('roi')),pc(o.get('zero',{}).get('roi')),rt(touch.get('fill_rate')),pc(touch.get('maker',{}).get('roi'))])
 table(['Bucket','Posted','Cross fill','Adverse selection pp','Win/loss fill ratio','Cross ROI maker fee','Cross ROI zero fee','Touch fill','Touch ROI maker fee'],rows)
w('The full spread-by-ask grid, sport-specific results, and full-period results are in summary.json and the multiple-testing ledgers.')
w()

w('## Track 2 — Structural audit of the two AFL-10 pockets')
w()
w('The audit includes all 85 NFL Passing YES and all 180 NHL Spread NO contracts in the 0.85–0.90 band, with the exact AFL-10 primary subsets flagged. Every contract is listed in pocket_contracts_audit.csv.')
w()
rows=[]
for s in ['14','16']:
 for fam,r in T['T2'][s].items():
  if fam=='contracts':continue
  o=r['overall'];rows.append([fam,o['n'],o['games'],o['dates'],rt(o['hit_rate']),pc(o['roi']),pc(o['ex_top']),tt(o)])
table(['Pocket','Contracts','Games','Dates','Hit rate','Taker ROI','ROI excl. top payout','t game / date'],rows)
w('NFL primary: BH q = 0.00118, but Bonferroni p = 0.238 across all AFL-11 tests, so it was not promoted.')
w()
rows=[]
for s in ['14','16']:
 for fam,r in T['T2'][s].items():
  if fam=='contracts':continue
  for k,o in r['breakdowns']['threshold_label'].items():
   rows.append([fam,k,o['n'],o['wins'],rt(o['hit_rate']),pc(o['roi'])])
table(['Pocket','Threshold','Contracts','Wins','Hit rate','Taker ROI'],rows)

w('### Concentration in the primary pockets')
w()
rows=[]
for s,sp in [('15','NFL'),('17','NHL')]:
 r=T['T2'][s][f'{sp}|primary']
 for dim in ['entity','team','game_date']:
  c=r['concentration'][dim]
  label='Backed team and puck line' if sp=='NHL' and dim=='entity' else ('Team whose win margin is opposed' if sp=='NHL' and dim=='team' else ('Quarterback' if dim=='entity' else dim))
  rows.append([sp,label,c['unique'],', '.join(f"{x['value']} ({x['n']})" for x in c['top'][:4]),rt(c['top5_share']),pc(r['leave_one_out'][dim]['min_roi'])])
table(['Sport','Dimension','Unique','Most frequent','Top-5 share','Worst ROI leaving one out'],rows)

w('### Kalshi versus sportsbook consensus')
w()
rows=[]
for fam in ['NFL|primary|sportsbook','NHL|primary|sportsbook','NFL|all_pocket_contracts|sportsbook','NHL|all_pocket_contracts|sportsbook']:
 for col in ['sb_close','sb_available']:
  r=T['T2']['18'][fam][col]
  rows.append([fam.split('|sportsbook')[0],col,f"{r['n']}/{r['total']}",rt(r.get('mean_ask')),rt(r.get('mean_mid')),rt(r.get('mean_sportsbook')),f(r.get('mean_sb_minus_ask_pp')),r.get('n_sb_above_cost','—')])
table(['Pocket','Benchmark','Matched','Kalshi ask','Kalshi mid','Sportsbook fair','Sportsbook − ask pp','Sportsbook above Kalshi cost'],rows)
w('The available safe NFL passing sportsbook export covers only December 17–26, 2026, which does not overlap the NFL pocket. NHL comparisons use closing sportsbook prices and are diagnostic benchmarks.')
w()

w('### Multi-season historical base rates')
w()
w('NFL: pregame-defined primary quarterbacks with prior history in the same season. The conditional column selects, using only prior games, a threshold whose estimated probability is 0.85–0.90. These are outcome base rates, not historical sportsbook prices for the same passing thresholds.')
w()
rows=[]
H=T['T2']['19']['pregame_primary_qb']
for season in ['2020','2021','2022','2023','2024','2025','2026','2020-2025']:
 r=H[season];c=r.get('conditional_prior_0.85-0.90',{})
 rows.append([season,r['150']['n'],rt(r['125']['hit_rate']),rt(r['150']['hit_rate']),rt(r['175']['hit_rate']),rt(r['200']['hit_rate']),rt(r['pocket_weighted']['hit_rate']),c.get('n',0),rt(c.get('hit_rate')),pc(c.get('hypothetical',{}).get('roi'))])
table(['NFL season','QB games','125+','150+','175+','200+','Pocket-weighted','Conditional n','Conditional hit','Conditional ROI at 0.875'],rows)

rows=[]
N=T['T2']['20']
for season in ['2023','2024','2025','2026','2023-2025']:
 r=N[season];c=N['conditional'].get(f'0.85-0.90|{season}',{})
 rows.append([season,r['+1.5']['n'],rt(r['+1.5']['hit_rate']),rt(r['+2.5']['hit_rate']),c.get('n',0),rt(c.get('mean_p')),rt(c.get('hit_rate')),pc(c.get('hypothetical',{}).get('roi'))])
table(['NHL season','Team-games','+1.5 hit','+2.5 hit','Conditional n','Mean implied p','Conditional hit','Conditional ROI at 0.875'],rows)
w('NHL conditional probabilities map closing moneylines to puck-line outcomes using only earlier seasons. fs_legs has no NFL passing or NHL spread markets; related NFL and NHL sportsbook markets are retained as context in summary.json.')
w()
w('Neither pocket is confirmed as a structural mispricing. The NFL primary result has only one loss in 58 contracts, while historical conditional estimates lose money in every season. Historical conditional NHL outcomes are close to break-even, and sportsbook closing prices were below the Kalshi ask on every matched NHL contract.')
w()

w('## Track 3 — Pregame price drift and steam')
w()
w('Primary signal: earliest quote 360–60 minutes before tipoff to the earliest quote within the final 60 minutes. Entry occurs at the later quote. Taker fee is 0.07 × p × (1 − p). Because both sides of each contract are included, fading a downward move largely mirrors buying the upward move on the opposite side; these are not independent signals.')
w()
rows=[]
for c in T['T3']:
 if c['scope']=='POOLED' and c['period']=='forward' and c['filter']=='all' and c['mode']=='early_to_late':
  t=c['taker']
  def m(k):
   o=c.get(k,{})
   return f"{pc(o.get('maker',{}).get('roi'))} ({o.get('filled',0)})"
  rows.append([c['signal'],c['n'],rt(c.get('hit_rate')),pc(t.get('roi')),tt(t),m('bid_cross'),m('mid_cross'),m('bid_touch')])
table(['Signal','Legs','Hit rate','Taker ROI','t game / date','Bid cross ROI (fills)','Mid cross ROI (fills)','Bid touch ROI (fills)'],rows)

w('### Sport-specific and alternative-window results')
w()
rows=[]
for c in T['T3']:
 if c['period']=='forward' and c['filter']=='all' and c['signal'] in ['up>=0.02','up>=0.03','up>=0.05','walk_forward_selected'] and not(c['scope']=='POOLED' and c['mode']=='early_to_late'):
  t=c['taker'];o=c.get('bid_cross',{})
  rows.append([c['scope']+(' (shadow)' if c['scope']=='NCAAB' else ''),c['mode'],c['signal'],c['n'],pc(t.get('roi')),tt(t),f"{pc(o.get('maker',{}).get('roi'))} ({o.get('filled',0)})"])
table(['Scope','Timing','Signal','Legs','Taker ROI','t game / date','Bid cross ROI (fills)'],rows)

w('## Track 4 — Dabble fixed multipliers versus Kalshi')
w()
D=I['dabble']
w(f"Inventoried {D['inventory_files']} safe Dabble data files. Matched **{D['matched_unique_contracts']}** unique Dabble legs to exact pregame Kalshi contracts across {len(T['T4']['matched']['dates'])} dates. Sportsbook closing matches: {D['matched_sportsbook_close']}.")
w()
w('Thresholds assume equal independent per-leg probabilities. Kalshi is benchmarked as a combo whose legs are priced at the same fair probability, multiplied by the RFQ ratio: 0.977 for 1.1–5x, 0.442 for 250x+, and empirical median ratios for intermediate bands. p* is the probability at which Dabble clears both break-even and the Kalshi expected payout. The separate payout column compares Dabble’s perfect-ticket payout directly with Kalshi’s payout; for Hedge tickets this ignores Dabble’s partial payouts.')
w()
rows=[]
for c in T['T4']['configs']:
 a=c['tests']['p_kalshi|forward|all_tickets'];g=c['tests']['p_kalshi|forward|clears_exact']
 cl=c['leg_clearance']['p_kalshi']
 rows.append([c['mode'],c['k'],f"{c['payouts']['0']:g}x",rt(c['p_break_even']),rt(c['p_beats_kalshi_ev']),rt(c['p_all_hit_payout_beats_kalshi']),rt(c['p_star']),f"{cl['clear_forward']}/{cl['n_forward']}",f"{g['tickets']}/{a['tickets']}",pc(a['dabble'].get('roi')),pc(a['kalshi'].get('roi'))])
table(['Mode','Legs','Dabble all-hit payout','Break-even p','p beating Kalshi EV','p beating Kalshi all-hit payout','p*','Forward legs ≥ p*','Forward tickets clearing / built','Dabble realized ROI','Kalshi RFQ realized ROI'],rows)
w('Dabble rules allow All-In only through 12 legs; 13–16 legs are Hedge only. The standard table can overstate payouts when Dabble reduces the multiplier for safer picks. Only 3 of the 74 matched legs had a recorded per-leg adjustment, so positive expected values under the standard table are not confirmed available payouts. No matched date had enough distinct games to build a 16-leg ticket. The 74 matched legs hit 56.8%, versus an average Kalshi midpoint of 59.8%.')
w()
A=T['T4']['actual_dabble_history']
w(f"Actual Dabble results ledger: {A['results_n']} entries, USD {A['results_stake']:.2f} staked, USD {A['results_payout']:.2f} returned ({pc(A['results_roi'])}). The separate actual leg ledger contains {A['ledger_wins']} wins and {A['ledger_losses']} losses across {A['ledger_slips']} slips.")
w()
w('A separate Kalshi-only proxy simulation is stored in summary.json as diagnostic output. It selects high-probability Kalshi props without confirming Dabble availability or adjusted multipliers and should not be treated as an achievable Dabble return.')
w()
w('## Recommendation for AFL-12')
w()
w('Analyze synchronized pregame Kalshi order-book and trade data to measure queue-aware passive fills, restricting the primary analysis to contracts with repeated subsequent observations. Freeze the NFL passing and NHL spread pockets as paper-only watchlists. For Dabble, use only the actual app-displayed multiplier for each matched leg. Keep December 27 onward and the final holdout untouched.')
w()
w('AFL-12 was not launched.')
(O/'summary.md').write_text('\n'.join(L)+'\n')
print('wrote',len(L),'lines')
