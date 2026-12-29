# W32 — Dabble line shopping (2026-10-29)

**Paper only; no live display column or ranking tiebreak promoted.** The Less-specific line-edge adjustment worsens both held-out losses. `combo`, daily plan, Less board, routines and processes were not changed. No orders, authenticated requests, Odds API, commits or pushes.

Prior-art check: NEGATIVE_RESULTS.md R-STALE (2026-10-21) and early-staleness game tests were negative/underpowered. This audit tests the narrower untested variant: Dabble strike advantage beyond side×league cal_blend, rather than generic stale-price EV.

| Coverage | N |
|---|---:|
| Graded pregame Dabble observations | 29248 |
| Unique contracts (earliest shown_at/id) | 6223 |
| Contracts with saved book consensus | 4132 |
| Available line-edge feature / nonzero | 1810 / 510 |
| Contracts with multiple strikes at one or more books | 2980 |
| Book probability: direct / transported / unavailable | 3986 / 17 / 2220 |

Pregame requires saved shown_at strictly before event start, excluding placed_in_game flags. Outcomes are win/loss only; voids/pushes are excluded. Identity: event, player, market, side, strike. Missing Model % does **not** remove contracts from the population; missing evidence remains missing at the earliest observation. PT event dates: 2026-10-21: 2747, 2026-10-22: 1222, 2026-10-28: 2254.

Consensus is median of per-book medians of unique saved strikes for the selected side, excluding DFS and Kalshi and quotes captured after shown_at. This is an observable alt-ladder median, **not proof of a sportsbook main line or stale Dabble quote**. Favorability = Dabble minus consensus for Less, reversed for More. A >=1.0-unit threshold is fixed. First-listed-strike-per-book sensitivity finds 1270 favorable contracts versus 749 under the primary definition; main-line identification materially affects classification.

| >=1 unit favorable cohort | N / events | Hit [event-clustered 95% CI] |
|---|---:|---|
| All sides, descriptive | 749 / 37 | 56.48% [52.72%, 60.05%] |
| Less, descriptive | 547 / 37 | 59.41% [54.27%, 64.14%] |
| More, descriptive | 202 / 31 | 48.51% [41.23%, 55.95%] |
| Less, earlier-label training available | 223 / 16 | 54.26% [46.37%, 61.16%] |

Comparisons below use **matched rows** for each probability. Descriptive calibrated values include raw fallback where there is no prior fit. Only the OOS rows represent prior-trained calibration.

| Less >=1 cohort / probability | Matched N | Hit | Mean probability | Hit − probability [95% CI] |
|---|---:|---:|---:|---|
| All descriptive: Model | 185 | 65.41% | 64.91% | 0.50% [-7.35%, 7.85%] |
| All descriptive: Calibrated | 185 | 65.41% | 64.12% | 1.28% [-6.20%, 8.41%] |
| All descriptive: Books at Dabble strike | 492 | 57.11% | 54.12% | 2.99% [-2.16%, 8.08%] |
| OOS: Model | 62 | 59.68% | 67.25% | -7.58% [-19.43%, 3.14%] |
| OOS: Calibrated | 62 | 59.68% | 64.90% | -5.23% [-16.44%, 4.83%] |
| OOS: Books at Dabble strike | 192 | 51.04% | 53.37% | -2.32% [-11.53%, 5.22%] |

Book probability is the equal-book mean of paired over/under no-vig probabilities **at the Dabble strike**. When absent, nearest paired strike is transported by the change in distribution log odds. Direct evidence dominates; transport is model-dependent, not an independently observed market probability. No books or outcomes are fetched.

Feature: `line_edge = P_model(hit at Dabble) - P_model(hit at consensus)`. Equal strikes give zero. For unequal strikes, reconstruct a count NB from saved mean and predictive SD (`SD = abs(projection_margin/projection_margin_sd)`, `r = mean²/(SD²−mean)`); require variance >= mean and reconstructed Dabble probability within 0.02 of saved Model %. Missing moments, inconsistent reconstructions and NFL yardage distributions stay unavailable. This is a **moment-matched approximation**, including aggregate-count markets, not recovery of an archived served PMF. No current model refit or future box score enters the feature.

Walk-forward: expanding PT slates; training dates strictly earlier and graded_at strictly before the **earliest decision in the entire holdout slate**. This deliberately conservative common cutoff leaves Oct 21 and Oct 22 without usable training (some Oct 22 contracts were shown Oct 21 before results). They are descriptive only. The only eligible OOS slate is Oct 28. Cal_blend is rebuilt from all earlier unique model-bearing contracts across venues, with its existing side×league blend/Platt fallback and minimum 60. It is a temporal reconstruction of the current approach, not a replay of a saved historical parameter artifact.

Augmentation: `sigmoid(logit(cal_blend) + beta*line_edge)`, fitted on earlier labeled feature-bearing rows, fixed summed-log-loss ridge penalty `5*beta²`, bounded beta ±20, minimum 60 training rows. Primary target fits beta on Less only; a shared-side slope is diagnostic. Both baselines and candidates score identical available-feature rows; missing features do not get imputed. These are exploratory fixed specifications, not a preregistered experiment.

| Holdout / variant | Train edge N | Test N / events | Brier base → candidate | Brier gain [95% CI] | Log-loss gain [95% CI] |
|---|---:|---:|---|---|---|
| 2026-10-28 / Less-specific (primary) | 550 | 384 / 16 | 0.238374 → 0.238471 | -0.000097 [-0.000182, -0.000016] | -0.000221 [-0.000409, -0.000039] |
| 2026-10-28 / Shared slope, all | 1069 | 741 / 16 | 0.243901 → 0.243999 | -0.000098 [-0.000225, +0.000021] | -0.000222 [-0.000490, +0.000026] |
| 2026-10-28 / Shared slope, Less | 1069 | 384 / 16 | 0.238374 → 0.238539 | -0.000165 [-0.000307, -0.000027] | -0.000376 [-0.000692, -0.000068] |

Gain = baseline loss minus candidate loss; positive is better. Intervals resample full events (3,000 draws, fixed seed), preserving all correlated player/side/strike contracts. They condition on the fitted training model, do not include training-fit uncertainty, and are descriptive without multiplicity adjustment. Only 16 held-out events and one eligible slate limit generalization. No causal stale-line or profitability claim is supported.

**Decision:** fails the every-holdout OOS gate. The apparent favorable Less hit rate does not establish incremental prediction beyond cal_blend. Approximate distributions and ambiguous sportsbook main lines further limit interpretation. Keep the feature in the research artifact only. Next useful variant requires contemporaneous per-book main-line identifiers and frozen served PMFs captured before decisions; do not repeat the same ladder-median test as a new live candidate.

Validation: `python3 -m pytest -q tests/ -p no:cacheprovider` — **1323 passed, 1 skipped, 49 subtests passed** (52.53s). Read-only SQLite URI used; no external requests. Recorder pid 103032 remained running.

Artifacts: `w32_lines.py` (reproduce audit), `w32_report.py`, `W32_results.json` (cohorts, matched comparisons, holdouts), `W32_contracts.json` (frozen row-level evidence, exclusions via nulls), `W32_run.log`, `W32_pytest.log`.
