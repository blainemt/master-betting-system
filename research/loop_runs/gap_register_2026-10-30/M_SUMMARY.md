# Wave M — hooks applied; historical NFL certification remains blocked

Owner risk policy is wired. No predictive model or calibrated selector was promoted. The current Nov1 NFL export/registry/list-model path matches on473 checked forecasts, with numeric input receipts;473 registry values and456 admitted list values match, with17 injury abstentions preserved. The original2025/2026 historical replay is still uncertified: reproducing an old recipe does not establish current-incumbent identity or issued-before-quote availability. M2 is therefore incomplete; no NFL_MARKET_ANCHOR was enabled and the incumbent remains in place.

| Item | n / games / dates | Metric gains with95% CI | ECE before → after | Decision/status |
|---|---|---|---|---|
| NFL player_reception_yds, unchanged I grid; diagnostic2025 real lines | 5658/195/48, 2025-09-04–2026-01-04 | Brier +0.008251 [+0.002226, +0.014406]; LL +0.018917 [+0.005989, +0.032203] | More 6.656% → 2.495%; Less 6.656% → 2.607% | Score CIs pass on proxy, NOT PROMOTED: historical certification fails; both top20 noninferiority intervals admit harm |
| NFL player_receptions, unchanged I grid; diagnostic2025 real lines | 2049/195/48, 2025-09-04–2026-01-04 | Brier +0.008212 [+0.002765, +0.013669]; LL +0.019064 [+0.006642, +0.031666] | More 7.330% → 3.373%; Less 7.330% → 3.373% | Score CIs pass on proxy, NOT PROMOTED: historical certification fails; both top20 noninferiority intervals admit harm |
| NFL player_rush_yds, unchanged I grid; diagnostic2025 real lines | 2366/193/48, 2025-09-04–2026-01-04 | Brier +0.013257 [+0.003551, +0.023110]; LL +0.035471 [+0.012261, +0.058833] | More 9.842% → 0.977%; Less 9.842% → 0.977% | Score CIs pass on proxy, NOT PROMOTED: historical certification fails; both top20 noninferiority intervals admit harm |
| NFL player_pass_yds two-sided real-line blend | 0/0/0 | unavailable | unavailable | No eligible two-sided comparison; no fabricated lines |
| NFL targets6 two-sided real-line blend | 0/0/0 | unavailable | unavailable | No eligible two-sided comparison; no fabricated lines |
| NFL2026 real-line market anchoring | 0 jointly scoreable two-sided contracts in retained I replay | unavailable | unavailable | INCOMPLETE; no2026 promotion evidence |
| Current Nov1 serving-route identity |473 forecasts /12 scheduled games /1 future slate | Registry473/473 and admitted pre-tail list Model456/456 match exported decoder within1e-12;17 injury abstentions preserved; no graded gain | N/A, no outcomes | Operational identity PASS; all473 numeric receipt checks pass; injury exclusions preserved |
| Oct25 archived-recipe reconstruction |574 distributions across5 markets /12 scheduled games /1 slate; archived total across3 slates672 distributions |574/574 base distributions match within1e-8 after archived roof restoration; current signal differs in181 receiving distributions | N/A | Root cause reproduced; NOT a certified current-incumbent historical replay |
| Default .60 owner floor |782/47/4 historical rows;699 retained | Same-row Brier/LL gains0 [0,0]; no probability changed | Pooled4.86% →3.92% on different selected cohorts | POLICY, not promotion; Oct29 retained hit46/78 vs57/93 before |
| Exact Dabble payout paper metadata | Future Dabble list rows with complete final schedule/partner inputs | No loss, rank, sort/filter or Model change | unchanged | Applied I hook; unknown/invalid inputs explicitly unqualified |
| K capture health and football start joins | Both835639/826404 alive; retained scan33008 rows including repeated capture rounds |15651 previously startless rows uniquely joined;16236 unmatched stay startless;1121 already had starts | N/A | Loader usable now; no process restart; not a model promotion |
| R ops fixes | Q1 event-date filter; calibration scratch-directory isolation | No prediction calibration claim | unchanged | Applied both pure correctness hooks with tests |

Positive loss gains mean incumbent loss minus candidate loss. M_NFL_RESULTS.json has5000 whole-game paired bootstrap draws (seed10302026), full/affected cohorts and both More/Less decile tables. The original I grid/rules were reused exactly, including earlier-date training and minimum200 earlier rows/20 games. Market-only and blend-versus-market results are also retained. 2023/24 are development,2025 reused holdout, and2026 is reported separately; there was no retuning.

## Owner floor policy

LEG_FLOOR_GUARD defaults ON. LEG_FLOOR_DK_KALSHI defaults0.60; invalid values fail closed. allow_longshot is an explicit Python argument only, never derived from desired payout or an incoming unchecked request. Missing Model/payout provenance still fails under the explicit override. Dabble dispatches its entry-size/mode break-even; PrizePicks uses its own supplied break-even or the existing conservative fallback. No market price is substituted for Model.

Guarded assembly paths: picks.build_parlays; engine.parlay_rules combo_reasons/select; engine.dabble_less_slips; parlay_lab tickets/r2; engine.parlay; alt50; scripts.daily_plan stack and its combo variants; app_picks optimization/analysis/final display/lock validation; subscriber and product saved-combo displays. HC/dump builders inherit combo_reasons. The app routes delegate to these guarded modules; no app.py edit or service restart was needed. General sportsbook paper views use the same conservative numeric floor. Available ML/spread/alt alternatives in picks/app pools select the highest eligible Model per game before edge ranking. No opposite-side quote is invented. Stored logs and placed-bet displays are historical records, not newly assembled recommendations.

Exact Dabble metadata is paper-only: requires actual_payout_schedule_hits and actual_partner_probabilities; a safer/boosted multiplier alone cannot certify entry EV. Existing approximate reference break-even remains explicitly distinct from exact final-entry qualification. Same-game dependence/injury/pregame rules remain in force.

## .65/.70 descriptive comparison on exactly L rows

No default was chosen from these outcomes. The60–70% bucket pooled hit59.91%, while70–80/80–85/85%+ buckets hit83.24/85.39/91.22%; the higher bucket observation does not establish a validated selector or ROI.

| Cohort | Floor | Retained n / games | Hit rate [95% game CI] | ECE on selected population |
|---|---:|---:|---|---|
| all | 0 | 782/47 | 76.34% [71.67%, 80.22%] | 4.86% |
| all | 0.6 | 699/44 | 78.11% [73.77%, 81.86%] | 3.92% |
| all | 0.65 | 538/44 | 83.46% [79.64%, 86.60%] | 4.40% |
| all | 0.7 | 467/41 | 87.15% [84.08%, 89.87%] | 3.82% |
| development | 0 | 689/35 | 78.37% [73.64%, 82.54%] | 4.73% |
| development | 0.6 | 621/32 | 80.52% [76.24%, 84.21%] | 4.05% |
| development | 0.65 | 476/32 | 86.13% [82.88%, 89.03%] | 5.15% |
| development | 0.7 | 423/31 | 89.13% [86.73%, 91.46%] | 5.14% |
| test | 0 | 93/12 | 61.29% [48.19%, 70.41%] | 14.93% |
| test | 0.6 | 78/12 | 58.97% [43.75%, 68.89%] | 12.78% |
| test | 0.65 | 62/12 | 62.90% [48.48%, 71.88%] | 11.17% |
| test | 0.7 | 44/10 | 68.18% [56.67%, 79.25%] | 8.81% |

L_ROWS.json unchanged; M_FLOOR_DESCRIPTIVE.json retains each threshold’s More/Less decile reliability. Selected-population ECE and hit-rate differences compare different membership; they are not same-contract proper-score improvements or a replacement/payout backtest. L’s held-out .60 paired hit-change CI remains[-7.90,+0.81]pp.

## NFL root cause, fixes and limits

Oct25 was generated2026-10-21T06:02:41Z (Oct20 PT). Replaying at game-date cutoff ignored issuance, and applying today’s receiving signal changed the historical recipe. More decisively, current nfl_games.csv roof=closed for2026_07_NYG_HOU and2026_07_DEN_ARI; independently retained nfl_factors/games_table.pickle has missing roof for both. core.build maps missing roof to dome0 and closed to dome1. All residual base-model mismatches are those four teams. Using the archived roof table reproduces all574 distributions, including181 receiving-yards base forecasts; the current signal changes those181. The archive’s file timestamp is Oct28 and does not independently certify its original pre-issuance publication. Restoring it explains numeric drift; it cannot certify an as-of2025 replay. M_PARITY_DIAGNOSIS.json and M_PARITY_ARCHIVED_ROOF.json preserve both results, including failures. N_PARITY.json was not overwritten or relabeled passed.

Fixed the replay’s issue-date history cutoff. New NFL exports preserve selected numeric features (including dome), artifact/signal hashes and history cutoff. Future replays need these exact immutable values, rather than reconstructing roof state from a later final-game schedule. Receipt hashes detect input changes. Existing export files were preserved.

The predictor writes immutable versioned forecasts, while runtime previously read only the unsuffixed file; the weekend builder already selected newer versions. Fixed future NFL runtime loading for slates>=2026-10-31 behind NFL_FORECAST_LATEST (defaultON), validating league/date/aware issuance<=now, with cached issuance metadata. No probabilities are transformed by this ops fix; it selects the export produced by the existing recipe. Kill switch0 restores original base-path loading. New input receipts and this route fix do not retrospectively create historical forecast-publication receipts.

Current receipt parity is a serving-code check on future forecasts, not an out-of-sample outcome test. Historical coverage by season/week is inventoried in M_NFL_CERTIFICATION.json:2025/2026 frame rows exist through2026 week8, but issued numeric receipt count is0 in the retained scored replay. Three2025 quoted markets pass diagnostic loss CIs; every More/Less top20 interval permits deterioration, and no2026 two-sided scored cohort exists. A certified2025+2026 current-incumbent replay and the requested comparison against that certified incumbent remain unavailable. No blend is wired or claimed promoted.

## Weekend dry run and capture health

Completed command: `python3 scripts/weekend_football_slate.py --cfb-date 2026-10-31 --nfl-dates 2026-11-01 --dry-run --output-dir research/loop_runs/gap_register_2026-10-30/M_WEEKEND_SCRATCH`. Use the final v3 scratch JSON/MD:25 CFB games,12 NFL games, zero eligible; NFL3690 posted prop sides+72 game sides, CFB934+150. No existing data/lists file was written. The first scratch report was valid but its relative-path stdout formatting failed; resolving the output directory fixed it, and the successful v2 remains separate. A final v3 run exercised the corrected completion-time issuance stamp and newest numeric receipts; both successful scratch versions remain immutable. Additional predictor exports are immutable new paths.

Both requested capture PIDs are alive and fresh successful Dabble/ESPN/Kalshi/game-line receipts are in M_K_HEALTH.json. PrizePicks remains blocked403, and subscriber-only NHL forward lines/D pairs remain unavailable. No bypass/restart was attempted. The Kalshi loader now joins old startless raw rows immediately using unique sport/both teams/ET ticker date; close/expiration time is never substituted. Unmatched or ambiguous rows are retained raw but excluded by asof. M_K_JOIN.json is a capture-round count, not independent contracts/games. CFB coverage remains partial where schedules/title aliases are absent. Running loop imports still contain old normalization until its normal operator restart; the loader fix does not require one.

## Verification and boundaries

Initial full suite:1785 passed,1 skipped,58 subtests in110.35s (M_PYTEST_initial.log records tool output). Intermediate full suite:1801 passed,1 skipped,58 subtests. Final full suite:1803 passed,1 skipped,58 subtests in87.97s (M_PYTEST_final.log). Focused final hooks/picks/review suite:72 passed,4 subtests (M_OWN_TESTS.log). git diff --check passed for edited tracked source. Expected legacy fixtures were updated to supply explicit Model evidence or expect abstention for market-only examples; existing arithmetic/ranking tests were retained. New tests cover floors, explicit overrides, game-side preference, final assembly, exact paper metadata, date/DST filtering, calibration directory isolation, capture joins/ambiguity/asof cutoffs, numeric input tampering and immutable NFL export selection.

No commit/push, orders/RFQs/bets, authenticated/paid calls, routine/cron edits, protected process restarts/kills, existing frozen-list rewrites, real-bet-file writes or data/*.db writes. Public scratch refreshes used existing unauthenticated cached adapters. No research/live_snipe files were read or edited. The app was not reloaded; long-running imports require the operator’s normal deployment before the new guards apply there. M_FILES_CHANGED.txt lists this wave’s source/report/output files; other waves’ pre-existing work was preserved.
