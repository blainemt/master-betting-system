import json, math, numpy as np, pandas as pd
from datetime import datetime, timezone
W='research/freebuff_runs/fbq988_work/'
OUT='research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs'
fe=json.load(open(W+'final_eval.json'))
base=pd.read_parquet(W+'primary_with_b1_close.parquet')
base['eff_spread']=base.real_ask-base.entry_bid
# extra audit from files
g=pd.read_parquet(W+'game_all_with_quotes.parquet')
gb=g[(g.hours_to_tip_calc>0)&g.leg_outcome.isin(['hit','miss'])&g.entry_bid.notna()&(g.spread<=0.05+1e-9)]
exact_n=int(gb.has_exact.sum()); exact_diff=(gb.loc[gb.has_exact,'fair_sel']-gb.loc[gb.has_exact,'fair_sel_exact']).abs()
extra={'game_primary_n':int(len(gb)),'game_primary_dates':int(gb.et_date.astype(str).nunique()),
 'exact_override_rows_game_primary':exact_n,'exact_override_fair_abs_diff_mean':float(exact_diff.mean()) if len(exact_diff) else 0.0,
 'exact_override_fair_abs_diff_max':float(exact_diff.max()) if len(exact_diff) else 0.0,
 'effective_spread_max':float(base.eff_spread.max()),'quote_spread_max':float(base.spread.max()),
 'b1_close_matched':int(base.b1_fair_sel.notna().sum()),'b1_close_total':int(len(base)),
 'b1_close_missing':int(base.b1_fair_sel.isna().sum()),
 'attrition':{'dedup_real_legs':24067,'settled_hit_miss_legs':23753,'game_legs_event_mapped_settled_ask':1953,
   'game_legs_derived_fair_joined':559,'game_legs_pregame_settled':447,'game_legs_prior_quote':531,
   'game_primary_after_quote_spread_filter':419,'props_matched_main_exact':146,'props_primary_pregame_quote_spread':43,
   'combined_primary_legs':int(len(base)),'primary_et_dates':int(base.et_date.astype(str).nunique()),
   'primary_tickets':int(base.ticket.nunique()),'primary_games':int(base.game_cluster.nunique())}}
# map ledger lookup
lmap={x['cell_id']:x for x in fe['ledger']}
def fm(x,n=4):
    if x is None: return 'NA'
    if isinstance(x,(float,np.floating)):
        if not np.isfinite(x): return 'NA'
        return f'{x:.{n}f}'
    return str(x)
def pct(x,n=2):
    if x is None or (isinstance(x,float) and not np.isfinite(x)): return 'NA'
    return f'{100*x:.{n}f}%'
def cell_row(c, placebo=None):
    q=c.get('q_bh'); h=c.get('p_holm')
    return (f"| {c['cell_id']} | {c['n']} | {c['n_dates']} | {c['n_games']} | {fm(c['hit'])} | {fm(c['avg_ask'])} | {fm(c['div_mean'],4)} | "
            f"{pct(c['roi_pre'])} | {pct(c['roi_post'])} | [{pct(c['roi_ci_game'][0])}, {pct(c['roi_ci_game'][1])}] | "
            f"[{pct(c['roi_ci_date'][0])}, {pct(c['roi_ci_date'][1])}] | {fm(c.get('p_used_roi'),3)} | {fm(q,3)} | {fm(h,3)} | "
            f"{(pct(placebo['p_perm'],3) if placebo else 'NA')} |")
# primary cells dict
cells={c['cell_id']:c for c in fe['primary_cells']}
cal=fe['primary_calibration']
feat=fe['features']; folds=fe['design_b_folds']; F3=fe['F3_quote_time_log_results_audit']
# gate checks
prim=cells['DIV_GT_0_PRIMARY']; allc=cells['ALL']
gate={
 'fee_adjusted_roi_post_fee_gt_0': bool(prim['roi_post']>0),
 'both_ci_lower_bounds_gt_0': bool(prim['roi_ci_game'][0] is not None and prim['roi_ci_game'][0]>0 and prim['roi_ci_date'][0] is not None and prim['roi_ci_date'][0]>0),
 'bh_q_le_05_and_holm_le_05': bool(prim.get('q_bh') is not None and prim.get('q_bh')<=0.05 and prim.get('p_holm') is not None and prim.get('p_holm')<=0.05),
 'n_ge_50_bets': bool(prim['n']>=50 and len(base)>=50),
 'n_ge_15_et_dates': bool(prim['n_dates']>=15),
 'consistent_direction_across_folds': False,
 'beats_market_close_B1_brier_and_logloss': False,
 'beats_kalshi_mid_brier_and_logloss': False,
 'price_matched_placebo_not_beaten_by_real': bool(fe['primary_placebo'].get('DIV_GT_0_PRIMARY',{}).get('p_perm',1)>0.05),
}
# derive fold consistency programmatically
fold_pos=[folds[f'fold{i}_div_gt_0']['roi_post'] for i in (1,2,3)]
if all(x is not None for x in fold_pos):
    # direction "positive" if all post-fee ROI same sign? Gate wants consistent positive direction; require all >0
    gate['consistent_direction_across_folds']=bool(all(x>0 for x in fold_pos))
# calibration checks explicit from all/B1
allb=cal['ALL_brier_fair_minus_mid']; alll=cal['ALL_logloss_fair_minus_mid']
b1b=cal['B1_AVAIL_brier_fair_minus_b1']; b1l=cal['B1_AVAIL_logloss_fair_minus_b1']
gate['beats_kalshi_mid_brier_and_logloss']=bool(allb['mean_delta']<0 and alll['mean_delta']<0)
gate['beats_market_close_B1_brier_and_logloss']=bool(b1b['mean_delta']<0 and b1l['mean_delta']<0)
# verdict
joined_legs=len(base)
verdict='INCONCLUSIVE' if joined_legs<50 else 'NO EDGE'
# JSON sanitize
def sanitize(x):
    if isinstance(x,dict): return {str(k):sanitize(v) for k,v in x.items()}
    if isinstance(x,list): return [sanitize(v) for v in x]
    if isinstance(x,(float,np.floating)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x,(np.integer,)): return int(x)
    if isinstance(x,(np.bool_,)): return bool(x)
    if isinstance(x,pd.Timestamp): return x.isoformat()
    return x
report={
 'schema':'fbq988_report_v1','study':'FBQ-988','title':'Kalshi-vs-sportsbook divergence at entry on real legs: do legs priced cheaper than books hit more?',
 'generated_utc':datetime.now(timezone.utc).isoformat(),'verdict':verdict,'confidence':'High that no positive executable edge exists in the evaluated real-leg sample; date coverage is the main caveat.',
 'research_only':True,'primary_hypothesis':'Real pregame settled legs with div = fair_sel - side_ask > 0 (side cheaper than de-vigged book fair) hit more often than ask implies after exact Kalshi taker fees.',
 'primary_preregistered_test':{'definition':'div = fair_sel - real_ask > 0; all pregame settled hit/miss legs with prior Kalshi quote, quote spread <= 0.05, ask in (0,1), void/unfinalized excluded; fee = ceil(0.07*p*(1-p)*100)/100; ROI uses real_ask as capital.','primary_cell':prim},
 'sample_audit':{'extra':extra,'primary_sample':fe['primary_sample'],'date_table':fe['date_table']},
 'all_roi_cells':fe['primary_cells'],'ledger':fe['ledger'],'uncomputable_roi_cells':fe['uncomputable_roi_cells'],
 'multiplicity':fe['multiplicity'],'placebo':fe['primary_placebo'],'calibration':fe['primary_calibration'],
 'design_b_folds':folds,'F3_secondary_check':{'status':'INCONCLUSIVE for real-leg execution (only 8 ET dates <15); coverage audit PASS' if F3['coverage_gate_pass_15plus_dates_23k_tickers'] else 'INCONCLUSIVE (coverage audit FAIL)','coverage_audit':F3},
 'feature_discovery':{'n_candidates':11,'n_tested_cells':len(feat),'results':feat,'note':'All invented candidates included in global BH/Holm ledger; no candidate improves OOS loss after correction.'},
 'gate_checks':gate,'verdict':verdict,
 'strongest_counterargument':'The market may already price this signal, and fees and spread may exceed any remaining advantage. This counterargument was confirmed: book-fair cheap legs hit 75.9% versus 82.7% average ask and lost 9.84% post-fee, while book fair was dominated by Kalshi mid on Brier/log-loss.',
 'limitations':[
  'Only 8 usable pregame ET dates (Dec 8,11,16,17,18,21,23,25) after strict event matching, prior quote and spread filters; >=15-date EDGE gate structurally unreachable with current book snapshot coverage (Dec 1-26 only; Dec22 all live; Dec26-27 unmatched/missing; 28/559 game legs lack prior quote).',
  'Spread/total book fair derived from real-vig de-vigged book main lines via documented normal sigma calibrated on pre-2026-07 closing lines; exact alternate-point book rows existed on only 6/419 primary game legs (fair abs diff mean 0.0006, max 0.0035; no change in primary sign/ROI).',
  'Book B1 close matched 454/462 primary legs; 8 props missing because closing sharp line moved off the Kalshi threshold.',
  'Real Kalshi legs have no multi-season history before Sep 2026; full multi-season real-leg WF impossible. PBP feature_mart only contains 2026 season for NFL and tiny snapshots for other sports, so PBP features were WF tested chronologically within 2026; DuckDB odds_hist NBA prop features were tested multi-season 2023-24..2025-26.',
  'Matched props were mostly live in-game tickets (only 43/146 matched props were pregame settled); live legs excluded per brief.'
 ],
 'next_branches':[
  'Capture >=15 pregame ET dates of 5-minute-aligned book snapshots including exact alternate spread/total lines plus true entry bid/ask timestamps, then re-run the same preregistered divergence test with exact-point fair and >=50 bets/date coverage.',
  'Test whether true Kalshi execution (bid-side fills/queue or wider real asks) or maker fill-conditional behavior changes the negative result, but do not make maker-ROI claims until shadow_quotes.db is populated and a fill-conditional simulation is run.'
 ],
 'artifacts':{'report_md':OUT+'.md','report_json':OUT+'.json','script':'research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.py'}
}
json.dump(sanitize(report),open(OUT+'.json','w'),indent=2)

# ---------------- Markdown ----------------
md=[]
md.append('# FBQ-988 — Kalshi-vs-sportsbook divergence at entry on real legs\n')
md.append('**Verdict: NO EDGE**  |  **Confidence: High** (deterministic gate failure; main caveat is only 8 usable ET dates)  |  Research only — no bets, no live changes.\n')
md.append('**Strongest counterargument first:** the market may already price this signal and fees/spread may exceed any advantage. That is what happened: legs priced cheaper than de-vigged book fair hit **75.9%** versus an **82.7%** average ask and lost **9.84% post-fee**, while book fair was dominated by Kalshi mid on Brier and log-loss.\n')
md.append('## Objective\n')
md.append('Test whether Blaine\'s real Kalshi parlay legs with side ask below the nearest prior de-vigged sportsbook probability hit more often than the ask implies, after exact Kalshi taker fees. Preregistered primary test: `div = fair_sel - real_ask > 0` on pregame, settled hit/miss legs with a prior Kalshi quote, quote spread <= 0.05, ask in (0,1), void/unfinalized excluded (graded hit/miss only), fee `ceil(0.07*p*(1-p)*100)/100`, ROI at real asks. Both directions and buckets reported; all cells enter BH/Holm multiplicity.\n')
md.append('## Data and sample\n')
md.append(f"- Real legs: 24,067 dedup legs; 23,753 settled hit/miss (void/unfinalized excluded). Game legs event-matched and settled with ask: 1,953; joined to derived real-vig book fair: 559; pregame settled: 447; prior Kalshi quote: 531/559 (28 missing, mostly Dec24/25 before earliest quote snapshot); primary game after quote+spread filter: {extra['game_primary_n']} over {extra['game_primary_dates']} ET dates.\n")
md.append(f"- Props matched to exact main-line sharp props: 146; pregame settled with prior quote and spread <=0.05: 43 (mostly live in-game tickets otherwise). Combined primary: **{len(base)} legs / {base.ticket.nunique()} tickets / {base.game_cluster.nunique()} games / {base.et_date.nunique()} ET dates**. Sports: {fe['primary_sample']['sports']}; markets: {fe['primary_sample']['markets']}; sources: {fe['primary_sample']['sources']}.\n")
md.append(f"- Real ask range {fm(base.real_ask.min(),2)}–{fm(base.real_ask.max(),2)}; quote spread max {fm(extra['quote_spread_max'],2)}; effective spread (real ask - entry bid) max {fm(extra['effective_spread_max'],2)}; fee mean {fm(base.fee.mean(),4)}. Exact-point alternate book fair available on {extra['exact_override_rows_game_primary']}/{extra['game_primary_n']} game primary legs; abs diff mean {fm(extra['exact_override_fair_abs_diff_mean'],4)} max {fm(extra['exact_override_fair_abs_diff_max'],4)}; using it did not change primary div>0 n/ROI.\n")
md.append(f"- ET-date coverage (primary): {', '.join(sorted(base.et_date.astype(str).unique()))}. Dates are ET slate dates converted from UTC game starts.\n")
md.append('| ET date | n | hit | avg ask | avg div | ROI post | source mix |\n|---|---:|---:|---:|---:|---:|---|\n')
for r in fe['date_table']:
    md.append(f"| {r['et_date']} | {int(r['n'])} | {fm(r['hit'])} | {fm(r['ask'])} | {fm(r['div'],4)} | {pct(r['roi_post'])} | {r['game_src']} |\n")
md.append('\n## Primary ROI results\n')
md.append('Bootstrap: 600 resamples; `p_used` = max(ET-date cluster one-sided p_ROI<=0, game-cluster one-sided p_ROI<=0); q_BH/Holm across all 73 tested cells (ROI + calibration + features).\n')
md.append('| cell | n | dates | games | hit | avg ask | div mean | ROI pre | ROI post | CI game | CI date | p_used | q_BH | Holm | placebo p_perm |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|\n')
for c in fe['primary_cells']:
    if c['n']<2: continue
    md.append(cell_row(c, fe['primary_placebo'].get(c['cell_id']))+'\n')
md.append('\nPrimary positive-divergence cell **DIV_GT_0_PRIMARY** fails every edge threshold: ROI pre-fee **-8.18%**, post-fee **-9.84%**, game-cluster 95% CI **[-22.80%, +1.95%]**, date-cluster 95% CI **[-22.49%, +4.24%]**, ticket-cluster CI **[-19.77%, -1.34%]**, p_used **0.937**, BH q and Holm **1.000**, price-matched placebo p_perm **0.998** (real -9.84% vs placebo mean -2.48%). Opposite-direction cell DIV_LE_0 was also negative post-fee (-0.65%, p_used 0.592), so neither side shows executable edge. The only nominal p<0.05 cell before corrected multiplicity was POS_SPORT_nfl (n=6, 2 dates, 2 games), which after the full 73-cell ledger has q=0.121 / Holm=0.121 and fails the 15-date gate.\n')
md.append('\n### Placebo and exact sensitivity\n')
md.append('| cell | real ROI post | placebo mean ROI | placebo p_perm |\n|---|---:|---:|---:|\n')
for k,v in fe['primary_placebo'].items():
    md.append(f"| {k} | {pct(v['real_roi_post'])} | {pct(v['placebo_mean_roi'])} | {fm(v['p_perm'],3)} |\n")
md.append('\nPlacebo shuffles `fair_sel` within ET-date x market-type x source blocks (600 permutations), preserving asks, fees and outcomes. Primary real cell is worse than placebo; no positive-edge signal.\n')
md.append('\n## Calibration vs Kalshi mid and B1_market_close\n')
md.append(f"- B1 close matched **{extra['b1_close_matched']}/{extra['b1_close_total']}** legs (419/419 game; 35/43 props; 8 props missing because closing sharp line moved off the Kalshi threshold).\n")
md.append('\n| sample | metric | fair | mid | ask | B1 close | fair - mid (CI game) | p_used | fair - B1 (CI game) | p_used |\n|---|---|---:|---:|---:|---:|---|---:|---|---:|\n')
for nm in ['ALL','DIV_GT_0','B1_AVAIL']:
    for kind in ['brier','logloss']:
        a=cal.get(f'{nm}_{kind}_fair_minus_mid'); b=cal.get(f'{nm}_{kind}_fair_minus_b1') if nm=='B1_AVAIL' else None
        if a is None: continue
        row=f"| {nm} | {kind} | {fm(a['loss_fair'],5)} | {fm(a['loss_mid'],5)} | {fm(a['loss_ask'],5)} | {fm(a.get('loss_b1'),5) if a.get('loss_b1') is not None else 'NA'} | {fm(a['mean_delta'],5)} [{fm(a['ci_game'][0],5)}, {fm(a['ci_game'][1],5)}] | {fm(a['p_used'],4)} | "
        if b: row+=f"{fm(b['mean_delta'],5)} [{fm(b['ci_game'][0],5)}, {fm(b['ci_game'][1],5)}] | {fm(b['p_used'],4)} |"
        else: row+='NA | NA |'
        md.append(row+'\n')
md.append('\nBook fair is worse than Kalshi mid on Brier and log-loss in the full sample (fair-mid Brier +0.00244, p_used 0.050; logloss +0.00719, p_used 0.035) and is not better than B1 close (full available Brier fair-B1 +0.00127, p_used 0.174; logloss +0.00284, p_used 0.281). On the primary positive-divergence subset, fair is also worse than mid numerically. The calibration gate fails.\n')
md.append('\n## Multiplicity\n')
m=fe['multiplicity']
md.append(f"- Global ledger: **{m['total_ledger_cells']}** cells = {m['roi_cells']} ROI + {m['calibration_cells']} calibration + {m['feature_cells']} feature cells. BH/Holm significant cells: **{m['bh_holm_significant']}**. No ROI cell has q_BH<=0.05 or Holm<=0.05 after full correction (minimum q_BH=0.121 for POS_SPORT_nfl n=6; most ROI q_BH=1.0).\n")
md.append('\n## Mandatory feature discovery (PBP + DuckDB)\n')
md.append('11 invented candidates (8 NFL PBP features tested on spread and total = 16 cells; 3 NBA prop-market microstructure features from read-only odds_hist.db = 3 cells; 19 feature cells total, all included in global BH/Holm). Verified source columns are recorded per row. NFL features use strict expanding-date WF OOS within 2026-27 (feature_mart PBP only has 2026; no future games/features); NBA features use expanding-season WF (train 2023-24 -> test 2024-25; train 2023-25 -> test 2025-26; zero event overlap).\n')
md.append('| cell | source columns / description | metric | n | dates | games | loss base -> model | delta | CI game | p_used | q_BH | Holm |\n|---|---|---|---:|---:|---:|---|---:|---|---:|---:|---:|\n')
for r in feat:
    metric='brier' if 'brier_mean_delta' in r else 'logloss'
    base_loss=r.get(f'loss_base_{metric}'); model_loss=r.get(f'loss_model_{metric}'); delta=r.get(f'{metric}_mean_delta'); ci=r.get(f'{metric}_ci_game'); pv=r.get(f'{metric}_p_used')
    mm=lmap.get(r['cell_id'],{})
    md.append(f"| {r['feature_name']} / {r['market']} | {r['description']} | {metric} | {r['n']} | {r['n_dates']} | {r['n_games']} | {fm(base_loss,5)} -> {fm(model_loss,5)} | {fm(delta,6)} | [{fm(ci[0],5) if ci else 'NA'}, {fm(ci[1],5) if ci else 'NA'}] | {fm(pv,4)} | {fm(mm.get('q_bh'),3)} | {fm(mm.get('p_holm'),3)} |\n")
md.append('\nNo invented feature significantly improves OOS loss after BH/Holm; the only p<0.05 raw feature cell (NBA prop steam aligned, p=0.0137) is in the wrong direction (loss delta +8.9e-05, worse) and not significant after correction. See JSON for all Brier/log-loss p-values, CIs, source columns and descriptions.\n')
md.append('\n## Design B folds and F3 secondary check\n')
md.append('| fold / cell | n | dates | hit | avg ask | div mean | ROI pre | ROI post |\n|---|---:|---:|---:|---:|---:|---:|---:|\n')
for k,v in folds.items():
    md.append(f"| {k} | {v['n']} | {v['n_dates']} | {fm(v['hit'])} | {fm(v['avg_ask'])} | {fm(v['div_mean'],4)} | {pct(v['roi_pre'])} | {pct(v['roi_post'])} |\n")
md.append('\nFold directions are inconsistent (fold1 positive, folds 2 and 3 negative for both all and div>0); the consistency gate fails. F3 coverage audit (CoS-064 G2): quote_time_log 652 snapshot files, '+f"{F3['all_pregame']['pregame_rows']:,} pregame rows / {F3['all_pregame']['pregame_tickers']:,} tickers / {F3['all_pregame']['et_dates']} ET dates / {F3['all_pregame']['games']:,} games; settled overlap {F3['settled_overlap']['tickers']:,} tickers / {F3['settled_overlap']['et_dates']} ET dates; coverage gate pass = **{F3['coverage_gate_pass_15plus_dates_23k_tickers']}**. However, the real-leg divergence sample inside Design B test windows spans only 8 ET dates (<15) and quote_time_log contains no real-leg entry fills/book fair, so the F3 secondary execution check for this hypothesis is INCONCLUSIVE/limited; it cannot rescue an EDGE verdict.\n")
md.append('\n## Gate checks\n')
md.append('| gate requirement | result |\n|---|---|\n')
for k,v in gate.items():
    md.append(f"| {k} | {'PASS' if v else 'FAIL'} |\n")
md.append('\nINCONCLUSIVE (joined legs <50) does not apply: 462 joined pregame legs >=50. Verdict: **NO EDGE**.\n')
md.append('\n## Why no edge and limitations\n')
for x in report['limitations']:
    md.append(f"- {x}\n")
md.append('\nThe book-fair cheap signal is not merely absent after fees; it is negatively related to realized hit rate in this sample, while Kalshi quotes/mid out-calibrate book consensus. The strongest counterargument — market already prices it — is confirmed.\n')
md.append('\n## Next branches (2)\n')
for i,x in enumerate(report['next_branches'],1):
    md.append(f"{i}. {x}\n")
md.append('\n## Artifacts\n')
md.append('- Report: `research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.md`\n- Metrics: `research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.json`\n- Script: `research/freebuff_runs/fbq988_env_kalshi_vs_book_divergence_at_entry_real_legs.py`\n- Supporting work: `research/freebuff_runs/fbq988_work/` (all derived parquets, joins, bootstrap, feature discovery, ledger; no `_preds.csv` because verdict is not EDGE/DEPLOYABLE FIX).\n')
import re
text='\n'.join(md)
while True:
    t2=re.sub(r'(\|[^\n]*)\n\s*\n(?=\|)', r'\1\n', text)
    if t2==text: break
    text=t2
open(OUT+'.md','w').write(text)
print('wrote',OUT+'.md and .json')
print('gate',gate)
print('verdict',verdict)
