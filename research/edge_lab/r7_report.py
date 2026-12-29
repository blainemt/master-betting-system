"""Render frozen R7 reports without changing shared/live files."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
RUN=HERE.parent/'loop_runs/edge_r7_2026-10-30'
def fmt(v):return 'unavailable' if v is None else f'{v:+.7f}'
def interval(e):return '['+', '.join(fmt(v) for v in e['ci'])+']'
def main():
 d=json.loads((HERE/'results_r7.json').read_text())
 lines=['# Edge R7 results — 2026-10-30','',
 '**SURVIVOR_NOT_GO. No live promotion.** Six new same-stat, other-player market-menu models; 24 endpoints in one BH family. R7-05 NHL points has a median-price ROI discovery, but fails sample-size and incremental forecast gates. Its 66 selected contracts all overlap the exposed R5-03 selections: this is not independent confirmation.','',
 'Preregistration commit `4c5d006` preceded every R7 feature, fit and outcome comparison. Training uses season-start 2023/2024 only; testing uses completed 2025 only. No October 2026 outcomes. This previously exposed history is chronological OOS, not a blind holdout.','',
 'Each book contributes other offered players at exactly its target quote timestamp, same event and same stat. Candidate features are log sum(line+.5), strike-weight HHI and log menu count, excluding the target source name. Require four other names/book and two eligible books. No other-player outcome, team/lineup assignment or injury label enters eligibility. The incomplete sportsbook menu is not a team total or an expected-production estimate.','',
 'Target modal strikes are fixed before outcomes. Certified regular games, unambiguous played joins, half-integer strikes, actual latest-safe quotes at least five minutes prestart. Each side uses the lower observed median real book price, vig retained. Base calibrates the target no-vig/strike; candidate adds three menu features, fixed ridge20. Both fit identical earlier-season cohorts. One frozen highest-EV policy, EV>=3%, absolute probability gap>=3pp.','',
 'Inference uses 9,999 whole-game PCG64 resamples per endpoint, fixed preregistered seeds, ratios of game sums/counts, centered one-sided tests and marginal 95% percentile CIs. Exactly one BH q=.10 across 24 endpoints, including p=1 empty/underpowered cells. Fixed-fit intervals omit parameter uncertainty.','',
 '| ID | Target | Train n/games | OOS n/games | Bets/games | W–L | Median ROI [95% CI] | C p/q |',
 '|---|---|---|---|---|---|---|---|']
 for h in d['hypotheses']:
  c=h['endpoints']['C'];s=h.get('bet_summary',{})
  lines.append(f"| {h['id']} | {h['sport']} {h['target']} | {h['train_n']}/{h['train_games']} | {h['eligible_test_n']}/{h['eligible_test_games']} | {c['n']}/{c['games']} | {s.get('wins',0)}–{s.get('losses',0)} | {fmt(c['effect'])} {interval(c)} | {c['p']:.4f}/{c['q']:.4f} |")
 lines+=['','A=LL(raw median paired no-vig)−LL(candidate); B=LL(calibration)−LL(candidate); C=median-price ROI; D=Brier(calibration)−Brier(candidate). Positive is better.','',
 '| ID | Endpoint | n/games | Effect | 95% game CI | p | BH q | Status |','|---|---|---|---|---|---|---|---|']
 for h in d['hypotheses']:
  for k,e in h['endpoints'].items():
   lines.append(f"| {h['id']} | {k} | {e['n']}/{e['games']} | {fmt(e['effect'])} | {interval(e)} | {e['p']:.4f} | {e['q']:.4f} | {e['reason']} |")
 lines+=['','R7-05 returns **+20.55% [4.24%,35.07%], p=.0024, q=.0516**, 52–14, all Unders. Raw-book LL also survives (A q=.0516). However, incremental LL is −0.0002101 [−0.0004781,+0.0000123] and incremental Brier −0.0001017 [−0.0002319,+0.0000045], both q=1. The entire NHL points test cohort has only 92 games. **GO is false:** 66<200 selected bets, 47<100 selected games, and calibration gains fail. No paired current-live archived forecasts or independent later closes establish live superiority/CLV.','',
 'Every R7-05 selected event/player/strike is among R5-03’s 67 historical bets (66/66 overlap). This descriptive overlap is not an additional significance test. The new menu features do not improve the calibration comparator, so the profitable historical subset supplies no incremental model validation. Do not tune this menu, cutoff or exposed season until significant. The frozen R5 paper replication is unchanged.','',
 'R7-01 and R7-06 have one selected game each; their degenerate single-game percentile intervals cannot establish profitability. R7-02/04 make zero bets, not a measured zero ROI. R7-03 loses on ten bets/nine games. All six fits succeeded; all 18 proper-score comparisons and the 47-game NHL ROI are estimable, with no failed optimizer rescues. NBA threes A is nominally positive but BH q=.1896 and incremental calibration scores lose.','',
 '| ID | Training dates | Test dates | Exclusions |','|---|---|---|---|']
 for h in d['hypotheses']:
  lines.append(f"| {h['id']} | {h.get('train_dates')} | {h.get('test_dates')} | {json.dumps(h['exclusions'],sort_keys=True)} |")
 lines+=['','Exclusion counters distinguish contract exclusions from `book_menu_fewer_than_four_others` (book-level), and are not additive independent cohorts. Source-join/DNP/ambiguous/push coverage is retained by sport/market in JSON. Target half strikes have no pushes; missing other-player outcomes never exclude their source quotes. Source DB, outcome/regular metadata, model coefficients/scaling, artifact hashes and every endpoint are saved in results_r7.json. Compressed receipts include eligible train and test menus; predictions retain every OOS row and actual price/book/time on both sides.','',
 '| ID | Forecast | Log loss | Brier |','|---|---|---|---|']
 for h in d['hypotheses']:
  for label,s in h.get('scores',{}).items():lines.append(f"| {h['id']} | {label} | {s['logloss']:.7f} | {s['brier']:.7f} |")
 lines+=['','R5-03 paper operations: the unchanged grader was run repeatedly with cached data only; ledger entries=0, settled selected bets=0, new grades=0, status WAITING_FUTURE_CAPTURES. Ledger hash unchanged; frozen model/protocol match dae5989 and grader matches ae3decc. No review is due (requires 200 bets/100 games); no paper GO, capture, retrospective backfill or retuning. Audit: paper_grade_audit.json.','',
 'Other paper angles: news_lag has no selections/verified model-consumption evidence; outside_models explicitly NO-GO with zero forward captures. The previously reported numeric gap-scan GO lacks adjusted-payout/sharp-close integrity receipts. No existing angle receives a newly certified GO. No interim paper inference was run.','',
 'Validation: r7_validate.py independently checks complete same-time source menus without outcome conditioning, prices, training means/scales/objectives, held-out forecasts, outcomes, selection/returns, all 24 effects/CIs/p-values and BH. See validation.json. Full pytest including frozen-paper checks: **1,560 passed, 1 skipped, 58 subtests passed** in 100.88s.','',
 'An initial run finished calculations but failed JSON serialization of a NumPy boolean. Only artifact serialization/compression was repaired; the identical registered settings/seeds were rerun. No experimental result was used to alter a model. The experiment uses experiment.log; run.log belongs to the session launcher and is excluded from the research commit.','',
 'No live probability/ranking/flag, frozen list, real-bet file, routine, service or DB row was changed. No network or Odds API calls, so zero spend and no paid-call balance check was needed. Source DB opened mode=ro. Limitations: incomplete/source-selected menus, previously exposed seasons, cross-book asynchrony despite exact within-book menus, uncertified outcome retrieval vintage and fixed-fit bootstrap. Local commits only; never pushed.','',
 'Reproduce: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r7_run.py`, then `python3 research/edge_lab/r7_validate.py` and `python3 research/edge_lab/r7_report.py`. No alternative settings authorized.']
 (HERE/'RESULTS_R7.md').write_text('\n'.join(lines)+'\n')
 survivor=['# R7-05 statistical survivor — GO rule NOT met','',
 '**SURVIVOR_NOT_GO. No live change.** NHL points median-price ROI is +20.55% [4.24%,35.07%], p=.0024, BH q=.0516 across all 24 R7 endpoints; 66 bets/47 games, 52 wins/14 losses, all Unders. Raw-book LL also survives at q=.0516.','',
 '**Fails GO:** fewer than 200 bets and 100 games; incremental LL versus calibration −0.0002101 [−0.0004781,+0.0000123], Brier −0.0001017 [−0.0002319,+0.0000045], both q=1. All 66 selected contracts overlap R5-03’s exposed historical selections. This is not independent replication or an incremental forecasting win.','',
 'Exact frozen policy/model: HYPOTHESES_R7.md (`4c5d006`), R7-05. Same-book/same-time other-player points-menu log weight sum, HHI, log count; ridge20 market-logit offset plus strike. Train 2023/2024 only, completed 2025 OOS. Actual lower observed median offered price; EV>=3%, probability gap>=3pp. 9,999 whole-game draws, seed20261533. No retuning.','',
 'No paired timestamp-safe current-live comparison or independent later-close evidence. No live promotion, paper GO or modification to frozen R5-03 replication. See RESULTS_R7.md and results_r7.json.']
 (HERE/'R7_SURVIVOR.md').write_text('\n'.join(survivor)+'\n')
 neg=['\n\n## 2026-10-30 — Edge R7: same-stat other-player market menus — SURVIVOR_NOT_GO\n',
 'Frozen preregistration 4c5d006 before R7 features/fits/tests; six new market hypotheses, 24 endpoints, one BH q=.10. Earlier seasons2023/2024 fit, completed2025 test, actual lower observed median sportsbook prices, 9,999 whole-game draws/fixed seeds. Menu features are other offered player strike sum/HHI/count at exact same book/time; no other-player grade, injury or lineup labels. Exposed history, not blind confirmation.\n']
 for h in d['hypotheses']:
  neg.append(f"\n### {h['id']} — {h['sport']} {h['target']} — NO GO\n")
  for k,e in h['endpoints'].items():neg.append(f"{k}: n={e['n']}, games={e['games']}, effect={e['effect']}, 95% CI={e['ci']}, p={e['p']}, BH q={e['q']}; {e['reason']}.\n")
  neg.append('No incremental/calibration and sample-size GO. Empty/underpowered betting evidence is not a measured zero edge.\n')
 neg+=['\nR7-05 C is a statistical survivor (66/47, +20.55%, q=.0516), but selected N/games fail200/100 and incremental LL/Brier are negative. All66 bets overlap exposed R5-03 selections; not independent replication. Raw-book A also q=.0516. No live superiority or measured CLV. No promotion/retuning.\n',
 'R5 paper grader unchanged: empty ledger0, new grades0, settled0; repeat grade idempotent, no paper GO/review. No paid/network calls. Full results, coefficients, source hashes, source/price/inference audit: research/edge_lab/RESULTS_R7.md, R7_SURVIVOR.md, results_r7.json; research/loop_runs/edge_r7_2026-10-30/validation.json. Full pytest1560 passed,1 skipped,58 subtests. No live/list/real-bet/routine changes.\n']
 (RUN/'negative_append.md').write_text('\n'.join(neg))
if __name__=='__main__':main()
