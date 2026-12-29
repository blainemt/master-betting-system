# R5 statistical discovery — go rule NOT passed

**R5-03 endpoint C survives BH at the median offered price; no R5 hypothesis is go-qualified.** This file records the required statistical survivor without treating a sparse selected subset as a deployment approval.

| Hypothesis / endpoint | n | Games | Effect | 95% game-cluster CI | p | Nine-test BH q |
|---|---:|---:|---:|---|---:|---:|
| R5-03 / C | 67 | 47 | +18.70% | [+1.70%, +34.62%] | 0.0104 | 0.0936 |

Exact policy: NHL player_points candidate logit offset from median paired-book no-vig plus fixed ridge20 intercept/strike terms and synchronized SOG/points price features; trained only 2023–24/2024–25. Choose highest candidate EV side at the lower observed median book price, EV≥3% and absolute candidate-minus-no-vig probability gap≥3pp; one bet/player/game. Completed 2025–26 test only. Selected record 52 wins, 15 losses, all Unders. Bootstrap: 9,999 whole-game draws, seed 20261332; nine-endpoint BH.

**Why it is not GO:** 67<200 bets and 47<100 games. Candidate LL gain vs simple market/strike calibration is −0.0016323 [−0.0033514,+0.0000885], q=.9975; Brier also loses. The all-contract NHL cohort has only 92 games. Its raw-book LL interval crosses zero and q=.2246. No incremental forecast advantage over calibration, no independent CLV, no live-incumbent win and no blind confirmation.

Use: candidate for a separately preregistered, prospectively frozen paper replication on new games. Keep this exact historical result as exposed evidence; no retuning or profitable-subset expansion. **No runtime implementation or live promotion.** Any future integration must be default-OFF and apply only to eligible future dates; no current slate/list regeneration.

Existing gap-scan numeric paper GO flags are separately documented in RESULTS_R5.md/r5_validation.json. Missing verified adjusted payouts and sharp-close receipts prevent certifying the integrity part of its go rule. It is not a second certified survivor.
