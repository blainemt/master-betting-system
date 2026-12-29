# B2 — archive Less calibration and fixed big-gap caps (2026-10-29)

**Paper only. No pooled candidate beats the date-refit incumbent on both losses with 95% CIs excluding zero. No engine, probability, ranking, selection or flag change was made.**

Fixed per-league × market logistic calibration of logit(book Under), monotone slope, identity-centered slope ridge=1. Fit only seasons 2023–24/2024–25, validate season 2025–26, then freeze those curves for October 2026. No holdout tuning or cap selection. Integer pushes excluded. All deltas below are candidate minus comparator: negative is better. 5,000 paired whole-game bootstrap draws, seed 102902; marginal percentile 95% CIs. Reused October dates are chronological OOS, not fresh blind evidence.

| Saved date | Saved Less | Explicit NV + supported archive market | Evaluated | Training rows / max date |
|---|---:|---:|---:|---|
| 2026-10-21 | 1357 | 93 | 0 | 0 / none |
| 2026-10-22 | 408 | 185 | 185 | 2036 / 2026-10-21 |
| 2026-10-28 | 937 | 376 | 376 | 2781 / 2026-10-22 |

Only explicit saved `market_nv` enters the paired cohort; fair_prob fallback is retained solely inside the incumbent training procedure to match X3. Oct21 has no earlier saved-model fit, so its 93 otherwise eligible contracts are not scored against an invented incumbent. No other graded saved-model slate (including Oct23) is available. Paired OOS: 561 contracts / 30 games; Oct22 185/14, Oct28 376/16. This is narrower than all 1,345 saved-model Less rows on those two dates.

Incumbent uses X3’s exact date/grade embargo and `fit_cal_blend.fit/apply`; archive-input candidate keeps those fitted coefficients and substitutes the calibrated book input. Honest uses `best20.honest` with original normalized stat names, exact Under fallback cohorts, pick_log plus official graded snapshot history, earlier PT slate dates and grades strictly before earliest holdout capture. Over-only soft-leg history cannot enter any Under cohort and is not read. Snapshot selection is read directly, avoiding `daily_top50.ensure` writes.

Archive holdout versus raw book (no October 2026 rows in this stage):

| League / market | Train n | Holdout n / games | Brier Δ [95% CI] | Logloss Δ [95% CI] |
|---|---:|---:|---:|---:|
| nba|player_assists | 12746 | 5913 / 432 | -0.000230 [-0.000534, +0.000099] | -0.000459 [-0.001084, +0.000209] |
| nba|player_points | 13196 | 6591 / 432 | -0.000057 [-0.000477, +0.000387] | -0.000083 [-0.000943, +0.000823] |
| nba|player_rebounds | 13129 | 6440 / 432 | -0.000279 [-0.000797, +0.000224] | -0.000570 [-0.001627, +0.000453] |
| nba|player_threes | 11863 | 5736 / 432 | -0.000391 [-0.000976, +0.000186] | -0.000824 [-0.002092, +0.000425] |
| nhl|player_points | 3155 | 1537 / 92 | -0.001283 [-0.002189, -0.000349] | -0.002704 [-0.004610, -0.000752] |
| nhl|player_shots_on_goal | 2941 | 1387 / 92 | -0.000306 [-0.001644, +0.001136] | -0.000621 [-0.003328, +0.002311] |

Only NHL points clears both archive loss CIs; that compares with raw book, not the live model. The six curves are all retained under the fixed protocol.

Pooled October results versus date-refit cal_blend:

| Candidate | n / games | Brier Δ [95% CI] | Logloss Δ [95% CI] |
|---|---:|---:|---:|
| base | 561 / 30 | +0.000000 [+0.000000, +0.000000] | +0.000000 [+0.000000, +0.000000] |
| book_cal | 561 / 30 | +0.000330 [-0.004572, +0.004863] | -0.000122 [-0.010678, +0.009511] |
| blend_archive | 561 / 30 | +0.000909 [-0.000056, +0.001944] | +0.002100 [+0.000030, +0.004289] |
| honest | 561 / 30 | -0.000779 [-0.004768, +0.002708] | -0.002172 [-0.011547, +0.005952] |
| base_cap05 | 561 / 30 | -0.000711 [-0.002666, +0.000921] | -0.002385 [-0.007213, +0.001664] |
| base_cap10 | 561 / 30 | -0.001067 [-0.002588, +0.000051] | -0.003079 [-0.007306, +0.000085] |
| book_cal_cap05 | 561 / 30 | +0.000330 [-0.004572, +0.004863] | -0.000122 [-0.010678, +0.009511] |
| book_cal_cap10 | 561 / 30 | +0.000330 [-0.004572, +0.004863] | -0.000122 [-0.010678, +0.009511] |
| blend_archive_cap05 | 561 / 30 | +0.000287 [-0.002024, +0.002256] | -0.000127 [-0.005770, +0.004615] |
| blend_archive_cap10 | 561 / 30 | -0.000154 [-0.002009, +0.001403] | -0.000991 [-0.005957, +0.003011] |
| honest_cap05 | 561 / 30 | -0.000283 [-0.003264, +0.002397] | -0.001310 [-0.008211, +0.004833] |
| honest_cap10 | 561 / 30 | -0.000686 [-0.004044, +0.002300] | -0.001953 [-0.009925, +0.005015] |

The +10pp cap on cal_blend improves both losses on Oct28 alone (Brier −0.001009 [−0.002369,−0.000119]; logloss −0.003011 [−0.007335,−0.000258]), but Oct22 and pooled CIs cross zero. This isolated result is insufficient to promote. Both predeclared caps remain reported; neither is selected. Honest caps do not improve pooled Honest itself with confidence; see detailed comparator tables.

Big-gap support (raw Model minus raw book):

| Date | Gap | n / games | Honest stated | Hit |
|---|---|---:|---:|---:|
| Oct22 | ≥10pp | 34 / 10 | 67.3% | 73.5% |
| Oct28 | ≥10pp | 133 / 16 | 67.2% | 65.4% |
| Pooled | ≥10pp | 167 / 26 | 67.2% | 67.1% |
| Oct22 | ≥15pp | 13 / 6 | 68.2% | 76.9% |
| Oct28 | ≥15pp | 76 / 14 | 67.7% | 61.8% |
| Pooled | ≥15pp | 89 / 20 | 67.8% | 64.0% |

Against uncapped Honest itself, +5pp cap pooled Brier Δ+0.000496 [−0.002419,+0.003273], logloss +0.000862 [−0.005699,+0.007119]; +10pp cap Brier +0.000093 [−0.001138,+0.001258], logloss +0.000219 [−0.002637,+0.003041]. Thus better-looking mean calibration after capping does not establish better forecast loss.

Pooled reliability (candidate-defined bands; changing membership is descriptive, not a paired policy win):

| Candidate | Band | n / games | Stated | Hit | Hit minus stated 95% CI |
|---|---|---:|---:|---:|---|
| base | 70%-80% | 53 / 16 | 73.1% | 73.6% | [-11.7pp, +11.5pp] |
| base | 80%-90% | 11 / 6 | 81.7% | 63.6% | [-44.4pp, +8.0pp] |
| book_cal | 70%-80% | 21 / 16 | 72.4% | 71.4% | [-17.1pp, +15.9pp] |
| book_cal | 80%-90% | 0 / 0 | — | — | not estimable |
| blend_archive | 70%-80% | 63 / 23 | 73.2% | 68.3% | [-16.9pp, +5.4pp] |
| blend_archive | 80%-90% | 11 / 6 | 81.9% | 63.6% | [-44.4pp, +7.9pp] |
| honest | 70%-80% | 82 / 24 | 73.9% | 72.0% | [-11.1pp, +7.3pp] |
| honest | 80%-90% | 1 / 1 | 82.3% | 0.0% | not estimable (<2 games) |
| base_cap05 | 70%-80% | 25 / 16 | 72.6% | 76.0% | [-13.0pp, +17.8pp] |
| base_cap05 | 80%-90% | 1 / 1 | 80.3% | 100.0% | not estimable (<2 games) |
| base_cap10 | 70%-80% | 38 / 17 | 72.5% | 71.1% | [-13.7pp, +10.8pp] |
| base_cap10 | 80%-90% | 3 / 3 | 81.4% | 66.7% | [-80.9pp, +19.7pp] |
| honest_cap05 | 70%-80% | 31 / 21 | 73.2% | 71.0% | [-17.0pp, +11.1pp] |
| honest_cap05 | 80%-90% | 0 / 0 | — | — | not estimable |
| honest_cap10 | 70%-80% | 50 / 23 | 73.1% | 68.0% | [-15.6pp, +5.9pp] |
| honest_cap10 | 80%-90% | 1 / 1 | 80.9% | 0.0% | not estimable (<2 games) |

80–90% support is too sparse for a strong calibration claim (incumbent 11 contracts / six games; Honest one contract / one game). Caps trigger only for raw model minus raw book ≥10pp, and can only lower a candidate. The archive book candidate’s own caps are mathematically unchanged. All candidate/date/gap≥10/gap≥15 paired scores versus both cal_blend and Honest, reliability bands and grade cutoff audits are in B2_results.json and B2_TABLES.md. Predictions retain IDs for audit.

Validation: five B2 tests cover curve orientation/identity, cap threshold/no-raise, grade/date embargo, paired whole-game bootstrap and history exclusion. The existing best20 min-honest unit test depended on the mutable live Dabble cache; its two build calls now pass `board_check=False` to isolate the filter under test. No shared runtime file was edited. Two further test fixtures were isolated from mutable production inputs: the haircut test now uses synthetic temporary combo records/output; the injury-gate test’s in-memory schemas include columns/table read by the concurrent B1 book-index addition. The initial haircut test regenerated its tracked calibration artifact; its previously clean bytes were restored before rerunning. **Required full suite: 1,476 passed, 1 skipped, 49 subtests passed in 69.24s** (`python3 -m pytest -q tests/ -p no:cacheprovider`; B2_pytest_final.log). Focused checks: 42 passed.

Exact files created/changed by B2 (operator commits; no commit or push performed):

- research/loop_runs/build_2026-10-29/b2_less_archive.py
- research/loop_runs/build_2026-10-29/B2_archive.json
- research/loop_runs/build_2026-10-29/B2_results.json
- research/loop_runs/build_2026-10-29/B2_predictions.json
- research/loop_runs/build_2026-10-29/B2_TABLES.md
- research/loop_runs/build_2026-10-29/B2_SUMMARY.md
- research/loop_runs/build_2026-10-29/B2_run.log
- research/loop_runs/build_2026-10-29/B2_pytest.log
- research/loop_runs/build_2026-10-29/B2_pytest_final.log
- tests/test_b2_less_archive.py
- tests/test_best20.py (two test-call arguments only)
- tests/test_floor_cal.py (temporary synthetic haircut fixture)
- tests/test_injury_gate.py (in-memory schema fixture only)
- research/NEGATIVE_RESULTS.md (dated append only)

Reproduce: `python3 research/loop_runs/build_2026-10-29/b2_less_archive.py`. Database access uses URI mode=ro; no network calls, paid calls, orders/RFQs/authentication, process changes, frozen-list writes or protected-path edits. Existing unrelated workspace changes are outside this manifest.
