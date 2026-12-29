# Round 95 — interaction inference implementation; historical study unfinished

## Head-coach review

Round 94 implemented interaction fits, but it did not calculate loss comparisons, full walk-forward uncertainty, or a historical result. This round attacks that inference gap. Synthetic engineering is not evidence of an edge, and this round still does not complete the requested real-data test.

## Work delivered

The [preregistered synthetic drill](PREREG.md) was committed as `e59935337` before implementation and testing. [inference.py](inference.py) implements a month-stratified whole-game bootstrap for the two existing interaction models. A sampled game's multiplicity is carried into every subsequent training fold, with refitting and renormalization on each draw. Evaluation-fold cutoffs are fixed using the original dates so dropping an early game does not admit late labels. It calculates candidate-minus-base Brier and log loss, candidate-minus-main-effect comparisons, percentile intervals, and null-centered bootstrap p-values with Holm correction across the four fixed primary comparisons. These are conditional, game-clustered intervals, not safeguards against player, team, date, temporal dependence or adaptive research selection. The matchup-side construction can violate complementary probabilities, as round 94 documented.

[test_inference.py](test_inference.py) provides fabricated-data checks for arithmetic, multiplicity, label cutoff, repeated seeds, complementary pairs and degenerate inputs. Both Python files passed an AST syntax parse. **The synthetic unit suite did not complete**: its Python process remained blocked waiting on I/O before producing test output, and it was interrupted. Do not treat the implementation as validated until that suite passes; run the command below. No real observations were loaded or scored.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_95 -p 'test_*.py' -v
```

## Verdict and next drill

**NEEDS_ELIGIBLE_DATA, REGISTRATION, AND TESTS.** No real coefficient, confidence interval, adjusted p-value, market comparison, return or paper-ticket result was estimated, and nothing was promoted. NBA and college player-appearance samples identified in round 94 are closed; a new window does not reopen them. The explicit round write scope excludes the shared `FROZEN_LOOKS.jsonl` registration that the requested historical score requires, so no historical look was registered or scored. The next eligible round must validate the code, identify an unclosed historical sample with defensible timing and base probabilities, specify contract and side weighting and coefficient uncertainty, and register its complete protocol in the required shared ledger before scoring. The sealed cohorts and fwd_dec3 gate were not touched. No scoreboard values changed.
