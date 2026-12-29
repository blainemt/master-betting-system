# Round 31839 — NHL shared-pace equation

## Head-coach review

The latest quant equation pass (Dec 9) stopped at prior-art and eligibility review and produced no score. That was incomplete. This round froze one equation and scored it on the existing NHL seasonal walk-forward history. The Dec 9 live-clock result remains a different target and cannot substitute for the requested possession-aware NBA model; this report does not repeat that study. The alt-coefficient fit remains below its 30-slate capture gate.

## Result

The shared Gamma-Poisson candidate did **not** improve both preregistered proper scores at either threshold. The training-only dispersion estimate was zero in all four season folds, so the Gamma component collapsed to its Poisson limit. The run therefore compares a sum of separately fitted home/away Poisson rates against a direct total-goals Poisson regression; it found no surviving threshold under the preregistered gate.

The test contains 4,383 games from season IDs 2023–2026 (2023–24 through 2026–27 through Dec 2). Every fold trains only on earlier seasons. Lagged team features update after all games on each date, so completed earlier dates within a test season can inform later test-game features. These exact seasons and outcomes had already appeared in the prior NHL price-free report: this is temporal out-of-season scoring on exposed history, not blind confirmation.

| Threshold / score | Shared-pace candidate | Direct Poisson | Candidate − direct Poisson (95% game-bootstrap CI) | Holm p |
|---|---:|---:|---:|---:|
| Over 5.5 Brier | 0.246630 | 0.246481 | +0.000148 [−0.000134, +0.000432] | 1.000 |
| Over 5.5 log loss | 0.686540 | 0.686215 | +0.000324 [−0.000265, +0.000918] | 1.000 |
| Over 6.5 Brier | 0.249628 | 0.249770 | −0.000142 [−0.000428, +0.000144] | 1.000 |
| Over 6.5 log loss | 0.692490 | 0.692794 | −0.000305 [−0.000901, +0.000286] | 1.000 |

Differences are candidate minus comparator; lower is better. The intervals resample whole games (5,000 draws, fixed seed 31839). Holm correction covers the four pooled threshold-by-score comparisons. Neither threshold has both scores improving with adjusted p ≤ 0.05. The season-by-season scores are in metrics.json; those are descriptive, not extra tests.

The mean candidate probability versus observed over rate was 57.87% versus 56.33% at 5.5 and 41.89% versus 45.24% at 6.5. The direct Poisson values were 57.55% and 41.58%. This is a small calibration summary, not a calibrated side-selection policy.

## Model-to-market scoreboard

For NHL game totals, market log loss and executable asks are unavailable in the frozen snapshot. The candidate/direct-Poisson outcome scores above are not a market comparison. Paper ROI at ask, fills, and combo EV were not measured. No 750x+ ticket was built or graded. Gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x; this single-game total model supplies no priced multi-leg joint probability to compare with either threshold.

## Limits and next drill

The fixed feature code uses retrospective game summaries and lagged team states. Whole-game bootstrap intervals do not account for shared-team or date dependence. The Gamma dispersion estimate is a method-of-moments estimate with a boundary at zero; its repeated zero is evidence that this candidate did not find overdispersion under the fixed formula, not proof that NHL scoring has no pace variation. No features were promoted or wired, and no claim of betting value is supported.

Do not refit or change the dispersion rule on this same sample. The next useful check is a fresh, separately preregistered NHL season or a real timestamped game-total price cohort after it matures; it must compare to the actual ask and fees before any economic claim.

## Reproduction and registration

The frozen protocol and code were committed before scoring in commit `8b6f9a05b`. The look was registered before scoring in commit `efa040ff8`. Reproduce with:

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_31839/study.py

The script checks the frozen source hashes and writes metrics.json and paired_predictions.csv.gz only in this round directory. The result hash is recorded in research/codex_manager/look_ledger/NHL_R31839_GAMMA_PACE_SCORED.jsonl. No database, API, placement code, sealed cohort, or protected process was accessed.
