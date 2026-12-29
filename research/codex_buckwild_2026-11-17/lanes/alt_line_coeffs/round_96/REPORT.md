# Round 96 — interaction bootstrap validation

## Head-coach review

Round 95 built interaction inference but did not finish its unit tests and produced no historical coefficient result. That leaves its calculations unverified and does not advance the betting model. This round validates the unfinished inference work and adds a fail-closed guard; manufactured data are not evidence of an edge.

## Finding and fix

Round 95's five synthetic tests now pass. In a manufactured case where all 100 bootstrap estimates equal a nonzero observed effect, its existing null-centered calculation gives raw p = 1/101: a small p-value even though the resampled estimates provide no measurable variation. This is a numerical/inference failure mode, not an empirical basketball result. Its existing synthetic tests did not exercise this case.

[inference_safe.py](inference_safe.py) reuses the earlier chronological fitting and whole-game resampling but rejects inference if **any** primary bootstrap distribution is constant or numerically indistinguishable from constant. It also rejects nonfinite or malformed statistics; otherwise it retains the four-test Holm correction. The conservative guard can refuse legitimate but degenerate data. It is an isolated research tool, not a change to the old file, production model, forecast, or existing preregistration. Its intervals and p-values remain conditional on the specified game resampling, and do not control for date, team, player, or the larger adaptive search. The guard does not fix the matchup-by-side model's complementary-probability problem, bootstrap calibration in small samples, missing coefficient intervals, or data provenance.

The [new tests](test_inference_safe.py) reproduce the failure, reject full and partial degeneracy including zero effects, reject nonfinite inputs, check positive/negative/zero examples with the four-test Holm arithmetic, and run a full synthetic walk-forward bootstrap. All five passed. An initial expected-value assertion omitted the Monte Carlo +1 correction; it was corrected and the suite rerun. The five original round-95 tests also passed. The [protocol](PREREG.md) was committed before tests as `0ceaf7162`.

## Verdict and limits

**Historical interaction test remains unfinished.** There is no real-data coefficient, effect-size confidence interval, Holm-adjusted real-data result, matched market comparison, paper ROI, ticket, or promotion. Rounds 27783/27784/27786 and 27787–27789 reported the examined NBA and NCAAB player-appearance samples closed. The requested historical look also requires advance registration in `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl`, whereas the round-specific write scope permits this directory and the named shared logs only. No substitute or retroactive registration was made. The correct next step is to resolve the registration scope and identify an eligible unclosed historical dataset with defensible information times and base probabilities; then preregister and register the exact family and score the walk-forward once. The as-of fit, fwd_dec3 gate, sealed cohorts and live databases were not accessed. No new empirical scoreboard value exists.

Reproduce the synthetic checks:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_95 -p 'test_*.py' -v
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_96 -p 'test_*.py' -v
```
