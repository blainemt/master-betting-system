# Round 101 — pregame college team-total inputs

## Head-coach review

Round 100 improved coherent interaction inference but did not test a basketball outcome. This round builds another missing part of the requested college study, but still does not deliver its historical walk-forward or a betting edge. Synthetic checks are engineering evidence, not model performance.

## Delivered

[team_total_adapter.py](team_total_adapter.py) creates a prior-game team-total probability and calls the round-90 extractor for back-to-back, rolling scoring form, opponent points allowed and timestamped coach identity. It accepts in-memory inputs only. A decision must precede the authenticated tip; the league-local target date must agree with the tip; both teams need asserted complete schedule and result coverage; seven prior team games are required; and the baseline uses at most ten prior available scores with a fixed ten-point minimum standard deviation. Half-point totals avoid integer-score pushes. YES and NO baseline probabilities are exact complements. Scores, dates and coverage are caller assertions, not independently authenticated facts; coach identity is not a fitted coaching effect.

The adapter rejects a game dated before the target whose completion or score receipt contradicts asserted complete results at the decision, as well as duplicate team games and ambiguous same-day ordering. It ignores target-game and later-date records and preserves missing opponent or coach features. It does not generate labels or fit coefficients. Its cutoff is based on the claimed game and score receipt times, not proof that the archived score has never been corrected.

The original [synthetic protocol](PREREG.md) was committed as `e63c6fdee` before implementation and tests. Six initial tests passed, but review found that silently excluding a late score could contradict the completeness assertion. The pre-retest amendment was committed as `826bddff6`; the guard now fails closed. Seven adapter tests and six round-90 extractor tests passed:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_101 -p 'test_*.py' -v
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_90 -p 'test_*.py' -v
```

## Remaining work and verdict

**Historical walk-forward unfinished.** The output is a team-total proxy, not a player-prop or spread implementation, and it does not yet integrate labels into the walk-forward evaluator or estimate the four families. No real-data coefficient, Brier or log-loss difference, clustered confidence interval, Holm-adjusted p-value, market score, ROI, ticket, or promotion was produced. The normal baseline, ten-point deviation floor and minimum history are unvalidated assumptions. Missing coach identity cannot be treated as a zero or a numeric coaching effect.

The previously inspected NBA and college player-appearance samples have reached their sample caps (rounds 27783/27784/27786 and 27787–27789), and round 100 also records an overlapping college team-score sample at its cap. Shifting seasons does not reopen them. A valid real-data test still needs an independently eligible sample, defensible timing and coverage, source mapping, a preregistered baseline and four-family estimands, prior shared-ledger registration and game-clustered multiple-test-corrected inference. The round's explicit permitted write paths exclude the specified shared ledger; no stand-in or post-score registration was made. No fwd_dec3 gate, as-of fit, sealed outcomes, live databases, protected processes, placement code or real-bet records were accessed. There is no new empirical scoreboard result.
