# Wave H — NBA/NHL calibration and selection, 2026-10-30

**No predictive model or selector promoted. Incumbents retained.** Added probability receipts to future list/slip builds; no probability, ranking, injury gate, distribution, existing list, bet or database changed. Existing Wave E/F correctness fixes were read and left in place.

Chronological saved-route replay, not a fresh blind holdout. H_PREREG.md was written before H scoring; its disclosed coverage amendment separates raw from calibrated pick-log probabilities and reuses completed E gate evidence. Train PT dates are strictly earlier, and training grades must be published before the earliest test capture. Isotonic uses min100 earlier rows/10 games, identity shrink n/(n+500); no fitted candidate was deployed. Gains below are saved receipt loss minus candidate loss, with 5,000 paired whole-game draws, seed103030. Current-live identity is not certified by these historical receipts; NHL split-TOI repair starts Oct31 and old saved forecasts cannot be substituted for that repaired incumbent.

| Item | n / games / PT dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | Decision/status |
|---|---:|---|---|---|---|
| H1 NBA More / pick_log | 810/17/3 | +0.001430 [-0.003181, +0.006088] | +0.001205 [-0.009630, +0.011981] | 6.58% → 5.16% | NOT PROMOTED; joint score gate fails |
| H1 NBA Less / pick_log | 1234/17/3 | +0.002106 [-0.000767, +0.005027] | +0.003494 [-0.002863, +0.009885] | 5.08% → 3.61% | NOT PROMOTED; joint score gate fails |
| H1 NHL More / pick_log | 285/15/2 | -0.000582 [-0.003143, +0.001720] | -0.003772 [-0.010861, +0.002547] | 7.30% → 7.16% | NOT PROMOTED; joint score gate fails |
| H1 NHL Less / pick_log | 294/15/2 | +0.000486 [-0.002061, +0.003205] | -0.002411 [-0.010972, +0.006170] | 10.97% → 11.09% | NOT PROMOTED; joint score gate fails |
| H1 NBA More / pick_log_raw | 810/17/3 | +0.002478 [-0.001829, +0.006921] | +0.003366 [-0.006730, +0.013625] | 7.80% → 4.78% | NOT PROMOTED; joint score gate fails |
| H1 NBA Less / pick_log_raw | 1234/17/3 | +0.003083 [+0.000303, +0.005746] | +0.005166 [-0.001200, +0.011180] | 6.01% → 4.42% | NOT PROMOTED; joint score gate fails |
| H1 NHL More / pick_log_raw | 285/15/2 | +0.000850 [-0.003110, +0.004630] | -0.000427 [-0.010376, +0.009079] | 9.60% → 8.82% | NOT PROMOTED; joint score gate fails |
| H1 NHL Less / pick_log_raw | 294/15/2 | +0.000629 [-0.002191, +0.003291] | -0.003827 [-0.016363, +0.006383] | 13.02% → 12.75% | NOT PROMOTED; joint score gate fails |
| H1 ranked-list isotonic | NBA All100 Less: 1/1/1; other league/side list routes: 0 eligible OOS | single-row gain +.002128; one-game CI is degenerate | single-row gain +.005157; one-game CI is degenerate | 29.28% → 28.91% (see machine result for exact values) | Insufficient independent support; no promotion |
| H2 probability meaning / receipts | 3 future build routes; 5 regression tests | N/A; no probabilities changed | N/A | unchanged | Implemented metadata only; prior integer/provenance bugs already fixed by F |
| H3 NHL new-team market shrink | pick_log 18/13/4 available; 0/0/0 OOS fits | unavailable | unavailable | candidate unavailable | NOT PROMOTED; fewer than25 earlier affected rows; trade flag is a proxy |
| H4 NHL Less .5 ≥70% gate | E recovered raw 419/22/4, retained247; E reconstructed calibrated334 | 0 on retained unchanged probabilities (not a gain) | 0 on retained unchanged probabilities (not a gain) | selection-dependent; full tables below | NOT PROMOTED; top10 shortfalls and noninferiority fails |
| H5 NBA blowout/injury market anchor | 0 timely captured exposure flags in primary contracts | unavailable | unavailable | unavailable | Incomplete/blocked by retained as-of exposure; no B/W36 spec repeated |
| H6 same-game Less dependence | NBA/NHL saved lists and separate pick_log panels | diagnostic only | diagnostic only | marginal calibration confounds independence | Handoff below; no joint-pricing or selector change |

Raw and calibrated pick_log panels overlap; **never sum their n**. Forecast model panels and ranked list routes also overlap. H_RESULTS.json retains each independently. The single-row list CI is not population evidence. No fitted calibrator, kill switch or PROMOTED changelog entry is appropriate for this result.

## Bucket evidence and selection

All available terminal saved raw pick-log contracts, one earliest capture per contract; these are not the particular Oct29 list behind the reported50/52. The high bucket does not generalize across sports or routes.

| Sport/side | Model band | n/games/dates | Saved mean Model | Actual hit | ECE |
|---|---|---:|---:|---:|---:|
| NBA More | 63_85 | 224/25/4 | 71.63% | 67.41% | 8.37% |
| NBA More | 85_plus | 46/11/4 | 89.57% | 86.96% | 8.36% |
| NBA Less | 63_85 | 700/28/4 | 70.57% | 66.14% | 6.70% |
| NBA Less | 85_plus | 93/21/4 | 92.73% | 81.72% | 11.01% |
| NHL More | 63_85 | 17/10/3 | 65.20% | 52.94% | 12.26% |
| NHL More | 85_plus | 0/0/0 | unavailable | unavailable | unavailable |
| NHL Less | 63_85 | 410/29/4 | 71.72% | 64.15% | 7.57% |
| NHL Less | 85_plus | 24/15/4 | 89.02% | 62.50% | 26.52% |

Excluding63–85% at fixed top10/day:

| Route/sport/side | Hit change [game CI] | Dates with insufficient eligible legs | Status |
|---|---|---:|---|
| list:alt50|nba|over | 0.00% [0.00%, 0.00%] | 0 | Unchanged; no evidence for gate |
| list:top100_all|nba|over | 3.27% [-0.83%, 10.16%] | 2 | FAIL / unresolved |
| list:top100_all|nba|under | -0.91% [-10.71%, 0.00%] | 1 | FAIL / unresolved |
| list:top100_all|nhl|over | 0.44% [-13.34%, 10.78%] | 2 | FAIL / unresolved |
| list:top100_all|nhl|under | 5.56% [-23.22%, 24.17%] | 3 | FAIL / unresolved |
| list:top50_props|nba|over | -33.33% [-33.33%, -16.67%] | 2 | FAIL / unresolved |
| list:top50_props|nba|under | 0.00% [-17.40%, 14.77%] | 0 | FAIL / unresolved |
| list:top50_props|nhl|over | 10.00% [-25.00%, 71.43%] | 2 | FAIL / unresolved |
| list:top50_props|nhl|under | 7.29% [-26.60%, 37.93%] | 4 | FAIL / unresolved |
| pick_log|nba|over | -5.00% [-20.51%, 4.58%] | 0 | FAIL / unresolved |
| pick_log|nba|under | -15.00% [-28.20%, -0.25%] | 0 | FAIL / unresolved |
| pick_log|nhl|over | 7.50% [-5.17%, 19.51%] | 0 | FAIL / unresolved |
| pick_log|nhl|under | -12.50% [-34.76%, 8.40%] | 0 | FAIL / unresolved |
| pick_log_raw|nba|over | -5.00% [-20.51%, 4.58%] | 0 | FAIL / unresolved |
| pick_log_raw|nba|under | -5.00% [-13.29%, 0.00%] | 0 | FAIL / unresolved |
| pick_log_raw|nhl|over | 7.50% [-5.57%, 18.78%] | 0 | FAIL / unresolved |
| pick_log_raw|nhl|under | -5.00% [-22.95%, 13.10%] | 0 | FAIL / unresolved |

The monotone isotonic-plus-identity transform preserves within-side rankings, so its eligible-cohort top10 hit deltas are zero. That fact does not rescue failed probability-score CIs or establish the band-exclusion selector.

## NHL points Less .5 gate

| Saved route | All / retained / rejected n | Hit all → retained | ECE all → retained | Top10 hit delta [CI] | Shortfall dates |
|---|---:|---|---|---|---:|
| list:top100_all | 2 / 0 / 2 | 0.00% → unavailable | 52.45% → unavailable | unavailable | 2 |
| pick_log | 32 / 0 / 32 | 46.88% → unavailable | 15.33% → unavailable | unavailable | 4 |
| pick_log_raw | 32 / 1 / 31 | 46.88% → 0.00% | 16.11% → 72.01% | -37.50% [-54.55%, -20.76%] | 4 |
| E_recovered_raw | 419 / 247 / 172 | 61.58% → 71.66% | 10.54% → 8.87% | 9.17% [-0.00%, 24.25%] | 1 |
| E_reconstructed_cal_blend | 334 / 201 / 133 | 59.88% → 70.65% | 10.97% → 7.37% | -1.96% [-8.79%, 0.00%] | 1 |

E panels reuse completed prior evidence, not additional independent rows. E recovered raw top10 rises by9.17pp but CI includes zero and Oct22 cannot fill the required legs. E reconstructed calibrated top10 falls1.96pp. Primary current saved list and pick-log cohorts are reported separately; there are no retained `list:unders` graded rows. A membership gate leaves each retained marginal forecast unchanged, hence same-row paired Brier/log-loss gains are exactly zero; comparing average losses on different membership would be invalid.

## What Model % means

| Route | Actual probability / ranking | Market/participation semantics | Receipt/change |
|---|---|---|---|
| app registry cards | registry.prop_side_prob; daily distribution exact side, legacy fallback | F removes integer push for strict Under from Oct31; injury/provenance policy remains | F already supplies model_incumbent; no new card edit |
| Props50 / All100 | top_lists.model_prob → tail_runtime.adjust → hit_prob; raw_model_prob retained | tail beta or model/market blend; fallback proxy/raw; probability multiplied by estimated participation when known | Added probability_provenance: input, output, transformation, ranking/display field, version, incumbent semantics |
| Ranked Less | parlay_rules.model_probability precedence model_p,p_model,model_prob,hit_prob,p; cal_blend output cal_p ranks | captured exact-side market_nv/fair_prob; conditional/model-only fallback; raw hit_prob remains separate | Added receipt and missing model_incumbent (raw input); existing repair comparator preserved |
| picks.true_prob | logit model/market blend; severe disagreement arithmetic model weight≤.1; model-only fallback capped.62 unless model_calibrated | different estimator from all100 and Less | Read-only; wave H does not own picks.py; provenance table documents semantics |
| Dabble Less slips | cal_blend / earlier-date fitted params → calibrated; one/player and one/game; floor_cal not applied | exact captured no-vig; injury soft gate remains | Added receipt preserving model_raw and upstream model_incumbent; payout/joint work belongs I |
| Kalshi daily-plan combos | scripts.daily_plan.list_a: floor_cal → book_floor.blended → model; stack uses those marginal values | book_floor exact as-of anchor; model_incumbent=p_floor; combo_max_hit explicitly assumes independence | Read-only; not top_lists tail or picks.true_prob; correlation/selector work belongs I |

“Unify” here means explicit provenance and unambiguous fields. Forcing all routes to share a numeric probability would itself be an unvalidated model change. Additive receipts are correctness/observability work, not calibration promotion; they do not require a probability kill switch. No frozen payload is retrofitted. Remaining gap: picks/combos do not yet share this receipt schema, and incumbent fields inherited across different transforms need their named semantics, not a universal numeric interpretation.

## Same-game handoff to wave I

One earliest contract/player/game/route, distinct players only. No repeated ladder pseudo-pairs. Full hit-count PMFs by bundle size and per game are in H_RESULTS.json → dependence → hit_count_by_leg_count/events. These are observed selected groups, not actual Hedge16 tickets.

| Route/sport | games / legs / pairs | Empirical pair Pearson | Centered covariance [game CI] | All hit: observed / independent | All-hit difference CI |
|---|---:|---:|---|---|---|
| list:top100_all|nba | 11/95/379 | +0.064565 | +0.003070 [-0.019751, +0.033641] | 9.09% / 14.73% | -15.46%, 11.52% |
| list:top100_all|nhl | 13/47/136 | -0.036259 | -0.028605 [-0.134855, +0.079298] | 23.08% / 44.58% | -40.18%, -1.13% |
| list:top50_props|nba | 20/78/148 | -0.042026 | -0.038057 [-0.075285, -0.000093] | 20.00% / 25.58% | -22.84%, 14.95% |
| list:top50_props|nhl | 11/26/20 | -0.311805 | -0.041075 [-0.105469, +0.012074] | 27.27% / 49.00% | -44.79%, 3.08% |
| pick_log|nba | 28/556/5308 | +0.015984 | +0.005261 [-0.001009, +0.012221] | 0.00% / 0.01% | -0.01%, -0.01% |
| pick_log|nhl | 29/590/5915 | -0.001497 | +0.000011 [-0.004837, +0.005363] | 0.00% / 0.08% | -0.13%, -0.03% |
| pick_log_raw|nba | 28/556/5308 | +0.015984 | +0.005261 [-0.001009, +0.012221] | 0.00% / 0.01% | -0.01%, -0.01% |
| pick_log_raw|nhl | 29/590/5915 | -0.001497 | +0.000011 [-0.004837, +0.005363] | 0.00% / 0.14% | -0.26%, -0.05% |

Pair counts are not independent sample sizes. Centering uses reporting-cohort market-specific hit rates for diagnostics only, never as a predictive fit. Pair orientation follows capture order. Saved-p independence errors combine marginal miscalibration and dependence; do not infer a pricing haircut or 16-leg payout from these data. Retain the existing one/game Dabble-slip constraint pending validated joint evidence. In particular NHL All100 all-hit23.08% versus independence44.58% is a warning, not an identified causal correlation coefficient.

## Most-recent outcomes and source limits

- Oct30 nhl forecast:nhl_points_v2: 35 terminal contracts in the read-only snapshot.
- Oct30 nhl forecast:nhl_sog_v2: 35 terminal contracts in the read-only snapshot.

Oct30 NHL final401892611 is present through recorder grades; NBA full-game events remained in progress at extraction and contribute no terminal Oct30 rows. A grade from an unfinished game is excluded even if a More already hit. No later settlement or live in-game quote is used as pregame evidence. NBA1Q GRADE_2026-10-30.md still labels its model checks retrospective and grades pending at read time; no 1Q calibration promotion is inferred. First-quarter scaled full-game projections remain unvalidated; the independent research Q1 model is default off.

list_model_calibration.md at initial read reported0 official model-only graded legs, while pick_scorecard.md aggregates77,963 settled picks of mixed source/version/side. Neither aggregate supplies the paired event-row provenance needed here. We recovered actual rows via read-only master.db pick_log/list_snapshots/list_grades/forecasts; deduplicated repeated captures per route and kept locked model forecasts separate. E and F retained research inputs are reused for gate coverage/mover flags. Missing as-of exposure and overwritten daily projections remain blockers. No pseudo lines are manufactured for H ranked tests.

## Verification and scope

Initial full suite:1 failed,1707 passed,1 skipped,58 subtests; failure in test_best20 read a concurrently truncated Dabble JSON board (unowned feed left unchanged). Targeted receipt/list/slip suite:44 passed. Final full suite: **1764 passed,1 skipped,58 subtests passed in97.57s**; receipt H_PYTEST_final.log. Five new tests cover receipt values/field semantics, preserved repair comparator, chronological grade embargo,5000-draw equality, and gate shortfall rejection.

No commits/pushes, paid/authenticated calls, orders/RFQs/bets, public fetches, DB/list/bet writes, live_snipe access, routine/cron edits, or process restarts/kills. No service reload performed; already-imported long-running modules may retain their prior code until the operator’s normal reload. Exact H files are listed in H_FILES_CHANGED.txt.

Next evidence needed: retain pregame current-incumbent and raw/market/transformation receipts plus final grades on additional independent PT dates; capture as-of traded-team spells and NBA risk flags; then rerun the fixed preregistered tests. These are remaining gaps, not claims of closure.

Frozen filesystem list inventory:15 JSON files /191 rows, no embedded win/loss results; no additional gradeable file-only contracts were found. Snapshot grades and linked recorder terminal grades remain the row-level outcome source. H_INPUT_AUDIT.json records this coverage.
