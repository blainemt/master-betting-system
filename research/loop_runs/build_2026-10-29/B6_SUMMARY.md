Same-game Less dependence is real, but the fitted adjustment does not reliably beat the incumbent. **Paper only; no live lookup or hook.** B6, 2026-10-29.

Fit uses only 2023–24 and 2024–25 seasons; the untouched 2025–26 season is the primary holdout. October 2026 is a separate forward check. Exact cache counts differ from the prompt estimates:

| Sport / sample | Contracts | Games | Dates |
|---|---:|---:|---|
| NBA train | 50,934 | 860 | 2023-10-24 to 2025-04-13 |
| NBA holdout | 24,680 | 432 | 2025-10-21 to 2026-04-12 |
| NBA forward_cache | 0 | 0 | — |
| NBA saved_picks | 779 | 25 | Oct 21–28, 2026 (UTC) |
| NHL train | 6,096 | 201 | 2023-10-10 to 2025-04-17 |
| NHL holdout | 2,924 | 92 | 2025-10-07 to 2026-04-16 |
| NHL forward_cache | 3,846 | 96 | 2026-10-07 to 2026-10-20 |
| NHL saved_picks | 557 | 18 | Oct 21–28, 2026 (UTC) |

All historical contracts have game-specific team identities. Saved picks retain 1,336 contracts / 43 games from 29,123 displayed rows, using the earliest eligible pregame display per player/stat/game, settled strict Under outcomes, and paired same-line, same-book, same-capture-time no-vig quotes. Repeated displays and alternative rungs are removed. Two NBA contracts lack team identity; their non-player relationships remain unknown/independent. NHL ESPN identities are joined from existing cached boxes. No network fetches.

**Pair measurements.** Every distinct same-game contract pair is included. Residual is `Under hit − no-vig Under probability`; correlation is symmetric centered Pearson correlation of the two residual endpoints. Joint lift is `sum(both hits) / sum(p1*p2)`. Intervals resample whole games (2,000 draws), never individual pairs. Pair rows are dependent observations, not independent sample sizes.

| Sport / relationship | Train residual rho | Holdout pairs / games | Holdout residual rho, 95% CI | Holdout joint lift, 95% CI |
|---|---:|---:|---|---|
| NBA same player, different stat | +0.162 | 34,923 / 432 | +0.163 [+0.150, +0.176] | 1.222 [1.193, 1.254] |
| NBA same team, same stat | -0.025 | 79,486 / 432 | -0.025 [-0.032, -0.019] | 1.035 [1.008, 1.064] |
| NBA same team, different stat | -0.001 | 237,169 / 432 | -0.002 [-0.007, +0.003] | 1.058 [1.032, 1.086] |
| NBA opponents, same stat | +0.003 | 89,872 / 429 | +0.004 [-0.002, +0.010] | 1.067 [1.039, 1.094] |
| NBA opponents, different stat | -0.004 | 267,786 / 429 | -0.005 [-0.009, -0.001] | 1.057 [1.028, 1.082] |
| NHL same player, different stat | +0.145 | 1,322 / 92 | +0.158 [+0.104, +0.213] | 1.281 [1.174, 1.393] |
| NHL same team, same stat | +0.076 | 10,613 / 92 | +0.071 [+0.042, +0.100] | 1.204 [1.104, 1.300] |
| NHL same team, different stat | +0.001 | 10,517 / 92 | +0.023 [-0.001, +0.048] | 1.162 [1.070, 1.252] |
| NHL opponents, same stat | -0.014 | 11,659 / 92 | -0.031 [-0.060, -0.004] | 1.131 [1.034, 1.230] |
| NHL opponents, different stat | +0.002 | 11,579 / 92 | -0.012 [-0.038, +0.012] | 1.136 [1.046, 1.234] |

Specific same-player holdout residual correlations: NBA assists + points **+0.085 [+0.059, +0.110]** (5,909 pairs / 432 games); NHL points + SOG **+0.158 [+0.104, +0.215]** (1,322 / 92). NBA points + threes is much stronger, +0.523 [+0.501, +0.543] (5,728 / 431), so one pooled same-player category misses meaningful stat differences. Full train/holdout/October/saved-pick stat-pair tables and all lift CIs are in B6_results.json.

Raw lift exceeds one even for some negatively correlated residuals because book Under marginals are biased low. It must not be interpreted as pure dependence.

**Joint probability test.** Freeze one candidate before holdout: for each sport/relationship fit `lift = 1 + G/(G+50) * sum(residual1*residual2)/sum(p1*p2)` on training only. Multiply independence by the fitted lift for every leg pair, then clip to joint Fréchet bounds. Unknown pairs have lift one. No holdout tuning or fitting on October outcomes. These pairwise products are an approximation, not a fitted multivariate distribution.

Choose up to 12 uniformly sampled distinct contract combinations per game per size 2–6 using deterministic seeds, without outcome or price-edge selection. All methods receive identical combinations and identical marginal probabilities. This measures random same-game Less combos, not a replay of live eligibility/selection. Positive score gain means the candidate is better. Games, not overlapping combos, are the bootstrap units.

| Holdout sport / legs | Combos / games | Brier gain vs independence, 95% CI | Logloss gain vs independence, 95% CI |
|---|---:|---|---|
| NBA / 2 | 5,182 / 432 | -0.000109 [-0.000324, +0.000113] | -0.000301 [-0.000819, +0.000249] |
| NBA / 3 | 5,182 / 432 | +0.000096 [-0.000059, +0.000260] | +0.000463 [-0.000167, +0.001113] |
| NBA / 4 | 5,177 / 432 | +0.000049 [-0.000045, +0.000142] | +0.000462 [-0.000201, +0.001110] |
| NBA / 5 | 5,173 / 432 | +0.000109 [+0.000030, +0.000201] | +0.001271 [+0.000410, +0.002229] |
| NBA / 6 | 5,172 / 431 | +0.000025 [-0.000008, +0.000060] | +0.000584 [-0.000168, +0.001389] |
| NHL / 2 | 1,104 / 92 | +0.000463 [-0.000079, +0.001042] | +0.000999 [-0.000377, +0.002405] |
| NHL / 3 | 1,104 / 92 | +0.000512 [-0.000028, +0.001110] | +0.002186 [+0.000099, +0.004491] |
| NHL / 4 | 1,104 / 92 | +0.000436 [+0.000038, +0.000877] | +0.002330 [-0.000274, +0.005172] |
| NHL / 5 | 1,104 / 92 | +0.000530 [+0.000188, +0.000906] | +0.005580 [+0.002087, +0.009299] |
| NHL / 6 | 1,104 / 92 | +0.000126 [+0.000007, +0.000255] | +0.004137 [+0.001081, +0.007565] |

Pooled 2–6-leg comparisons:

| Sample | Combos / games | Brier gain vs independence, 95% CI | Brier gain vs incumbent, 95% CI | Logloss gain vs incumbent, 95% CI |
|---|---:|---|---|---|
| NBA holdout | 25,886 / 432 | +0.000034 [-0.000035, +0.000110] | +0.000022 [-0.000000, +0.000046] | +0.000114 [-0.000006, +0.000249] |
| NHL holdout | 5,520 / 92 | +0.000414 [+0.000151, +0.000700] | +0.000053 [-0.000010, +0.000116] | +0.000108 [-0.000334, +0.000486] |
| NHL forward_cache | 5,760 / 96 | +0.000170 [-0.000156, +0.000521] | -0.000040 [-0.000150, +0.000075] | -0.000119 [-0.000551, +0.000355] |
| NBA saved_picks | 1,500 / 25 | +0.000032 [-0.000318, +0.000461] | +0.000015 [-0.000129, +0.000160] | +0.000281 [-0.000266, +0.000861] |
| NHL saved_picks | 1,080 / 18 | +0.001123 [-0.000333, +0.002892] | +0.000642 [-0.000218, +0.001756] | +0.002026 [-0.000986, +0.005617] |

For the historical holdout, absolute Brier (independence / candidate / incumbent) is NBA 0.088672 / 0.088639 / 0.088661, NHL 0.103344 / 0.102931 / 0.102984. Absolute logloss is NBA 0.302175 / 0.301680 / 0.301794, NHL 0.347746 / 0.344700 / 0.344808.

Incumbent comparison uses the exact engine.sim correlation_matrix relationship/PSD logic called by engine/parlay.py, data/parlay_corr_v1.json latent correlations, and scrambled Sobol Gaussian draws (8,192 per game) at the same Under marginals. V1 already models the dominant dependence: SP latent rho NBA 0.2566 / NHL 0.2232; same-team/same-stat NBA −0.0391 / NHL +0.1049. Its JSON lift fields are not used by that engine path. Its `through=2026-10-20` overlaps the historical holdout, so historical incumbent comparisons are descriptive, not leakage-free promotion evidence. Saved picks occur after that stated cutoff; even these intervals cross zero. This is a joint-probability component comparison, not a replay of current calibrated live marginals or portfolio selection.

**Marginal-bias sensitivity.** Add each market’s train-only mean Under residual to every marginal for all methods, refit residual lifts on train only, and repeat holdout. NHL Brier gain vs independence +0.000269 [+0.000015, +0.000549]; logloss +0.001867 [+0.000367, +0.003475]. NBA Brier gain +0.000002 [-0.000066, +0.000078]. Dependence survives marginal correction for NHL, but no reliable two-metric incumbent win emerges. Exploratory distinct-player NBA combos actually lose to independence: Brier -0.000029 [-0.000052, -0.000007]. Do not apply a blanket same-game Under boost.

**Totals/pace.** The audited game_lines database contains NFL only; odds_hist prop_lines contains player markets, so there is no historical NBA/NHL total/pace panel for a train/holdout modifier. Recent line_snapshot totals permit a descriptive saved-pick check: latest available sportsbook line before game start, median across sources; Kalshi alt totals excluded. Fixed reporting thresholds are NBA 230 / NHL 6; no threshold or effect is fitted.

| Saved-pick total stratum | Contracts / games | All-pair residual rho, 95% CI |
|---|---:|---|
| nba|low (< threshold / ≥ threshold) | 187 / 6 | +0.008 [-0.030, +0.017] |
| nba|high (< threshold / ≥ threshold) | 567 / 18 | +0.014 [-0.012, +0.042] |
| nhl|low (< threshold / ≥ threshold) | 58 / 2 | -0.019 [-0.056, -0.019] |
| nhl|high (< threshold / ≥ threshold) | 345 / 10 | +0.016 [-0.014, +0.039] |

These 2–18-game strata are underpowered and confounded by player/stat composition; they do not establish a pace effect. No outcome-derived pace proxy is used.

Limitations: fixed-fit CIs omit training-estimation uncertainty; many descriptive cells have no multiple-testing correction; book contracts/settled saved picks are a selected sample; integer pushes are excluded; saved combo leg quotes can come from different pregame times; v1 integration is numerical and its small apparent gains should not be read below that resolution. Predicted joint outcomes and probabilities for holdout/forward/saved samples are saved in B6_predictions.jsonl; the marginal-bias sensitivity is fully reproducible from the runner and cached contracts.

**Validation:** `python3 -m pytest -q tests/ -p no:cacheprovider`: **1,476 passed, 1 skipped, 49 subtests passed** (67.33s). B6’s seven tests cover relationships, probability bounds, deterministic unique sampling, residual/lift estimation, clustered bootstrap, quote pairing, season boundaries, and cached NHL ESPN team joins. Earlier full-suite failures in concurrently edited B1/B5 areas cleared on the final run. B6 did not change those files.

No data/parlay_less_corr_v2.json, PARLAY_LESS_CORR_V2 hook, live probability/ranking/selection changes, frozen-list edits, database writes, paid/authenticated calls, process restarts, commits, or pushes. Prior W35/W44 negative results were read before implementation. Negative result appended to research/NEGATIVE_RESULTS.md. Finished before 15:15 PT.

**Exact files changed/created by B6** (other concurrent jobs’ files are excluded):

- `research/loop_runs/build_2026-10-29/b6_less_corr.py`
- `research/loop_runs/build_2026-10-29/B6_results.json`
- `research/loop_runs/build_2026-10-29/B6_predictions.jsonl`
- `research/loop_runs/build_2026-10-29/B6_run.log`
- `research/loop_runs/build_2026-10-29/B6_pytest.log`
- `research/loop_runs/build_2026-10-29/B6_SUMMARY.md`
- `tests/test_b6_less_corr.py`
- `research/NEGATIVE_RESULTS.md` (append only)
