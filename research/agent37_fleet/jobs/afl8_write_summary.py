#!/usr/bin/env python3
import sys,json,math
from pathlib import Path
import numpy as np,pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl8_fullboard_3leg_rollover'
sys.path.insert(0,str(F/'jobs'))
import afl8_worker as w
from afl8_aggregate import bh
w.IN=F/'jobs/afl8_inputs'
S=json.load(open(O/'summary.json'))
T1,T2,T3,T4=[S['tracks'][k] for k in ['T1','T2','T3','T4']]
ties=json.load(open(O/'tie_break_audit.json'))
L=pd.read_csv(O/'multiple_testing_ledger.csv')
L=L[L.family!='T1_tie_audit'].copy().reset_index(drop=True)
extra=[]
for name in ['selected_afl7_reproduction','selected','fullboard']:
 D=w.pool(name).copy();D=D[D.ask>=.80].copy()
 D['leg_key']=[f'{i:09d}' for i in range(len(D))]
 R=w.priced(w.build(D,3,.80));R=R[R.date>=w.forward_start(name)]
 y=R.pay.to_numpy(float)-1
 w.SHARD=-1
 row=w.logtest('T1','T1_tie_audit',f'{name} | baseline | K=3 | original AFL-7 tie order',y,R.date,list(R.games),
  level=float(y.mean()),kind='diagnostic',shadow=name=='selected_afl7_reproduction',
  ex_top=w.excl(R.pay,1),ex_top3=w.excl(R.pay,3))
 row.update(ledger_id=f'AFL8-{len(L)+len(extra)+1:04d}',promotion_failure_reason='supplemental diagnostic',promoted=False)
 extra.append(row)
L=pd.concat([L,pd.DataFrame(extra)],ignore_index=True)
pp=pd.to_numeric(L.p_conservative,errors='coerce').fillna(1).to_numpy()
L['bh_q']=bh(pp);L['bonferroni_p']=np.minimum(1,pp*len(L))
for tr,idx in L.groupby('track').groups.items():
 idx=np.asarray(list(idx));L.loc[idx,'track_bh_q']=bh(pp[idx]);L.loc[idx,'track_bonferroni_p']=np.minimum(1,pp[idx]*len(idx))
L['bonferroni_p_cumulative_available']=np.minimum(1,pp*(len(L)+S['multiple_testing']['previous_available_tests']))

B=w.data('fullboard_legs.parquet')
X=B[(B.sport=='NBA')&(B.family=='AST')&(B.side=='yes')&(B.ask>=.85)&(B.game_date>=w.t2_start())]
C=w.priced(w.build(X,3,0))
prob=float(np.prod(C.indep.to_numpy(float)))
review=dict(hypothesis='NBA | AST | yes | >=0.85 | 3-leg combo net ROI',tickets=int(len(C)),wins=int(C.won.sum()),
 probability_all_win_if_independent_at_asks=prob,median_posted_mult=float(C.mult.median()),decision='withheld',
 reason='All 14 tickets won, so variance reflects only differences among winning payouts. Underlying direct legs had negative ROI. Median posted multiplier was below 1.1x.')
mask=L.hypothesis.eq(review['hypothesis'])
if 'literal_promotion_bar' not in L:L['literal_promotion_bar']=L.promoted.astype(bool)
L.loc[mask,'promoted']=False
L.loc[mask,'promotion_failure_reason']='withheld after review: all 14 tickets won; underlying legs unprofitable'
L.to_csv(O/'multiple_testing_ledger.csv',index=False)
with open(O/'multiple_testing_ledger.jsonl','w') as fh:
 for rec in L.to_dict('records'):fh.write(json.dumps(w.clean_json(rec),default=str)+'\n')
S['multiple_testing'].update(tests=len(L),computable=int(L.p_conservative.notna().sum()),
 bh_pass=int((L.bh_q<=.05).sum()),bonferroni_pass=int((L.bonferroni_p<=.05).sum()),
 literal_bar_pass=int(L.literal_promotion_bar.fillna(False).astype(bool).sum()),promoted=int(L.promoted.sum()))
S['tie_break_audit']=ties;S['promotion_review']=review
rec='For AFL-9, return to predicting high-probability full-board busts before placement using minutes, injuries, and role changes, with data through December 26 only. Test one prespecified cross-game 3-leg paper rule requiring a posted multiplier of at least 1.1x and averaging results over tied asks. Keep NHL spreads, NFL passing, and NBA 3PM as paper watchlists only, and collect contemporaneous paper RFQ quotes for exact full-board tickets. Leave December 27 onward and the final holdout untouched.'
S['recommendation_afl9']=rec

def ok(x):return x is not None and not(isinstance(x,float) and not math.isfinite(x))
def f(x):return f'{100*x:+.1f}%' if ok(x) else '—'
def n(x,d=2):return f'{x:.{d}f}' if ok(x) else '—'
def ci(x):return f'{f(x[0])} to {f(x[1])}' if x else '—'
def money(x):return ('-$'+f'{abs(x):.2f}' if x<0 else '$'+f'{x:.2f}') if ok(x) else '—'
def p(x):return f'{100*x:.1f}%' if ok(x) else '—'
lines=[]
def A(s=''):lines.append(s)
def table(head,rows):
 A('| '+' | '.join(head)+' |')
 A('|'+'|'.join(['---']*len(head))+'|')
 for r in rows:A('| '+' | '.join(str(x) for x in r)+' |')
 A()
b=S['batch'];v=S['verification'];m=S['inputs'];mt=S['multiple_testing']
A('# AFL-8 — Full-board versus selected-ticket 3-leg rollover audit\n')
A('Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.\n')
A('## Verdict\n')
A("**0 candidates promoted.** The +6% to +9% 3-leg rollover result does not survive on the broader full board. AFL-7's original +9.1% is exactly reproduced with its original tie order, but the result changes substantially with different tie breaks. One secondary combo numerically met the promotion bar and was withheld after review because all 14 of its tickets won.\n")
A('## Batch telemetry\n')
table(['Batch ID','Shards','Wall time','Estimated cost','Deleted','cleanup_errors','Remaining balance'],
 [[b['batch_id'],f"{b['succeeded']}/{b['shards']}",f"{b['runtime_seconds']:.1f} s",f"{b['estimated_cost_usd']:.5f} USD",f"{b['deleted']}/{b['shards']}",json.dumps(b['cleanup_errors']),money(b['balance_usd'])]])
A('Each sandbox used 2 vCPU / 4 GB. Other batches’ sandboxes were left untouched. Auto top-up remains off.\n')
A('## Data and cutoff\n')
A(f"All {v['shards_verified']} shards verified staged data. Maximum game date: **{v['max_game_date']}**. Rows dated ≥ 2026-12-27: **{v['rows_ge_2026_12_27']}**. Final-holdout rows: **{v['final_holdout_rows']}**.\n")
A(f"Selected pool: {m['verification']['selected_legs.parquet']['rows']:,} AFL-7 legs not flagged as in-game. Independent full board: {m['verification']['fullboard_legs.parquet']['rows']:,} real Kalshi legs, including {m['fullboard_overlap']['legs']:,} overlapping real-ticket legs. Sources: timestamp-verified pregame quote logs, earlier game lines, NFL and college pregame candles, and fs_forward.parquet. fs_forward has no per-row timing and is lower priority; confirmed-pregame sensitivities are included.\n")
A('All 949,971 rows in fs_legs.parquet are sportsbook or translated proxy prices and were excluded from strategy tests; proxy_inventory.csv tags them separately. No independent full-board MLB export with real Kalshi asks was found. The full board ends December 25.\n')
rows=[]
for sp in ['NBA','NFL','NHL','NCAAF','MLB','NCAAB']:
 a=m['coverage']['selected'].get(sp,{});c=m['coverage']['fullboard'].get(sp,{})
 rows.append([sp+(' (shadow)' if sp=='NCAAB' else ''),a.get('legs',0),a.get('dates',0),c.get('legs',0),c.get('dates',0),c.get('games',0)])
table(['Sport','Selected legs','Selected dates','Full-board legs','Full-board dates','Full-board games'],rows)

A('## Track 1 — Selection-bias audit\n')
A('One ticket per date, highest ask, maximum one leg per game and player, excluding NCAAB. AFL-8 breaks equal-ask ties lexically by leg identifier. Returns use AFL-7 empirical actual-fill RFQ curves fitted only on earlier dates. Full includes all dates with enough earlier RFQ history; forward also removes the first eight dates of each pool.\n')
rows=[]
for pn in ['selected','fullboard']:
 for sel in ['baseline','filtered']:
  for K in [3,2,4]:
   e=T1[f'{pn} | {sel} | K={K}']
   for per in (['full','forward','matched'] if K==3 else ['forward']):
    x=e.get(per,{})
    if x.get('tickets'):
     rows.append([pn,sel,K,per,x['dates'],x['games'],p(x['hit_rate']),f(x['roi']),ci(x['ci95']),f(x['isotonic_roi']),f(x['first_half']['roi']),f(x['second_half']['roi']),f(x['lodo_min'])+' to '+f(x['lodo_max']),f(x['ex_top1'])])
table(['Pool','Selection','K','Period','Dates / tickets','Games','Hit','ROI','Date 95% CI','Isotonic','First half','Second half','LODO range','Excl. top'],rows)
A('Exact date lists and daily 3-leg tickets are in summary.json.\n')
A('### Tie-break audit\n')
A('AFL-7 broke equal-ask ties using the original order of ticket records. This supplemental local audit randomizes only ties.\n')
table(['Pool, baseline K=3','Original-order ROI','Random-tie mean','Random-tie 5–95%','Positive random draws'],
 [[k,f(x['original_order']['roi']),f(x['random_mean_roi']),f(x['random_p05'])+' to '+f(x['random_p95']),p(x['share_positive'])] for k,x in ties.items()])
A('### Additional sensitivities, forward K=3\n')
rows=[]
for k,e in T1.items():
 if k.startswith('paired'):continue
 parts=k.split(' | ')
 if len(parts)<3 or parts[2]!='K=3':continue
 if parts[0] in ['selected','fullboard'] and len(parts)==3:continue
 x=e.get('forward',{})
 if x.get('tickets'):rows.append([parts[0]+(' | '+parts[3] if len(parts)>3 else ''),parts[1],x['dates'],x['games'],p(x['hit_rate']),f(x['roi']),ci(x['ci95'])])
table(['Variant','Selection','Dates','Games','Hit','ROI','95% CI'],rows)
fb=T1['fullboard | baseline | K=3']['forward']
A(f"The full board often offers 0.99 legs. Forward baseline full-board tickets averaged {fb['mean_ask']:.3f} per leg, with median posted multiplier {fb['median_posted_mult']:.3f}x. ROI at posted prices was {f(fb['posted_roi'])}.\n")

A('## Track 2 — Sides and sport × stat families\n')
A(f"Walk-forward evaluation begins {w.t2_start()}. Calibration uses only earlier dates. Edge = hit rate − ask; edge t statistics test whether edge exceeds +0.52 pp. Direct ROI deducts the taker fee; combo ROI uses all-in RFQ pricing.\n")
rows=[]
for k,g in T2.items():
 if k.startswith('_') or not g.get('legs') or g['shadow']:continue
 parts=k.split(' | ')
 if k.startswith('ALL |') or k.startswith('adaptive') or (len(parts)==4 and parts[0] in w.CORE and parts[2]=='mixed'):
  c=g['combo']
  rows.append([k,g['legs'],g['games'],g['dates'],f"{g['edge_pp']:+.2f}",n(g['edge_threshold_t_game'])+' / '+n(g['edge_threshold_t_date']),f(g['direct_roi']),f(c.get('roi')),c.get('tickets',0)])
table(['Group','Legs','Games','Dates','Edge (pp)','Edge t game / date','Direct ROI','3-leg combo ROI','Combos'],rows)
A(f"Non-shadow groups reliably clearing +0.52 pp/leg: **{len(mt['reliable_calibration_edges'])}**. NO legs lost less than YES legs, but both lost money. NCAAB shadow results and side-specific families are in summary.json.\n")

A('## Track 3 — Bankroll simulations\n')
A('Each simulation uses 5,000 resamples of complete dates. Every strategy starts with $1. Stop-target and ratchet strategies contribute a new $1 after a completed cycle; the ratchet also restarts after a bust. Pure compounding stops after its first bust. Net profit subtracts all contributions. Flat betting continues staking $1 even if cumulative wealth is negative, as in AFL-7. Fractional Kelly is capped at 25% of bankroll. Ruin means contribution-adjusted equity reached zero or below. Drawdown can exceed 100% when new contributions are made. Sharpe and Sortino are unannualized, based on per-slate dollar profit.\n')
for key in ['selected | baseline','selected | filtered','fullboard | baseline','fullboard | filtered']:
 d=T3[key]
 A(f"### {key} — {d['tickets']} forward slates\n")
 rows=[]
 for method,x in d['scenarios']['walkforward'].items():
  sens=' / '.join(money(d['scenarios'][sc][method]['median_net_profit']) for sc in ['0.960','0.977','0.984'])
  rows.append([method,money(x['median_ending_wealth']),money(x['median_contributions']),money(x['median_net_profit']),p(x['p_profit']),p(x['p_ruin']),p(x['median_max_drawdown']),n(x['median_sharpe']),n(x['median_sortino']),sens])
 table(['Strategy','Median ending wealth','Median contributions','Median net profit','P(profit)','P(ruin)','Median max DD','Sharpe','Sortino','Net at RFQ 0.960 / 0.977 / 0.984'],rows)
A('Kelly uses earlier outcomes shrunk toward implied probability. Unchanged Kelly balances mean the estimated edge was not positive and the strategy stayed in cash. Fixed RFQ sensitivities apply to tickets from 1.1x to 5x; other tickets retain walk-forward ratios.\n')

A('## Track 4 — RFQ fill-slippage drivers\n')
d=T4['combined | short_1.1_5x']
A(f"Inputs: 431 actual fills and 265 quote-only RFQs. Removing overlapping quotes leaves {d['rows']} observations. Primary short combos are posted at 1.1x to below 5x. Out-of-sample set: {d['oos_rows']} observations on {d['oos_dates']} dates ({d['oos_fills']} fills, {d['oos_quotes']} quotes), trained only on earlier dates.\n")
rows=[]
for k,x in d['models'].items():
 c=x['classification']
 rows.append([k,n(x['r2']),f"{x['mae']:.4f}",n(c['auc_high_vs_low']),f"{c['predicted_high']} / {p(c['high_precision'])}",f"{c['predicted_low']} / {p(c['low_precision'])}"])
table(['Model','OOS R²','OOS MAE','AUC high vs low','Predicted high: count / precision','Predicted low: count / precision'],rows)
A('High fill ≥ 0.97; high haircut < 0.90.\n')
table(['Added to multiplier-only ridge','OOS R²','OOS MAE','MAE improvement','t game / date'],
 [[k,n(x['r2']),f"{x['mae']:.4f}",f"{x['mae_improvement_vs_multiplier_ridge']:+.4f}",n(x['t_game'])+' / '+n(x['t_date'])] for k,x in d['ablations'].items()])
A('Descriptive short-combo results, not out-of-sample:\n')
rows=[]
for dim in ['leg_group','sport_mix','game_structure','quote_group','weekend']:
 for k,x in d['descriptive_short'][dim].items():
  rows.append([dim,k,x['n'],x['dates'],f"{x['median_ratio']:.3f}",p(x['high_share']),p(x['low_share'])])
table(['Dimension','Group','N','Dates','Median ratio','High-fill share','High-haircut share'],rows)
cov=d['feature_coverage']
A(f"Feature coverage: ask dispersion {cov['min_ask']['all']}/{d['rows']} (short combos {cov['min_ask']['short']}/{d['scope_rows']}); game structure {cov['same_game']['all']}/{d['rows']}; quote count {cov['all_quotes_count']['all']}/{d['rows']}. Quote count becomes known after requesting quotes and before accepting one. Daily slate volume may include games recorded later that day.\n")
A('No slippage rule is reliable enough to use before accepting a quote. Ridge trained only on earlier short combos showed some ranking ability, but its MAE did not beat the simple empirical curve.\n')

A('## Promotion and multiple testing\n')
A(f"The ledger contains **{mt['tests']}** tests, including three supplemental tie-break diagnostics. {mt['bh_pass']} pass global BH and {mt['bonferroni_pass']} pass global Bonferroni; most significant tests identify negative returns.\n")
g=T2['NBA | AST | yes | >=0.85'];c=g['combo']
A(f"NBA assists YES 3-leg combos won {c['hits']}/{c['tickets']} tickets across {c['games']} games, returning {f(c['roi'])}, and numerically passed the stated bar. **Withheld:** no ticket lost, median posted multiplier was {c['median_posted_mult']:.3f}x, and all underlying NBA assists YES legs returned {f(g['direct_roi'])} directly. If legs were independent with probabilities equal to their asks, the probability of winning all {c['tickets']} tickets would be {p(prob)}.\n")
A('All dates through December 26 were examined in earlier research, so internal forward splits are not an untouched holdout.\n')
A('## Recommendation for AFL-9\n')
A(rec+'\n')
A('AFL-9 was not launched.')

json.dump(w.clean_json(S),open(O/'summary.json','w'),indent=1,default=str)
watch=L[L.primary.fillna(False).astype(bool)&~L.promoted.astype(bool)]
cand=dict(version='AFL-8',promoted_count=int(L.promoted.sum()),promoted=w.clean_json(L[L.promoted.astype(bool)].to_dict('records')),
 withheld_after_review=[dict(review,ledger=w.clean_json(L[mask].to_dict('records')))],
 paper_watch=w.clean_json(watch.to_dict('records')),live_changes=False)
json.dump(cand,open(O/'candidates.json','w'),indent=1,default=str)
(O/'summary.md').write_text('\n'.join(lines)+'\n')
print('written',len(lines),'lines',len(L),'tests','probability',prob)
