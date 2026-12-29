# Quant equation audit — incomplete, no scored look

This is a prior-art and eligibility audit, not a new model result. Two distinct, eligible equations and an admissible paired sample were not established in this pass. No outcome was scored, no look was registered, and no conclusion about performance or ROI can be drawn. No claim is made that all possible datasets or all prior equations have been exhaustively reconciled.

## Already tested or reserved

| Equation or family | Prior status and source |
| --- | --- |
| Linear model-to-ask shrink, fitted global and league/market weights | S1/S2 tested and failed their gates, `research/quant_models_2026-11-30/REPORT.md` and `PREREG_shrinkage.md`. |
| Log-odds model/ask pooling, global and league/market weights | S3/S4 tested; intercept logit stack E2 was also tested and explicitly overlaps S3, same report and `PREREG_ensemble.md`. |
| Probability simplex ensemble of model, ask and production blend | E1 tested; selected weights reduced to linear shrinkage, same report. |
| Beta posterior using exact-line player history with model prior | W43 tested last 5/10/20 and season-to-date hit rates with a fixed ten-observation model prior; failed the reported holdout gates, `research/NEGATIVE_RESULTS.md`, W43. W51 tested a different hierarchical empirical-Bayes Less qualification. A hierarchical market-prior beta model with authenticated pseudo-counts was blocked in the Nov 30 quant study; do not describe that blocked variant as tested. |
| Negative-binomial alternative to Poisson | Fixed B6 is reserved by the forward quant freeze; an exposed NFL receptions historical B6 comparison was separately scored, `research/codex_manager/look_ledger/NFL_R27762_RECEPTION_B6_SCORED.jsonl`. Other NB models appear in `research/NEGATIVE_RESULTS.md`, including R11. |
| Elo, capped margin and rest for NCAAB game winners | Two historical samples scored; no rescore of either sample. The related forward forecast freeze is not a scored result. `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl` and `RULES.md`. NBA game-winner Elo/form/rest/travel family is exhausted under `RULES.md`. |
| Gaussian copula joint predictions | Global and league correlation variants C1/C2 tested and failed, quant-models report. Fixed rho=.15 B4 reserved by forward freeze. |
| Kelly sizing | Fractional Kelly exists in the incumbent, and a separate correlated-vs-independent paper Kelly shadow failed its gate, quant-models report and `OVERLAP.md`. It is a sizing rule, not itself a new probability forecast. |
| Fixed Kelly-edge half-shrink, favorite-longshot power, midpoint-minus-fee, two-hour fade/follow | B1, B2, B3, B5a/B5b reserved under `research/codex_manager/forward_prereg_dec3/FREEZE_SPEC.md`; the quant lane round 1 report records implementation, not economic results. Do not count these as already proven or scored. |

## Sample and embargo checks

* `research/quant_models_2026-11-30/SAMPLE_INVENTORY.md` describes 59,874 timed, priced and graded `k_legs` rows through Nov 27, but those dates have substantial prior exposure. Its Nov 28–29 restrictions remain in force for that study, and the look-ledger rules separately close specified samples and families. The historical dataset is not a fresh blind holdout merely because a new formula is written.
* The `k_legs` build reconstructs a served probability from an archived raw field using a later serving function; this audit did not establish that it equals the **current** model probability as of each historical decision. That distinction and timestamp-safe grade availability must be resolved before a paired current-model claim. The inventory reports historical asks, but this audit has not verified executable depth or exact quote custody for a new sample; ROI is therefore unavailable here.
* The Dec 4–17 NBA YES haircut and Dec 5–18 live-mid forward windows in `FROZEN_LOOKS.jsonl` have explicit unseal times and overlap priority. The NCAAB Dec 4–5 forecast freeze and the planned player-prop forward look have their own constraints. Do not access or score a protected cohort on the strength of this audit.
* The look cap applies to a sport × target × feature family across windows, not merely to identical formula constants or sample IDs. Check `research/codex_manager/look_ledger/RULES.md` and all relevant family registrations before any new test.

## What remains

First reconcile a genuinely distinct family against the complete prior-art and look ledgers, then identify a dated, unsealed sample with archived predecision incumbent probabilities, settlement-availability timestamps, game IDs, and exact-side asks where available. Freeze two equations, their chronological training and held-out dates, game-clustered inference, Holm family, and price/fee selection rules before registering in `FROZEN_LOOKS.jsonl` and opening outcomes for scoring. A historical replay can be exploratory even if eligible; do not present it as independent forward confirmation. The requested walk-forward tests, no-lookahead unit tests, confidence intervals, adjusted p-values, and ROI remain undone.
