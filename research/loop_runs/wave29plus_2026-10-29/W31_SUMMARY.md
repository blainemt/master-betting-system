# W31 — teammate injury / usage redistribution

**Paper-only; no live promotion.** Neither new variant beats the comparator on every holdout. No changes to `engine/floor_cal.py`, `scripts/daily_plan.py`, `combo` selection, routines, processes, or live artifacts. No orders/RFQs/authenticated calls/Odds API, commits or pushes. Databases opened with `mode=ro`; all public inputs already cached.

## Scope and provenance

`news_opp` already rejected generic DNP-based opportunity redistribution for stats; NS1 rejected thin bench/vacated minutes. This test instead uses **confirmed OUT of a prior top-two usage-proxy teammate** and **confirmed OUT of a prior same-position starter**. The predictor is current exposure minus the player’s prior-ten known exposures, to avoid reapplying an established replacement role.

Prior-only ranking uses (FGA + .44 FTA + turnovers)/minutes, not official USG%. Rotation requires >=3 prior same-season/team games, >=20 mean minutes, latest known team matching, and appearance within 30 days; starter requires >=50% prior-ten starts. G/F/C comes from earlier boxes. Own and future box outcomes never identify absent teammates. Targets whose current team differs from their last prior box are excluded rather than using a new team learned from the outcome.

| Input / coverage | N |
|---|---|
| Deduplicated public box player-games | 80762 |
| Archive parsed injury rows | 39512 |
| Snapshot injury rows | 7206 |
| Same-team player-games with >=3 priors | 77467 |
| Excluded: target team differs from last prior box | 808 |
| Excluded: no usable team report | 29608 |
| Known-report player-games | 47859 |
| Historical archive / recorder player-games | 47432 / 427 |
| OOS pseudo player-games / events | 46572 / 2227 |
| OOS >=28 expected-minute player-games / events | 14928 / 2222 |

PDF **header** publication time, including 5:30 PM headers in nominal 5 PM files, must precede tip minus 30 minutes. The report must cover that team/game date. Archived publication is assumed public availability, not recorded historical ingestion. Recorder rows require max(fetched_at, report_time) <= decision; actual Less replay uses saved shown_at. Prior-day statuses are not carried forward. Only explicit Out counts; G League assignments are excluded. Missing status is absence of confirmed OUT, not proof of a return.

## Walk-forward method

Fourteen expanding monthly holdouts, 2024-11 through 2026-10 (available NBA months). Fixed ridge 100, no intercept, separate residual slopes for minutes and each stat. All fits and dispersions use earlier dates; no holdout tuning. Pseudo-lines are floor(prior-ten mean)+.5. Floors: points 10/15/20, rebounds 2/4/6, assists 2/4, threes 1/2; baseline expected minutes >=28. Same dispersions in both arms: prior-only pseudo-line likelihood fit and full-count floor likelihood fit. These historical floor comparisons reconstruct the current approach; they cannot replay unavailable historical served shape/posthoc artifacts.

Gains are baseline loss minus candidate loss. Intervals are paired **game/event-clustered 95% bootstrap, 3,000 draws**. Contract rungs and players in one game are dependent. CIs are marginal/descriptive across the prespecified two variants and multiple stats, without multiplicity adjustment; no significance-based selection or causal claim.

## Pooled OOS scores

**pseudo**

| Variant | Stat | N rows | Games | Brier gain [95% CI] | Log-loss gain [95% CI] | Joint winning months |
|---|---|---|---|---|---|---|
| top2_delta | points | 46572 | 2227 | +0.001801 [+0.001351, +0.002202] | +0.003220 [+0.002189, +0.004177] | 13/14 |
| top2_delta | rebounds | 46572 | 2227 | +0.001164 [+0.000864, +0.001466] | +0.002321 [+0.001665, +0.002972] | 13/14 |
| top2_delta | assists | 46572 | 2227 | +0.001187 [+0.000873, +0.001500] | +0.002593 [+0.001885, +0.003283] | 14/14 |
| top2_delta | threes | 46572 | 2227 | +0.000444 [+0.000220, +0.000668] | +0.001222 [+0.000651, +0.001768] | 13/14 |
| samepos_starter_delta | points | 46572 | 2227 | +0.001646 [+0.001243, +0.002036] | +0.003115 [+0.002211, +0.003985] | 14/14 |
| samepos_starter_delta | rebounds | 46572 | 2227 | +0.001132 [+0.000785, +0.001472] | +0.002252 [+0.001472, +0.002994] | 11/14 |
| samepos_starter_delta | assists | 46572 | 2227 | +0.000792 [+0.000486, +0.001100] | +0.001607 [+0.000917, +0.002298] | 12/14 |
| samepos_starter_delta | threes | 46572 | 2227 | +0.000613 [+0.000384, +0.000841] | +0.001526 [+0.000954, +0.002078] | 13/14 |

**floors**

| Variant | Stat | N rows | Games | Brier gain [95% CI] | Log-loss gain [95% CI] | Joint winning months |
|---|---|---|---|---|---|---|
| top2_delta | points | 44784 | 2222 | +0.000727 [+0.000522, +0.000938] | +0.001722 [+0.001241, +0.002218] | 14/14 |
| top2_delta | rebounds | 44784 | 2222 | +0.000040 [-0.000132, +0.000211] | +0.000147 [-0.000275, +0.000561] | 8/14 |
| top2_delta | assists | 29856 | 2222 | +0.000253 [+0.000048, +0.000470] | +0.000528 [+0.000014, +0.001076] | 10/14 |
| top2_delta | threes | 29856 | 2222 | -0.000025 [-0.000183, +0.000139] | -0.000071 [-0.000468, +0.000334] | 7/14 |
| samepos_starter_delta | points | 44784 | 2222 | +0.000282 [+0.000086, +0.000464] | +0.000691 [+0.000244, +0.001125] | 10/14 |
| samepos_starter_delta | rebounds | 44784 | 2222 | -0.000058 [-0.000256, +0.000140] | -0.000151 [-0.000659, +0.000344] | 6/14 |
| samepos_starter_delta | assists | 29856 | 2222 | +0.000063 [-0.000137, +0.000256] | +0.000208 [-0.000307, +0.000686] | 10/14 |
| samepos_starter_delta | threes | 29856 | 2222 | -0.000014 [-0.000179, +0.000154] | +0.000037 [-0.000353, +0.000439] | 7/14 |

## Estimated shifts and held-out minutes

October coefficients use 47,432 earlier player-games, last date 2026-04-12. These are conditional associations for a full +1 exposure change relative to prior history, not causal on/off effects. A stable longstanding absence has near-zero delta.

| Variant | Nonzero train exposures | Minutes | Points | Rebounds | Assists | Threes |
|---|---|---|---|---|---|---|
| top2_delta | 31084 | +2.382 | +1.538 | +0.467 | +0.351 | +0.141 |
| samepos_starter_delta | 26211 | +2.891 | +1.485 | +0.530 | +0.343 | +0.163 |

| October 2026 currently-OUT subset | N | Games | Minutes MAE baseline | Adjusted | MAE gain [95% CI] |
|---|---|---|---|---|---|
| top2_delta | 50 | 5 | 5.4357 | 5.4275 | +0.008173 [-0.571292, +0.495238] |
| samepos_starter_delta | 34 | 7 | 5.5471 | 4.9123 | +0.634755 [-0.007292, +1.036185] |

Full monthly minutes/stat MAE tables, including currently-OUT subsets, and every holdout loss are in `W31_results.json`; `W31_HOLDOUTS.md` contains every probability-score cell.

## Graded Less replay

First saved pregame unique event/player/market/line under contract, win/loss only. Apply the fitted injury NB log-odds delta to saved model odds. Compare saved raw baseline and date-walk-forward `cal_blend` refit on strictly earlier slates; the same calibrator is used in both arms so only the injury adjustment changes. This is a retrospective model replay, not executed returns, CLV or profitability.

| Coverage | N |
|---|---|
| paper_return_risk_contracts | 2 |
| unique_under_contracts | 2236 |
| matched | 1282 |
| with_report | 745 |
| nonzero_changes | [581, 467] |

Exclusions/coverage: `{'unsupported_or_no_report_box': 954, 'no_asof_report_unchanged': 537}`. Matched contracts lacking an as-of report remain unchanged in both arms; contracts lacking supported market/report-box matches are excluded. This limits generalization.

| Slate | Variant | Baseline | Contracts | Games | Brier gain [95% CI] | Log-loss gain |
|---|---|---|---|---|---|---|
| 2026-10-21 | top2_delta | saved_raw | 593 | 11 | +0.000180 [-0.000212, +0.000731] | +0.000230 |
| 2026-10-21 | samepos_starter_delta | saved_raw | 593 | 11 | +0.000133 [-0.000307, +0.000637] | +0.000180 |
| 2026-10-22 | top2_delta | saved_raw | 70 | 2* | +0.008749 [+0.000534, +0.016508] | +0.019001 |
| 2026-10-22 | top2_delta | current_blend_wf | 70 | 2* | +0.002366 [+0.000467, +0.004160] | +0.005036 |
| 2026-10-22 | samepos_starter_delta | saved_raw | 70 | 2* | +0.009920 [+0.001510, +0.017862] | +0.022098 |
| 2026-10-22 | samepos_starter_delta | current_blend_wf | 70 | 2* | +0.003000 [+0.000673, +0.005198] | +0.006391 |
| 2026-10-28 | top2_delta | saved_raw | 619 | 12 | +0.003801 [+0.001534, +0.005775] | +0.007727 |
| 2026-10-28 | top2_delta | current_blend_wf | 619 | 12 | +0.001045 [+0.000505, +0.001546] | +0.002186 |
| 2026-10-28 | samepos_starter_delta | saved_raw | 619 | 12 | +0.002989 [-0.000044, +0.005787] | +0.006245 |
| 2026-10-28 | samepos_starter_delta | current_blend_wf | 619 | 12 | +0.000723 [+0.000006, +0.001385] | +0.001501 |

*Only two games on October 22: the displayed bootstrap interval is descriptive and cannot support a reliable inference. Current-blend comparisons exist on only two later slates: 689 contracts / 14 games pooled. October 21 is the seed slate, so there is no earlier-slate calibrated comparator; raw gains there are small. Several soft-floor/stat holdouts fail despite positive pooled pseudo scores.*

## Decision, return risk, validation

| Variant | Joint winning score cells | Promotion |
|---|---|---|
| top2_delta | 97/117 | OFF |
| samepos_starter_delta | 88/117 | OFF |

No floor adjustment hook or live daily-plan risk flag is installed: the prerequisite unanimous OOS gate failed, and live flags could alter eligibility and the real-money combo. The paper replay includes `paper_return_risk` and a tested `return_risk` helper: the same named previously-OUT teammate, now explicitly Available/Probable/Active, with prior exposure can mark possible role shrink; omission from a report cannot. This diagnostic is unpromoted and cannot establish actual minute redistribution. A future production flag must additionally enforce freshness, roster and event identity at plan time.

Full requested suite: **1323 passed, 1 skipped, 49 subtests passed** (see `W31_pytest.log`). Six new tests cover publication after decision, ingestion/stale-day boundaries, confirmed OUT versus questionable/missing/assignment, return clearing, explicit-return warning, and same-teammate identity. No live plan regenerated.

Reproduce: `python3 research/loop_runs/wave29plus_2026-10-29/w31_injury.py` then `python3 research/loop_runs/wave29plus_2026-10-29/w31_report.py`. The parser cache lives under `data/raw/nba_injury_pdf/w31_parsed_v1.json`. Remaining limitations: incomplete pre-tip reports, conditional-on-playing boxes (no DNP probability), usage proxy and coarse positions, trade/season history gaps, observational confounding, clustered small Less sample, and missing exact historical served-floor artifacts.
