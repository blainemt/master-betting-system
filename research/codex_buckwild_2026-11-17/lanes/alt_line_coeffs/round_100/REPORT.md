# Round 100 — coherent interaction uncertainty component

## Head-coach review

Round 99 correctly refused closed historical samples, but ended without a report or an empirical result. Round 98 built a coherent binary-event interaction but left its game-clustered inference unfinished. This round closes that engineering gap on synthetic fixtures; it does not claim to complete the historical interaction test.

## Work and verification

[coherent_bootstrap.py](coherent_bootstrap.py) adds a month-stratified game-cluster bootstrap to the round 98 matchup × baseline-favorite-orientation model. It counts a binary contract once even if both sides appear, keeps the original evaluation cutoffs fixed, carries each game's resampling multiplicity into later training folds, and refits feature scaling and both nested and interaction models on each draw. It computes candidate-minus-nested Brier and log loss, percentile intervals and centered two-sided p-values with Holm correction across the two metrics. The code rejects nonvarying bootstrap distributions and excessive failed fits. The [protocol](PREREG.md) was committed as `fd671db2c` before implementation and tests.

Five [synthetic tests](test_coherent_bootstrap.py) passed. They cover YES/NO representation invariance, seeded reproducibility, fixed cutoffs and future-label isolation, game-level multiplicity and refitting, Holm adjustment, invalid pair rejection and failed/degenerate bootstrap handling. Run:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_100 -p 'test_*.py' -v
```

## Verdict and next drill

**NEEDS_FORWARD_DATA / historical study unfinished.** The interaction is with the baseline-favorite orientation, not selected YES/NO side; this code does not deliver the specified fatigue × hot-streak comparison or establish a selected-side effect. The tests demonstrate software behavior on synthetic data, not statistical coverage, predictive improvement or market value. They produce no real-data coefficients, confidence intervals, corrected significance, market log loss, paper ROI, 750x ticket or model promotion.

Prior rounds report the inspected NBA and college player-appearance samples and overlapping college team-score sample at their look caps. The round's explicit path limit also excludes the shared ledger required to register a scored exploratory look. A later authorized study needs an eligible sample, defensible pregame availability and base probabilities, a matching estimand, and advance shared-ledger registration; do not score a closed sample or infer that a new window resets the cap. The as-of and fwd_dec3 protocols, sealed cohorts, live databases, placement code and protected processes were not accessed. No empirical scoreboard value changed.
