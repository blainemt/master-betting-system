# Round 93 — training-game refit uncertainty

## Head-coach review

Round 92 built a useful chronological evaluator but treated fitted predictions as fixed and supplied no coefficient intervals. That understates the scope of uncertainty a real four-family test needs. This round adds and tests a component to measure training-fit variability, but does not establish a predictive result.

## Delivered

[refit_bootstrap.py](refit_bootstrap.py) resamples whole training games, retaining all legs in each sampled game, and refits both the round-92 ridge logistic-offset coefficient and feature standardization for each draw. It reports fold-specific standardized and raw-unit coefficients and candidate-minus-baseline log-loss and Brier differences, with percentile intervals conditional on the fixed evaluation fold. It enforces the prior-month and label-known cutoff, requires at least two training games and 100 draws, records failed draws, and fails if more than 5% of draws cannot be fit. The contract was committed before implementation in `c516dcfd6`.

Six synthetic tests passed, including whole-game sampling, determinism, duplicate-leg invariance, late labels, mirrored sides, independently calculated losses, and degenerate-fit rejection. The round 90–92 suites also passed: 19 tests. Run this round's suite with `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_93 -p 'test_*.py' -v`.

## Verdict and next drill

**NEEDS_FORWARD_DATA; historical walk-forward remains unfinished.** The intervals condition on one fixed evaluation fold and omit evaluation-game sampling uncertainty and the dependence from overlapping training folds. They are not complete confidence intervals for overall OOS performance, do not supply Holm-adjusted tests, and must not be interpreted as evidence of predictive value. Per-standard-deviation effects vary with each resampled training scale; raw-unit coefficients are also returned. No coefficient, effect size, market comparison, ROI, ticket, or significance claim was estimated on actual data and no model was promoted.

To complete the requested study, first identify an unclosed eligible historical sample with defensible information times and base probabilities, freeze the sampling and full-walk-forward inference protocol, and register the scored look in the shared ledger before reading results. The round's explicit write scope excludes that ledger; this synthetic contract is not a substitute for registration. The closed as-of fit and fwd_dec3 look, sealed cohorts, live databases, placement code and real-bet data were not accessed. There is no new empirical scoreboard result.
