#!/usr/bin/env python3
import json,math
from pathlib import Path
import pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl10_liquid_residual_and_dislocation'
S=json.load(open(O/'summary.json'));T=S['tracks']
L=pd.read_csv(O/'multiple_testing_ledger.csv')
idx={(r.track,r.family,r.hypothesis):r for r in L.itertuples()}
def ok(x):return x is not None and not (isinstance(x,float) and not math.isfinite(x))
def n(x,d=2):return f'{x:.{d}f}' if ok(x) else '—'
def pc(x):return f'{100*x:+.1f}%' if ok(x) else '—'
def pp(x):return f'{x:+.2f}' if ok(x) else '—'
def tt(r):return f"{n(r.get('t_game'))} / {n(r.get('t_date'))}"
def corr(tr,fa,h):
 r=idx.get((tr,fa,h))
 return ['—','—'] if r is None else [n(r.bh_q,3),n(r.bonferroni_p,3)]
lines=[]
def w(s=''):lines.append(s)
def table(head,rows):
 w('| '+' | '.join(map(str,head))+' |')
 w('|'+'---|'*len(head))
 for r in rows:w('| '+' | '.join(str(x).replace('|', chr(92)+'|') for x in r)+' |')
 w()
B=S['batch'];V=S['verification'];M=S['multiple_testing']
w('# AFL-10 — Liquid residual bust models, passive execution, and cross-book dislocations');w()
w('Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.');w()
w(f"**{M['promoted']} candidates cleared the full promotion bar.** {M['tests']:,} tests are logged; {M['bh_pass']:,} passed BH and {M['bonferroni_pass']:,} passed Bonferroni, including negative and diagnostic results.");w()
w('## Batch telemetry');w()
table(['Batch','Succeeded','Wall time','Estimated cost','Deleted','Cleanup errors'],
 [[b['batch_id'],f"{b['succeeded']}/{b['shards']}",f"{b['runtime_seconds']:.1f} s",f"{b['estimated_cost_usd']:.5f} USD",f"{b['deleted']}/{b['shards']}",b['cleanup_errors']] for b in B['batches']])
w(f"The initial batch used 36 parallel 2 vCPU / 4 GB sandboxes. Five Track 4 shards failed because of mixed timestamp formats and succeeded on retry after the parser fix. Total estimated cost: {B['estimated_cost_usd']:.5f} USD. Remaining balance: **{B['balance_usd']:.6f} USD**. Auto top-up remains off.");w()
w(f"Maximum game date: **{V['max_game_date']}**. Rows dated December 27 or later, including the final holdout: **{V['rows_ge_2026_12_27']}**. Recorded model folds: {V['model_folds']}; overlapping training/test games: **{V['fold_game_overlap']}**. NCAAB is shadow-only. No confirmed-pregame MLB full-board data were available.");w()
w('All dates through December 26 were examined in earlier batches. These forward splits are internal walk-forward evaluations, not an untouched holdout.');w()

w('## Track 1 — Liquid market-anchored residual models');w()
w(f"Liquid confirmed-pregame legs with ask ≥ 0.80 and spread ≤ 0.02: **{S['inputs']['liquid_favorites']:,}**. Models use logit(p_bust) = logit(base_p) + f(X), shrinking f toward zero. Primary models exclude sportsbook closing features. The prespecified downstream model is pooled, mid-anchored logistic regression with C = 0.02.");w()
models=T['T1']['models']
for fs in ['pregame','closing_benchmark']:
 ms=[m for m in models if m['feature_set']==fs]
 w(f"- **{fs}:** {len(ms)} configurations; {sum(m['brier']<m['mid']['brier'] for m in ms)} beat raw mid Brier; {sum(m['brier']<m['ask']['brier'] for m in ms)} beat raw ask Brier; {sum(m['beats_both_all_metrics'] for m in ms)} beat both baselines on Brier, log-loss, and AUC.")
w();w('C = 0.02, pregame-only features. Positive improvement means the model is better.');w()
table(['Scope','Anchor','Model','OOS legs','Brier model / mid / ask','Log-loss model / mid / ask','AUC model / mid / ask','t vs mid','t vs ask'],
 [[m['scope'],m['anchor'],m['model'],m['n'],f"{m['brier']:.5f} / {m['mid']['brier']:.5f} / {m['ask']['brier']:.5f}",
 f"{m['logloss']:.4f} / {m['mid']['logloss']:.4f} / {m['ask']['logloss']:.4f}",
 f"{n(m['auc'],3)} / {n(m['mid']['auc'],3)} / {n(m['ask']['auc'],3)}",tt(m['mid']),tt(m['ask'])]
 for m in models if m['feature_set']=='pregame' and m['C']==.02])
w('All pooled regularization values:');w()
table(['Features','Anchor','Model','C','Brier','Log-loss','AUC','Δ Brier vs mid','t vs mid','Δ Brier vs ask','t vs ask'],
 [[m['feature_set'],m['anchor'],m['model'],m['C'],n(m['brier'],5),n(m['logloss'],5),n(m['auc'],4),f"{m['mid']['brier_improvement']:+.6f}",tt(m['mid']),f"{m['ask']['brier_improvement']:+.6f}",tt(m['ask'])]
 for m in models if m['scope']=='POOLED' and (m['feature_set']=='pregame' or m['C']==.02)])
sig=L[(L.track=='T1')&(L.effect>0)&(L.t_game>=3)&(L.t_date>=3)&(L.bh_q<=.05)]
w(f"Positive prediction tests with both clustered t ≥ 3 and BH q ≤ 0.05: {len(sig)}; {int((sig.bonferroni_p<=.05).sum())} also passed Bonferroni. These are diagnostic prediction tests.");w()

w('## Track 2 — Full-board spread and passive maker economics');w()
w(f"AFL-8 contained {S['inputs']['afl8_confirmed_pregame']:,} confirmed-pregame legs. Staged {S['inputs']['verification']['fullboard.parquet']['rows']:,} with valid two-sided quotes and ask ≥ 0.05; unknown-timing rows were excluded. Tables show forward dates. The main board is 0.05–0.95; 0.95+ is supplemental. Both YES and NO sides are included.")
w();w('Passive ROI assumes every order fills; no passive fills were observed. Taker fee: 0.07 × p × (1 − p). Maker fee: 0.0175 × p × (1 − p), with a zero-fee sensitivity. Fees are unrounded per contract.');w()
P=T['T2']['12']
rows=[]
for k,c in P['cells'].items():
 if (k.endswith('|all') or '|all|ask ' in k) and c.get('n'):
  rows.append([k.replace('POOLED|',''),c['n'],pp(c['hit_minus_ask_pp']),pp(c['hit_minus_mid_pp'])]+[pc(c[e].get('roi')) for e in ['taker','mid_maker','mid_zero','bid_maker','bid_zero']])
table(['Slice','Legs','Hit − ask pp','Hit − mid pp','Taker','Mid maker','Mid zero','Bid maker','Bid zero'],rows)
spreads=['<=0.01','0.01-0.02','0.02-0.03','0.03-0.05','>0.05']
bands=['0.05-0.20','0.20-0.50','0.50-0.80','0.80-0.90','0.90-0.95','0.95+']
for e,title in [('taker','Taker'),('mid_maker','Hypothetical mid maker')]:
 w(f'{title} ROI by ask band and bid-ask spread (legs):');w()
 rows=[]
 for b in bands:
  row=[b]
  for s in spreads:
   c=P['cells'].get(f'POOLED|spread {s}|ask {b}',{})
   row.append(f"{pc(c[e].get('roi'))} ({c['n']:,})" if c.get('n') else '—')
  rows.append(row)
 table(['Ask band']+spreads,rows)
w('Adverse-selection tolerance, pooled forward board:');w()
table(['Execution','ROI','t game / date','Tolerable hit decline pp','Min winner/loser fill ratio','ROI at −1 pp','ROI at −2 pp'],
 [[e,pc(r['roi']),tt(r),pp(r['adverse_selection_tolerance_pp']),n(r.get('min_winner_to_loser_fill_ratio'),3),pc(r['roi_adverse_1pp']),pc(r['roi_adverse_2pp'])]
 for e,r in [(e,P['cells']['POOLED|all'][e]) for e in ['mid_maker','mid_zero','bid_maker','bid_zero']]])
w('With no fixed order cost, outcome-independent fill rates change total profit but not ROI. The fill-ratio column assumes every losing order fills and calculates the minimum fraction of winning orders that must fill to break even. A ratio above 1 means the strategy loses even with unbiased fills.');w()
rows=[]
for s,sp in [(13,'NBA'),(14,'NFL'),(15,'NHL'),(16,'NCAAF'),(17,'NCAAB')]:
 c=T['T2'][str(s)]['cells'][f'{sp}|all']
 rows.append([sp,c['n'],pp(c['hit_minus_ask_pp']),pp(c['hit_minus_mid_pp']),pc(c['taker']['roi']),pc(c['mid_maker']['roi']),pc(c['bid_maker']['roi'])])
table(['Sport','Legs','Hit − ask pp','Hit − mid pp','Taker','Mid maker','Bid maker'],rows)
w('Walk-forward selection of spread × ask cells that were profitable on earlier dates, pooled:');w()
table(['Execution','Legs','ROI','t game / date','Excl. top payout'],[[e,r['n'],pc(r['roi']),tt(r),pc(r['ex_top'])] for e,r in P['selection'].items() if r.get('n')])

w('## Track 3 — Liquid watchlists and 3-leg combos');w()
for lab in ['NHL Spread NO 0.85-0.90','NFL Passing YES 0.85-0.90','NBA Spread fades shard 22','NBA Spread fades shard 23']:
 d=T['T3'][lab];w(f'### {lab}');w()
 rows=[]
 for k,r in d['results'].items():
  if not r.get('n'):
   rows.append([k,0,'—','—','—','—','—','—','—','—']);continue
  fa='NBA Spread fade' if lab.startswith('NBA') else lab
  h=k if lab.startswith('NBA') else lab+'|'+k
  rows.append([k,r['n'],r['games'],f"{100*r['hit_rate']:.1f}%",pc(r['roi']),tt(r)]+corr('T3',fa,h)+[f"{pc(r['lodo_min'])} to {pc(r['lodo_max'])}",pc(r['ex_top'])])
 table(['Test','Legs','Games','Hit','Net ROI','t game / date','BH q','Bonferroni','LODO range','Excl. top payout'],rows)
w('### Cross-game 3-leg combos');w()
w('One $1 paper ticket per date, distinct games, excluding NCAAB, posted multiplier ≥ 1.10, averaged over 200 tie-break draws. RFQ ratios use only earlier fills. Vetoes remove the highest 10% or 20% of predicted excess bust risk within sport and date.');w()
rows=[]
for v in ['unrestricted_baseline','liquid_unfiltered','liquid_veto_top10','liquid_veto_top20']:
 d=T['T3'][v];r=d.get('walkforward_rfq',{})
 if r.get('dates'):
  rows.append([v,r['dates'],f"{100*r['hit_rate']:.1f}%",n(r['median_posted_mult'],3),pc(r['roi']),f"{pc(r['ci95'][0])} to {pc(r['ci95'][1])}",tt(r),pc(d['cross_game_0.983']['roi']),pc(d['posted']['roi']),pc(r['ex_top'])])
table(['Variant','Dates','Hit','Median posted ×','RFQ ROI','Date 95% CI','t game / date','Cross-game 0.983','Posted','Excl. top date'],rows)
pa=T['T3']['paired_common_dates']
w(f"Paired comparisons on {pa['dates']} common dates:");w()
for k,r in pa['differences'].items():w(f"- {k}: {100*r['mean_roi_difference']:+.2f} pp ROI; date-clustered t = {n(r['t_date'])}.")
w()

w('## Track 4 — Kalshi versus sportsbook dislocations');w()
w('Sportsbook fair probability is the median of within-book proportionally de-vigged two-sided quotes. Contracts match exact game, team, market, and line. Prediction markets and exchanges are excluded from consensus.');w()
w('**Timestamp alignment.** Event-odds closing snapshots are generally a few minutes before tipoff, while most Kalshi quotes are earlier. Closing benchmarks can therefore contain information unavailable at the Kalshi quote. Event-odds data contained spreads and totals; separate game_snapshots exports supplied moneylines and additional contemporaneous quotes.');w()
w('- **event_close:** event-odds closing benchmark; may postdate the Kalshi quote.')
w('- **event_available_pregame:** latest event-odds snapshot at or before the Kalshi quote.')
w('- **snapshot_available_pregame:** latest game-snapshot consensus in the 120 minutes at or before the Kalshi quote.')
w('- **snapshot_last_pregame:** last pregame game-snapshot consensus; may postdate the Kalshi quote.');w()
w('AFL-8 lacked NFL game lines and NBA/NHL moneylines. Supplemental real pregame Kalshi quotes were settled from safe final-score exports or inferred from settled Kalshi spreads. Scores were used only as outcomes.');w()
w('Derived-score agreement with existing Kalshi settlements: '+ '; '.join(f"{k}: {v['agree']:,}/{v['compared']:,}" for k,v in S['inputs'].get('derived_score_audit',{}).items())+'.');w()
rows=[]
for key,d in T['T4'].items():
 if d['scope']!='POOLED':continue
 t=d['timing_forward']
 if t.get('n'):rows.append([d['benchmark'],t['n'],t['games'],n(t['kalshi_minutes_to_tip']['0.5'],1),n(t['sportsbook_minus_kalshi_minutes']['0.5'],1),t['sportsbook_before_or_at_kalshi'],t['within_30_minutes']])
table(['Benchmark','Forward legs','Games','Median Kalshi min to tip','Median sportsbook − Kalshi min','Sportsbook at/before Kalshi','Within ±30 min'],rows)
rows=[]
for key,d in T['T4'].items():
 if d['scope']!='POOLED':continue
 for timing in ['all','near_tipoff_<=90m','early_>180m','contemporaneous_abs30m']:
  for th in [.02,.03,.04,.05]:
   k=f'{timing}|gap>={th:.2f}'
   r=d['results'].get(k+'|taker',{});m=d['results'].get(k+'|mid_maker',{})
   if not r.get('n'):
    rows.append([d['benchmark'],timing,f'≥{th:.2f}',0,'—','—','—','—','—','—','—']);continue
   rows.append([d['benchmark'],timing,f'≥{th:.2f}',r['n'],r['games'],pc(r['roi']),tt(r)]+corr('T4',d['benchmark'],f"POOLED|{d['benchmark']}|{k}|taker")+
    [f"{pc(r['lodo_min'])} to {pc(r['lodo_max'])}",pc(m.get('roi'))])
table(['Benchmark','Timing','Gap','Legs','Games','Taker ROI','t game / date','BH q','Bonferroni','LODO range','Mid maker ROI'],rows)
w('Sport and market breakdowns at the 2 pp threshold:');w()
rows=[]
for key,d in T['T4'].items():
 if d['scope']=='POOLED':
  for fa in ['ML','Spread','Total']:
   r=d['results'].get(f'family={fa}|gap>=0.02|taker',{});m=d['results'].get(f'family={fa}|gap>=0.02|mid_maker',{})
   if r.get('n'):rows.append([d['benchmark'],'POOLED '+fa,r['n'],r['games'],pc(r['roi']),tt(r),pc(m.get('roi'))])
 else:
  r=d['results'].get('all|gap>=0.02|taker',{});m=d['results'].get('all|gap>=0.02|mid_maker',{})
  rows.append([d['benchmark'],d['scope'],r.get('n',0),r.get('games','—'),pc(r.get('roi')),tt(r),pc(m.get('roi'))])
table(['Benchmark','Scope','Legs','Games','Taker ROI','t game / date','Mid maker ROI'],rows)
w('Additional early and near-tipoff Kalshi snapshots, pooled:');w()
rows=[]
for key,d in T['T4'].items():
 if d['scope']!='POOLED':continue
 for timing in ['all_snapshots|near_tipoff_<=90m','all_snapshots|early_>180m']:
  for th in [.02,.05]:
   k=f'{timing}|gap>={th:.2f}'
   r=d['results'].get(k+'|taker',{});m=d['results'].get(k+'|mid_maker',{})
   rows.append([d['benchmark'],timing,f'≥{th:.2f}',r.get('n',0),pc(r.get('roi')),tt(r),pc(m.get('roi'))])
table(['Benchmark','Timing','Gap','Legs','Taker ROI','t game / date','Mid maker ROI'],rows)
w('Walk-forward threshold selection using earlier dates only:');w()
rows=[]
for key,d in T['T4'].items():
 if d['scope']!='POOLED':continue
 for e in ['taker','mid_maker']:
  r=d['results'].get(f'walkforward_selected_threshold|{e}',{})
  rows.append([d['benchmark'],e,r.get('n',0),pc(r.get('roi')),tt(r),pc(r.get('ex_top'))])
table(['Benchmark','Execution','Legs','ROI','t game / date','Excl. top payout'],rows)
w('Sportsbook versus Kalshi Brier scores, pooled forward legs:');w()
rows=[]
for key,d in T['T4'].items():
 if d['scope']=='POOLED' and d.get('prediction'):
  a=d['prediction']['mid_prob'];b=d['prediction']['ask']
  rows.append([d['benchmark'],a['n'],n(a['sportsbook_brier'],5),n(a['kalshi_brier'],5),n(b['kalshi_brier'],5),tt(a)])
table(['Benchmark','Legs','Sportsbook Brier','Kalshi mid Brier','Kalshi ask Brier','t vs mid'],rows)

w('## Multiple testing and promotion');w()
w(f"All {M['tests']:,} tests are in multiple_testing_ledger.csv and multiple_testing_ledger.jsonl. Corrections cover the full AFL-10 ledger; a cumulative Bonferroni column includes {M['previous_available_tests']:,} earlier tests. Hypothetical passive fills and closing-line strategies with potentially later sportsbook information are excluded from promotion.");w()
pos=L[(L.kind=='strategy')&L.forward.fillna(False).astype(bool)&~L.shadow.fillna(False).astype(bool)&(pd.to_numeric(L.level_effect,errors='coerce')>0)].copy()
pos['mint']=pos[['t_game','t_date']].min(axis=1);pos=pos.sort_values('mint',ascending=False)
w(f"Positive forward non-shadow taker/combo strategy tests: {len(pos)}. Promoted: **{M['promoted']}**.");w()
table(['Track','Hypothesis','N','Net ROI','t game / date','BH q','Bonferroni'],
 [[r.track,r.hypothesis,r.n,pc(r.level_effect),f'{n(r.t_game)} / {n(r.t_date)}',n(r.bh_q,4),n(r.bonferroni_p,4)] for r in pos.head(12).itertuples()])
w('## Recommendation for AFL-11');w()
w('Freeze a small paper-only watchlist and collect synchronized pregame Kalshi order books, sportsbook quotes, and passive-order fill outcomes. Keep the raw Kalshi midpoint as the default probability baseline, and evaluate passive execution with realistic adverse selection. Keep December 27 onward and the final holdout untouched.');w()
w('AFL-11 was not launched.')
(O/'summary.md').write_text(chr(10).join(lines)+chr(10))
print('wrote',len(lines),'lines')
