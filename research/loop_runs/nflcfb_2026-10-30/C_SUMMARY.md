# Wave C: CFB for Saturday October 31, 2026

**CFB props: NO GO. CFB game lines: market-only, with independent research distributions labeled separately.** No CFB model or selection hook was promoted. No existing list was regenerated.

Built a native free-data acquisition/cache, player-game and game panels, PT-date-lagged player and team features, weekly expanding fits, model-family selection on 2024 only, separately scored 2025 holdout and 2026 OOS, paired event bootstrap, More/Less reliability and daily exports. The full numerical outputs are in `models/v2/cfb/results.json`, and both-side before/after decile reliability is in `C_RELIABILITY.csv`; per-contract forecasts and training dates are in `C_PREDICTIONS.jsonl`.

Coverage: {'games': 3502, 'player_games': 217374, 'feature_rows': 118186, 'season_rows': {'2023': 24349, '2024': 35793, '2025': 37354, '2026': 20690}}. Raw ESPN summaries, scoreboards, core odds, venue/conference metadata and fetch receipts are under `data/raw/cfb/`. Cached sources are never re-downloaded. Some source query shapes silently returned incomplete data; explicit daily queries were used for 2024–2026. 2023's uncapped year response had 970 events; January postseason games are also covered by the following year's daily queries.

Ten January 2023 bowls from season2022 are retained in the raw calendar-year response; props exclude these, while the game model uses them only as prior history. Positive gain means lower loss than the prior-mean baseline. Each contract is counted once; More and Less are complementary views. CIs use 5,000 whole-game paired draws. These are pseudo/fixed research strikes, not historical posted CFB prop lines. ECE is ten equal-width probability bins.

| Market / chosen / season / line | n / games / dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after (More; Less) | Decision |
|---|---:|---|---|---|---|
| Passing yards / glm / 2025 / pseudo | 2270 / 953 / 79 | +0.010458 [+0.005425, +0.015425] | +0.024327 [+0.012327, +0.036005] | 8.6036% → 5.5763%; 8.6036% → 5.5763% | NO GO: loss gate |
| Passing yards / glm / 2025 / fixed | 2270 / 953 / 79 | +0.005454 [+0.002042, +0.008818] | +0.017895 [+0.007725, +0.028229] | 3.8314% → 2.8436%; 3.8314% → 2.8436% | NO GO: loss gate |
| Passing yards / glm / 2026 / pseudo | 1288 / 557 / 33 | +0.007464 [+0.000771, +0.013939] | +0.016262 [-0.000519, +0.032179] | 10.4320% → 7.6848%; 10.4320% → 7.6848% | NO GO: loss gate |
| Passing yards / glm / 2026 / fixed | 1288 / 557 / 33 | +0.003744 [-0.000843, +0.008214] | +0.000488 [-0.017370, +0.017384] | 7.1499% → 6.1035%; 7.1499% → 6.1035% | NO GO: loss gate |
| Rushing yards / glm / 2025 / pseudo | 8586 / 957 / 79 | +0.008307 [+0.006336, +0.010195] | +0.017803 [+0.013513, +0.021993] | 5.1157% → 3.5116%; 5.1157% → 3.5116% | NO GO: selection / ECE / export checks |
| Rushing yards / glm / 2025 / fixed | 8586 / 957 / 79 | +0.006796 [+0.005381, +0.008221] | +0.017397 [+0.013286, +0.021551] | 3.6791% → 2.1084%; 3.6791% → 2.1084% | NO GO: selection / ECE / export checks |
| Rushing yards / glm / 2026 / pseudo | 4820 / 566 / 33 | +0.009214 [+0.006322, +0.012232] | +0.019463 [+0.013145, +0.026038] | 5.1813% → 3.2777%; 5.1813% → 3.2777% | NO GO: selection / ECE / export checks |
| Rushing yards / glm / 2026 / fixed | 4820 / 566 / 33 | +0.005863 [+0.003918, +0.007818] | +0.017742 [+0.012350, +0.023139] | 2.1472% → 1.6758%; 2.1472% → 1.6758% | NO GO: selection / ECE / export checks |
| Receiving yards / ensemble / 2025 / pseudo | 10979 / 957 / 79 | +0.001502 [+0.000248, +0.002736] | +0.003183 [+0.000564, +0.005750] | 2.5417% → 1.4001%; 2.5417% → 1.4001% | NO GO: loss gate |
| Receiving yards / ensemble / 2025 / fixed | 10979 / 957 / 79 | +0.001861 [+0.001102, +0.002608] | +0.004569 [+0.002483, +0.006600] | 3.1852% → 2.6160%; 3.1852% → 2.6160% | NO GO: loss gate |
| Receiving yards / ensemble / 2026 / pseudo | 6003 / 565 / 33 | +0.000958 [-0.000761, +0.002657] | +0.001979 [-0.001584, +0.005533] | 2.1206% → 1.7541%; 2.1206% → 1.7541% | NO GO: loss gate |
| Receiving yards / ensemble / 2026 / fixed | 6003 / 565 / 33 | +0.002316 [+0.001340, +0.003317] | +0.006045 [+0.003280, +0.008948] | 2.4330% → 2.1843%; 2.4330% → 2.1843% | NO GO: loss gate |
| Receptions / glm / 2025 / pseudo | 10979 / 957 / 79 | +0.000108 [-0.001310, +0.001532] | +0.000254 [-0.002729, +0.003217] | 3.2907% → 6.0586%; 3.2907% → 6.0586% | NO GO: loss gate |
| Receptions / glm / 2025 / fixed | 10979 / 957 / 79 | +0.001197 [+0.000173, +0.002192] | +0.001908 [-0.000824, +0.004621] | 2.4318% → 3.5689%; 2.4318% → 3.5689% | NO GO: loss gate |
| Receptions / glm / 2026 / pseudo | 6003 / 565 / 33 | +0.002058 [+0.000124, +0.003937] | +0.004405 [+0.000377, +0.008339] | 2.7290% → 4.2714%; 2.7290% → 4.2714% | NO GO: loss gate |
| Receptions / glm / 2026 / fixed | 6003 / 565 / 33 | +0.001724 [+0.000427, +0.003041] | +0.003484 [+0.000056, +0.006960] | 2.9034% → 3.2688%; 2.9034% → 3.2688% | NO GO: loss gate |
| Passing TDs / ensemble / 2025 / pseudo | 2270 / 953 / 79 | +0.003765 [+0.000345, +0.007332] | +0.007595 [+0.000054, +0.015418] | 2.9048% → 5.3906%; 2.9048% → 5.3906% | NO GO: loss gate |
| Passing TDs / ensemble / 2025 / fixed | 2270 / 953 / 79 | +0.005465 [+0.002798, +0.008165] | +0.012932 [+0.005981, +0.020195] | 1.2734% → 2.3784%; 1.2734% → 2.3784% | NO GO: loss gate |
| Passing TDs / ensemble / 2026 / pseudo | 1288 / 557 / 33 | +0.004081 [-0.000782, +0.008899] | +0.007879 [-0.002957, +0.018638] | 3.7606% → 3.7919%; 3.7606% → 3.7919% | NO GO: loss gate |
| Passing TDs / ensemble / 2026 / fixed | 1288 / 557 / 33 | +0.008349 [+0.004815, +0.012101] | +0.018568 [+0.009137, +0.028500] | 3.9593% → 3.2773%; 3.9593% → 3.2773% | NO GO: loss gate |
| Completions / baseline / 2025 / pseudo | 2270 / 953 / 79 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 12.3033% → 12.3033%; 12.3033% → 12.3033% | NO GO: loss gate |
| Completions / baseline / 2025 / fixed | 2270 / 953 / 79 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 6.7437% → 6.7437%; 6.7437% → 6.7437% | NO GO: loss gate |
| Completions / baseline / 2026 / pseudo | 1288 / 557 / 33 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 14.5693% → 14.5693%; 14.5693% → 14.5693% | NO GO: loss gate |
| Completions / baseline / 2026 / fixed | 1288 / 557 / 33 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] | 7.3259% → 7.3259%; 7.3259% → 7.3259% | NO GO: loss gate |

Game-line results compare a fixed 50/50 probability blend with actual two-sided no-vig ESPN prices at its retained spread/total. Pushes excluded. Source `close` fields lack independently archived pregame quote timestamps: even a favorable diagnostic CI cannot authorize promotion. No arbitrary 16-point market SD is used. The ridge margin/total distributions have training-only residual SDs and are explicitly research-only.

| Game market / season | n / games / dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | Decision |
|---|---:|---|---|---|---|
| margin / 2025 | 940 / 940 / 79 | -0.005241 [-0.011065, +0.000560] | -0.011047 [-0.023056, +0.000894] | 2.3747% → 7.6494% | market-only: timing uncertified |
| margin / 2026 | 559 / 559 / 32 | -0.013027 [-0.021251, -0.004975] | -0.027530 [-0.044549, -0.010822] | 4.8477% → 8.5844% | market-only: timing uncertified |
| total / 2025 | 947 / 947 / 79 | -0.001093 [-0.004406, +0.002223] | -0.002252 [-0.008957, +0.004445] | 0.5068% → 2.9727% | market-only: timing uncertified |
| total / 2026 | 566 / 566 / 33 | -0.005016 [-0.009011, -0.001028] | -0.010109 [-0.018168, -0.002048] | 2.3420% → 6.2003% | market-only: timing uncertified |

Calibration comparison:

| Reference | ECE | Comparability |
|---|---:|---|
| Current `data/iteration/list_model_calibration.json` at initial inspection | unavailable: 0 legs, null Brier, no ECE | Cannot certify a current live NBA/NHL threshold |
| NBA Wave B daily-line points subset (B_SUMMARY) | 3.4145% incumbent; candidate 4.7162% | 398 rows / 15 games / 2 dates; cohort-specific, not pooled live ECE |
| NHL Wave E promoted split-TOI cohort (E_SUMMARY) | 8.146% → 3.701% | 1,720 affected rows / 18 games / 3 dates; cohort-specific |
| CFB 2026 | See each market/line above | Pseudo/fixed lines, participation-conditioned; not directly comparable to quoted NBA/NHL contracts |

The ECE admission comparator is not established from the available current-live artifact. This is an additional fail-closed blocker, not a relaxation to whichever audit number is easiest to beat.

Inputs actually used: shrunk L3/L5 versus season, prior-ten production, opportunity share/trend, prior missing usage leader and prior QB-leader change proxies, prior opponent role allowance adjusted for player prior production, prior scoring strength, FBS/FCS when season membership is explicit, pace, rest/bye, venue-city travel proxy, home/neutral and prior-team history shrunk across a switch. ESPN usually lacks actual positions, so receiver/rusher role labels are disclosed proxies. Player-level target counts are absent on most box scores; reception share is never labeled target share. Current ESPN offensive roster snapshots bridge player IDs to Saturday teams, including transfers with prior-school history. Roster membership is not confirmed active status. No actual snaps, announced current QB, complete injury report or dedicated transfer registry was acquired; players without three prior market appearances are abstentions.

Odds and weather: raw ESPN open/close/current fields are cached, but untimestamped historical odds are excluded from predictive features. Current Saturday market data is in the game export. Public Open-Meteo forecast responses are cached where coordinates are resolved. Historical merged forecast issue times are uncertified, so forecast weather is missing in the fitted model; observed weather is never substituted. Outdoor-only forecast context is descriptive, not a validated model coefficient. Indoor source metadata is retained with missing flags. These remaining table-stakes gaps are reasons not to admit CFB picks.

Daily exports: `python3 models/v2/cfb/predict_daily.py --date 2026-10-31`; `data/predictions/cfb_2026-10-31.json` uses the NFL-style player/market distribution schema with `inputs`, separate `model_incumbent`, and `admitted_to_picks: false`. `cfb_games_2026-10-31.json` labels market-only probabilities and research margin/total distributions. Players use current ESPN roster IDs where available (365-day history limit), otherwise last-known team participants within 60 days. Ambiguous normalized names and multi-event roster identities are abstentions. Neither source confirms game-day active status. No runtime/registry/list shared hook was added; these exports cannot enter picks through a new CFB hook.

The 99 exported yard quantiles approximate the smoothed 999-quantile research scoring distribution; exact serving-format calibration is not established. Leakage assertions check every feature and training cutoff against the strictly earlier PT date. Shuffled-label diagnostics and any triggered prior-mean ablation are recorded in results; no model choice changes after holdout scoring. Latest school/position publication timestamps and corrected box-score publication times are not independently archived. Historical outputs are retrospective chronological evidence, not prospectively timestamped forecasts.

Validation receipts: `C_PYTEST_initial.log`, `C_PYTEST_final.log`, `C_PYTEST_own.log`. Initial full suite: 1663 passed, 1 skipped, 58 subtests passed. Final outcome is recorded in its receipt. No frozen list, persistent DB, real bet, process, routine, authenticated endpoint, or prohibited shared Python source was edited. No commit/push. Exact created/modified files: `C_FILES_CHANGED.txt`.

Rushing yards is the one family that passes both loss CIs in both test seasons and at both strike types. Its 2026 pseudo-line ECE (3.2777%) is below the cited NBA points (3.4145%) and NHL affected-cohort (3.701%) references, but those are different cohorts, not a certified pooled live threshold. Independently, the preregistered top20 noninferiority gate fails. This is sufficient for NO GO even if those ECE references were accepted. All top20 metrics are in C_TOP20.csv.

| Rushing yards top20 / season / line / side | Hit before → after | Paired 95% gain CI |
|---|---|---|
| 2025 / pseudo / More | 52.761% → 53.731% | [-0.374%, +2.271%] |
| 2025 / pseudo / Less | 60.299% → 63.284% | [+0.983%, +5.001%] |
| 2025 / fixed / More | 41.493% → 42.910% | [+0.261%, +2.577%] |
| 2025 / fixed / Less | 87.239% → 87.463% | [-0.495%, +0.928%] |
| 2026 / pseudo / More | 57.804% → 58.834% | [-1.277%, +3.539%] |
| 2026 / pseudo / Less | 62.779% → 65.866% | [-0.114%, +6.468%] |
| 2026 / fixed / More | 41.509% → 41.681% | [-2.030%, +2.337%] |
| 2026 / fixed / Less | 91.252% → 91.081% | [-1.213%, +0.912%] |

Saturday export verification: 1364 players, 3461 market distributions, 47 games, 1548 explicit abstentions. Distribution mass, ordering, identity and strictly earlier date checks all passed; generic runtime shipped CFB markets = empty.

Final full suite: `1707 passed, 1 skipped, 58 subtests passed in 98.72s (0:01:38)`. Own tests: 10 passed. Actual missing-date CLI exited1 with a message and created no output.

Required full-suite handler tests regenerate shared `data/iteration/list_model_calibration.json` and `.md`, including test-DB metrics; concurrent runs also write these reports. No manual edit or restoration was attempted. These observed test side effects are disclosed in `C_TEST_SIDE_EFFECTS.md` and the manifest. No prohibited shared Python source was edited.
