"""Render Wave C receipts; append shared negative results once, never rewrite."""
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
RUN=Path(__file__).parent;ROOT=RUN.parents[2]
def read(name):return json.loads((RUN/name).read_text())
def f(v):return 'N/A' if v is None else f'{v:+.9f}'
def pct(v):return 'N/A' if v is None else f'{100*v:.3f}%'
def metric(r,j):
 return 'N/A' if r.get('gain') is None else f"{f(r['gain'][j])} [{', '.join(f(x) for x in r['ci95'][j]) if r['ci95'] else 'not estimable'}]"
def hit(r):return 'N/A' if not r.get('n') else pct(r['hit_before'])+' → '+pct(r['hit_after'])
def ece(r):return 'N/A' if not r.get('n') else pct(r['reliability_before']['ece'])+' → '+pct(r['reliability_after']['ece'])
def select(r):
 s=r['selection']
 return 'N/A' if not s['n_before'] else f"{s['n_before']}→{s['n_after']}; {pct(s['hit_before'])}→{pct(s['hit_after'])}; CI {s['hit_delta_ci95']}"

def main():
 r=read('C_RESULTS.json');a=read('C_ARCHIVE_RESULTS.json');inv=read('C_INVENTORY.json');gap=read('C_OCT29_GAP.json');now=datetime.now(ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%d %H:%M PT')
 primary={k.split('|',1)[1]:v for k,v in r.items() if k.startswith('dabble|')}
 s=['# Wave C — NHL table-stakes implementation and chronological audit', '',f'Completed {now}. **No promotion.** Eight increments implemented in an isolated research runner; seven produce affected primary rows, none passes both required loss CIs. Game total has usable test inputs but no qualifying timely earlier fit. Existing NHL production behavior remains unchanged; no existing list was regenerated.','',
 'The live projection path already includes recent 3/5/10/20 game counts, EWMAs, season means, shrunken counts, TOI, PP TOI, inferred PP1/PP2/rank, opponent shots/goals rates, rest, home/away, travel and season sample size. Adding the same feature names again would not establish that they repair calibration. This wave tests continuous discrepancies versus that estimator, not W34’s failed slices or generic hot/cold retuning.','',
 'Primary comparator: strictly earlier-date chronological Honest replay from F3/F1/G. This is the strongest retained presentation-model diagnostic, **not a provenance-certified replay of the exact raw Model on the user’s current frozen list**. Raw Model, Honest and historical projection C1 are different estimators. No candidate can be promoted from a legacy/surrogate win. Archive and saved Kalshi panels are kept separate.','',
 'Parameters fixed before scores in C_PROTOCOL.md: equal L5/L10 form with five-game shrink to season EB mean; ten-game season priors; no-intercept offset logistic ridge20; separate stat fits/shared More-Less sign; ±5pp cap; min25 earlier rows/five earlier games; PT dates and recorded-grade embargo; 5,000 whole-game paired bootstrap draws, seed103003. Positive gain = incumbent loss minus candidate loss. Conditional intervals do not refit forecasts and are not simultaneous across candidates. No outcome-picked thresholds. Context extension was preregistered after the first six diagnostics were seen and is disclosed as historically exposed.','',
 'A_SUMMARY.md was absent at registration and '+('present at final read; see that separate gate study.' if (RUN/'A_SUMMARY.md').exists() else 'still absent at final read.')+' All points Less0.5 rows are excluded from C fitting/scoring, across all panels. No Mantha-specific gate was duplicated.','',
 '| Increment | Verdict | affected rows/games/dates | Brier gain [95% CI] | log-loss gain [95% CI] | ECE before→after | fixed-cohort hit before→after |', '|---|---|---|---|---|---|---|']
 for k,v in primary.items():s.append(f"| {k} | NOT PROMOTED | {v['n']}/{v['games']}/{len(v['dates'])} | {metric(v,0)} | {metric(v,1)} | {ece(v)} | {hit(v)} |")
 s+=['','All affected primary test dates are Oct28/29; Oct22 supplies earlier fitting history, while Oct21 raw-only descriptive seeds never enter fitting. Exact date-specific gains, absolute losses, coefficients, training/grade cutoffs and predictions are in C_RESULTS.json, C_FITS.json and C_PREDICTIONS.json. Empty cohorts mean not estimable, not zero gain.','',
 '| Increment / stat / side | rows/games/dates | Brier gain [95% CI] | log-loss gain [95% CI] | ECE before→after | hit before→after |','|---|---|---|---|---|---|']
 for k,v in primary.items():
  for cohort,w in v['by_stat_side'].items():s.append(f"| {k} / {cohort.replace('|',' / ')} | {w['n']}/{w['games']}/{len(w['dates'])} | {metric(w,0)} | {metric(w,1)} | {ece(w)} | {hit(w)} |")
 s+=['','More and Less both enter the tests; the same model corrections reverse stat-direction signs. Neither side is silently treated as the only product. Fixed-contract hit rates cannot change when only forecast probabilities change. C_RELIABILITY.md gives every decile before/after on exactly the affected cohort, separately by stat/side and panel.','',
 '| Increment | NHL-only top20 diagnostic: n, hit before→after, paired game hit-delta CI |','|---|---|']
 for k,v in primary.items():s.append(f'| {k} | {select(v)} |')
 s+=['','Selection is top min(20,available) with max4/game and max2/player on this NHL-only saved pool. It is not an exact replay of the all-sport Best20/real slip eligibility, roster, payout or live builder. Fewer than40 total selections reflect the sparse saved pool. These diagnostics cannot certify the standing live selection gate.','',
 '## October 29 overconfident SOG unders','',
 'Fixed existing F1 big-gap threshold raw Model minus explicit same-contract no-vig ≥8pp: 103 contracts/11 games, hit47.573%, raw Model73.622%, chronological Honest67.733%. This broader cohort is not asserted to equal the specific earlier postmortem subset with ~16pp overconfidence.','',
 '| Increment on the same Oct29 gap cohort | Brier gain [95% CI] | log-loss gain [95% CI] |','|---|---|---|']
 for k,v in gap.items():s.append(f'| {k} | {metric(v,0)} | {metric(v,1)} |')
 s+=['','Recent-form/TOI increments do not explain away or repair the failure: their fitted October corrections worsen these gap scores. This is an incremental prediction finding, not a causal attribution of why each player exceeded his line. Final-game TOI was never an input.','',
 '## Prior-season and other graded history','',
 f"Native public cache: {inv['boxes']['games']} games; {inv['boxes']['player_games']} named positive-TOI player-games, {inv['boxes']['pp_observed']} with observed PP TOI; {inv['boxes']['unknown_name']} unmatched-name records and {inv['boxes'].get('ambiguous_name_keys_excluded',0)} normalized name collision excluded. Missing PP never becomes zero. Unambiguous full-name/PID archive links supplement nhl_names. Same-game and future outcomes cannot affect input features.",'',
 f"Projection_v4 archive inventory: SOG {inv['projection_v4']['sog']['n']} / points {inv['projection_v4']['points']['n']} scored actual contracts; each covers377 games/293 dates, Nov2023–Oct2026. Auxiliary paired More/Less panel uses {inv['archive']['n_train']} earlier-season training rows and {inv['archive']['n_test']} test rows/{inv['archive']['games_test']} games/{inv['archive']['dates_test']} dates (season2025 onward); A-reserved rows excluded. More/Less complements remain in the same game cluster. C1 uses historical research projections and previously exposed recipe selection, not the live incumbent.",'',
 '| Archive increment | affected rows/games/dates | Brier gain [95% CI] | log-loss gain [95% CI] | ECE before→after |','|---|---|---|---|---|']
 for k,v in a.items():s.append(f"| {k} | {v['n']}/{v['games']}/{len(v['dates'])} | {metric(v,0)} | {metric(v,1)} | {ece(v)} |")
 s+=['','Archive TOI/PP gains are research leads only: the October incumbent comparison fails, including significantly worse primary TOI scores. Do not cherry-pick the historical comparator. C_ARCHIVE_RESULTS.json includes More/Less per-stat scores and top20 hit CIs. C_RESULTS.json separately includes all saved Kalshi and W29 legacy rows with retained binary forecasts; no invented current-incumbent certificate or pooled effective sample.','',
 'Read-only inventory spans every data/*.db: master has forecasts, pick_log, list_grades/pick_settlement; models/pick_tracking.py writes pick_settlement metadata beside pick_log outcomes; reconciliation in C_SOURCE_AUDIT.json finds no additional settlement binary labels. Its PT-date inventory confirms the final graded date (UTC Oct30 rows include the Oct29 PT slate); all369 Oct20 model-bearing graded rows were captured post-start and are barred from a pregame test. C_INVENTORY.json records counts, per-NHL-stat/side missing forecasts, models/accuracy files, NHL iteration artifacts and final_2026-10-29 postmortem sources. models/accuracy/served_a2 is NBA-focused; it cannot supply absent NHL forecasts. Quote-only and unsupported market rows cannot become Model observations. The frozen F3/F1/G panels integrate saved graded pregame history through Oct29; unavailable/raw-only/current-artifact-overlap sources remain explicit diagnostics.','',
 '## Coverage gaps and measured dead ends','',
 '- Recent form/TOI: implemented and scored above; the baseline already consumes recent statistics. Full served build-time TOI/rate/shape bundles and historical capture-publication times are incomplete, so causal attribution and certified raw-current-Model replay remain unavailable.',
 '- PP unit: prior-PP trend is tested. Explicit historical PP1 versus PP2/linemate assignments at each forecast are not retained as a coherent unit history. Existing v3 PP unit is inferred from prior PP TOI rank, not confirmation. Missing shifts or source “Last Game” labels are not current lineup evidence (W57).',
 '- Linemate changes / teammate injuries: injury and lineup receipts are counted in C_INVENTORY.json but lack a complete historical line-unit/PP-unit membership history matched to forecasts. A generic absence count would repeat prior W31/DEEP proxy failures, not implement linemate effects. DEEP NBA injury proxy already had716 rows/11games, Brier−.002762 [−.006560,+.000696], logloss−.005587 [−.013463,+.001678]. No new fake role allocation is fitted.',
 '- Opponent rates: lagged opponent trend tested; baseline already has SA/GA. Confirmed/projected goalie: prior DEEP had38 confirmations, zero backup fields,34 precapture contracts/one game, only3 supported scoring contracts facing the prior modal starter; zero affected contracts. Current inventory also counts probable/unknown statuses. Fresh current pages cannot recover historical pregame confirmation. Not rerun with realized starter or a guessed backup.',
 f"- Total/spread: implemented receipt parser; {inv['context']['paired_game_line_receipts']} paired non-Kalshi receipts in the inventory. Game-total inputs exist on {primary['game_total']['feature_available_test_n']} test rows but no eligible earlier fit clears25 rows/five games under the grade embargo, so affected n=0 and all CIs unavailable. Spread fails both loss gates and the hit-rate interval. Actual team-total markets absent from line_snapshot; puck line is not an expected margin from which to manufacture implied team total.",
 '- Rest/B2B/travel/home: prior measured variants not retuned. NHL SOG incremental n41,249: rest p=.376312, B2B p=.403798, travel p=.292354, home p=.169415 (all rejected, no new loss-gain estimate). W34 location/TOI/PP intersections qualified0 of1,502. W34 is a different slice test from the continuous discrepancy increments here.',
 '- New-team/trade: prior-season modal-team versus scheduled current-team flag tested; traded players without any earlier appearance for the scheduled team are excluded rather than silently assigned their old team. No postgame roster membership enters the feature. Early-season sample shrink tested separately.',
 '- Other NHL props: live models/registry + v2 daily path has independent SOG/points models; legacy v1 fallback is SOG only. Goals/assists/saves/blocks have no corresponding independent daily NHL runtime distributions here. F3 retains22 goals-Less and6 assists-Less rows (More0), zero saves/blocks; too few for the fixed25-prior-row fitting minimum, and no paired current-independent-model provenance. Master raw pick_log has additional rows with null or market-derived model fields; those do not fill this gap. W34 pseudo-line assists/goals/blocks/saves work already existed and is not re-labeled a live incumbent test.',
 '',
 'No production hooks, kill switches, model_incumbent field or PROMOTED changelog line were added because no feature qualified. No frozen-list, real-bet, DB, Oct30 live-snipe, routine/cron or process edits; no network/authenticated calls/orders/RFQs/paid calls/bets/commits/pushes. All SQLite connections use URI mode=ro. Shared NEGATIVE_RESULTS is appended only.','',
 '## Validation','',
 'Tests enforce target/same-day/future exclusion, completion embargo, grade availability, More/Less signs, missing versus zero PP, wave A exclusion, minimum history, immutable inputs, paired game bootstrap and context receipt timing/home orientation. Full-suite receipt: C_PYTEST_FINAL.log (see final line for result). C_SOURCE_AUDIT.json also preserves SHA-256/source coverage from accuracy and iteration artifacts; these overlap saved history and are never added as independent rows.','',
 '## Exact files changed','']
 log=RUN/'C_PYTEST_FINAL.log'
 if log.exists():
  completed=[line for line in log.read_text().splitlines() if ' passed' in line and ' in ' in line]
  if completed:s.append('Final full suite: `'+completed[-1]+'`.')
 own=['research/loop_runs/form_audit_2026-10-30/'+p.name for p in sorted(RUN.iterdir()) if p.is_file() and (p.name.startswith('C_') or p.name in ('c_audit.py','c_report.py','c_sources.py'))]
 for extra in ['research/loop_runs/form_audit_2026-10-30/C_SUMMARY.md','research/loop_runs/form_audit_2026-10-30/C_RELIABILITY.md','research/loop_runs/form_audit_2026-10-30/C_FILES_CHANGED.txt','research/loop_runs/form_audit_2026-10-30/C_PYTEST_FINAL.log','research/NEGATIVE_RESULTS.md','tests/test_form_audit_c.py']:
  if extra not in own:own.append(extra)
 own=sorted(own);s.extend('- `'+p+'`' for p in own)
 (RUN/'C_SUMMARY.md').write_text('\n'.join(s)+'\n');(RUN/'C_FILES_CHANGED.txt').write_text('\n'.join(own)+'\n')
 rel=['# Wave C decile reliability', '', 'Affected cohorts only; absolute percentages. Empty bins retain n=0. More/Less complements are game-clustered, not independent observations. Full-precision metrics are in the JSON receipts.','']
 all_results=dict(r);all_results.update({'archive_C1|'+k:v for k,v in a.items()})
 for key,v in all_results.items():
  for cohort,w in [('all',v),*v['by_stat_side'].items()]:
   rel+=['## '+key+' / '+cohort,'']
   if not w['n']:rel+=['No affected rows; reliability not estimable.',''];continue
   rel += [f"n={w['n']}, games={w['games']}; ECE {ece(w)}.",'', '| Decile | n before | predicted before | hit before | n after | predicted after | hit after |','|---|---|---|---|---|---|---|']
   for b,c in zip(w['reliability_before']['deciles'],w['reliability_after']['deciles']):rel.append(f"| {b['lo']:.1f}–{b['hi']:.1f} | {b['n']} | {pct(b['pred'])} | {pct(b['hit'])} | {c['n']} | {pct(c['pred'])} | {pct(c['hit'])} |")
   rel.append('')
 (RUN/'C_RELIABILITY.md').write_text('\n'.join(rel)+'\n')
 neg=ROOT/'research/NEGATIVE_RESULTS.md';marker='Wave C NHL continuous discrepancy increments — no promotion'
 if marker not in neg.read_text():
  entries=[f'\n## {now} — {marker}\n','Preregistered C_PROTOCOL.md; prior grep C_PRIOR.txt. Distinct discrepancy increments, not retuned W34 slices or rejected generic home/rest/travel. October chronological Honest diagnostic, strictly earlier PT dates and available grades, ridge20/min25rows/5games, ±5pp cap, 5000 paired whole-game draws seed103003. Raw-current-live provenance remains incomplete; separate legacy/archive results cannot certify promotion. Entire points Less0.5 cohort reserved to A.\n']
  for k,v in primary.items():entries.append(f"### C/{k} — NOT PROMOTED\nAffected n={v['n']}, games={v['games']}, dates={v['dates']}; Brier gain {metric(v,0)}; logloss gain {metric(v,1)}; ECE {ece(v)}; fixed-cohort hit {hit(v)}. NHL-only top20 diagnostic {select(v)}. Both-loss gate fails or is not estimable.\n")
  entries+=['Unscored gaps: explicit PP-unit/linemate/lineup-change history missing; confirmed-starter/backup proxy already zero affected rows in DEEP; goalie quality not reconstructed from final starter. Goals22/assists6 saved Less rows, More0; saves/blocks0 and no independent daily runtime distribution/current-incumbent replay. Game total has test inputs but insufficient timely training; no fake implied team total from puck lines. Home/rest/travel dead ends not retuned.\n','All exact per-stat More/Less, per-date, archive C1, legacy Kalshi, reliability deciles, top20 hit CIs and files: research/loop_runs/form_audit_2026-10-30/C_SUMMARY.md, C_RESULTS.json, C_ARCHIVE_RESULTS.json, C_RELIABILITY.md. No live/frozen list/bet/DB/process change or commit/push.\n']
  with neg.open('a') as fneg:fneg.write('\n'.join(entries))
if __name__=='__main__':main()
