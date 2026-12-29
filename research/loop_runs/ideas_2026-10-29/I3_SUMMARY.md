# I3 — NFL alt game-line probabilities

**Empirical residuals modestly beat Normal for NFL spreads; buckets add no clear benefit, and totals are statistically tied. About 10–11 extra points are needed for modeled 80% legs; no lookup reaches 90% within +14.** Paper only; no model promoted or price edge established.

## Findings

**Spread:** lowest descriptive Brier on the common three-model soft zone is `c_bucket_empirical`. 3,028 distinct test games; 4,452 push contracts excluded.

| Candidate | Contracts in own 70–97% zone | Brier | Logloss | Stated | Hit |
|---|---:|---:|---:|---:|---:|
| a_normal | 88,393 | 0.15109 | 0.47822 | 78.54% | 81.22% |
| b_empirical | 93,879 | 0.15381 | 0.48414 | 79.12% | 80.66% |
| c_bucket_empirical | 94,739 | 0.15421 | 0.48498 | 79.16% | 80.57% |

| Candidate (same contracts) | n | Brier | Logloss |
|---|---:|---:|---:|
| a_normal | 87,335 | 0.15049 | 0.47685 |
| b_empirical | 87,335 | 0.15014 | 0.47580 |
| c_bucket_empirical | 87,335 | 0.15008 | 0.47561 |

Paired differences below use the intersection of each pair’s 70–97% zones, so both models score the same contracts. Negative favors the first model.

| Comparison | Δ Brier | Game-cluster 95% CI | Contracts / games |
|---|---:|---|---:|
| b_empirical_minus_a_normal | -0.00034 | [-0.00054, -0.00015] | 88,393 / 3,028 |
| c_bucket_empirical_minus_b_empirical | -0.00006 | [-0.00028, +0.00016] | 91,434 / 3,028 |

| Candidate | Probability band | Stated | Hit | n |
|---|---|---:|---:|---:|
| a_normal | 70%–80% | 75.07% | 77.75% | 50,021 |
| a_normal | 80%–85% | 82.49% | 85.23% | 31,015 |
| a_normal | 85%–90% | 85.48% | 87.90% | 7,357 |
| a_normal | 90%–95% | — | — | 0 |
| a_normal | 95%–97% | — | — | 0 |
| b_empirical | 70%–80% | 75.10% | 76.41% | 47,709 |
| b_empirical | 80%–85% | 82.50% | 84.36% | 35,706 |
| b_empirical | 85%–90% | 85.93% | 87.37% | 10,464 |
| b_empirical | 90%–95% | — | — | 0 |
| b_empirical | 95%–97% | — | — | 0 |
| c_bucket_empirical | 70%–80% | 75.04% | 76.28% | 48,045 |
| c_bucket_empirical | 80%–85% | 82.42% | 84.11% | 33,643 |
| c_bucket_empirical | 85%–90% | 85.92% | 87.27% | 13,051 |
| c_bucket_empirical | 90%–95% | — | — | 0 |
| c_bucket_empirical | 95%–97% | — | — | 0 |

95+ is restricted to 95–97% by the requested soft-zone ceiling. All-strike and common-three-model-zone metrics are in JSON.

**Total:** lowest descriptive Brier on the common three-model soft zone is `a_normal`. 3,028 distinct test games; 4,390 push contracts excluded.

| Candidate | Contracts in own 70–97% zone | Brier | Logloss | Stated | Hit |
|---|---:|---:|---:|---:|---:|
| a_normal | 86,685 | 0.16124 | 0.50170 | 78.48% | 79.45% |
| b_empirical | 87,729 | 0.16202 | 0.50344 | 78.70% | 79.31% |
| c_bucket_empirical | 88,589 | 0.16244 | 0.50435 | 78.64% | 79.22% |

| Candidate (same contracts) | n | Brier | Logloss |
|---|---:|---:|---:|
| a_normal | 85,427 | 0.16051 | 0.50008 |
| b_empirical | 85,427 | 0.16057 | 0.50020 |
| c_bucket_empirical | 85,427 | 0.16056 | 0.50015 |

Paired differences below use the intersection of each pair’s 70–97% zones, so both models score the same contracts. Negative favors the first model.

| Comparison | Δ Brier | Game-cluster 95% CI | Contracts / games |
|---|---:|---|---:|
| b_empirical_minus_a_normal | +0.00007 | [-0.00020, +0.00035] | 86,685 / 3,028 |
| c_bucket_empirical_minus_b_empirical | -0.00001 | [-0.00024, +0.00021] | 86,237 / 3,028 |

| Candidate | Probability band | Stated | Hit | n |
|---|---|---:|---:|---:|
| a_normal | 70%–80% | 75.26% | 76.21% | 50,721 |
| a_normal | 80%–85% | 82.64% | 83.60% | 31,139 |
| a_normal | 85%–90% | 85.38% | 86.80% | 4,825 |
| a_normal | 90%–95% | — | — | 0 |
| a_normal | 95%–97% | — | — | 0 |
| b_empirical | 70%–80% | 75.26% | 76.01% | 50,761 |
| b_empirical | 80%–85% | 82.57% | 83.09% | 28,973 |
| b_empirical | 85%–90% | 86.50% | 86.55% | 7,995 |
| b_empirical | 90%–95% | — | — | 0 |
| b_empirical | 95%–97% | — | — | 0 |
| c_bucket_empirical | 70%–80% | 75.22% | 75.92% | 52,557 |
| c_bucket_empirical | 80%–85% | 82.48% | 83.09% | 25,941 |
| c_bucket_empirical | 85%–90% | 86.54% | 86.51% | 10,063 |
| c_bucket_empirical | 90%–95% | 90.21% | 78.57% | 28 |
| c_bucket_empirical | 95%–97% | — | — | 0 |

95+ is restricted to 95–97% by the requested soft-zone ceiling. All-strike and common-three-model-zone metrics are in JSON.

## Lookup (descriptive best per market; trained through 2025)

Positive cushion k changes home handicap S to S+k, or total T to T−k for an over. Values are conditional on no push, not a binary contract’s strict-win probability.

| Market / main close | +3 cushion | +5 | +7 | +10 | +14 | First ≥80% | ≥85% | ≥90% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| spread -3 | 60.0% | 65.9% | 72.2% | 80.2% | 87.2% | 10.0 | 13.0 | >14 |
| spread -7 | 60.0% | 65.9% | 72.2% | 80.2% | 87.2% | 10.0 | 13.0 | >14 |
| spread -10 | 59.0% | 65.5% | 72.5% | 80.1% | 88.3% | 10.0 | 12.0 | >14 |
| total 44 | 59.1% | 64.9% | 70.4% | 77.8% | 85.8% | 11.0 | 14.0 | >14 |

Full half-point lookup is in JSON. These are model estimates, not guaranteed calibrated probabilities. The lookup candidate was selected descriptively on these test seasons; there is no independent post-selection holdout.

## Method and limits

- Fixed expanding-window train/test: 1999 onward, test each season 2015–2025, 56 offsets (−14…−0.5 and +0.5…+14), both directions, spread and total. Only nflverse documented closing rows; one row per game/market; completed scores required; 2026 excluded. Regular season and postseason are both included. Closing quote timestamps are unavailable in this source.
- Residuals: margin + home spread; combined score − closing total. Normal has mean zero and training sample SD, rounded to integer scores using continuity boundaries; empirical ECDF uses strict inequalities and retains discrete residual atoms, with no smoothing. Empirical samples match the query closing line’s fractional score lattice (integer vs half-point); this mechanical support alignment prevents fictitious pushes at half-point strikes. Candidate c conditions both markets on |home spread| <3, 3–7 inclusive, >7.
- Actual pushes are excluded for every candidate; all model win masses are divided by their non-push masses. Empirical pooling retains residual atoms and integer support but does **not** perfectly preserve absolute NFL margin key numbers at every new spread. A close-specific integer-margin PMF is a separate untested variant; do not claim precision around 3/7 from this pooled ECDF.
- Both sides and alt strikes from the same game are strongly correlated. The 2,000-draw paired bootstrap resamples whole games and keeps all contracts together. Counts are contract evaluations, not independent bets; intervals do not address season-level drift or candidate-selection uncertainty.
- Score-support correction during implementation: pooled residuals initially mixed integer/half-point lattices; final estimates align the empirical lattice and round the Normal score distribution. This is a structural support/push correction applied to both markets, not selection by holdout performance.
- Candidate-specific zone scores have different membership. Paired intersection intervals and common-zone metrics in JSON provide comparable samples. No holdout-driven bandwidth, bucket, parameter or probability recalibration was performed.
- A spread-only lookup has no team-strength interaction for a or b; identical rows are an expected consequence. For total c, the 44-point lookup uses the |spread|=3 bucket.
- Integer-strike pushes matter: binary Kalshi contracts can settle strict wins/losses rather than sportsbook voids. Use the actual settlement rule and push mass before applying these conditional probabilities. Marginal leg calibration does not justify multiplying correlated legs into a parlay probability.

## Coverage and prior dead ends

No adequate NBA/NHL historical season panel with final scores. Early database has only a one-week margin-graded sample, no full final scores/totals or sport column; snapshots has quotes but no normalized final-score table. Raw blobs not treated as verified historical finals.

Early-season observations: (389, 50, '2026-10-21T23:00Z', '2026-10-31T02:00Z'); graded rows / distinct events: (267, 37). Status details and snapshot counts are in JSON. Snapshot coverage:

| League | Market | Rows | Events | First / last fetch |
|---|---|---:|---:|---|
| nba | SPREAD | 46,657 | 84 | 2026-10-21T11:09:43.973770+00:00 / 2026-10-29T19:41:48.271590+00:00 |
| nba | TOTAL | 43,474 | 64 | 2026-10-21T17:00:40.933969+00:00 / 2026-10-29T19:14:42.299179+00:00 |
| nfl | SPREAD | 1,686 | 3 | 2026-10-21T11:09:49.966653+00:00 / 2026-10-29T18:57:01.837654+00:00 |
| nfl | TOTAL | 1,294 | 1 | 2026-10-28T16:09:34.179056+00:00 / 2026-10-29T18:57:03.774567+00:00 |
| nhl | SPREAD | 6,901 | 67 | 2026-10-21T11:09:51.960816+00:00 / 2026-10-29T19:14:52.300251+00:00 |
| nhl | TOTAL | 12,892 | 56 | 2026-10-21T17:52:39.914703+00:00 / 2026-10-29T19:14:54.308536+00:00 |

Required precheck: `research/NEGATIVE_RESULTS.md` matched “alt spread” at line 1972. Nearby NFL factor results rejected factor-shifted distributions vs an empirical residual PMF and flagged a stale 13.86 Normal SD. This run pivots to an unfactored, expanding-window Normal/ECDF/bucket calibration comparison in the soft-leg zone; it does not repeat the rejected factor shifts.

Reproduce: `python3 research/loop_runs/ideas_2026-10-29/i3_altlines.py`. Inputs are opened only with SQLite `mode=ro`, `uri=True`. No network, orders, RFQs, authenticated calls, live code edits, process changes, commit or push.
