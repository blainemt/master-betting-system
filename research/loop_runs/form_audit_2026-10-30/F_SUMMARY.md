# Wave F correctness/provenance audit — 2026-10-30

Implemented mandatory correctness fixes, effective PT slates >=2026-10-31. No predictive correction or participation gate promoted. Parameters were fixed in F_PROTOCOL.md before outcome analysis. Every reported CI uses 5,000 whole-event draws (seed103006); gains mean incumbent loss minus candidate loss. No fitting or holdout tuning. Current-incumbent certification is unavailable for saved/reconstructed diagnostic cohorts, so none can qualify for a predictive promotion.

## Correctness changes

- `top_lists.model_prob`: 24h issuance-age bound, timezone-aware timestamps, no future issuance, own-team membership, and target-event identity. The bound comes from app.tick’s 20h refresh plus four-hour subprocess allowance, not outcomes. NHL native/ESPN and NFL nflverse/ESPN IDs use cached schedule bridges; unknown IDs fail closed. Logs each abstention; output remains market-only with no Model, and preserves the former displayed probability (including tail adjustment) in `model_incumbent`. Valid rows retain projection issuance/team/event receipts. Kill switch `PROJECTION_PROVENANCE_GUARD=0`.

- Registry side scoring and the prop-card fallback now calculate strict integer Under; PMF push mass is excluded, empirical quantiles use strict inequality, legacy count/yard distributions use the survival function’s left limit. Half-lines are unchanged. Prop-card legs preserve `model_incumbent`. Kill switch `INTEGER_UNDER_FIX=0`. Both switches default ON but cannot force behavior onto pre-Oct31 slates.

## Historical exposure and replay limits

Frozen Props50/All100 unique contract/date rows with retained payloads: 1516. Saved original issuance minute is readable on 1446; 1185 match the retained payload issuance minute. Original saved ages >24h: 0; original future issuances: 0.

There are 13 team-mismatched rows with matching saved/retained issuance (NBA Oct21; e.g. Royce O’Neale CHA projection versus POR–PHX target). None has an available binary grade. These would lose Model. The incumbent saved Model is retained in the audit row; after probability is absent. Paired Brier/log-loss gains/CIs, affected ECE/hit before/after are unavailable (graded n/games/dates=0/0/0). These required correctness fixes are not claims of predictive improvement.

Another 274 rows fail when today’s retained payload is substituted into the historical capture; all 274 have issuance AFTER capture, and are overwrite/provenance sensitivities, not proof the original live scorer used future data or stale files. Together with the 13 team mismatches, this diagnostic rejects 287/1516. The diagnostic graded subset is 74/6/2; before Brier 0.15445518090216864, log-loss 0.4706957279675342, ECE 8.284%, hit 81.081%. After all affected rows abstain; scores, ECE, hit and paired CIs are undefined. Do not compare removed and retained groups as a score gain.

Integer-line inventory: four raw saved Under rows (two unique NFL “player_points” contracts), zero Model-bearing, zero graded. Frozen integer PMF-Under sensitivity cohort: zero. Therefore historical changed scored rows=0 observed, Brier/log-loss deltas/CIs and before/after ECE/hit unavailable. Unit fixtures demonstrate an integer line with PMF [.2,.3,.5]: old Under=.5, correct Under=.2, push=.3; half-line1.5 remains .5. Actual historical UI card render payloads were not archived, so total UI exposure is unknown.

## Participation

No NHL ranked Less legs exist in any retained `list:unders` snapshot: unknown0, known0, graded0, games0, dates0. Therefore unknown-minus-known hit CI, proper-score deltas/CIs, ECE/deciles and before/after ranked hit are unavailable. No gate promoted. Future rebuilds emit `readiness.nhl_participation_counts` and warning logs when admitted NHL legs have unknown participation. No historical/frozen row changed; strict combos remain subject to their existing participation rule.

## Movers

Mover is the requested roster-team versus strict career-majority historical-team mismatch, using only game dates strictly earlier than each target PT date. This is a proxy: majority disagreement does not establish a 2026 transfer date. Latest-2025-team mismatch is also reported separately. Strict-majority ties/missing histories are unknown. Source histories: NBA80,628 positive-minute regular-season player-games; NHL132,006 player-games/4,149 games with one ambiguous name excluded. Current roster and overwritten dated payloads cannot certify original capture-time team identity. Only unique pregame model-bearing contracts with later binary grades enter the primary saved cohort; repeated captures do not inflate n. Captured cal_p is preferred, otherwise saved raw model_prob. These are diagnostics, not an exact replay of today’s live incumbent.

| Sport/date | Frozen scored players | Classified | Movers | Roster candidates | Roster movers |
|---|---:|---:|---:|---:|---:|
| nba 2026-10-21 | 148 | 143 | 62 | 380 | 143 |
| nba 2026-10-22 | 9 | 8 | 4 | 68 | 16 |
| nba 2026-10-28 | 134 | 129 | 41 | 415 | 140 |
| nba 2026-10-29 | 39 | 39 | 14 | 102 | 41 |
| nba 2026-10-30 | 120 | 114 | 41 | 348 | 116 |
| nhl 2026-10-21 | 46 | 44 | 8 | 94 | 22 |
| nhl 2026-10-22 | 40 | 37 | 5 | 538 | 157 |
| nhl 2026-10-28 | 56 | 54 | 14 | 186 | 56 |
| nhl 2026-10-29 | 153 | 149 | 34 | 494 | 126 |
| nhl 2026-10-30 | 50 | 49 | 10 | 133 | 31 |

Tonight (Oct30) roster candidates include injured/unranked players; frozen scored players are distinct players in retained pregame Props50/All100, not bets or guaranteed availability. Tonight: NBA41/120 scored players are movers (6 unclassified); NHL10/50 (1 unclassified). Roster-candidate exposure is116/348 NBA and31/133 NHL.

| Sport/cohort | n/games/dates | Hit | Saved Model | ECE | Model−hit 95% CI |
|---|---|---:|---:|---:|---|
| nhl movers | 323/29/4 | 54.489% | 59.157% | 5.648% | [+0.00449960, +0.08413549] |
| nhl nonmovers | 867/29/4 | 60.208% | 59.558% | 6.505% | [-0.03846105, +0.02709518] |
| nba movers | 1391/28/4 | 58.016% | 57.107% | 3.653% | [-0.03875190, +0.02109348] |
| nba nonmovers | 2266/28/4 | 58.914% | 56.661% | 4.569% | [-0.04016559, -0.00432097] |

NHL mover-minus-nonmover excess overconfidence: +0.05317193 [+0.00968686, +0.09605885]. More/Less separate decile tables are in F_RELIABILITY.md; all four dates are Oct21/22/28/29.

NBA mover-minus-nonmover excess overconfidence: +0.01344883 [-0.01977224, +0.04884950]. More/Less separate decile tables are in F_RELIABILITY.md; all four dates are Oct21/22/28/29.

NBA: overconfidence difference is not significant, so the predeclared shrink trigger fails. No shrink candidate scored or promoted (affected candidate n/games/dates=0/0/0; paired loss deltas/CIs and before/after candidate ECE/hit unavailable). Existing probabilities/ranking are unchanged.

NHL: significant descriptive excess overconfidence triggers the fixed 50% shrink toward captured exact-side market probability for movers’ first10 current-team spell games. Weight/N are fixed, never optimized. Recent team spell counts only strictly earlier PT dates; missing market quotes abstain from the test. This is distinct from rejected learned Wave C trade_context; its prior106/15/2 Brier gain−.000659 CI[−.001876,+.000573] was not retuned.

| Feature | Status | n/games/dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before→after | Hit before→after |
|---|---|---|---|---|---|---|
| NHL mover first10 market50 | NOT PROMOTED | 18/13/4 | -0.00102821 [-0.02017840, +0.01912691] | -0.00300613 [-0.04384396, +0.03926994] | 11.106%→21.707% | 50.000%→50.000% |

Affected-cohort top20/day diagnostic selects all18 rows: hit 50.000%→50.000%; paired whole-event hit delta [+0.00000000, +0.00000000]. This tiny affected-cohort ranking is not a certified full-board topN replay. Both loss CIs cross zero, mean losses worsen, and exact-current-incumbent provenance is not certified: no promotion regardless of ranking. All scores/deciles are saved separately before/after.

## Source reconciliation

All available saved graded pregame October history is consumed from pick_log, list_grades and forecasts (separate cohorts). pick_tracking/pick_settlement add settlement/CLV metadata, not independent outcomes. F_RESULTS.json supplementary cohorts retain frozen-list and each locked v1/v2 model separately, preventing duplicate evidence. Projection_v4 panels (NBA points41,805/rebounds28,616/assists23,804/threes21,013; prior-season NHL panels), models/accuracy reports, iteration results and final_2026-10-29_work receipts were reconciled via the read B/C/D/A source inventories/results. They are research models or overlapping rows, not saved current-live probability receipts; none is substituted as incumbent. The accuracy frozen599 are all after start and are excluded. NHL prior archive trade_context1793/183/103 had Brier+.001104 CI[−.000283,+.002529], LL+.002315[−.000595,+.005289], also no promotion. Prior-season boxes supply mover histories without treating later-date boxes as earlier inputs. NFL/CFB predictive features are outside F’s NBA/NHL mover assignment; no lower calibration standard is introduced.

## Validation and scope

New tests cover age boundaries, future/missing timestamps, team/event rejection, native schedule bridges, fallback refusal, no-payload abstention, valid/disabled/old-date paths, integer PMF push removal, empirical equality, legacy left limits and half-lines. Initial full suite:1651 passed,1 skipped,58 subtests. Final suite receipt: F_PYTEST_final.log (result copied below after completion).

No commits/pushes, orders/RFQs/authenticated/paid fetches, bet/frozen-list/DB writes, active oct30 slip edits, routine/cron edits, process restarts/kills, or list regeneration. SQLite opened mode=ro only. All code edits and verification completed before the22:30 PT hard stop.

Exact Wave F source/artifact file list: F_FILES_CHANGED.txt. Reliability deciles: F_RELIABILITY.md. Replay issuance audit: F_REPLAY_VALIDITY.json. Per-row evidence: F_MOVER_ROWS.json, F_GUARD_ROWS.json, F_INTEGER_ROWS.json, F_PARTICIPATION_ROWS.json.

Final full-suite command: `python3 -m pytest -q tests/ -p no:cacheprovider`.

Final result: **1656 passed, 1 skipped, 58 subtests passed in 82.07s (0:01:22)**.

No service restart was performed. Existing long-running Python processes may retain already-imported modules until the operator’s normal reload; tests verify the on-disk live paths.

## Exact files created/modified by Wave F

- `app.py`
- `data/iteration/CHANGELOG.md`
- `engine/projection_guard.py`
- `models/registry.py`
- `research/NEGATIVE_RESULTS.md`
- `research/loop_runs/form_audit_2026-10-30/F_AUDIT.log`
- `research/loop_runs/form_audit_2026-10-30/F_FILES_CHANGED.txt`
- `research/loop_runs/form_audit_2026-10-30/F_GUARD_ROWS.json`
- `research/loop_runs/form_audit_2026-10-30/F_INTEGER_ROWS.json`
- `research/loop_runs/form_audit_2026-10-30/F_MOVER_ROWS.json`
- `research/loop_runs/form_audit_2026-10-30/F_PARTICIPATION_ROWS.json`
- `research/loop_runs/form_audit_2026-10-30/F_PRIOR.txt`
- `research/loop_runs/form_audit_2026-10-30/F_PROTOCOL.md`
- `research/loop_runs/form_audit_2026-10-30/F_PYTEST_final.log`
- `research/loop_runs/form_audit_2026-10-30/F_PYTEST_initial.log`
- `research/loop_runs/form_audit_2026-10-30/F_RELIABILITY.md`
- `research/loop_runs/form_audit_2026-10-30/F_REPLAY_VALIDITY.json`
- `research/loop_runs/form_audit_2026-10-30/F_RESULTS.json`
- `research/loop_runs/form_audit_2026-10-30/F_SUMMARY.md`
- `research/loop_runs/form_audit_2026-10-30/f_audit.py`
- `research/loop_runs/form_audit_2026-10-30/f_report.py`
- `tests/test_wave_f_provenance.py`
- `top_lists.py`
- `unders_list.py`
