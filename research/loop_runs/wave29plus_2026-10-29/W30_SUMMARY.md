# W30 — Season boundary NBA means (paper only)

**Decision: no live promotion.** No candidate clears every required holdout/comparator. `combo`, runtime models, live calibration files, routines, and processes unchanged. No orders/authenticated requests/Odds API, database writes, commits or pushes.

Precheck: searched NEGATIVE_RESULTS.md before work. Adjacent minutes/role and news-opportunity tests exist; exact season-boundary variant was untested. Used existing public ESPN caches only; no fetches. Both databases were left untouched (only master.db needed, opened with mode=ro).

Protocol: baseline last-10 minutes × last-25 per-minute rates, K=150. Weighted: exponential half-life 3 player games, prior-season weight ×0.25 for minutes. Role: when current-season mean minutes differs ≥20% from prior-season window or team changes, use current-season minutes and same-team/current-season rate history. Shrink: K ∈ {0,50,150,450,1000}, chosen separately by stat on earlier Octobers only; combined applies all three. No candidate selected from test results. Pseudo lines fixed from baseline last-10 mean, shared across candidates.

Historical evaluation merges/deduplicates nba_v2/box and nba_box caches. 2025 dispersion fitted before Oct 2025; 2026 uses shipped v1 r=[2,4,2,4]. Every feature/league rate excludes the target date. Market replay uses primary nba_box history only and unique first pregame contracts (same key/filter as fit_cal_blend.py), saved outcomes/no-vig. Oct 29 UTC rows belong to Oct 28 PT; no graded Oct 29 PT contracts available.

Positive gains favor candidate. Intervals: paired event-clustered bootstrap, 3,000 resamples, 95%; contracts/stat outcomes within event remain together. Intervals are exploratory and not multiplicity-adjusted; few market events limit precision. No ROI claim.

## Coverage

| Cache / cohort | N |
|---|---:|
| primary_rows | 28154 |
| union_rows | 80762 |
| matched_contracts | 2443 |
| PT 2026-10-21 graded matched contracts | 1270 |
| PT 2026-10-22 graded matched contracts | 133 |
| PT 2026-10-28 graded matched contracts | 1040 |
| PT 2026-10-29 graded matched contracts | 0 |

Excluded unique NBA contracts: `{'missing_box_or_history': 179, 'unsupported_market': 853}`. Unsupported markets include composite props; no probabilities fabricated. Existing missing-history exclusions limit scope.

## Season-start pseudo lines

| October | Variant | Contracts / events | Baseline Brier | Candidate Brier | Brier gain [95% CI] | Log-loss gain |
|---|---|---:|---:|---:|---|---:|
| 2025 | weighted | 6140 / 75 | 0.22909 | 0.22273 | +0.00637 [+0.00353, +0.00931] | +0.01379 |
| 2025 | role | 6140 / 75 | 0.22909 | 0.22735 | +0.00175 [-0.00228, +0.00572] | -0.00419 |
| 2025 | shrink | 6140 / 75 | 0.22909 | 0.22717 | +0.00193 [+0.00106, +0.00283] | +0.00520 |
| 2025 | combined | 6140 / 75 | 0.22909 | 0.22454 | +0.00455 [+0.00031, +0.00884] | +0.00293 |
| 2026 | weighted | 5632 / 68 | 0.22438 | 0.21928 | +0.00510 [+0.00225, +0.00790] | +0.01161 |
| 2026 | role | 5632 / 68 | 0.22438 | 0.22308 | +0.00131 [-0.00254, +0.00494] | -0.00572 |
| 2026 | shrink | 5632 / 68 | 0.22438 | 0.22317 | +0.00121 [+0.00052, +0.00191] | +0.00336 |
| 2026 | combined | 5632 / 68 | 0.22438 | 0.22155 | +0.00284 [-0.00107, +0.00662] | -0.00164 |

## Main-line Less market holdouts

Matched replay controls for cache coverage/as-of rates. Saved comparator additionally checks actual historical model probabilities. Calibrators are refitted using strictly earlier PT slates with official fit/apply functions; no all-data calibrator scores its training observations. First slate can use earlier Oct 20 data when available.

| PT slate | Variant | Stage | Under contracts / events | Brier gain [95% CI] | Log-loss gain |
|---|---|---|---:|---|---:|
| 2026-10-21 | weighted | raw_replay | 840 / 11 | -0.00226 [-0.00532, +0.00102] | -0.00488 |
| 2026-10-21 | role | raw_replay | 840 / 11 | +0.00000 [+0.00000, +0.00000] | +0.00000 |
| 2026-10-21 | shrink | raw_replay | 840 / 11 | +0.00195 [+0.00035, +0.00355] | +0.00417 |
| 2026-10-21 | combined | raw_replay | 840 / 11 | -0.00036 [-0.00353, +0.00322] | -0.00072 |
| 2026-10-22 | weighted | raw_replay | 79 / 2 | -0.00578 [-0.00610, -0.00545] | -0.01132 |
| 2026-10-22 | weighted | refit_cal | 79 / 2 | -0.00376 [-0.00485, -0.00269] | -0.00808 |
| 2026-10-22 | role | raw_replay | 79 / 2 | -0.01047 [-0.01550, -0.00531] | -0.02057 |
| 2026-10-22 | role | refit_cal | 79 / 2 | -0.00233 [-0.00488, +0.00029] | -0.00443 |
| 2026-10-22 | shrink | raw_replay | 79 / 2 | +0.00182 [-0.00015, +0.00384] | +0.00294 |
| 2026-10-22 | shrink | refit_cal | 79 / 2 | +0.00241 [+0.00139, +0.00346] | +0.00541 |
| 2026-10-22 | combined | raw_replay | 79 / 2 | -0.01212 [-0.01970, -0.00434] | -0.02369 |
| 2026-10-22 | combined | refit_cal | 79 / 2 | -0.00347 [-0.00552, -0.00137] | -0.00681 |
| 2026-10-28 | weighted | raw_replay | 655 / 12 | +0.00500 [-0.00079, +0.01208] | +0.00997 |
| 2026-10-28 | weighted | refit_cal | 655 / 12 | +0.00141 [-0.00100, +0.00430] | +0.00270 |
| 2026-10-28 | role | raw_replay | 655 / 12 | -0.00007 [-0.01039, +0.01162] | -0.00673 |
| 2026-10-28 | role | refit_cal | 655 / 12 | +0.00129 [-0.00255, +0.00587] | +0.00304 |
| 2026-10-28 | shrink | raw_replay | 655 / 12 | +0.00048 [-0.00143, +0.00233] | +0.00026 |
| 2026-10-28 | shrink | refit_cal | 655 / 12 | +0.00015 [-0.00081, +0.00104] | +0.00068 |
| 2026-10-28 | combined | raw_replay | 655 / 12 | +0.00083 [-0.00826, +0.01176] | -0.00284 |
| 2026-10-28 | combined | refit_cal | 655 / 12 | +0.00165 [-0.00199, +0.00622] | +0.00405 |
| 2026-10-21 | weighted | vs_saved_raw | 840 / 11 | -0.00377 [-0.01120, +0.00488] | -0.00403 |
| 2026-10-21 | role | vs_saved_raw | 840 / 11 | -0.00150 [-0.01087, +0.00847] | +0.00085 |
| 2026-10-21 | shrink | vs_saved_raw | 840 / 11 | +0.00044 [-0.00847, +0.00985] | +0.00502 |
| 2026-10-21 | combined | vs_saved_raw | 840 / 11 | -0.00186 [-0.00886, +0.00616] | +0.00013 |
| 2026-10-22 | weighted | vs_saved_raw | 79 / 2 | -0.01087 [-0.02068, -0.00131] | -0.02663 |
| 2026-10-22 | weighted | vs_saved_refit | 79 / 2 | -0.00032 [-0.00180, +0.00113] | -0.00079 |
| 2026-10-22 | role | vs_saved_raw | 79 / 2 | -0.01557 [-0.02054, -0.01071] | -0.03588 |
| 2026-10-22 | role | vs_saved_refit | 79 / 2 | +0.00024 [-0.00032, +0.00082] | +0.00065 |
| 2026-10-22 | shrink | vs_saved_raw | 79 / 2 | -0.00327 [-0.01139, +0.00464] | -0.01237 |
| 2026-10-22 | shrink | vs_saved_refit | 79 / 2 | +0.00297 [+0.00239, +0.00354] | +0.00624 |
| 2026-10-22 | combined | vs_saved_raw | 79 / 2 | -0.01721 [-0.01957, -0.01491] | -0.03900 |
| 2026-10-22 | combined | vs_saved_refit | 79 / 2 | -0.00023 [-0.00088, +0.00044] | -0.00032 |
| 2026-10-28 | weighted | vs_saved_raw | 655 / 12 | +0.00249 [-0.00350, +0.00977] | +0.00444 |
| 2026-10-28 | weighted | vs_saved_refit | 655 / 12 | +0.00021 [-0.00127, +0.00195] | +0.00018 |
| 2026-10-28 | role | vs_saved_raw | 655 / 12 | -0.00258 [-0.01309, +0.01031] | -0.01226 |
| 2026-10-28 | role | vs_saved_refit | 655 / 12 | +0.00051 [-0.00256, +0.00411] | +0.00143 |
| 2026-10-28 | shrink | vs_saved_raw | 655 / 12 | -0.00204 [-0.00709, +0.00333] | -0.00527 |
| 2026-10-28 | shrink | vs_saved_refit | 655 / 12 | -0.00062 [-0.00241, +0.00108] | -0.00137 |
| 2026-10-28 | combined | vs_saved_raw | 655 / 12 | -0.00168 [-0.01111, +0.00991] | -0.00836 |
| 2026-10-28 | combined | vs_saved_refit | 655 / 12 | +0.00082 [-0.00211, +0.00442] | +0.00216 |

Both-side counts, losses and uncertainty are retained in W30_results.json (not just the Less subset).

Oct 21 is the calibration seed slate: there is no earlier fitted calibration holdout in the matched cohort. It is reported raw, not mislabelled as calibrated OOS. Oct 22 has only two matched NBA events.

## Calibration gate

Official scripts.fit_cal_blend walk_forward/fit/apply run in memory; main() intentionally avoided because it writes live params. Full gate preserves other sports and unmatched contracts; replaces matched NBA raw predictions only. Gate requires Brier AND log loss improvement vs own raw on every forward slate. Passing this gate alone does not establish superiority to the current calibrated approach.

| Variant | Full official refit gate | NBA-only refit gate | All required comparisons |
|---|---|---|---|
| baseline | True | True | comparator |
| weighted | True | True | False |
| role | True | True | False |
| shrink | True | True | False |
| combined | True | True | False |

## Tuning provenance

| Holdout | Prior train player-games | Earlier-October tuning player-games | Last training date | K shrink (PTS/REB/AST/3PM) | K combined |
|---|---:|---:|---|---|---|
| 2025 | 50561 | 1469 | 2025-04-13 | [50, 50, 50, 50] | [50, 50, 50, 50] |
| 2026 | 76866 | 3004 | 2026-04-13 | [50, 50, 50, 50] | [50, 50, 50, 50] |

Tests: `python3 -m pytest -q tests/ -p no:cacheprovider`; **1317 passed, 1 skipped, 49 subtests passed** (82.92s); see W30_pytest.log.

Artifacts: w30_season.py (reproducible offline runner), w30_report.py, W30_params.json, W30_results.json (all metrics/95% CIs/gates), W30_market_replay.json (saved and reconstructed probabilities), W30_run.log.

Limitations: October 2025/2026 and historical coefficients have been examined in earlier research; this is a temporally honest replay, not a fresh blind confirmation. No archived pregame roster feed is required: role detection uses only observed earlier games and cannot anticipate a trade/new role before its first appearance. Same-day rest/DNPs and unsupported players are not invented. New October 29 PT grades and fresh forward slates are still needed.
