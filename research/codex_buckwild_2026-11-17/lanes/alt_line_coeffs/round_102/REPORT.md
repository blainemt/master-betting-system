# Round 102 — college spread pregame inputs

## Head-coach review

Round 101 delivered a guarded team-total adapter but no historical coefficient fit or betting edge. This round fills the separate spread-input gap in the requested college study. Synthetic tests are software evidence, not an empirical model result.

## Work and checks

[spread_adapter.py](spread_adapter.py) builds a signed half-point team-margin probability from both teams' previous completed games and obtains each team's as-of feature proxies from round 90. It reuses round 101's guarded timing and declared-coverage checks for each team, requires seven prior games each, ignores target and later dates, rejects ambiguous history, and returns exactly complementary YES/NO probabilities. The baseline symmetrically combines recent average margins and applies a 14-point standard-deviation floor. Those choices are unvalidated assumptions; no home-court adjustment or opponent-strength correction is included. The adapter takes in-memory data and does not grade outcomes.

The synthetic-only [protocol](PREREG.md) was committed as `aebacd9b0` before implementation and testing. Six new synthetic tests passed for sign and team-swap symmetry, future and target exclusion, late results, incomplete coverage, ambiguous dates, insufficient history, coach cutoffs, invalid lines and extreme probabilities. The six round-90 extractor tests and seven round-101 team-total tests also passed. Run the new tests with:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_102 -p 'test_*.py' -v
```

## Verdict and remaining work

**Historical walk-forward unfinished.** No historical outcomes were scored, no exploratory scored look was opened, and no coefficient, effect size, confidence interval, Holm-adjusted p-value, market comparison, ROI, ticket or promotion was produced. The inspected NBA player sample and college player sample are closed at three looks; the overlapping college team-score sample also has been reported at its cap. Shifting their windows does not reopen them. No eligible independent sample was established this round.

The input timestamps, coverage, team identity and schedule must be independently authenticated; a coach observation can be stale, and the score history may have been corrected. This code does not establish actual exchange terms, live execution, or retrospective data availability. A real-data test still needs eligible unclosed families and observations, a fully specified baseline and folds, defensible timing and coverage, and preregistration plus shared-ledger registration *before* scoring. The as-of fit, fwd_dec3 gate and sealed cohorts were untouched. No live databases, placement code, protected processes or real-bet records were accessed. No numerical scoreboard entry is justified.
