# Round 196 — scenario-penalized paper allocation

The strongest counterargument is that the candidate and baseline optimize different objectives: any return difference cannot be attributed to the scenario penalty alone. The candidate actually concentrated more heavily in individual games despite that penalty. The evidence is a selected, previously examined ticket sample, and the shared-uniform dependence model is an assumption. **Verdict: DONE as an exposed paper diagnostic; confidence: high in the reproduced arithmetic, low in generalization, unknown for a deployable edge. No model or policy was promoted.**

The preregistered test uses [round 194's settled ticket-leg records](../round_194/legs.jsonl) and round 195's fixed deduplication and selection. It reuses **1,624 paired ticket-leg occurrences**, representing **978 exposed date/ticker/side comparisons across 148 games**. The filter retained **386 sides from 89 games on 9 ticket dates**, with **330 hits**; these are not independent bets. On the selected sides, mean recorded model probability was **87.94%**, mean recorded ask **83.70%**, and model-minus-ask Brier and log loss were **+0.00138** and **+0.00390**, respectively; positive is worse. They are exposed comparisons, not held-out OOS.

Each date receives a separate hypothetical $100 budget. The candidate maximizes recorded model-implied return minus a fixed penalty for modeled squared missed-payout exposure. The model assumes all legs of a game share a uniform miss driver, with independent drivers between games; it is not a fitted empirical dependence model. The baseline is round 195's Brier-gradient-inspired allocation. Both use recorded asks plus an assumed rounded one-contract 7% taker fee; fractional contracts, unverified executable size and timing, and fee rounding make the resulting returns hypothetical.

| Equal-weighted ticket date | Selected sides | Baseline return | Candidate return |
|---|---:|---:|---:|
| Oct 29 | 7 | +28.36% | +40.85% |
| Nov 20 | 1 | +6.38% | +6.38% |
| Nov 21 | 67 | −9.91% | +17.68% |
| Nov 22 | 22 | −10.54% | +18.06% |
| Nov 25 | 35 | +8.02% | +17.95% |
| Nov 26 | 4 | −72.20% | −100.00% |
| Nov 27 | 108 | +0.43% | −100.00% |
| Nov 28 | 133 | +8.49% | −27.06% |
| Nov 30 | 9 | +6.71% | +16.34% |

Mean daily return was **−12.20%** for the candidate and **−3.81%** for the baseline: candidate minus baseline **−8.39 percentage points**, with a nine-date resampled 95% interval of **[−35.29, +13.81] pp**. The interval spans zero and does not correct for exposure, ticket selection, repeated contracts, heterogeneous dates, or candidate selection. November 27 particularly affected the candidate. These are not actual returns or a prospective finding.

The average largest-game share was **79.94%** for the candidate versus **45.52%** for the baseline, despite the assumed penalty. Average modeled missed-payout exposure was **0.12224** versus **0.13431** dollars per dollar staked, respectively; this is an expectation under recorded model probabilities, not realized loss. The candidate's expected-return term can dominate its penalty. A comparison to the same optimizer with and without the penalty would be necessary to isolate the penalty, and a genuinely future cohort is needed to test any resulting policy. We did not run that unregistered comparison.

The [frozen protocol](PREREG.md) was committed as `4633a86bd` before this score. [Analysis](analyze.py), [allocations](allocations.json), and [results with source hashes](results.json) preserve the calculation. An [independent verifier](verify.py) reconstructed the 978 paired rows and 386 selections, checked each allocation and payoff, independently recomputed the assumed scenario moments and objective, matched the prior baseline, and reproduced the date bootstrap. All nine optimizations passed the frozen numerical checks; those checks do not authenticate the scenario model or execution.

CURRENT 6 remains OPEN / WAITING: the read-only source has **4,080 rows** and SHA-256 `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1`, unchanged from round 192, so its grades were not rescored. CURRENT 9 remains OPEN / WAITING: the named owned unioned-ledger artifact and its pass-test deliverable were not found in the checked local filename patterns; no portfolio API was called. CURRENT 4 remains BLOCKED under the newer queue instruction. The printed reliability report and frozen clock-paper replay were completed previously; the latter is in rounds 125–126, with no timed live asks, and was not rescored. No November 29 live-ticket settlements or embargoed outcomes were opened. No bets, orders, RFQs, spending, live-database writes, gate changes, or production changes occurred.

Next, keep the allocation paper-only. If studying the penalty again, freeze a matched same-objective penalty/no-penalty comparison before a genuinely future cohort and use synchronized native asks, sizes, actual applicable fees, and game/date dependence; do not infer certification from this selected replay.

VERDICT_SUMMARY: DONE with 978 reused exposed real-Kalshi date-side comparisons across 148 games, 386 selected paper sides across 89 games and 9 dates, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
