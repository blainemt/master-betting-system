# Wave C — NHL table-stakes implementation and chronological audit

Completed 2026-10-30 16:21 PT. **No promotion.** Eight increments implemented in an isolated research runner; seven produce affected primary rows, none passes both required loss CIs. Game total has usable test inputs but no qualifying timely earlier fit. Existing NHL production behavior remains unchanged; no existing list was regenerated.

The live projection path already includes recent 3/5/10/20 game counts, EWMAs, season means, shrunken counts, TOI, PP TOI, inferred PP1/PP2/rank, opponent shots/goals rates, rest, home/away, travel and season sample size. Adding the same feature names again would not establish that they repair calibration. This wave tests continuous discrepancies versus that estimator, not W34’s failed slices or generic hot/cold retuning.

Primary comparator: strictly earlier-date chronological Honest replay from F3/F1/G. This is the strongest retained presentation-model diagnostic, **not a provenance-certified replay of the exact raw Model on the user’s current frozen list**. Raw Model, Honest and historical projection C1 are different estimators. No candidate can be promoted from a legacy/surrogate win. Archive and saved Kalshi panels are kept separate.

Parameters fixed before scores in C_PROTOCOL.md: equal L5/L10 form with five-game shrink to season EB mean; ten-game season priors; no-intercept offset logistic ridge20; separate stat fits/shared More-Less sign; ±5pp cap; min25 earlier rows/five earlier games; PT dates and recorded-grade embargo; 5,000 whole-game paired bootstrap draws, seed103003. Positive gain = incumbent loss minus candidate loss. Conditional intervals do not refit forecasts and are not simultaneous across candidates. No outcome-picked thresholds. Context extension was preregistered after the first six diagnostics were seen and is disclosed as historically exposed.

A_SUMMARY.md was absent at registration and still absent at final read. All points Less0.5 rows are excluded from C fitting/scoring, across all panels. No Mantha-specific gate was duplicated.

| Increment | Verdict | affected rows/games/dates | Brier gain [95% CI] | log-loss gain [95% CI] | ECE before→after | fixed-cohort hit before→after |
|---|---|---|---|---|---|---|
| form_discrepancy | NOT PROMOTED | 519/15/2 | -0.000005545 [-0.000051393, +0.000044518] | -0.000029615 [-0.000159105, +0.000098533] | 5.945% → 5.573% | 56.840% → 56.840% |
| toi_trend | NOT PROMOTED | 536/15/2 | -0.000281725 [-0.000459112, -0.000111853] | -0.000632810 [-0.001011358, -0.000272695] | 5.797% → 5.804% | 56.343% → 56.343% |
| pp_trend | NOT PROMOTED | 526/15/2 | -0.002010791 [-0.003981606, -0.000033254] | -0.004338779 [-0.008549299, -0.000082960] | 5.955% → 8.071% | 56.464% → 56.464% |
| opponent_trend | NOT PROMOTED | 484/15/2 | -0.000001716 [-0.000003868, +0.000000015] | -0.000003192 [-0.000007835, +0.000000465] | 5.189% → 5.189% | 56.612% → 56.612% |
| trade_context | NOT PROMOTED | 106/15/2 | -0.000658926 [-0.001876035, +0.000573357] | -0.001871968 [-0.004722221, +0.000885888] | 11.611% → 12.272% | 49.057% → 49.057% |
| early_shrink | NOT PROMOTED | 519/15/2 | -0.000031862 [-0.000338254, +0.000279537] | -0.000014183 [-0.000634375, +0.000618976] | 5.945% → 6.002% | 56.840% → 56.840% |
| game_total | NOT PROMOTED | 0/0/0 | N/A | N/A | N/A | N/A |
| spread | NOT PROMOTED | 367/14/2 | -0.000340686 [-0.003332032, +0.002798745] | -0.000635530 [-0.007320338, +0.006444788] | 8.493% → 9.742% | 52.316% → 52.316% |

All affected primary test dates are Oct28/29; Oct22 supplies earlier fitting history, while Oct21 raw-only descriptive seeds never enter fitting. Exact date-specific gains, absolute losses, coefficients, training/grade cutoffs and predictions are in C_RESULTS.json, C_FITS.json and C_PREDICTIONS.json. Empty cohorts mean not estimable, not zero gain.

| Increment / stat / side | rows/games/dates | Brier gain [95% CI] | log-loss gain [95% CI] | ECE before→after | hit before→after |
|---|---|---|---|---|---|
| form_discrepancy / shots_on_goal / over | 251/15/2 | +0.000022093 [-0.000088685, +0.000111124] | +0.000043974 [-0.000188301, +0.000231408] | 1.300% → 2.021% | 56.175% → 56.175% |
| form_discrepancy / shots_on_goal / under | 235/15/2 | -0.000040865 [-0.000099225, +0.000012161] | -0.000123453 [-0.000254801, +0.000000255] | 11.404% → 11.428% | 55.745% → 55.745% |
| form_discrepancy / points / over | 24/11/2 | +0.000036875 [-0.000195124, +0.000253666] | +0.000078177 [-0.000390702, +0.000519039] | 14.692% → 14.666% | 66.667% → 66.667% |
| form_discrepancy / points / under | 9/7/2 | +0.000032814 [-0.000200172, +0.000388777] | +0.000080805 [-0.000562742, +0.001061873] | 5.203% → 5.161% | 77.778% → 77.778% |
| toi_trend / shots_on_goal / over | 251/15/2 | -0.000095919 [-0.000317568, +0.000106355] | -0.000206504 [-0.000661727, +0.000210278] | 1.300% → 1.884% | 56.175% → 56.175% |
| toi_trend / shots_on_goal / under | 247/15/2 | -0.000425512 [-0.000702823, -0.000137249] | -0.000992813 [-0.001612510, -0.000352439] | 11.023% → 11.585% | 55.061% → 55.061% |
| toi_trend / points / over | 29/13/2 | -0.000858942 [-0.001500459, -0.000071635] | -0.001737273 [-0.003031213, -0.000146329] | 12.556% → 12.726% | 62.069% → 62.069% |
| toi_trend / points / under | 9/7/2 | +0.000342421 [-0.000498521, +0.000921043] | +0.000916897 [-0.001386641, +0.002428762] | 5.203% → 5.306% | 77.778% → 77.778% |
| pp_trend / shots_on_goal / over | 247/15/2 | -0.002308993 [-0.005194028, +0.000589947] | -0.004850094 [-0.010931282, +0.001289467] | 1.850% → 3.734% | 56.680% → 56.680% |
| pp_trend / shots_on_goal / under | 241/15/2 | -0.001450872 [-0.003464112, +0.000389303] | -0.003336470 [-0.007755112, +0.000661565] | 11.571% → 12.674% | 54.772% → 54.772% |
| pp_trend / points / over | 29/13/2 | -0.004712976 [-0.009849221, +0.001104077] | -0.009414793 [-0.019754877, +0.002194205] | 12.556% → 13.815% | 62.069% → 62.069% |
| pp_trend / points / under | 9/7/2 | -0.000113157 [-0.008039013, +0.005478702] | -0.000789620 [-0.022703738, +0.014461420] | 5.203% → 0.684% | 77.778% → 77.778% |
| opponent_trend / shots_on_goal / over | 226/15/2 | +0.000000031 [-0.000001536, +0.000001847] | +0.000000047 [-0.000003153, +0.000003747] | 3.103% → 3.103% | 56.637% → 56.637% |
| opponent_trend / shots_on_goal / under | 224/15/2 | -0.000001607 [-0.000003063, -0.000000352] | -0.000003365 [-0.000006737, -0.000000564] | 10.392% → 10.392% | 55.357% → 55.357% |
| opponent_trend / points / over | 26/13/2 | -0.000025597 [-0.000073960, +0.000012949] | -0.000052645 [-0.000150662, +0.000025430] | 12.227% → 12.229% | 61.538% → 61.538% |
| opponent_trend / points / under | 8/6/2 | +0.000023496 [-0.000022543, +0.000060622] | +0.000070847 [-0.000059035, +0.000181215] | 8.816% → 8.819% | 75.000% → 75.000% |
| trade_context / shots_on_goal / over | 56/15/2 | +0.000672101 [-0.000719575, +0.002222563] | +0.001382367 [-0.001537248, +0.004644895] | 7.413% → 10.268% | 50.000% → 50.000% |
| trade_context / shots_on_goal / under | 48/15/2 | -0.002212161 [-0.004043310, -0.000566570] | -0.005691634 [-0.010254580, -0.001769611] | 16.776% → 17.409% | 47.917% → 47.917% |
| trade_context / points / over | 2/2/2 | -0.000650086 [-0.000777654, -0.000522519] | -0.001321383 [-0.001595249, -0.001047517] | 5.183% → 5.161% | 50.000% → 50.000% |
| trade_context / points / under | 0/0/0 | N/A | N/A | N/A | N/A |
| early_shrink / shots_on_goal / over | 251/15/2 | -0.000082998 [-0.000631168, +0.000395769] | -0.000156128 [-0.001291623, +0.000852133] | 1.300% → 1.150% | 56.175% → 56.175% |
| early_shrink / shots_on_goal / under | 235/15/2 | +0.000015215 [-0.000342310, +0.000355445] | +0.000127183 [-0.000641258, +0.000851948] | 11.404% → 11.809% | 55.745% → 55.745% |
| early_shrink / points / over | 24/11/2 | +0.000019025 [-0.000609732, +0.000825088] | +0.000058629 [-0.001221716, +0.001716267] | 14.692% → 14.647% | 66.667% → 66.667% |
| early_shrink / points / under | 9/7/2 | +0.000029335 [-0.000546553, +0.000906231] | +0.000059118 [-0.001559703, +0.002613210] | 5.203% → 5.090% | 77.778% → 77.778% |
| game_total / shots_on_goal / over | 0/0/0 | N/A | N/A | N/A | N/A |
| game_total / shots_on_goal / under | 0/0/0 | N/A | N/A | N/A | N/A |
| game_total / points / over | 0/0/0 | N/A | N/A | N/A | N/A |
| game_total / points / under | 0/0/0 | N/A | N/A | N/A | N/A |
| spread / shots_on_goal / over | 167/10/2 | -0.001273825 [-0.007031131, +0.003128192] | -0.003164492 [-0.015211000, +0.006072462] | 4.387% → 4.418% | 50.898% → 50.898% |
| spread / shots_on_goal / under | 174/14/2 | +0.000219410 [-0.004926308, +0.005716825] | +0.000926811 [-0.011318642, +0.014059413] | 13.562% → 16.167% | 51.724% → 51.724% |
| spread / points / over | 20/9/2 | +0.001065161 [-0.016368205, +0.014165169] | +0.002524680 [-0.032747497, +0.029401154] | 16.728% → 15.388% | 65.000% → 65.000% |
| spread / points / under | 6/5/2 | +0.004702716 [-0.020418241, +0.038852860] | +0.013911960 [-0.051153914, +0.104382048] | 19.444% → 17.191% | 66.667% → 66.667% |

More and Less both enter the tests; the same model corrections reverse stat-direction signs. Neither side is silently treated as the only product. Fixed-contract hit rates cannot change when only forecast probabilities change. C_RELIABILITY.md gives every decile before/after on exactly the affected cohort, separately by stat/side and panel.

| Increment | NHL-only top20 diagnostic: n, hit before→after, paired game hit-delta CI |
|---|---|
| form_discrepancy | 36→36; 58.333%→61.111%; CI [0.0, 0.08333333333333337] |
| toi_trend | 36→36; 58.333%→58.333%; CI [-0.0753512132822477, 0.06756756756756754] |
| pp_trend | 36→36; 58.333%→61.111%; CI [0.0, 0.08333333333333337] |
| opponent_trend | 36→36; 58.333%→58.333%; CI [0.0, 0.0] |
| trade_context | 36→36; 58.333%→55.556%; CI [-0.08571428571428574, 0.0] |
| early_shrink | 36→36; 58.333%→55.556%; CI [-0.08333333333333337, 0.0] |
| game_total | N/A |
| spread | 36→36; 58.333%→66.667%; CI [-0.06429495073891625, 0.21830658783783774] |

Selection is top min(20,available) with max4/game and max2/player on this NHL-only saved pool. It is not an exact replay of the all-sport Best20/real slip eligibility, roster, payout or live builder. Fewer than40 total selections reflect the sparse saved pool. These diagnostics cannot certify the standing live selection gate.

## October 29 overconfident SOG unders

Fixed existing F1 big-gap threshold raw Model minus explicit same-contract no-vig ≥8pp: 103 contracts/11 games, hit47.573%, raw Model73.622%, chronological Honest67.733%. This broader cohort is not asserted to equal the specific earlier postmortem subset with ~16pp overconfidence.

| Increment on the same Oct29 gap cohort | Brier gain [95% CI] | log-loss gain [95% CI] |
|---|---|---|
| form_discrepancy | -0.000054557 [-0.000095335, -0.000016987] | -0.000127717 [-0.000222252, -0.000038823] |
| toi_trend | -0.000851091 [-0.001175234, -0.000543548] | -0.002001106 [-0.002766025, -0.001272295] |
| pp_trend | -0.001860923 [-0.005169536, +0.001273664] | -0.004607297 [-0.012193670, +0.002576910] |
| opponent_trend | +0.000000304 [-0.000000747, +0.000001394] | +0.000000772 [-0.000001650, +0.000003400] |
| trade_context | -0.000238629 [-0.000577917, +0.000042107] | -0.000575870 [-0.001315720, +0.000061824] |
| early_shrink | +0.000524112 [+0.000131950, +0.000979819] | +0.001205413 [+0.000285750, +0.002264051] |
| game_total | +0.000000000 [+0.000000000, +0.000000000] | +0.000000000 [+0.000000000, +0.000000000] |
| spread | +0.001837415 [-0.006360910, +0.010430996] | +0.004158988 [-0.015032893, +0.025007817] |

Recent-form/TOI increments do not explain away or repair the failure: their fitted October corrections worsen these gap scores. This is an incremental prediction finding, not a causal attribution of why each player exceeded his line. Final-game TOI was never an input.

## Prior-season and other graded history

Native public cache: 4149 games; 132006 named positive-TOI player-games, 129663 with observed PP TOI; 17336 unmatched-name records and 1 normalized name collision excluded. Missing PP never becomes zero. Unambiguous full-name/PID archive links supplement nhl_names. Same-game and future outcomes cannot affect input features.

Projection_v4 archive inventory: SOG 6556 / points 7379 scored actual contracts; each covers377 games/293 dates, Nov2023–Oct2026. Auxiliary paired More/Less panel uses 10575 earlier-season training rows and 10875 test rows/188 games/106 dates (season2025 onward); A-reserved rows excluded. More/Less complements remain in the same game cluster. C1 uses historical research projections and previously exposed recipe selection, not the live incumbent.

| Archive increment | affected rows/games/dates | Brier gain [95% CI] | log-loss gain [95% CI] | ECE before→after |
|---|---|---|---|---|
| form_discrepancy | 10849/188/106 | +0.000045514 [-0.000607162, +0.000727689] | +0.000042158 [-0.001342890, +0.001494457] | 2.798% → 2.750% |
| toi_trend | 10849/188/106 | +0.000377581 [+0.000067971, +0.000702314] | +0.000841557 [+0.000190370, +0.001529381] | 2.798% → 2.479% |
| pp_trend | 10849/188/106 | +0.000663588 [+0.000151325, +0.001188517] | +0.001439911 [+0.000355724, +0.002562046] | 2.798% → 2.403% |
| opponent_trend | 10557/188/106 | -0.000046481 [-0.000118318, +0.000026017] | -0.000093050 [-0.000249284, +0.000063367] | 2.712% → 2.768% |
| trade_context | 1793/183/103 | +0.001103881 [-0.000282729, +0.002528835] | +0.002315116 [-0.000595292, +0.005288909] | 2.839% → 2.512% |
| early_shrink | 10849/188/106 | -0.000510967 [-0.000966032, -0.000074407] | -0.001232918 [-0.002259248, -0.000254835] | 2.798% → 2.613% |
| game_total | 0/0/0 | N/A | N/A | N/A |
| spread | 0/0/0 | N/A | N/A | N/A |

Archive TOI/PP gains are research leads only: the October incumbent comparison fails, including significantly worse primary TOI scores. Do not cherry-pick the historical comparator. C_ARCHIVE_RESULTS.json includes More/Less per-stat scores and top20 hit CIs. C_RESULTS.json separately includes all saved Kalshi and W29 legacy rows with retained binary forecasts; no invented current-incumbent certificate or pooled effective sample.

Read-only inventory spans every data/*.db: master has forecasts, pick_log, list_grades/pick_settlement; models/pick_tracking.py writes pick_settlement metadata beside pick_log outcomes; reconciliation in C_SOURCE_AUDIT.json finds no additional settlement binary labels. Its PT-date inventory confirms the final graded date (UTC Oct30 rows include the Oct29 PT slate); all369 Oct20 model-bearing graded rows were captured post-start and are barred from a pregame test. C_INVENTORY.json records counts, per-NHL-stat/side missing forecasts, models/accuracy files, NHL iteration artifacts and final_2026-10-29 postmortem sources. models/accuracy/served_a2 is NBA-focused; it cannot supply absent NHL forecasts. Quote-only and unsupported market rows cannot become Model observations. The frozen F3/F1/G panels integrate saved graded pregame history through Oct29; unavailable/raw-only/current-artifact-overlap sources remain explicit diagnostics.

## Coverage gaps and measured dead ends

- Recent form/TOI: implemented and scored above; the baseline already consumes recent statistics. Full served build-time TOI/rate/shape bundles and historical capture-publication times are incomplete, so causal attribution and certified raw-current-Model replay remain unavailable.
- PP unit: prior-PP trend is tested. Explicit historical PP1 versus PP2/linemate assignments at each forecast are not retained as a coherent unit history. Existing v3 PP unit is inferred from prior PP TOI rank, not confirmation. Missing shifts or source “Last Game” labels are not current lineup evidence (W57).
- Linemate changes / teammate injuries: injury and lineup receipts are counted in C_INVENTORY.json but lack a complete historical line-unit/PP-unit membership history matched to forecasts. A generic absence count would repeat prior W31/DEEP proxy failures, not implement linemate effects. DEEP NBA injury proxy already had716 rows/11games, Brier−.002762 [−.006560,+.000696], logloss−.005587 [−.013463,+.001678]. No new fake role allocation is fitted.
- Opponent rates: lagged opponent trend tested; baseline already has SA/GA. Confirmed/projected goalie: prior DEEP had38 confirmations, zero backup fields,34 precapture contracts/one game, only3 supported scoring contracts facing the prior modal starter; zero affected contracts. Current inventory also counts probable/unknown statuses. Fresh current pages cannot recover historical pregame confirmation. Not rerun with realized starter or a guessed backup.
- Total/spread: implemented receipt parser; 2274 paired non-Kalshi receipts in the inventory. Game-total inputs exist on 400 test rows but no eligible earlier fit clears25 rows/five games under the grade embargo, so affected n=0 and all CIs unavailable. Spread fails both loss gates and the hit-rate interval. Actual team-total markets absent from line_snapshot; puck line is not an expected margin from which to manufacture implied team total.
- Rest/B2B/travel/home: prior measured variants not retuned. NHL SOG incremental n41,249: rest p=.376312, B2B p=.403798, travel p=.292354, home p=.169415 (all rejected, no new loss-gain estimate). W34 location/TOI/PP intersections qualified0 of1,502. W34 is a different slice test from the continuous discrepancy increments here.
- New-team/trade: prior-season modal-team versus scheduled current-team flag tested; traded players without any earlier appearance for the scheduled team are excluded rather than silently assigned their old team. No postgame roster membership enters the feature. Early-season sample shrink tested separately.
- Other NHL props: live models/registry + v2 daily path has independent SOG/points models; legacy v1 fallback is SOG only. Goals/assists/saves/blocks have no corresponding independent daily NHL runtime distributions here. F3 retains22 goals-Less and6 assists-Less rows (More0), zero saves/blocks; too few for the fixed25-prior-row fitting minimum, and no paired current-independent-model provenance. Master raw pick_log has additional rows with null or market-derived model fields; those do not fill this gap. W34 pseudo-line assists/goals/blocks/saves work already existed and is not re-labeled a live incumbent test.

No production hooks, kill switches, model_incumbent field or PROMOTED changelog line were added because no feature qualified. No frozen-list, real-bet, DB, Oct30 live-snipe, routine/cron or process edits; no network/authenticated calls/orders/RFQs/paid calls/bets/commits/pushes. All SQLite connections use URI mode=ro. Shared NEGATIVE_RESULTS is appended only.

## Validation

Tests enforce target/same-day/future exclusion, completion embargo, grade availability, More/Less signs, missing versus zero PP, wave A exclusion, minimum history, immutable inputs, paired game bootstrap and context receipt timing/home orientation. Full-suite receipt: C_PYTEST_FINAL.log (see final line for result). C_SOURCE_AUDIT.json also preserves SHA-256/source coverage from accuracy and iteration artifacts; these overlap saved history and are never added as independent rows.

## Exact files changed

Final full suite: `1625 passed, 1 skipped, 58 subtests passed in 89.53s (0:01:29)`.
- `research/NEGATIVE_RESULTS.md`
- `research/loop_runs/form_audit_2026-10-30/C_ARCHIVE_FITS.json`
- `research/loop_runs/form_audit_2026-10-30/C_ARCHIVE_PREDICTIONS.json`
- `research/loop_runs/form_audit_2026-10-30/C_ARCHIVE_RESULTS.json`
- `research/loop_runs/form_audit_2026-10-30/C_FILES_CHANGED.txt`
- `research/loop_runs/form_audit_2026-10-30/C_FITS.json`
- `research/loop_runs/form_audit_2026-10-30/C_INVENTORY.json`
- `research/loop_runs/form_audit_2026-10-30/C_OCT29_GAP.json`
- `research/loop_runs/form_audit_2026-10-30/C_PREDICTIONS.json`
- `research/loop_runs/form_audit_2026-10-30/C_PRIOR.txt`
- `research/loop_runs/form_audit_2026-10-30/C_PROTOCOL.md`
- `research/loop_runs/form_audit_2026-10-30/C_PYTEST.log`
- `research/loop_runs/form_audit_2026-10-30/C_PYTEST_FINAL.log`
- `research/loop_runs/form_audit_2026-10-30/C_RELIABILITY.md`
- `research/loop_runs/form_audit_2026-10-30/C_RESULTS.json`
- `research/loop_runs/form_audit_2026-10-30/C_RUN.log`
- `research/loop_runs/form_audit_2026-10-30/C_SOURCE_AUDIT.json`
- `research/loop_runs/form_audit_2026-10-30/C_SUMMARY.md`
- `research/loop_runs/form_audit_2026-10-30/c_audit.py`
- `research/loop_runs/form_audit_2026-10-30/c_report.py`
- `research/loop_runs/form_audit_2026-10-30/c_sources.py`
- `tests/test_form_audit_c.py`
