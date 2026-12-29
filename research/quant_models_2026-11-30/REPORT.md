# Quant models: paper-only scoring, 2026-11-30

**Recommendation: promote nothing and change no sizing.** Neither copula variant, any of the four shrinkage variants, the distinct ensemble look, the minutes model, nor the Kelly shadow passes its declared gate. The logit ensemble is an overlapping look, not another survivor. The evaluation window has only six days; even a statistical survivor would be ineligible for promotion. These are historical outcomes scored after a preregistration written on Nov 30, not a forward test of games played after registration. **Confidence: high in the stated gate results conditional on the local inputs; low in any claim of a durable betting edge.**

The preregistration commit is `0323aebb8d9c07df27f6f739a26730ad30e431e7`. The results commit is the commit containing this report; resolve its full hash with `git log -1 --format=%H -- research/quant_models_2026-11-30/REPORT.md`. A commit cannot contain its own literal cryptographic hash without changing that hash. All scripts and JSON results are in this folder; no production code or parameters were changed.

## Sample and constraints

The legal `k_legs` extract has **59,874** complete timed, priced and graded legs in **261** games: **38,708** train (Nov 6–21) and **21,166** evaluation (Nov 22–27). The ask maximum is 0.90; there are no asks above 0.90 in this sample. Nov 28–29 were excluded at the parquet read, before outcomes were aggregated. No barred paper-trial grades or Nov 29 live settlements were used. The source file SHA-256 is `6686d4a740a82e340d7bd1aadbc5bc5c5e7758a38bbf7ec0ad0fb0030e276445`. There is no 2021+ historical Kalshi prop-ask series on disk; this is a within-season split, not the requested multi-season historical validation. An ask is a priced side, not a classically de-vigged midpoint. **Confidence: high.**

## Recomputed same-game dispersion

The original **1.465** Strategy Lab claim is not the result on the legal pooled sample. Recompute from `k_legs`: NBA YES, binary grades, 0.70 ≤ ask < 0.85, one rung closest to 0.775 per game, ticker player identifier and prop family; ticker lexical tie-break. We use the ticker's player segment because the `player` field can be empty, and the first three ticker-player characters as team code. This is the preregistered `k_legs` equivalent, not a reproduction on Exp 43's broader cache, so the two samples are not identical. The null uses the observed mean shift, 2,000 independent simulations, seed 20261130. Nov 28–29 are excluded in all three cuts.

| Cut | Legs | Games | Game D | Null 5th–95th | P(null D ≥ observed) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Train | 2,494 | 85 | 1.0363 | 0.7562–1.2700 | 0.3825 |
| Eval | 1,190 | 40 | 1.4782 | 0.6513–1.3973 | 0.0265 |
| Pooled | 3,684 | 125 | 1.1787 | 0.8095–1.2255 | 0.0925 |

The pooled game-team cut is D **1.2343**, null 0.8531–1.1595, p **0.0100**, across 249 game-team groups. The evaluation game-team cut is D **1.1452**, null 0.7497–1.2842, p **0.1920**, across 80 groups. Both train and pooled cuts are descriptive; the small, retrospective evaluation cut is not a tradable edge. **Confidence: high in the computation, moderate in interpreting the six-day dependence signal.**

## Decisions

`n_ask` counts evaluation legs with recorded asks used in the relevant test; for minutes it counts joined, fully observed player-games with an ask. Kelly counts priced legs on eligible real tickets. CIs are unadjusted 95% game-clustered percentile intervals with the preregistered seeds and 2,000 resamples; copula differences are independent minus candidate (positive favors the copula), while shrinkage and ensemble differences are candidate minus baseline (negative favors the candidate).

| Model / look | Status | n_ask | Evaluation evidence |
| --- | --- | ---: | --- |
| Joint C1, global rho | failed | 2,990 | vs independence: log loss Δ 0.000777, CI −0.000690 to 0.002388; Brier Δ 0.000211, CI −0.000256 to 0.000727 |
| Joint C2, league rhos | failed | 2,990 | log loss Δ 0.002536, CI −0.002710 to 0.008120; Brier Δ 0.000772, CI −0.000981 to 0.002675 |
| Shrinkage S1 | failed | 21,166 | vs ask: log loss Δ −0.000788, CI −0.001582 to 0.000027; Brier Δ −0.000279, CI −0.000606 to 0.000048 |
| Shrinkage S2 | failed | 21,166 | vs ask: log loss Δ −0.000473, CI −0.002118 to 0.001059; Brier Δ −0.000160, CI −0.000826 to 0.000464 |
| Shrinkage S3 | failed | 21,166 | vs ask: log loss Δ −0.000449, CI −0.001027 to 0.000164; Brier Δ −0.000161, CI −0.000383 to 0.000065 |
| Shrinkage S4 | failed | 21,166 | vs ask: log loss Δ −0.000459, CI −0.001810 to 0.000724; Brier Δ −0.000148, CI −0.000685 to 0.000328 |
| Hierarchical beta shrinkage | blocked-no-data | 0 | No authenticated pseudo-count joined; the single-ratio version duplicates S1. |
| Kelly paper shadow | failed | 559 | 11 eligible tickets; correlated and independent both skip every ticket, so their wealth difference is zero. |
| Hierarchical minutes | failed | 437 | MAE Δ vs existing projection +0.542 minutes, CI +0.243 to +0.862; vs train player mean +0.167, CI −0.008 to +0.341. |
| Ensemble E1 | failed | 21,166 | vs ask: log loss Δ −0.000842, CI −0.001822 to 0.000039; Brier Δ −0.000299, CI −0.000692 to 0.000050. |
| Ensemble E2 | non-evidence | 21,166 | Overlaps shrinkage and fails to beat frozen R_prod on both required intervals. |

There are **no survivors**, so no survivor CI is omitted. Full comparisons against both ask and R_prod, calibration, per-k results, band and league-by-family results, and bootstrap details are in the model JSONs. **Confidence: high in the mechanical verdicts; moderate in the data joins and economic interpretation.**

### Details that matter

- **Copula.** The locked train rho is **0.015** globally; league rhos are NBA **0.0075**, NHL **0.055**, NFL **0.08**. The fit uses 6,004 train legs from 175 games; the eval has 2,990 unique legs across 86 games and 18,060 sampled subsets. The small NFL training sample has only five games. The confidence intervals cross zero for both C1 and C2 on both required metrics. Pairwise results and the secondary frozen-R_prod marginal are in the JSON. Five completely graded paper-trial eval tickets and 11 usable real tickets were scored separately; each ticket sample is below 20 and is **non-evidence**. Paper ticket payouts were illustrative, not executable combo quotes. The Nov 27 paper grade file has a Nov 28 timestamp and was not opened. **Confidence: moderate.**
- **Shrinkage and ensemble.** S1's train weight is 0.09. E1 chooses model/ask/R_prod weights **0.10/0.90/0**, making the selected E1 prediction a linear-shrinkage reparameterization. E2's two intervals versus the ask are below zero, but its log-loss difference vs R_prod is +0.000068 (CI −0.000601 to +0.000741) and Brier difference +0.000053 (CI −0.000210 to +0.000321); it fails the full gate and is not independent evidence. The asks above 0.90, true de-vigged close, and authenticated hierarchical pseudo-count are blocked. **Confidence: moderate.**
- **Kelly.** Of 27 evaluation placements, 14 have an eligible legal settlement, and 11 also have usable leg files and filled all-in odds. All 11 lost. Starting at $100, flat $1 stakes end at **$89**; independent and correlated Kelly both end at **$100** because the locked minimum skips every stake. The correlated-minus-independent 95% interval is **$0 to $0**, so the required strict superiority fails. The three-ticket legal burn-in is separate and non-evidence. Each of the 559 leg start times follows its ticket's placement, but the leg files have no individual quote-capture timestamps; leg-ask timing is less certain than the recorded filled ticket and placement. These results do not justify a sizing change. **Confidence: moderate in the replay arithmetic, low in generalization.**
- **Minutes.** The local box join gives 822 complete train and 437 complete eval player-games across 40 eval games. Candidate MAE is **4.664** minutes, versus **4.122** for stored projected minutes and **4.498** for the train-only player mean. The environment lacks `statsmodels`, so the preregistered regularized fixed-effect fallback uses player and team intercepts, ridge penalty 1 on those intercepts, and the available rest, opponent rest, home and blowout fields; no penalty search was made. Coach and authenticated pregame spread are blocked. No authenticated de-vigged close exists for the second score; a minutes result alone is not proof of an edge against Kalshi. **Confidence: moderate.**

## Multiplicity and reproducibility

There are **eight fitted looks**: C1/C2 (2), S1–S4 (4), E1 (1), and the minutes model (1), plus **one fixed Kelly replay**. E2 is reported as an overlapping shrinkage look, and the beta hierarchy was blocked; neither adds an independent survivor. The 231 simplex grid points and 101-point shrinkage grids are parameter choices within their declared looks, not 231 or 101 independent surviving models. All CIs are unadjusted; no familywise correction was applied, so isolated nominal significance would be weaker evidence still. The paper and real ticket cuts are secondary and do not rescue a failed bundle test.

The first run failed because zero-valued model probabilities produced undefined logits. The scripts now clip the logit input to `[10⁻⁶, 1−10⁻⁶]`, then rerun the same preregistered windows, grids and seeds; this bug fix is not an additional look. The ridge penalty and all numerical conventions are recorded in the scripts. `score_priced.py`, `score_minutes.py`, `score_kelly.py`, `score_tickets.py`, and `audit_ticket_timing.py`, in that order, reproduce the outputs. All newly written Python was scanned for ` ind`; the only matches are `indent`, `independent` and `individual`, not corrupted digits. **Confidence: high.**
