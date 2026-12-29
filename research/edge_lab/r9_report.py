"""Render frozen R9 results without touching shared operational outputs."""
from pathlib import Path
import json
HERE=Path(__file__).resolve().parent
RUN=HERE.parent/'loop_runs/edge_r9_2026-10-31'
def fmt(v):return 'NA' if v is None else f'{v:+.7f}'
def ci(e):return '['+', '.join(fmt(v) for v in e['ci'])+']'
def main():
 d=json.loads((HERE/'results_r9.json').read_text())
 lines=['# Edge R9 results — 2026-10-31','',f"**ROI FDR survivors: {d['survivors'] or 'none'}. GO: {d['go'] or 'none'}. No live promotion.**",'',
 'Six preregistered cross-stat other-player menu models, conditional on the full R7 same-stat menu feature set. Preregistration committed as `16bf016` before feature construction or testing. Each menu excludes the target player; no other-player outcome controls eligibility. This tests cross-stat depth information, rather than repeating own-player cross-stat ratios or same-stat menu effects. All six share one mechanism.', '',
 'Fit once on season-start 2023/2024; completed season-start 2025 OOS only, July boundary. Previously exposed history is chronological OOS, not blind confirmation. The comparator includes strike plus same-stat menu log sum/HHI/log count on exactly the candidate cohort. Candidate adds cross-stat log-sum ratio/HHI difference/log-count ratio. Fixed ridge20, train-only scaling, no tuning or post-outcome variants.', '',
 'Safe original modal target strikes, half-integer lines, certified regular games, conservative played joins, at least two qualified actual books. Both menus require four other names at each exact book/event/target snapshot. Actual lower observed median offered prices independently per side; paired multiplicative no-vig median benchmark. Choose highest candidate EV side, tie Over; EV>=3%, probability gap>=3pp. Missing identity/outcome/menu inputs abstain. No synthetic -110 or best-book prices.', '',
 'Exactly 24 endpoints, one BH q=.10 family. 9,999 whole-game PCG64 draws per endpoint, retaining all within-game rows; ratio sampled sums/counts, centered one-sided p, marginal95% percentile CI, preregistered seeds. Fewer than30 games/empty/constant endpoints receive p=1. Fixed-fit intervals omit training uncertainty.', '',
 '| ID | Target ← auxiliary | Train n/g | OOS n/g | Bets/g | W–L | Median ROI [95% CI] | C p/q | GO |','|---|---|---|---|---|---|---|---|---|']
 for h in d['hypotheses']:
  c=h['endpoints']['C'];s=h.get('bet_summary',{})
  lines.append(f"| {h['id']} | {h['sport']} {h['target']} ← {h['auxiliary']} | {h['train_n']}/{h['train_games']} | {h['eligible_test_n']}/{h['eligible_test_games']} | {c['n']}/{c['games']} | {s.get('wins',0)}–{s.get('losses',0)} | {fmt(c['effect'])} {ci(c)} | {c['p']:.4f}/{c['q']:.4f} | {h['go']} |")
 lines+=['','A=LL(raw median no-vig)−LL(candidate); B=LL(same-stat-menu base)−LL(candidate); C=selected net ROI; D=Brier(base)−Brier(candidate). Positive means improvement.','','| ID | Endpoint | N/games | Effect | 95% CI | p | BH q | State |','|---|---|---|---|---|---|---|---|']
 for h in d['hypotheses']:
  for k,e in h['endpoints'].items():lines.append(f"| {h['id']} | {k} | {e['n']}/{e['games']} | {fmt(e['effect'])} | {ci(e)} | {e['p']:.4f} | {e['q']:.4f} | {e['reason']} |")
 lines+=['','GO requires >=200 selected bets and >=100 selected games plus all A/B/C/D q<=.10 and lower95% CIs>0. Promotion additionally needs paired archived timestamp-safe current-live forecasts with positive LL/Brier lower CIs, More/Less calibration checks and selector noninferiority. Those live receipts are unavailable here. A fitted same-stat-menu baseline is not the live incumbent. No measured entry-to-close CLV exists from this single near-close historical proxy.', '',
 '| ID | Train dates | OOS dates | Exclusions |','|---|---|---|---|']
 for h in d['hypotheses']:lines.append(f"| {h['id']} | {h.get('train_dates')} | {h.get('test_dates')} | {json.dumps(h['exclusions'],sort_keys=True)} |")
 lines+=['','| ID | Forecast | Log loss | Brier |','|---|---|---|---|']
 for h in d['hypotheses']:
  for k,s in h.get('scores',{}).items():lines.append(f"| {h['id']} | {k} | {s['logloss']:.8f} | {s['brier']:.8f} |")
 lines+=['', 'Frozen R5/R7/R8 NHL Under family: historical R7/R8 have66 bets/47 games; R5 has67/47. These overlapping historical bets are not new evidence. The unmodified prospective R5 grader returns WAITING_FUTURE_CAPTURES: ledger0, settled0, selected bets0, games0, new grades0, profit0 units, ROI undefined, GO=false. Oct30 completed games cannot enlarge an empty immutable pregame ledger. No capture/backfill/refit or interim inferential review occurred. First formal paper review requires200 settled selected bets/100 games. Operations currently require an explicit future pregame capture; no scheduler is installed.', '',
 'R9-05 includes all66 historical R7/R8 NHL points selections among74 selected bets (overlap.json). This is exposed overlap, not forward confirmation. NBA points has488 selected bets/201games, clearing size gates but ROI−7.54%; NHL points incremental LL loses with its entire CI below zero. NHL SOG positive marginal ROI CI on52bets/23games remains underpowered (p=q=1); it is not a survivor.', '',
 'Paper context: news_lag lacks verified model-consumption/qualifying frozen bets; outside_models has no integrity-qualified forward GO. Early-spread observations lack actual offered side prices and independently frozen closes. Existing numeric gap GO lacks verified payout/sharp-close receipts. Matchup FINAL_REPORT promotes nothing; gap register highlights capture/incumbent provenance, test regressions and polluted reliability artifacts. R9 certifies no other paper GO.', '',
 'Source coverage/exclusions, hashes, coefficients and scaling are in results_r9.json. Local menu_receipts.jsonl.gz contains every eligible row and full qualified menus; predictions.jsonl.gz contains all OOS forecasts, chosen prices/books/times and profits. Source completeness, menu exclusions/features, actual payouts, objectives, forecasts, policy, all24 bootstrap endpoints and global BH are checked by r9_validate.py. Outcome caches are outcomes only; retrieval vintage remains uncertified. Incomplete book-selected menus and historical reuse limit interpretation.', '',
 'Zero network/Odds API calls/spend; no paid-call balance check required. Shared databases opened read-only; no frozen lists, real bets, placement code, scheduled outputs or live model flags changed. All R9 flags remain OFF. Reproduce: OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r9_run.py; then r9_validate.py and r9_report.py. Validation and full pytest results are in the run STATUS.md.']
 (HERE/'RESULTS_R9.md').write_text('\n'.join(lines)+'\n')
 if d['survivors']:
  out=['# R9 median-price statistical survivor — NOT_GO','', 'No promotion. Live-incumbent evidence is unavailable.']
  for h in d['hypotheses']:
   if h['roi_bh_discovery']:
    c=h['endpoints']['C'];out += ['',f"{h['id']}: {c['n']} bets/{c['games']} games; ROI {fmt(c['effect'])} {ci(c)}, p={c['p']}, BH q={c['q']}. GO={h['go']}."]
    out += [f"{k}: effect {fmt(e['effect'])}, CI {ci(e)}, q={e['q']}" for k,e in h['endpoints'].items()]
  out+=['','GO requires200 bets/100 games and positive lower CIs/FDR for all four endpoints. Historical overlap with R5/R7/R8 is exposed evidence, not prospective replication. See RESULTS_R9.md and overlap.json.']
  (HERE/'R9_SURVIVOR.md').write_text('\n'.join(out)+'\n')
if __name__=='__main__': main()
