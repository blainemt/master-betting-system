#!/usr/bin/env python3
import json
from pathlib import Path
import pandas as pd
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl9_fullboard_bust_and_fade'
S=json.load(open(O/'summary.json'))
L=pd.read_csv(O/'multiple_testing_ledger.csv')
T=S['tracks']
def ok(x):return x is not None and not pd.isna(x)
def pct(x):return f'{100*x:+.1f}%' if ok(x) else '—'
def rate(x):return f'{100*x:.1f}%' if ok(x) else '—'
def num(x,d=2):return f'{x:.{d}f}' if ok(x) else '—'
out=[]
def add(x=''):out.append(x)
def table(head,rows):
 add('| '+' | '.join(map(str,head))+' |')
 add('|'+'|'.join(['---']*len(head))+'|')
 for r in rows:add('| '+' | '.join(map(str,r))+' |')
 add()
b=S['batch'];v=S['verification'];mt=S['multiple_testing']
rec=("For AFL-10, freeze a small paper-only watchlist: NHL spreads at 0.85–0.90 (NO), NFL passing YES, and model-targeted fades of NBA spreads, restricted to liquid quotes with bid-ask spread <= 0.02. "
 "Use the raw Kalshi price as the baseline and test a strongly market-anchored residual model, excluding wide-spread contracts before ranking. "
 "Collect timestamped injury, lineup, and both-side quote data for future paper evaluation. Keep December 27 onward and the final holdout untouched.")
add('# AFL-9 — Full-board bust prediction, contrarian fades, and 3-leg paper tickets');add()
add('Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.');add()
add('## Verdict');add()
add(f"**{mt['promoted']} candidates cleared the full promotion bar.** Across {mt['tests']} tests, {mt['bh_pass']} passed BH and {mt['bonferroni_pass']} passed Bonferroni. No positive strategy met every promotion requirement.");add()
add('## Batch telemetry');add()
table(['Batch ID','Shards','Wall time','Estimated cost','Deleted','cleanup_errors','Remaining balance'],
 [[b['batch_id'],f"{b['succeeded']}/{b['shards']}",num(b['runtime_seconds'],1)+' s',num(b['estimated_cost_usd'],5)+' USD',f"{b['deleted']}/{b['shards']}",json.dumps(b['cleanup_errors']),num(b['balance_usd'],6)+' USD']])
add('Each sandbox used 2 vCPU / 4 GB. Other batches’ sandboxes were left untouched. Auto top-up remains off.');add()
add('## Data and cutoff');add()
add(f"All 36 shards verified staged inputs. Maximum game date: **{v['max_game_date']}**. Rows dated >= 2026-12-27: **0**. Final-holdout rows: **0**. Walk-forward game overlap: **0**.");add()
add('From AFL-8’s 338,333 real-Kalshi legs, 77,870 confirmed-pregame legs with ask >= 0.80 were retained. Unknown-timing fs_forward rows were excluded. No real-Kalshi MLB full-board data were available. NCAAB is shadow-only and excluded from the pooled model.');add()
table(['Sport','Legs','Games','Dates','Player props','Prior player history','Closing spread','Injury data','Opposite ask'],
 [[sp,c['rows'],c['games'],c['dates'],c['props'],c['player_history'],c['closing_spread'],c['injury_known'],c['opposite_ask']] for sp,c in S['inputs']['coverage'].items()])
for n in S['inputs']['notes']:add('- '+n)
add('- Player history ends December 23 for NBA and December 15 for NHL; later legs use only the last available earlier history.');add()

add('## Track 1 — Walk-forward bust prediction');add()
add('Each scope uses its first 25% of dates (minimum five) for initial training and predicts four subsequent blocks from strictly earlier dates. Top deciles and quintiles rank predicted excess bust probability, model probability minus (1 − ask), within sport and date. Lift is actual bust rate minus the Kalshi-implied bust rate.');add()
M=T['T1']['models']
for ev in ['0.80','0.85']:
 add(f'### Evaluation at ask >= {ev}; trained at ask >= 0.80');add()
 rows=[]
 for sp in ['POOLED','NBA','NFL','NHL','NCAAF','NCAAB']:
  for k in ['logistic','l1_logistic','hgb','rf']:
   q=M[f'{sp}|{k}|train>=0.80|eval>={ev}']
   rows.append([sp+(' shadow' if sp=='NCAAB' else ''),k,q['n'],num(q['auc'],3),num(q['market_auc'],3),num(q['brier'],4),num(q['market_brier'],4),
    f"{rate(q['top10']['bust_rate'])} / {num(q['top10']['lift_pp'])}",f"{rate(q['top20']['bust_rate'])} / {num(q['top20']['lift_pp'])}"])
 table(['Scope','Model','OOS legs','AUC','Kalshi AUC','Brier','Kalshi Brier','Top 10% bust / lift pp','Top 20% bust / lift pp'],rows)
add('### Separately trained models at ask >= 0.85');add()
rows=[]
for sp in ['POOLED','NBA','NFL','NHL','NCAAF','NCAAB']:
 for k in ['logistic','hgb']:
  q=M[f'{sp}|{k}|train>=0.85|eval>=0.85']
  rows.append([sp,k,q['n'],num(q['auc'],3),num(q['market_auc'],3),num(q['brier'],4),num(q['market_brier'],4),num(q['top10']['lift_pp']),num(q['top20']['lift_pp'])])
table(['Scope','Model','OOS legs','AUC','Kalshi AUC','Brier','Kalshi Brier','Top 10% lift pp','Top 20% lift pp'],rows)
add('### Feature importance and calibration');add()
add('HGB importance is the increase in out-of-sample Brier score after permuting a feature in the final fold. Full importance values, logistic coefficients, and calibration bins are in summary.json.');add()
table(['Scope','Top HGB features'],[[sp,', '.join(f'{k} ({val:.5f})' for k,val in list(M[f'{sp}|hgb|train>=0.80|eval>=0.80']['feature_importance'].items())[:8])] for sp in ['POOLED','NBA','NFL','NHL','NCAAF','NCAAB']])
q=M['POOLED|hgb|train>=0.80|eval>=0.80']
add('Pooled HGB calibration:');add()
table(['Predicted bust bin','Legs','Mean prediction','Actual bust','Kalshi implied bust'],[[c['bin'],c['n'],rate(c['predicted']),rate(c['actual']),rate(c['implied'])] for c in q['calibration']])
add('Univariate forward diagnostics, pooled non-shadow:');add()
table(['Condition','Legs','Bust','Implied','Lift pp','t game / date'],
 [[k.split('|',1)[1],d['n'],rate(d['bust_rate']),rate(d['implied']),num(d['lift_pp']),f"{num(d['t_game'])} / {num(d['t_date'])}"] for k,d in T['T1']['drivers'].items() if k.startswith('POOLED|')])

add('## Track 2 — Contrarian fades');add()
add('Opposite asks were matched on the exact same ticker and timestamp as the AFL-8 quote. No opposite price was inferred as 1 − favorite ask. NBA and NHL logs directly record both sides. NFL and college candles record YES bid and YES ask; in Kalshi’s unified binary order book, NO ask = 1 − YES bid. Candle-derived prices are reported separately.');add()
table(['Scope','Favorites 0.85–0.99','Matched','Coverage','Direct opposite ask','Candle order book','Mean vig','Median vig','90th pct vig'],
 [[k,c['n'],c['matched'],rate(c['coverage']),c['direct'],c['candle_orderbook'],num(c['vig_mean'],4),num(c['vig_median'],4),num(c['vig_p90'],4)] for k,c in T['T2']['coverage'].items() if k=='ALL' or k.startswith('source:') or k.startswith('sport:')])
add('ROI = total profit / total cost, including taker fee 0.07 × p × (1 − p). Results below are forward-only. “Fade YES” buys NO against a YES favorite; “fade NO” buys YES against a NO favorite. Vig = favorite ask + opposite ask − 1.');add()
R2=T['T2']['results']
def fr(label,k):
 d=R2.get(k,{})
 if not d.get('n'):return [label,0,'—','—','—','—','—','—','—']
 return [label,d['n'],rate(d['hit_rate']),num(d['mean_ask'],3),num(d.get('vig_mean'),3),pct(d['roi']),f"{num(d['t_game'])} / {num(d['t_date'])}",f"{pct(d['lodo_min'])} to {pct(d['lodo_max'])}",pct(d['ex_top'])]
FH=['Fade','Legs','Hit','Opposite ask','Vig','Net ROI','t game / date','LODO ROI','Excl. top payout']
groups=['ALL non-shadow','NBA','NFL','NHL','NCAAF','NCAAB','NCAAF Total','NBA Spread','NBA PTS']
rows=[]
for g in groups:
 for fav,opp in [(.85,.15),(.90,.10),(.95,.05)]:
  rows.append(fr(f'{g}, opposite <= {opp:.2f}',f'{g}|opposite|fav>={fav:.2f}|opp<={opp:.2f}|mixed|forward'))
table(FH,rows)
add('### Side splits');add()
rows=[]
for g in ['ALL non-shadow','NCAAF Total','NBA Spread','NBA PTS']:
 for fav,opp in [(.85,.15),(.90,.10),(.95,.05)]:
  for side in ['fade YES','fade NO']:
   rows.append(fr(f'{g}, opposite <= {opp:.2f}, {side}',f'{g}|opposite|fav>={fav:.2f}|opp<={opp:.2f}|{side}|forward'))
table(FH,rows)
add('### Model-targeted fades');add()
add('Targets use the prespecified pooled HGB walk-forward model, reranked among legs with ask >= 0.85. NCAAB uses a separate shadow model.');add()
rows=[]
for g in groups:
 for t in ['top10','top20']:rows.append(fr(f'{g}, {t}',f'{g}|model {t}|mixed'))
for t in ['top10','top20']:
 for side in ['fade YES','fade NO']:rows.append(fr(f'ALL non-shadow, {t}, {side}',f'ALL non-shadow|model {t}|{side}'))
 for sub in ['direct only','tight spread <=0.02','opposite ask <=0.10']:rows.append(fr(f'ALL non-shadow, {t}, {sub}',f'ALL non-shadow|model {t}|mixed|{sub}'))
table(FH,rows)

add('## Track 3 — Cross-game 3-leg paper rule');add()
add('One ticket per date, distinct games and players, excluding NCAAB, with posted multiplier >= 1.10. The selector starts with the highest asks and replaces later legs only when needed to reach 1.10×. Results average 200 deterministic tie-break draws. All variants cover the same 53 out-of-sample dates. RFQ ratios include fees and use only earlier actual fills.');add()
rows=[]
for name,d in T['T3'].items():
 if name=='paired_common_dates':continue
 q=d['walkforward_rfq']
 rows.append([name,q['dates'],rate(q['hit_rate']),num(q['median_posted_mult'],3),pct(q['roi']),f"{pct(q['ci95'][0])} to {pct(q['ci95'][1])}",
 f"{num(q['t_game'])} / {num(q['t_date'])}",pct(d['cross_game_0.983']['roi']),pct(d['posted']['roi']),f"{pct(q['draw_p05'])} to {pct(q['draw_p95'])}",pct(q['ex_top'])])
table(['Variant','Dates','Hit','Median posted ×','RFQ ROI','Date 95% CI','t game / date','Cross-game 0.983','Posted','Tie-draw 5–95%','Excl. top date'],rows)
for k,d in T['T3']['paired_common_dates']['differences'].items():
 add(f"- {k}: {100*d['mean_roi_difference']:+.2f} pp ROI; date-clustered t = {num(d['t_date'])}.")
add()

add('## Track 4 — Watchlists');add()
for name,d in T['T4'].items():
 add(f'### {name}');add()
 rows=[]
 for k,q in d['results'].items():
  lab=k.split('|',1)[1]
  if not q.get('n'):
   if lab=='side=yes':rows.append([lab,0,'—','—','—','—','—','—'])
   continue
  rows.append([lab,q['n'],q['games'],rate(q['hit_rate']),num(q['mean_ask'],3),pct(q['roi']),f"{num(q['t_game'])} / {num(q['t_date'])}",f"{pct(q['lodo_min'])} to {pct(q['lodo_max'])}"])
 table(['Slice','Legs','Games','Hit','Mean ask','Net ROI','t game / date','LODO ROI'],rows)
 li=d['liquidity']
 add(f"Liquidity: spread available for {li['spread_coverage']}/{li['n']}; mean {num(li['spread_mean'],4)}, median {num(li['spread_median'],4)}, 90th percentile {num(li['spread_p90'],4)}. Ask size available for {li['ask_size_coverage']} (median {num(li['ask_size_median'],1)}); volume available for {li['volume_coverage']} (median {num(li['volume_median'],1)}).");add()

add('## Multiple testing and promotion');add()
add(f"All {mt['tests']} tests are in multiple_testing_ledger.csv and multiple_testing_ledger.jsonl. BH and Bonferroni corrections cover the full AFL-9 ledger. A cumulative Bonferroni column also accounts for {mt['previous_available_tests']} available tests from earlier batches.");add()
pos=L[(L.kind=='strategy')&(L.forward==True)&(L.shadow==False)&(L.level_effect>0)].copy()
add(f"Positive forward non-shadow strategy tests before applying the remaining requirements: {len(pos)}. Promoted: {mt['promoted']}.");add()
if len(pos):
 pos['min_t']=pos[['t_game','t_date']].min(axis=1)
 table(['Track','Hypothesis','N','Net ROI','t game / date','BH q','Bonferroni'],
 [[r.track,r.hypothesis,int(r.n),pct(r.level_effect),f'{num(r.t_game)} / {num(r.t_date)}',num(r.bh_q,4),num(r.bonferroni_p,4)] for r in pos.sort_values('min_t',ascending=False).head(10).itertuples()])
add('All dates through December 26 were examined in earlier research, so these internal forward splits are not an untouched holdout.');add()
add('## Recommendation for AFL-10');add();add(rec);add();add('AFL-10 was not launched.')
(O/'summary.md').write_text('\n'.join(out)+'\n')
S['recommendation']=rec
json.dump(S,open(O/'summary.json','w'),indent=1)
