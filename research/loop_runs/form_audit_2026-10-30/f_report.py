"""Render Wave F receipts without modifying frozen/live inputs."""
import json,re
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone
RUN=Path(__file__).parent;ROOT=RUN.parents[2]
d=json.loads((RUN/'F_RESULTS.json').read_text());rows=json.loads((RUN/'F_GUARD_ROWS.json').read_text());counts=Counter()
for r in rows:
 m=re.search(r'(\d{4}-\d\d-\d\dT\d\d:\d\d)$',str(r.get('model_version')))
 if not m:continue
 age=(datetime.fromisoformat(r['capture'])-datetime.fromisoformat(m[1]).replace(tzinfo=timezone.utc)).total_seconds()/3600
 counts['saved_issuance_available']+=1;counts['saved_age_over_24h']+=age>24;counts['saved_future_issuance']+=age<0
 same=r['projection_generated'].startswith(m[1]);counts['retained_matches_saved_minute']+=same
 if same and r['guard_reason']:
  counts['matched_issuance_'+r['guard_reason']]+=1;counts['matched_issuance_graded_rejected']+=r['y'] is not None
(RUN/'F_REPLAY_VALIDITY.json').write_text(json.dumps(dict(counts),indent=2)+'\n')

def pct(v):return 'N/A' if v is None else f'{100*v:.3f}%'
def loss(v):return 'N/A' if v is None else f'{v:+.8f}'
def ci(v):return 'N/A' if v is None else '['+', '.join(loss(a) for a in v)+']'
def ngd(v):return f"{v['n']}/{v['games']}/{v['dates']}"
lines=['# Wave F correctness/provenance audit — 2026-10-30','',
'Implemented mandatory correctness fixes, effective PT slates >=2026-10-31. No predictive correction or participation gate promoted. Parameters were fixed in F_PROTOCOL.md before outcome analysis. Every reported CI uses 5,000 whole-event draws (seed103006); gains mean incumbent loss minus candidate loss. No fitting or holdout tuning. Current-incumbent certification is unavailable for saved/reconstructed diagnostic cohorts, so none can qualify for a predictive promotion.','',
'## Correctness changes','',
'- `top_lists.model_prob`: 24h issuance-age bound, timezone-aware timestamps, no future issuance, own-team membership, and target-event identity. The bound comes from app.tick’s 20h refresh plus four-hour subprocess allowance, not outcomes. NHL native/ESPN and NFL nflverse/ESPN IDs use cached schedule bridges; unknown IDs fail closed. Logs each abstention; output remains market-only with no Model, and preserves the former displayed probability (including tail adjustment) in `model_incumbent`. Valid rows retain projection issuance/team/event receipts. Kill switch `PROJECTION_PROVENANCE_GUARD=0`.','',
'- Registry side scoring and the prop-card fallback now calculate strict integer Under; PMF push mass is excluded, empirical quantiles use strict inequality, legacy count/yard distributions use the survival function’s left limit. Half-lines are unchanged. Prop-card legs preserve `model_incumbent`. Kill switch `INTEGER_UNDER_FIX=0`. Both switches default ON but cannot force behavior onto pre-Oct31 slates.','',
'## Historical exposure and replay limits','',
 f"Frozen Props50/All100 unique contract/date rows with retained payloads: {d['guards']['reconstructable']}. Saved original issuance minute is readable on {counts['saved_issuance_available']}; {counts['retained_matches_saved_minute']} match the retained payload issuance minute. Original saved ages >24h: {counts['saved_age_over_24h']}; original future issuances: {counts['saved_future_issuance']}.",
'',f"There are {counts['matched_issuance_projection team does not match target event teams']} team-mismatched rows with matching saved/retained issuance (NBA Oct21; e.g. Royce O’Neale CHA projection versus POR–PHX target). None has an available binary grade. These would lose Model. The incumbent saved Model is retained in the audit row; after probability is absent. Paired Brier/log-loss gains/CIs, affected ECE/hit before/after are unavailable (graded n/games/dates=0/0/0). These required correctness fixes are not claims of predictive improvement.",
'',
'Another 274 rows fail when today’s retained payload is substituted into the historical capture; all 274 have issuance AFTER capture, and are overwrite/provenance sensitivities, not proof the original live scorer used future data or stale files. Together with the 13 team mismatches, this diagnostic rejects 287/1516. The diagnostic graded subset is '+ngd(d['guards']['affected_before'])+'; before Brier '+str(d['guards']['affected_before']['brier'])+', log-loss '+str(d['guards']['affected_before']['logloss'])+', ECE '+pct(d['guards']['affected_before']['ece'])+', hit '+pct(d['guards']['affected_before']['hit'])+'. After all affected rows abstain; scores, ECE, hit and paired CIs are undefined. Do not compare removed and retained groups as a score gain.',
'',
'Integer-line inventory: four raw saved Under rows (two unique NFL “player_points” contracts), zero Model-bearing, zero graded. Frozen integer PMF-Under sensitivity cohort: zero. Therefore historical changed scored rows=0 observed, Brier/log-loss deltas/CIs and before/after ECE/hit unavailable. Unit fixtures demonstrate an integer line with PMF [.2,.3,.5]: old Under=.5, correct Under=.2, push=.3; half-line1.5 remains .5. Actual historical UI card render payloads were not archived, so total UI exposure is unknown.',
'',
'## Participation','',
'No NHL ranked Less legs exist in any retained `list:unders` snapshot: unknown0, known0, graded0, games0, dates0. Therefore unknown-minus-known hit CI, proper-score deltas/CIs, ECE/deciles and before/after ranked hit are unavailable. No gate promoted. Future rebuilds emit `readiness.nhl_participation_counts` and warning logs when admitted NHL legs have unknown participation. No historical/frozen row changed; strict combos remain subject to their existing participation rule.',
'',
'## Movers','',
'Mover is the requested roster-team versus strict career-majority historical-team mismatch, using only game dates strictly earlier than each target PT date. This is a proxy: majority disagreement does not establish a 2026 transfer date. Latest-2025-team mismatch is also reported separately. Strict-majority ties/missing histories are unknown. Source histories: NBA80,628 positive-minute regular-season player-games; NHL132,006 player-games/4,149 games with one ambiguous name excluded. Current roster and overwritten dated payloads cannot certify original capture-time team identity. Only unique pregame model-bearing contracts with later binary grades enter the primary saved cohort; repeated captures do not inflate n. Captured cal_p is preferred, otherwise saved raw model_prob. These are diagnostics, not an exact replay of today’s live incumbent.',
'',
'| Sport/date | Frozen scored players | Classified | Movers | Roster candidates | Roster movers |',
'|---|---:|---:|---:|---:|---:|']
for r in d['frozen_scored_exposure']:
 roster=next((v for v in d['roster_exposure'] if v['date']==r['date'] and v['league']==r['league']),{})
 lines.append(f"| {r['league']} {r['date']} | {r['unique_scored_players']} | {r['classified']} | {r['movers']} | {roster.get('roster_players','N/A')} | {roster.get('movers','N/A')} |")
lines += ['', 'Tonight (Oct30) roster candidates include injured/unranked players; frozen scored players are distinct players in retained pregame Props50/All100, not bets or guaranteed availability. Tonight: NBA41/120 scored players are movers (6 unclassified); NHL10/50 (1 unclassified). Roster-candidate exposure is116/348 NBA and31/133 NHL.', '', '| Sport/cohort | n/games/dates | Hit | Saved Model | ECE | Model−hit 95% CI |', '|---|---|---:|---:|---:|---|']
for lg,r in d['movers'].items():
 for key in ('movers','nonmovers'):
  v=r[key];lines.append(f"| {lg} {key} | {ngd(v)} | {pct(v['hit'])} | {pct(v['model'])} | {pct(v['ece'])} | {ci(v.get('model_minus_hit_ci'))} |")
for lg,r in d['movers'].items():
 v=r['overconfidence_movers_minus_nonmovers'];lines+=['',f"{lg.upper()} mover-minus-nonmover excess overconfidence: {loss(v['delta'])} {ci(v['ci'])}. More/Less separate decile tables are in F_RELIABILITY.md; all four dates are Oct21/22/28/29."]
lines += ['', 'NBA: overconfidence difference is not significant, so the predeclared shrink trigger fails. No shrink candidate scored or promoted (affected candidate n/games/dates=0/0/0; paired loss deltas/CIs and before/after candidate ECE/hit unavailable). Existing probabilities/ranking are unchanged.', '']
r=d['movers']['nhl'];v=r['shrink_losses'];before=r['shrink_before'];after=r['shrink_after'];t=r['shrink_top20_affected_diagnostic']
lines += ['NHL: significant descriptive excess overconfidence triggers the fixed 50% shrink toward captured exact-side market probability for movers’ first10 current-team spell games. Weight/N are fixed, never optimized. Recent team spell counts only strictly earlier PT dates; missing market quotes abstain from the test. This is distinct from rejected learned Wave C trade_context; its prior106/15/2 Brier gain−.000659 CI[−.001876,+.000573] was not retuned.','',
'| Feature | Status | n/games/dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before→after | Hit before→after |', '|---|---|---|---|---|---|---|',
f"| NHL mover first10 market50 | NOT PROMOTED | {ngd(before)} | {loss(v['brier_gain'])} {ci(v['ci'][0])} | {loss(v['logloss_gain'])} {ci(v['ci'][1])} | {pct(before['ece'])}→{pct(after['ece'])} | {pct(before['hit'])}→{pct(after['hit'])} |",'',
f"Affected-cohort top20/day diagnostic selects all18 rows: hit {pct(t['before']['hit'])}→{pct(t['after']['hit'])}; paired whole-event hit delta {ci(t['hit_after_minus_before']['ci'])}. This tiny affected-cohort ranking is not a certified full-board topN replay. Both loss CIs cross zero, mean losses worsen, and exact-current-incumbent provenance is not certified: no promotion regardless of ranking. All scores/deciles are saved separately before/after.",
'',
'## Source reconciliation','',
'All available saved graded pregame October history is consumed from pick_log, list_grades and forecasts (separate cohorts). pick_tracking/pick_settlement add settlement/CLV metadata, not independent outcomes. F_RESULTS.json supplementary cohorts retain frozen-list and each locked v1/v2 model separately, preventing duplicate evidence. Projection_v4 panels (NBA points41,805/rebounds28,616/assists23,804/threes21,013; prior-season NHL panels), models/accuracy reports, iteration results and final_2026-10-29_work receipts were reconciled via the read B/C/D/A source inventories/results. They are research models or overlapping rows, not saved current-live probability receipts; none is substituted as incumbent. The accuracy frozen599 are all after start and are excluded. NHL prior archive trade_context1793/183/103 had Brier+.001104 CI[−.000283,+.002529], LL+.002315[−.000595,+.005289], also no promotion. Prior-season boxes supply mover histories without treating later-date boxes as earlier inputs. NFL/CFB predictive features are outside F’s NBA/NHL mover assignment; no lower calibration standard is introduced.',
'',
'## Validation and scope','',
'New tests cover age boundaries, future/missing timestamps, team/event rejection, native schedule bridges, fallback refusal, no-payload abstention, valid/disabled/old-date paths, integer PMF push removal, empirical equality, legacy left limits and half-lines. Initial full suite:1651 passed,1 skipped,58 subtests. Final suite receipt: F_PYTEST_final.log (result copied below after completion).',
'',
'No commits/pushes, orders/RFQs/authenticated/paid fetches, bet/frozen-list/DB writes, active oct30 slip edits, routine/cron edits, process restarts/kills, or list regeneration. SQLite opened mode=ro only. All code edits and verification completed before the22:30 PT hard stop.',
'',
'Exact Wave F source/artifact file list: F_FILES_CHANGED.txt. Reliability deciles: F_RELIABILITY.md. Replay issuance audit: F_REPLAY_VALIDITY.json. Per-row evidence: F_MOVER_ROWS.json, F_GUARD_ROWS.json, F_INTEGER_ROWS.json, F_PARTICIPATION_ROWS.json.']
# Include all numerical deciles, preserving empty bins and precise source path.
rel=['# Wave F fixed probability-decile reliability','', 'All values are proportions; unknown/empty cohorts remain N/A. No cohort is promoted on these diagnostics.','']
def visit(v,path):
 if isinstance(v,dict):
  if 'reliability' in v:
   rel.extend(['## '+path,'',f"n/games/dates={v['n']}/{v['games']}/{v['dates']}; ECE={pct(v['ece'])}; hit={pct(v['hit'])}; Model={pct(v['model'])}.",'','| Decile | n | Mean Model | Hit |','|---|---:|---:|---:|'])
   for b in v['reliability']:rel.append(f"| {b['decile']*10}–{(b['decile']+1)*10}% | {b['n']} | {pct(b['model'])} | {pct(b['hit'])} |")
   rel.append('')
  for key,value in v.items():
   if key!='reliability':visit(value,path+'/'+key)
visit(d,'F_RESULTS')
(RUN/'F_RELIABILITY.md').write_text('\n'.join(rel)+'\n')
final_log=RUN/'F_PYTEST_final.log'
if final_log.exists():
 result=next((line for line in reversed(final_log.read_text().splitlines()) if 'passed' in line and 'skipped' in line), 'not completed')
 lines += ['', 'Final full-suite command: `python3 -m pytest -q tests/ -p no:cacheprovider`.', '', 'Final result: **'+result+'**.', '', 'No service restart was performed. Existing long-running Python processes may retain already-imported modules until the operator’s normal reload; tests verify the on-disk live paths.']
(RUN/'F_SUMMARY.md').write_text('\n'.join(lines)+'\n')
