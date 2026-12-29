# Wave E — NHL missing split TOI and Less selection gates

**PROMOTED: missing split-TOI exposure repair, only slates dated 2026-10-31 onward.** A2 hot-form and A3 Model≥70% gates are **NOT PROMOTED**. Existing lists, snapshots, real bets and the active Oct30 slip directory were not changed or regenerated. No commit/push, process restart, routine edit, execution/paid calls or public fetch was performed.

## Decision and parameters

Fix missing/partial/null/nonfinite/all-zero split reports on positive total TOI by allocating observed total TOI using cumulative observed own split shares strictly before that player-game date; otherwise prior position shares (D vs forward), then league shares, then existing 12/1/1 cold-start prior only if no observations exist. Complete split records, including genuine zero PP/SH, are preserved. Same-date observations and imputed shares never teach priors. No fitted weights/windows, model retraining or holdout-selected parameter. All 2,376 missing-split player-games conserve total TOI; 2,368 use player priors and 8 position priors. Every repaired history row stores a flag and source; daily markets expose fallback-used and count.

Promotion uses the current top_lists tail/presentation path on raw-distribution-matched saved pregame contracts, with captured side no-vig, plus a separate earlier-date cal_blend replay for ranked Less. Tail coefficients were fitted through 2026-04-16 or earlier, preceding every test date; cal_blend folds use strictly earlier PT dates and timely grades. Current means use artifacts trained through 2026-10-19 and only on later feature dates. Whole-game paired bootstrap: 5,000 draws, seed103005, percentile95% CIs. Gains = incumbent loss minus repaired loss. All contracts for a game share bootstrap weight, including alternative strikes/sides. Fit/search uncertainty is not included. No repeated-capture pseudo-replication; native event/player/stat/side/line keys are unique.

Per user’s bug-fix rule, the pooled affected current-live cohort passes both proper-score CIs and no stat/side score cohort is significantly worse. A distribution repair is not a gate; the extra nonworsening-selection requirement applies to A2/A3. Best-N effects remain mixed and are reported below; passing marginal scores is not a promise of improved selected tickets. The declared selector rule requires nonnegative point changes and lower CI bounds for Best5/10/20 in current ranked, historical holdout and pooled checks. Neither gate passes; no rule/threshold was retuned.

## Current live incumbent: affected cohorts, all available strikes

| Cohort | Rows / games / PT dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after |
|---|---:|---|---|---|
| pooled | 1720 / 18 / 3 | +0.01065251 [+0.00196675, +0.01917705] | +0.03110836 [+0.00905387, +0.05462389] | 8.146% → 3.701% |
| points / over | 506 / 18 / 3 | +0.02057702 [+0.00521148, +0.03540787] | +0.06822122 [+0.02024434, +0.11641844] | 14.149% → 7.526% |
| points / under | 352 / 14 / 3 | +0.01718986 [+0.00136651, +0.03371412] | +0.04028053 [+0.00490820, +0.07740008] | 13.782% → 5.355% |
| shots_on_goal / over | 428 / 15 / 2 | +0.00292375 [-0.00592662, +0.01173009] | +0.00703403 [-0.01196253, +0.02559948] | 7.600% → 4.180% |
| shots_on_goal / under | 434 / 15 / 2 | +0.00140128 [-0.00689705, +0.00901111] | +0.00414087 [-0.01366912, +0.02007541] | 6.544% → 4.037% |
| points / over / 0.5 | 363 / 18 / 3 | +0.01843005 [+0.00311451, +0.03497979] | +0.04184826 [+0.00801704, +0.07701782] | 12.961% → 6.726% |
| points / over / 1.5 | 93 / 13 / 2 | +0.03561465 [+0.01443049, +0.06078729] | +0.12766539 [+0.04898730, +0.22642377] | 20.000% → 12.553% |
| points / over / 2.5 | 48 / 10 / 1 | +0.00877234 [-0.00221896, +0.01943960] | +0.15771418 [+0.02245360, +0.29762703] | 14.602% → 12.733% |
| points / over / 3.5 | 2 / 2 / 1 | -0.00568650 [-0.01054417, -0.00082883] | -0.05707164 [-0.08730260, -0.02684068] | 1.314% → 6.715% |
| points / under / 0.5 | 331 / 11 / 2 | +0.01858255 [+0.00256587, +0.03502299] | +0.04292351 [+0.00744533, +0.07905869] | 14.469% → 5.831% |
| points / under / 1.5 | 21 / 9 / 3 | -0.00476147 [-0.05620312, +0.04218406] | -0.00137789 [-0.12013529, +0.14810201] | 15.276% → 15.129% |
| shots_on_goal / over / 0.5 | 184 / 15 / 2 | +0.00128960 [-0.01762162, +0.02155627] | +0.00346032 [-0.03725878, +0.04716399] | 7.324% → 5.489% |
| shots_on_goal / over / 1.5 | 170 / 15 / 2 | +0.00112518 [-0.00986711, +0.01272669] | +0.00252281 [-0.02081307, +0.02719412] | 9.548% → 2.294% |
| shots_on_goal / over / 2.5 | 63 / 14 / 2 | +0.00841648 [-0.00301569, +0.02181325] | +0.02094865 [-0.00573788, +0.05334183] | 14.061% → 9.672% |
| shots_on_goal / over / 3.5 | 11 / 7 / 2 | +0.02659636 [-0.00303326, +0.06640036] | +0.05683853 [-0.00398511, +0.13708235] | 25.274% → 19.632% |
| shots_on_goal / under / 0.5 | 157 / 15 / 2 | -0.00542441 [-0.02715117, +0.01706003] | -0.00990549 [-0.05522657, +0.03800733] | 5.525% → 8.169% |
| shots_on_goal / under / 1.5 | 173 / 15 / 2 | +0.00026555 [-0.01128426, +0.01204758] | +0.00107657 [-0.02357918, +0.02631510] | 3.712% → 2.185% |
| shots_on_goal / under / 2.5 | 83 / 15 / 2 | +0.01359425 [+0.00234542, +0.02720345] | +0.03083313 [+0.00532486, +0.06297056] | 16.731% → 12.496% |
| shots_on_goal / under / 3.5 | 21 / 11 / 2 | +0.01359632 [-0.00947323, +0.04109020] | +0.02890007 [-0.02393897, +0.09172271] | 16.483% → 11.832% |

Pooled Brier 0.23860280 → 0.22795028; log loss 0.67768250 → 0.64657414. Affected test dates: 2026-10-22, 2026-10-28, 2026-10-29. Same-cohort realized hit 49.012% → 49.012% (identical labels, not a selection change). SOG has positive point gains but CIs cross zero on each side; it is covered by the user-authorized pooled/no-significant-harm criterion, not independently claimed significant. One strike-specific cell, points More3.5 (2 rows/2 games/1 date), worsens on both scores: Brier gain−.00568650 CI[−.01054417,−.00082883], log-loss gain−.05707164 CI[−.08730260,−.02684068]. That two-event percentile bootstrap has very limited population support; it is nevertheless an adverse cell, not hidden by the aggregate. The declared no-significant-harm criterion is across each all-strike stat/side cohort; no strike-specific exception is fitted.

## Best5/10/20 outcomes

Primary current-live affected pool (1720 rows/18 games/3 dates):

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 15 / 80.000% → 15 / 80.000%; Δ +0.000pp [+0.000, +0.000] |
| 10 | 25 / 80.000% → 25 / 84.000%; Δ +4.000pp [-6.119, +18.453] |
| 20 | 45 / 84.444% → 45 / 86.667%; Δ +2.222pp [-1.819, +7.586] |

All exact-distribution-matched eligible contracts, including unchanged rows (1735 rows/24 games/3 dates):

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 15 / 100.000% → 15 / 93.333%; Δ -6.667pp [-21.429, +0.000] |
| 10 | 30 / 83.333% → 30 / 83.333%; Δ +0.000pp [-16.514, +14.914] |
| 20 | 60 / 83.333% → 60 / 85.000%; Δ +1.667pp [-1.362, +5.615] |

Ranked Less exact affected pool (earlier-date cal_blend):

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 11 / 100.000% → 11 / 100.000%; Δ +0.000pp [+0.000, +0.000] |
| 10 | 21 / 90.476% → 21 / 95.238%; Δ +4.762pp [-12.500, +26.961] |
| 20 | 41 / 87.805% → 41 / 92.683%; Δ +4.878pp [-0.144, +13.957] |

All ranked Less exact matched contracts, including unchanged rows:

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 15 / 100.000% → 15 / 100.000%; Δ +0.000pp [+0.000, +0.000] |
| 10 | 25 / 92.000% → 25 / 96.000%; Δ +4.000pp [-10.006, +21.429] |
| 20 | 45 / 88.889% → 45 / 93.333%; Δ +4.444pp [-0.115, +12.551] |

Points Less0.5 only, all reconstructed saved contracts (A6 comparison sensitivity):

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 20 / 80.000% → 20 / 80.000%; Δ +0.000pp [-17.282, +13.333] |
| 10 | 40 / 77.500% → 40 / 80.000%; Δ +2.500pp [-1.429, +8.335] |
| 20 | 78 / 79.487% → 78 / 78.205%; Δ -1.282pp [-6.631, +4.831] |

Points Less0.5 only, exact-distribution-matched subset:

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 13 / 92.308% → 13 / 100.000%; Δ +7.692pp [+0.000, +20.000] |
| 10 | 23 / 86.957% → 23 / 91.304%; Δ +4.348pp [-0.238, +11.667] |
| 20 | 43 / 86.047% → 43 / 83.721%; Δ -2.326pp [-12.263, +9.879] |

Wave A’s all-ES diagnostic Best20 79.49%→76.92%, CI[-7.038,+1.617]pp was statistically unresolved. The requested prior-share fallback is a different fixed reconstruction. The broader fixed reconstruction includes419 target rows (two have fewer than5 prior games and are ineligible for the form gate). Its Best20 still falls79.49%→78.21%, delta−1.28pp CI[−6.63,+4.83]; the decrease persists as a statistically unresolved point estimate. The broader affected More/Less points+SOG pool instead rises84.44%→86.67%, delta+2.22pp CI[−1.82,+7.59]. The narrow and broader per-side/pool tables are distinct candidate populations; do not call a CI containing negative values a proof of noninferiority. In the full exact mixed-side pool Best5 falls 100%→93.33% (CI[-21.43,0]pp), while Best20 rises83.33%→85%; the affected pool has unchanged Best5 and improved point estimates at10/20. This is a mixed selection result, not a reason to claim every ranking improved.

## Ranked Less proper scores and calibration

| Cohort | Rows / games / PT dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after |
|---|---:|---|---|---|
| pooled | 786 / 16 / 3 | +0.00942724 [+0.00296650, +0.01515972] | +0.02134874 [+0.00754264, +0.03345611] | 10.813% → 3.464% |
| points / under | 352 / 14 / 3 | +0.00926755 [-0.00094278, +0.02013064] | +0.02035066 [-0.00195394, +0.04458428] | 11.087% → 5.284% |
| shots_on_goal / under | 434 / 15 / 2 | +0.00955675 [+0.00184785, +0.01628987] | +0.02215825 [+0.00577697, +0.03646089] | 10.590% → 2.923% |

All exact per-strike reliability deciles before/after, including empty bins, are in E_RELIABILITY.md. E_LIVE_PATH_RESULTS.json retains absolute Brier/log loss, fixed-cohort hit, selection counts/CIs and all per-strike measurements.

## A2/A3 selectors: unchanged probabilities, changed membership

Paired shared-row Brier and log-loss gains are exactly0 [0,0] for both gates. This does not establish calibration improvement, and is not treated as a failure solely because a pure selector leaves probabilities unchanged. The applicable additional requirement is nonworsening realized Best-N with game-clustered CIs. Historical2024 CV is descriptive, historical2025 is chronological retained-family holdout, and October uses saved current-family contracts; the historical model family is not falsely relabelled as today’s served calibrated incumbent. Pooled figures are descriptive across these different probability sources.

### saved_raw

Eligible 417 rows / 22 games / 4 PT dates; hit 61.631%, ECE 10.454%.

gate70: retained 246 rows, hit 71.545%, ECE 8.967%; removed 171, hit 47.368%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 20 / 75.000% → 15 / 86.667%; Δ +11.667pp [-0.575, +33.333] |
| 10 | 40 / 77.500% → 30 / 86.667%; Δ +9.167pp [-0.311, +25.000] |
| 20 | 78 / 79.487% → 60 / 85.000%; Δ +5.513pp [+0.705, +14.016] |

gate_form: retained 290 rows, hit 67.241%, ECE 9.114%; removed 127, hit 48.819%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 20 / 75.000% → 20 / 80.000%; Δ +5.000pp [-1.429, +17.949] |
| 10 | 40 / 77.500% → 38 / 81.579%; Δ +4.079pp [-4.888, +16.777] |
| 20 | 78 / 79.487% → 68 / 82.353%; Δ +2.866pp [-1.137, +9.425] |

### saved_ranked_calibration

Eligible 417 rows / 22 games / 4 PT dates; hit 61.631%, ECE 8.028%.

gate70: retained 246 rows, hit 71.545%, ECE 5.639%; removed 171, hit 47.368%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 20 / 75.000% → 15 / 86.667%; Δ +11.667pp [-0.575, +33.333] |
| 10 | 40 / 77.500% → 30 / 86.667%; Δ +9.167pp [-0.370, +24.903] |
| 20 | 78 / 79.487% → 60 / 85.000%; Δ +5.513pp [+0.705, +14.082] |

gate_form: retained 290 rows, hit 67.241%, ECE 6.038%; removed 127, hit 48.819%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 20 / 75.000% → 20 / 80.000%; Δ +5.000pp [-1.429, +17.949] |
| 10 | 40 / 77.500% → 38 / 81.579%; Δ +4.079pp [-4.878, +16.705] |
| 20 | 78 / 79.487% → 68 / 82.353%; Δ +2.866pp [-1.111, +9.496] |

### historical_holdout

Eligible 1468 rows / 92 games / 92 PT dates; hit 56.403%, ECE 4.803%.

gate70: retained 55 rows, hit 61.818%, ECE 10.854%; removed 1413, hit 56.192%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 460 / 65.870% → 55 / 61.818%; Δ -4.051pp [-16.561, +7.089] |
| 10 | 920 / 59.891% → 55 / 61.818%; Δ +1.927pp [-10.738, +13.152] |
| 20 | 1463 / 56.528% → 55 / 61.818%; Δ +5.290pp [-7.183, +16.665] |

gate_form: retained 740 rows, hit 60.270%, ECE 5.051%; removed 728, hit 52.473%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 460 / 65.870% → 440 / 65.682%; Δ -0.188pp [-3.461, +3.063] |
| 10 | 920 / 59.891% → 687 / 61.426%; Δ +1.535pp [-1.065, +4.078] |
| 20 | 1463 / 56.528% → 740 / 60.270%; Δ +3.743pp [+0.958, +6.476] |

### historical_cv

Eligible 1434 rows / 96 games / 96 PT dates; hit 51.464%, ECE 3.570%.

gate70: retained 53 rows, hit 66.038%, ECE 9.966%; removed 1381, hit 50.905%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 480 / 58.125% → 51 / 66.667%; Δ +8.542pp [-6.383, +21.460] |
| 10 | 959 / 55.579% → 53 / 66.038%; Δ +10.459pp [-4.332, +22.538] |
| 20 | 1433 / 51.500% → 53 / 66.038%; Δ +14.537pp [-0.623, +26.973] |

gate_form: retained 772 rows, hit 53.627%, ECE 3.940%; removed 662, hit 48.943%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 480 / 58.125% → 471 / 56.263%; Δ -1.862pp [-4.870, +1.223] |
| 10 | 959 / 55.579% → 738 / 54.201%; Δ -1.378pp [-3.674, +0.941] |
| 20 | 1433 / 51.500% → 772 / 53.627%; Δ +2.127pp [-0.133, +4.426] |

### pooled_holdout_saved_raw

Eligible 1885 rows / 114 games / 96 PT dates; hit 57.560%, ECE 3.896%.

gate70: retained 301 rows, hit 69.767%, ECE 9.312%; removed 1584, hit 55.240%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 480 / 66.250% → 70 / 67.143%; Δ +0.893pp [-9.183, +10.025] |
| 10 | 960 / 60.625% → 85 / 70.588%; Δ +9.963pp [+0.128, +18.385] |
| 20 | 1541 / 57.690% → 115 / 73.913%; Δ +16.223pp [+7.597, +22.817] |

gate_form: retained 1030 rows, hit 62.233%, ECE 5.103%; removed 855, hit 51.930%. NOT PROMOTED.

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 480 / 66.250% → 460 / 66.304%; Δ +0.054pp [-3.060, +3.031] |
| 10 | 960 / 60.625% → 725 / 62.483%; Δ +1.858pp [-0.724, +4.370] |
| 20 | 1541 / 57.690% → 808 / 62.129%; Δ +4.439pp [+1.716, +7.048] |

## Broad saved NHL Less selector sensitivity

Target-only selector diagnostics above are complemented by the full resolved NHL Less pool, retaining other markets/strikes unchanged. This is a probability-ranked captured-pool sensitivity, not a replay of every historic Dabble qualification, payout, news or one-game ticket eligibility. No ticket profitability claim.

gate70, 1328 eligible NHL Less contracts:

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 20 / 95.000% → 20 / 95.000%; Δ +0.000pp [+0.000, +0.000] |
| 10 | 40 / 87.500% → 40 / 87.500%; Δ +0.000pp [+0.000, +0.000] |
| 20 | 80 / 86.250% → 80 / 86.250%; Δ +0.000pp [+0.000, +0.000] |

gate_form, 1328 eligible NHL Less contracts:

| N | Selected N / hit before → after; paired game CI |
|---:|---|
| 5 | 20 / 95.000% → 20 / 95.000%; Δ +0.000pp [+0.000, +0.000] |
| 10 | 40 / 87.500% → 40 / 87.500%; Δ +0.000pp [+0.000, +0.000] |
| 20 | 80 / 86.250% → 80 / 86.250%; Δ +0.000pp [+0.000, +0.000] |

## Coverage, archives and source reconciliation

Saved sources before dedup/exclusions: {'pick_log': 3855, 'forecasts': 2982, 'list_snapshots': 3325, 'postmortem_final_board': 734}. Resolved graded skater contracts 2765; evaluated served-feature contracts 2709; exact raw-distribution matches 1735. Mean absolute saved-vs-replay discrepancy 0.00309526, max 0.14848154. Mismatches are excluded from primary proof; reconstructed same-formula sensitivity is kept separately, never repaired by additive probability offsets. Exclusions: {'non_model_source': 408, 'not_pregame': 429, 'unfinished_or_outside_cutoff': 1511, 'ungraded': 681, 'no_v3_feature_consumer_goals': 50, 'no_v3_feature_consumer_assists': 6, 'ambiguous_or_no_native_player': 32}.

Native census: 4149 games; 2376 missing-split positive-TOI player-games, dates2026-10-20 through2026-10-29, no earlier-season missing splits. Archive exact-line contracts14298 (through2026-10-20), player-points C1 panel7379 and SOG C1 panel6556 inspected; 43 archive contracts share a missing own-game split but **0** contracts have a prior missing-split exposure. Own target-game missing exposure cannot affect pregame features. Historical affected n/games/dates=0/0/0; gains/CIs, reliability changes and selection changes are not estimable, not asserted significant or set to favorable zeros. Older retained current-family gate predictions use2024 CV1434 rows and2025 holdout1468 rows;2023 supports training/history only.

Only points and SOG consume these production v3 features. Goals/assists/saves/blocks do not inherit these distributions; evaluated resolved saved goals50/assists6 are outside the feature consumer path. Unmatched goalie props cannot be pretended skater v3 consumers. E_SOURCE_INVENTORY.json documents all data/*.db read-only inventories, accuracy studies, pick_tracking, iteration artifacts, native archives and final Oct29 postmortem. The legacy accuracy study’s599 frozen records were all after start; settlement records add no independent labels. Distinct projection_v4/C1 probabilities and iteration surrogates were not pooled with live current probabilities.

The first extraction missed final-postmortem ladders and some explicit raw/no-vig fields. Correcting source coverage adds217 unique points More contracts,168 exact matches (no native exact-key duplicates); raw/candidate parameters remain fixed. Initial results are retained as E_INITIAL_RESULTS.json / E_INITIAL_LIVE_PATH_RESULTS.json / E_INITIAL_GATE_RESULTS.json and the amendment is recorded in E_PROTOCOL.md. Initial current-tail Brier CI crossed zero; the complete mandatory cohort passes. No preferred feature, threshold or bootstrap setting was selected from holdout. All historical dates have been examined by earlier waves, so this is chronological replay rather than an untouched blind prospective trial.

## Mantha reconstruction

At Oct30 feature cut, raw frozen-bundle mean 0.282933105 → 0.443836040; Less0.5 75.357% → 64.157%. Four missing split exposures repaired. The own-share fallback differs from Wave A’s all-ES diagnostic (.454607946 /63.47%). The separately reported Dabble slip64.1% is not relabelled as the saved75.36% raw forecast. No Oct30 output is regenerated, and this game’s ongoing result is not added to the OOS test.

## Live wiring and rollback

`models/nhl_split_toi.py` has LIVE_FROM=2026-10-31, PROMOTED=True and default-on `NHL_SPLIT_TOI_FALLBACK`. Setting it to0 disables the repair on new builds and selects the retained incumbent distributions at runtime, including warm caches. Setting it to1 cannot override the date boundary. `State()` and undated training builds retain legacy behavior; dated build3 uses the release policy. Fixed states retain a separate incumbent shadow with identical historical observations. Daily payloads store the full `model_incumbent` distribution and fallback metadata; runtime supplies exact-strike incumbent masses; top_lists applies the same presentation transformation to both and retains displayed incumbent separately. Ranked Less row dictionaries preserve metadata and Dabble slip output carries the incumbent field. No selection gate was installed in unders_list/top_lists/slips.

Legacy null/nonfinite split values could not generate a finite old-model forecast. The rollback shadow treats those malformed numeric values as legacy missing=0, without allowing them to crash the repaired build. Ordinary legacy State() behavior is unchanged; cached historical inputs use valid numeric fields or absent records, so shadow parity is exact for the full native history.

## Validation and recommendation

E_LIVE_PARITY.json verifies production shadow/history parity, repaired TOI conservation and the Mantha mean/probability replay. Targeted tests cover complete genuine zero splits, partial/null/nonfinite records, personal/position priors, same/future-date exclusion, slate/switch/release boundaries, full retained incumbent distribution, integer win/push semantics, warm-cache rollback, top_lists propagation and mocked daily builds for Oct30/Oct31/switch-off (temporary output only). Final full-suite result: **1663 passed, 1 skipped, 58 subtests passed in 88.79s (0:01:28)**. Recorded in E_PYTEST_final.log and E_VALIDATION.json.

Recommendation: deploy the bug fix per the standing pooled affected/no-significant-stat-side-harm rule; keep both gates off. Continue forward observation because only18 affected game clusters support the pooled live result, SOG side intervals remain uncertain, and Best-N comparisons are mixed. No claim that removing a handicapping defect guarantees an individual result.

## Files created or modified by Wave E

Exact path manifest: E_FILES_CHANGED.txt. Shared top_lists and ledgers already contained other workers’ changes; Wave E adds only its own incumbent metadata hunks and dated append-only records. The manifest lists touched paths, not ownership of other workers’ edits.

```
data/iteration/CHANGELOG.md
engine/dabble_less_slips.py
models/nhl_split_toi.py
models/v2/nhl/predict_daily.py
models/v2/nhl/v3_features.py
models/v2/runtime.py
research/NEGATIVE_RESULTS.md
research/loop_runs/form_audit_2026-10-30/E_CHANGELOG_ENTRY.txt
research/loop_runs/form_audit_2026-10-30/E_FILES_CHANGED.txt
research/loop_runs/form_audit_2026-10-30/E_GATE_PREDICTIONS.json
research/loop_runs/form_audit_2026-10-30/E_GATE_RESULTS.json
research/loop_runs/form_audit_2026-10-30/E_INITIAL_GATE_RESULTS.json
research/loop_runs/form_audit_2026-10-30/E_INITIAL_LIVE_PATH_RESULTS.json
research/loop_runs/form_audit_2026-10-30/E_INITIAL_RESULTS.json
research/loop_runs/form_audit_2026-10-30/E_INVENTORY.log
research/loop_runs/form_audit_2026-10-30/E_LIVE_PARITY.json
research/loop_runs/form_audit_2026-10-30/E_LIVE_PATH.log
research/loop_runs/form_audit_2026-10-30/E_LIVE_PATH_PREDICTIONS.json
research/loop_runs/form_audit_2026-10-30/E_LIVE_PATH_RESULTS.json
research/loop_runs/form_audit_2026-10-30/E_MISSING_SPLITS.json
research/loop_runs/form_audit_2026-10-30/E_MODEL_RECEIPTS.json
research/loop_runs/form_audit_2026-10-30/E_NEGATIVE_ENTRIES.txt
research/loop_runs/form_audit_2026-10-30/E_PARITY.log
research/loop_runs/form_audit_2026-10-30/E_PREDICTIONS.json
research/loop_runs/form_audit_2026-10-30/E_PRIOR.txt
research/loop_runs/form_audit_2026-10-30/E_PROTOCOL.md
research/loop_runs/form_audit_2026-10-30/E_PYTEST_final.log
research/loop_runs/form_audit_2026-10-30/E_PYTEST_initial.log
research/loop_runs/form_audit_2026-10-30/E_RANKED_LESS_PREDICTIONS.json
research/loop_runs/form_audit_2026-10-30/E_RELIABILITY.md
research/loop_runs/form_audit_2026-10-30/E_RESOLVED_SAVED.json
research/loop_runs/form_audit_2026-10-30/E_RESULTS.json
research/loop_runs/form_audit_2026-10-30/E_RUN.log
research/loop_runs/form_audit_2026-10-30/E_SOURCE_INVENTORY.json
research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md
research/loop_runs/form_audit_2026-10-30/E_VALIDATION.json
research/loop_runs/form_audit_2026-10-30/e_audit.py
research/loop_runs/form_audit_2026-10-30/e_finish.py
research/loop_runs/form_audit_2026-10-30/e_inventory.py
research/loop_runs/form_audit_2026-10-30/e_live_paths.py
research/loop_runs/form_audit_2026-10-30/e_parity.py
research/loop_runs/form_audit_2026-10-30/e_report.py
tests/test_nhl_split_toi_fallback.py
top_lists.py
```
