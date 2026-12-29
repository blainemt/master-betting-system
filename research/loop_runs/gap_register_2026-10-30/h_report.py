"""Render H-owned reports from immutable research outputs, no production writes."""
import json
from pathlib import Path
from collections import Counter
RUN=Path(__file__).parent;ROOT=RUN.parents[2]
x=json.loads((RUN/'H_RESULTS.json').read_text());rows=json.loads((RUN/'H_ROWS.json').read_text())
def num(v):return 'unavailable' if v is None else f'{v:+.6f}'
def pct(v):return 'unavailable' if v is None else f'{100*v:.2f}%'
def gain(g,k):return 'unavailable' if not g else num(g[k+'_gain'])+' ['+', '.join(num(t) for t in g[k+'_ci'])+']'
def count(v):return f"{v['n']}/{v['games']}/{len(v['dates'])}"
def ece(v):return pct(v['before']['ece'])+' → '+pct((v['after'] or {}).get('ece'))
def hit(v):return pct(v['hit_delta'])+' ['+', '.join(pct(a) for a in v['hit_ci'])+']' if v['hit_ci'] else 'unavailable'
summary=['# Wave H — NBA/NHL calibration and selection, 2026-10-30', '',
'**No predictive model or selector promoted. Incumbents retained.** Added probability receipts to future list/slip builds; no probability, ranking, injury gate, distribution, existing list, bet or database changed. Existing Wave E/F correctness fixes were read and left in place.', '',
'Chronological saved-route replay, not a fresh blind holdout. H_PREREG.md was written before H scoring; its disclosed coverage amendment separates raw from calibrated pick-log probabilities and reuses completed E gate evidence. Train PT dates are strictly earlier, and training grades must be published before the earliest test capture. Isotonic uses min100 earlier rows/10 games, identity shrink n/(n+500); no fitted candidate was deployed. Gains below are saved receipt loss minus candidate loss, with 5,000 paired whole-game draws, seed103030. Current-live identity is not certified by these historical receipts; NHL split-TOI repair starts Oct31 and old saved forecasts cannot be substituted for that repaired incumbent.', '',
'| Item | n / games / PT dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | Decision/status |',
'|---|---:|---|---|---|---|']
for route in ('pick_log','pick_log_raw'):
 for lg in ('nba','nhl'):
  for side in ('over','under'):
   v=x['calibration'][f'{route}|{lg}|{side}'];p=v['oos'];summary.append(f"| H1 {lg.upper()} {'More' if side=='over' else 'Less'} / {route} | {count(p['before'])} | {gain(p['gain'],'brier')} | {gain(p['gain'],'logloss')} | {ece(p)} | NOT PROMOTED; joint score gate fails |")
summary += [
'| H1 ranked-list isotonic | NBA All100 Less: 1/1/1; other league/side list routes: 0 eligible OOS | single-row gain +.002128; one-game CI is degenerate | single-row gain +.005157; one-game CI is degenerate | 21.91% → 21.42% (see machine result for exact values) | Insufficient independent support; no promotion |',
'| H2 probability meaning / receipts | 3 future build routes; 5 regression tests | N/A; no probabilities changed | N/A | unchanged | Implemented metadata only; prior integer/provenance bugs already fixed by F |',
'| H3 NHL new-team market shrink | pick_log 18/13/4 available; 0/0/0 OOS fits | unavailable | unavailable | candidate unavailable | NOT PROMOTED; fewer than25 earlier affected rows; trade flag is a proxy |',
'| H4 NHL Less .5 ≥70% gate | E recovered raw 419/22/4, retained247; E reconstructed calibrated334 | 0 on retained unchanged probabilities (not a gain) | 0 on retained unchanged probabilities (not a gain) | selection-dependent; full tables below | NOT PROMOTED; top10 shortfalls and noninferiority fails |',
'| H5 NBA blowout/injury market anchor | 0 timely captured exposure flags in primary contracts | unavailable | unavailable | unavailable | Incomplete/blocked by retained as-of exposure; no B/W36 spec repeated |',
'| H6 same-game Less dependence | NBA/NHL saved lists and separate pick_log panels | diagnostic only | diagnostic only | marginal calibration confounds independence | Handoff below; no joint-pricing or selector change |', '',
'Raw and calibrated pick_log panels overlap; **never sum their n**. Forecast model panels and ranked list routes also overlap. H_RESULTS.json retains each independently. The single-row list CI is not population evidence. No fitted calibrator, kill switch or PROMOTED changelog entry is appropriate for this result.', '',
'## Bucket evidence and selection', '',
'All available terminal saved raw pick-log contracts, one earliest capture per contract; these are not the particular Oct29 list behind the reported50/52. The high bucket does not generalize across sports or routes.', '',
'| Sport/side | Model band | n/games/dates | Saved mean Model | Actual hit | ECE |',
'|---|---|---:|---:|---:|---:|']
for lg in ('nba','nhl'):
 for side in ('over','under'):
  v=x['calibration'][f'pick_log_raw|{lg}|{side}']
  for band,b in v['all_bands'].items():summary.append(f"| {lg.upper()} {'More' if side=='over' else 'Less'} | {band} | {count(b)} | {pct(b.get('mean_p'))} | {pct(b['hit'])} | {pct(b['ece'])} |")
summary += ['', 'Excluding63–85% at fixed top10/day:', '', '| Route/sport/side | Hit change [game CI] | Dates with insufficient eligible legs | Status |', '|---|---|---:|---|']
for k,v in x['calibration'].items():
 if k.startswith('forecast:'):continue
 s=v['exclude_band_top10'];summary.append(f"| {k} | {hit(s)} | {len(s['shortfalls'])} | {'Unchanged; no evidence for gate' if s['pass_noninferiority'] else 'FAIL / unresolved'} |")
summary += ['', 'The monotone isotonic-plus-identity transform preserves within-side rankings, so its eligible-cohort top10 hit deltas are zero. That fact does not rescue failed probability-score CIs or establish the band-exclusion selector.', '', '## NHL points Less .5 gate', '',
'| Saved route | All / retained / rejected n | Hit all → retained | ECE all → retained | Top10 hit delta [CI] | Shortfall dates |', '|---|---:|---|---|---|---:|']
for k,v in x['gate70'].items():summary.append(f"| {k} | {v['all']['n']} / {v['retained']['n']} / {v['rejected']['n']} | {pct(v['all']['hit'])} → {pct(v['retained']['hit'])} | {pct(v['all']['ece'])} → {pct(v['retained']['ece'])} | {hit(v['top10'])} | {len(v['top10']['shortfalls'])} |")
summary += ['', 'E panels reuse completed prior evidence, not additional independent rows. E recovered raw top10 rises by9.17pp but CI includes zero and Oct22 cannot fill the required legs. E reconstructed calibrated top10 falls1.96pp. Primary current saved list and pick-log cohorts are reported separately; there are no retained `list:unders` graded rows. A membership gate leaves each retained marginal forecast unchanged, hence same-row paired Brier/log-loss gains are exactly zero; comparing average losses on different membership would be invalid.', '',
'## What Model % means', '', '| Route | Actual probability / ranking | Market/participation semantics | Receipt/change |', '|---|---|---|---|',
'| app registry cards | registry.prop_side_prob; daily distribution exact side, legacy fallback | F removes integer push for strict Under from Oct31; injury/provenance policy remains | F already supplies model_incumbent; no new card edit |',
'| Props50 / All100 | top_lists.model_prob → tail_runtime.adjust → hit_prob; raw_model_prob retained | tail beta or model/market blend; fallback proxy/raw; probability multiplied by estimated participation when known | Added probability_provenance: input, output, transformation, ranking/display field, version, incumbent semantics |',
'| Ranked Less | parlay_rules.model_probability precedence model_p,p_model,model_prob,hit_prob,p; cal_blend output cal_p ranks | captured exact-side market_nv/fair_prob; conditional/model-only fallback; raw hit_prob remains separate | Added receipt and missing model_incumbent (raw input); existing repair comparator preserved |',
'| picks.true_prob | logit model/market blend; severe disagreement arithmetic model weight≤.1; model-only fallback capped.62 unless model_calibrated | different estimator from all100 and Less | Read-only; wave H does not own picks.py; provenance table documents semantics |',
'| Dabble Less slips | cal_blend / earlier-date fitted params → calibrated; one/player and one/game; floor_cal not applied | exact captured no-vig; injury soft gate remains | Added receipt preserving model_raw and upstream model_incumbent; payout/joint work belongs I |',
'| Kalshi daily-plan combos | scripts.daily_plan.list_a: floor_cal → book_floor.blended → model; stack uses those marginal values | book_floor exact as-of anchor; model_incumbent=p_floor; combo_max_hit explicitly assumes independence | Read-only; not top_lists tail or picks.true_prob; correlation/selector work belongs I |', '',
'“Unify” here means explicit provenance and unambiguous fields. Forcing all routes to share a numeric probability would itself be an unvalidated model change. Additive receipts are correctness/observability work, not calibration promotion; they do not require a probability kill switch. No frozen payload is retrofitted. Remaining gap: picks/combos do not yet share this receipt schema, and incumbent fields inherited across different transforms need their named semantics, not a universal numeric interpretation.', '',
'## Same-game handoff to wave I', '', 'One earliest contract/player/game/route, distinct players only. No repeated ladder pseudo-pairs. Full hit-count PMFs by bundle size and per game are in H_RESULTS.json → dependence → hit_count_by_leg_count/events. These are observed selected groups, not actual Hedge16 tickets.', '',
'| Route/sport | games / legs / pairs | Empirical pair Pearson | Centered covariance [game CI] | All hit: observed / independent | All-hit difference CI |', '|---|---:|---:|---|---|---|']
for k,v in x['dependence'].items():
 if not v['games']:continue
 cov=num(v['mean_centered_pair_covariance'])+' ['+', '.join(num(a) for a in v['covariance_ci'])+']'
 summary.append(f"| {k} | {v['games']}/{v['legs']}/{v['pairs']} | {num(v['pearson_binary'])} | {cov} | {pct(v['observed_all_hit'])} / {pct(v['independent_all_hit'])} | "+', '.join(pct(a) for a in v['all_hit_difference_ci'])+' |')
summary += ['', 'Pair counts are not independent sample sizes. Centering uses reporting-cohort market-specific hit rates for diagnostics only, never as a predictive fit. Pair orientation follows capture order. Saved-p independence errors combine marginal miscalibration and dependence; do not infer a pricing haircut or 16-leg payout from these data. Retain the existing one/game Dabble-slip constraint pending validated joint evidence. In particular NHL All100 all-hit23.08% versus independence44.58% is a warning, not an identified causal correlation coefficient.', '',
'## Most-recent outcomes and source limits', '']
by=Counter((r['route'],r['league'],r['date']) for r in rows)
for (route,lg,date),n in sorted(by.items()):
 if date=='2026-10-30':summary.append(f'- Oct30 {lg} {route}: {n} terminal contracts in the read-only snapshot.')
summary += ['','Oct30 NHL final401892611 is present through recorder grades; NBA full-game events remained in progress at extraction and contribute no terminal Oct30 rows. A grade from an unfinished game is excluded even if a More already hit. No later settlement or live in-game quote is used as pregame evidence. NBA1Q GRADE_2026-10-30.md still labels its model checks retrospective and grades pending at read time; no 1Q calibration promotion is inferred. First-quarter scaled full-game projections remain unvalidated; the independent research Q1 model is default off.', '',
'list_model_calibration.md at initial read reported0 official model-only graded legs, while pick_scorecard.md aggregates77,963 settled picks of mixed source/version/side. Neither aggregate supplies the paired event-row provenance needed here. We recovered actual rows via read-only master.db pick_log/list_snapshots/list_grades/forecasts; deduplicated repeated captures per route and kept locked model forecasts separate. E and F retained research inputs are reused for gate coverage/mover flags. Missing as-of exposure and overwritten daily projections remain blockers. No pseudo lines are manufactured for H ranked tests.', '',
'## Verification and scope', '',
'Initial full suite:1 failed,1707 passed,1 skipped,58 subtests; failure in test_best20 read a concurrently truncated Dabble JSON board (unowned feed left unchanged). Targeted receipt/list/slip suite:44 passed. Final full-suite receipt: H_PYTEST_final.log (final result appended below). Five new tests cover receipt values/field semantics, preserved repair comparator, chronological grade embargo,5000-draw equality, and gate shortfall rejection.', '',
'No commits/pushes, paid/authenticated calls, orders/RFQs/bets, public fetches, DB/list/bet writes, live_snipe access, routine/cron edits, or process restarts/kills. No service reload performed; already-imported long-running modules may retain their prior code until the operator’s normal reload. Exact H files are listed in H_FILES_CHANGED.txt.', '',
'Next evidence needed: retain pregame current-incumbent and raw/market/transformation receipts plus final grades on additional independent PT dates; capture as-of traded-team spells and NBA risk flags; then rerun the fixed preregistered tests. These are remaining gaps, not claims of closure.']
# Correct the single-row reliability from the machine receipt rather than hardcoding.
v=x['calibration'].get('list:top100_all|nba|under',{}).get('oos')
if v and v['before']['n']==1:
 summary=[s.replace('21.91% → 21.42%',ece(v)) for s in summary]
(RUN/'H_SUMMARY.md').write_text('\n'.join(summary)+'\n')
rel=['# H fixed decile reliability — all route/side panels kept separate','', 'Before/after refer to the same chronological OOS contracts; empty bins retained. No current-incumbent promotion certified.','']
for k,v in x['calibration'].items():
 rel += ['## '+k,'','| Decile | Before n / mean p / hit | After n / mean p / hit |','|---|---|---|']
 a=v['oos']['before']['reliability'];b=(v['oos']['after'] or {}).get('reliability',[])
 if not a:rel.append('| all | No eligible OOS | No eligible OOS |')
 for j,(u,w) in enumerate(zip(a,b)):rel.append(f"| {j*10}–{(j+1)*10}% | {u['n']} / {pct(u['model'])} / {pct(u['hit'])} | {w['n']} / {pct(w['model'])} / {pct(w['hit'])} |")
 rel.append('')
(RUN/'H_RELIABILITY.md').write_text('\n'.join(rel)+'\n')
audit=dict(generated=x['generated'],unique_contracts_by_route={k:sum(r['route']==k for r in rows) for k in sorted(set(r['route'] for r in rows))},terminal_date_counts=[dict(route=k[0],league=k[1],date=k[2],n=v) for k,v in sorted(by.items())],known_blowout_rows=sum(r.get('blowout_high') is not None for r in rows if r['route']=='pick_log'),known_injury_rows=sum(r.get('known_injury') is not None for r in rows if r['route']=='pick_log'),fold_assertions=all(f['train_max_date']<f['date'] for f in x['folds']),no_promotion=True,notes='Route counts overlap; never pool. DB URI mode=ro and stable BEGIN read snapshot. Raw input files retained, no network.')
(RUN/'H_INPUT_AUDIT.json').write_text(json.dumps(audit,indent=2)+'\n')
# Prepare append records separately; the operator script appends each once.
negative=[]
for route in ('pick_log','pick_log_raw'):
 for lg in ('nba','nhl'):
  for side in ('over','under'):
   p=x['calibration'][f'{route}|{lg}|{side}']['oos']
   negative.append(f"2026-10-30 — GAP_H1 {route}/{lg}/{side} identity-shrunk walk-forward isotonic NOT PROMOTED: n/games/dates={count(p['before'])}; Brier gain {gain(p['gain'],'brier')}; log-loss gain {gain(p['gain'],'logloss')}; ECE {ece(p)}; 5000 paired game draws, earlier PT-date and grade embargo. Joint score gate fails; historical receipt not certified current incumbent. H_SUMMARY.md/H_RESULTS.json.")
negative += ['2026-10-30 — GAP_H3 NHL learned team-change market shrink NOT PROMOTED:18 affected pick_log rows/13 games/4 dates, fewer than25 earlier affected training rows;0 eligible OOS fits, score CIs/ECE unavailable. Fixed50% F failed spec not repeated; no current incumbent certification. See gap_register_2026-10-30/H_SUMMARY.md.',
'2026-10-30 — GAP_H4 NHL points Less0.5 Model>=70% NOT PROMOTED: reused E recovered419/22/4,247 retained; top10 hit delta +.091667 CI[-.000012,+.242467], Oct22 shortfall. E reconstructed-calibrated334 rows top10 delta-.019565 CI[-.087912,0], shortfall. Marginal probabilities unchanged; paired score gains0 on retained rows, not a calibration improvement.5000 paired game draws; overlapping prior panels not new evidence. H_RESULTS.json.',
'2026-10-30 — GAP_H1 band-exclusion selector NOT PROMOTED: raw NBA Less top10 hit delta-.05 CI[-.132873,0]; raw NBA More-.05 CI[-.205128,+.045778]; no noninferiority established. Saved-list route shortfalls reported separately. No threshold retuning. gap_register_2026-10-30/H_SUMMARY.md.']
(RUN/'H_NEGATIVE_ENTRIES.txt').write_text('\n'.join(negative)+'\n')
print('H report written: no predictive promotion; receipts added; model and selection failures retained.')
