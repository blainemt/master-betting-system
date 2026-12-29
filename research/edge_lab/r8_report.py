"""Render R8 frozen artifacts; never mutates shared negative ledger or live files."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
RUN=HERE.parent/'loop_runs/edge_r8_2026-10-30'
def fmt(v):return 'unavailable' if v is None else f'{v:+.7f}'
def ci(e):return '['+', '.join(fmt(v) for v in e['ci'])+']'
def main():
 d=json.loads((HERE/'results_r8.json').read_text())
 status='SURVIVOR_NOT_GO' if d['survivors'] else 'NO_SURVIVORS'
 lines=['# Edge R8 results — 2026-10-30','',f'**{status}. No live promotion.** Six market-specific margin/grid models; 24 endpoints in one BH family. NHL points ROI survives, but its 66 bets/47 games fail size gates and its incremental LL/Brier both lose. All 66 selections overlap R5/R7; no independent confirmation.','',
 'Preregistration `6d0b603` was committed before R8 features, fits and scoring. Train season-start 2023/2024 only; test completed season-start 2025 only, no October 2026 labels. History is exposed: chronological OOS, not a blind holdout.','',
 'Candidate adds two quote-only features to the earlier-season market/strike calibration: inverse-overround-weighted direction relative to equal-weight paired no-vig, and signed imbalance in prices divisible by ten American points. All original valid target books remain in the median benchmark/payout. No book identity selection, agreement gate, movement, schedule/news proxy, cross-stat ratio or other-player menu. Six markets share one mechanism; they are not six independent innovations.','',
 'Original modal strikes selected before outcomes, >=2 valid sportsbook quotes, latest-safe >=5 minutes prestart, half-integer strikes, certified regular games and unambiguous played joins. Missing/DNP/nonregular abstain. Real payout is the lower observed median decimal independently per side, with actual book/time saved. Base and candidate use identical cohorts and fixed ridge20. Entry chooses highest candidate EV (tie Over), EV>=3% and absolute probability gap>=3pp; no side restriction.','',
 'Inference: 9,999 whole-game PCG64 bootstrap draws/endpoint, sorted game clusters, ratios of resampled sums/counts, fixed preregistered seeds, centered one-sided p and marginal 95% percentile CI. ONE BH q=.10 over all24 endpoints, including underpowered p=1. Fixed-fit bootstrap omits fit uncertainty.','',
 '| ID | Target | Train n/g | OOS n/g | Bets/g | W–L | Median ROI [95% CI] | C p/q |',
 '|---|---|---|---|---|---|---|---|']
 for h in d['hypotheses']:
  e=h['endpoints']['C'];s=h.get('bet_summary',{})
  lines.append(f"| {h['id']} | {h['sport']} {h['target']} | {h['train_n']}/{h['train_games']} | {h['eligible_test_n']}/{h['eligible_test_games']} | {e['n']}/{e['games']} | {s.get('wins',0)}–{s.get('losses',0)} | {fmt(e['effect'])} {ci(e)} | {e['p']:.4f}/{e['q']:.4f} |")
 lines+=['','A=LL(raw paired median no-vig)−LL(candidate); B=LL(calibration)−LL(candidate); C=median-price net ROI; D=Brier(calibration)−Brier(candidate). Positive is better.','',
 '| ID | Endpoint | n/games | Effect | 95% CI | p | BH q | State |','|---|---|---|---|---|---|---|---|']
 for h in d['hypotheses']:
  for k,e in h['endpoints'].items():lines.append(f"| {h['id']} | {k} | {e['n']}/{e['games']} | {fmt(e['effect'])} | {ci(e)} | {e['p']:.4f} | {e['q']:.4f} | {e['reason']} |")
 lines+=['',
 'R8-05 points: 52–14, all Unders; ROI +20.55% [4.17%,35.18%], p=.0018, BH q=.0432. Raw-book LL also passes (A q=.0924). Incremental LL is −0.0001802 [−0.0006271,+0.0002690], Brier −0.0000870 [−0.0003043,+0.0001320], both q=1. GO=false: 66<200 bets, 47<100 games and neither incremental gain clears zero. The entire NHL test cohort has just92 games. See R8_SURVIVOR.md.','',
 'The 66 selected NHL points contracts exactly equal R7-05 selections and are all within the67 historical R5-03 selections (overlap.json). New quote features do not establish incremental information beyond calibration. Repeated selection of this exposed Under cohort is not evidence to promote or retune. This round does not enlarge either frozen historical ledger. The only authorized forward R5 ledger remains empty.','',
 'NBA threes raw-book LL has nominal positive CI but BH q=.128, and neither incremental score CI excludes zero. NBA points incremental loss/Brier worsen. Other incremental comparisons cross zero. Every other ROI endpoint is <30games and receives p=q=1; NHL SOG +31.09% on30bets/25games is not qualified inference and its CI spans losses. All six fits succeeded; no optimizer rescue or post-outcome setting change. No policy reaches200 selected bets/100games, despite broad NBA forecast cohorts.','',
 '| ID | Train dates | Test dates | Exclusions |','|---|---|---|---|']
 for h in d['hypotheses']:lines.append(f"| {h['id']} | {h.get('train_dates')} | {h.get('test_dates')} | {json.dumps(h['exclusions'],sort_keys=True)} |")
 lines+=['','Source join/DNP/ambiguous/missing coverage and original metadata hashes are saved in results_r8.json. Half-strike entry excludes pushes before outcomes. quote_receipts.jsonl.gz retains every eligible train/test row and complete original quote set; predictions.jsonl.gz retains every OOS forecast, selected side/profit and both real prices/books/times. Coefficients, train scaling and objective values are in JSON.','',
 '| ID | Forecast | Log loss | Brier |','|---|---|---|---|']
 for h in d['hypotheses']:
  for label,s in h.get('scores',{}).items():lines.append(f"| {h['id']} | {label} | {s['logloss']:.7f} | {s['brier']:.7f} |")
 lines+=['',
 'R5-03 paper: unmodified idempotent grader ran against cached data repeatedly; ledger0, settled0, new grades0, WAITING_FUTURE_CAPTURES, GO=false. Ledger hash unchanged. Frozen model/protocol match dae5989; operations/grader match ae3decc. No capture, backfill, refit or interim significance. First review requires200 selected settled bets/100games. Audit: paper_grade_audit.json.','',
 'Paper-angle context: news_lag describes availability/move latency but lacks qualifying frozen selections and verified model consumption. outside_models has no integrity-qualified forward GO. Prior gap numeric GO lacks verified adjusted payouts/sharp-close receipts; early-SOG and other paper angles remain below full gates. No new paper GO is certified.','',
 'Scope choices: rest/B2B/travel, generic goalie/injury timing and pre-capture movement are prior art. The served-pick/high-confidence audits already expose small October samples; NFL/college football do not supply the completed earlier-season paired current-live/median-price cohorts required here. No retrospective reconstructed live forecast or today-fetched news is substituted. R8 does not claim to solve the cross-sport high-confidence objective. A separate new feature with sufficient immutable history would require another preregistration.','',
 'No archived timestamp-safe current-live pairs establish superiority on this cohort. Calibration is a nuisance comparator, never the live incumbent. Single near-close historical snapshots cannot establish entry-to-later-close CLV. Source-selected quote coverage, book asynchrony, uncertified outcome retrieval vintage and reused history limit interpretation. No live/list/real-bet/routine/process/database changes; zero network/Odds API calls/spend, so no paid-call balance check was needed. Local commits only, never push.','',
 'Reproduce offline: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r8_run.py`; `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r8_validate.py`; `python3 research/edge_lab/r8_report.py`. The independent validator checks source completeness, actual payouts, fit objectives/scaling, forecasts, exact policy, all24 bootstrap results, BH and source fingerprints. Validation/test counts are recorded in STATUS.md and validation.json/pytest.log.']
 (HERE/'RESULTS_R8.md').write_text('\n'.join(lines)+'\n')
 for h in d['hypotheses']:
  if h['roi_bh_discovery']:
   e=h['endpoints']['C'];b=h['endpoints']['B'];f=h['endpoints']['D']
   (HERE/'R8_SURVIVOR.md').write_text(f"# R8 statistical survivor — GO NOT met\n\n**SURVIVOR_NOT_GO. No promotion.** {h['id']} NHL points: {e['n']}bets/{e['games']}games, median ROI {fmt(e['effect'])} {ci(e)}, p={e['p']}, BH q={e['q']}. 52–14, all Unders.\n\nGO=false: fewer than200 bets/100games, incremental LL {fmt(b['effect'])} {ci(b)}, incremental Brier {fmt(f['effect'])} {ci(f)}; both q=1. No timestamp-safe current-live win. All66 selected contracts overlap exposed R7 and R5; this is not independent confirmation.\n\nFrozen protocol6d0b603: margin-conditioned price/grid residual, train2023/2024, completed2025 test, actual lower observed median prices, EV>=3% and probability gap>=3pp. 9,999 whole-game draws, single24-endpoint BH. No retuning, backfill or live change. Frozen forward R5 ledger0; no paper GO. See RESULTS_R8.md/results_r8.json.\n")
 neg=['\n\n## 2026-10-30 — Edge R8 margin-conditioned price/grid — '+status+'\n',
 'Preregistered6d0b603 before features/fits/scoring. Six markets/24endpoints; train2023/2024, completed2025 OOS; actual lower observed median payouts,9,999whole-game draws/fixed seeds,ONE BH q=.10. No live promotion. Reused historical outcomes are not blind confirmation.\n']
 for h in d['hypotheses']:
  neg.append(f"\n### {h['id']} — {h['sport']} {h['target']} — NO GO\n")
  for k,e in h['endpoints'].items():neg.append(f"{k}: n={e['n']},games={e['games']},effect={e['effect']},95%CI={e['ci']},p={e['p']},BHq={e['q']}; {e['reason']}.\n")
  neg.append('No200bet/100game incremental LL/Brier/calibration GO. Underpowered ROI is unavailable inference, not a measured zero edge.\n')
 neg+=['\nR8-05 ROI is a statistical discovery only:66/47,+20.55%,CI[4.17,35.18]%,q=.0432; incremental LL/Brier negative and q=1. All66 bets overlap R7/R5. No new independent replication or live superiority. No retuning.\n',
 'Frozen R5-03 paper grader idempotent:ledger0,settled0,newgrades0,WAITING_FUTURE_CAPTURES;no paper GO. No network/Odds spend/live/list/real-bet/routine changes. Full coefficients,source hashes,source/price/inference audit: research/edge_lab/RESULTS_R8.md,results_r8.json,R8_SURVIVOR.md and research/loop_runs/edge_r8_2026-10-30/{STATUS.md,validation.json,paper_grade_audit.json,overlap.json,pytest.log}.\n']
 (RUN/'negative_append.md').write_text('\n'.join(neg))
if __name__=='__main__':main()
