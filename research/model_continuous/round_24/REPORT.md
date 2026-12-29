# Round 24 — paper-builder probability switch

The strongest counterargument is decisive: the frozen paper legs and proposed blend were already examined, and the optimizer selects a different set of legs when the switch changes. This replay cannot establish an independent edge or justify enabling the switch. Even on the same selected NBA legs, the improvement over raw is uncertain and the switched probabilities do not convincingly beat the recorded ask. **Verdict: DONE for the exposed paper replay; no production change. Confidence: high in the reported arithmetic and the no-promotion decision, low in any claim of future improvement.**

We replayed the current v15 planner on the available frozen candidate pools and their latest recorded grades through November 27, with the switch off and on as specified in [PREREG.md](PREREG.md), committed before this replay. The on case applies the existing NBA and NHL prop blends and the ≥0.95 ask fallback, but retains raw NHL player-points NO below 0.95. Other paths remain raw. The planner's game exclusivity, target assignment, haircut and fee assumptions were held fixed. Frozen pools have different historical builder versions; imposing v15 uniformly is a counterfactual, not a reconstruction of historical issued tickets. Nothing was sent to Kalshi.

There are **1,621 distinct date/ticker/side comparisons of a recorded model probability, recorded Kalshi ask and binary paper grade**, across **147 games and 16 dates**, in the union of both selected sets. These count as real-Kalshi comparisons under the queue's definition; they are **exposed historical comparisons, not independently verified held-out OOS comparisons**. The saved grading script says it uses Kalshi public market results; the stored grades and hashes were checked, but the underlying API responses and forecast/quote chronology were not independently authenticated here. Distinct comparisons are not independent games. The replay included 18 dated pools with both candidates and grade files; two produced no selected tickets.

| Paper replay | Tickets | Selected leg occurrences | Binary win/loss grades | Void grades | Fully binary-graded tickets | Wins among fully graded |
|---|---:|---:|---:|---:|---:|---:|
| Switch off | 40 | 1,222 | 1,179 | 43 | 14 | 0 |
| Switch on | 43 | 1,294 | 1,254 | 40 | 20 | 0 |

There were no missing or ambiguous selected-leg joins and no other grade states. A ticket with a void was excluded from the fully binary-graded ticket tally; its actual combo settlement and executable payout are not inferred. The switch-off and switch-on sets overlap on 812 exact-side legs. There were 367 off-only and 442 on-only graded legs. No live fill or executable combo quote is established.

For the *same* selected, binary-graded prop legs, negative model-minus-ask is better; intervals resample dates 10,000 times. These are descriptive comparisons on an exposed, selected sample. Values are Brier and log-loss differences per leg, not returns.

| Sport | Common legs / games / dates | Raw Brier − ask [95% CI] | Switch Brier − ask [95% CI] | Raw LL − ask [95% CI] | Switch LL − ask [95% CI] |
|---|---:|---:|---:|---:|---:|
| NBA | 603 / 79 / 16 | +0.00195 [−0.00091, +0.00486] | +0.00006 [−0.00032, +0.00044] | +0.00671 [−0.00344, +0.01687] | +0.00016 [−0.00102, +0.00135] |
| NHL | 158 / 17 / 11 | +0.00110 [−0.00381, +0.00664] | +0.00112 [−0.00381, +0.00667] | +0.00423 [−0.01751, +0.02945] | +0.00428 [−0.01751, +0.02952] |
| NFL | 51 / 5 / 3 | +0.00291 [−0.01076, +0.02232] | +0.00291 [−0.01076, +0.02232] | +0.01614 [−0.05072, +0.07125] | +0.01614 [−0.05072, +0.07125] |

On common NBA legs, the paired switch-minus-raw Brier difference is **−0.00189 [−0.00442, +0.00060]** and LL is **−0.00655 [−0.01552, +0.00242]**. Both intervals cross zero. On common NHL legs the paired differences are **+0.000020 [0.000000, +0.000053]** Brier and **+0.000056 [0.000000, +0.000148]** LL. The NFL switch makes no probability changes. These intervals condition on the selected, exposed sample and do not correct for earlier research or establish performance of the entire ticket selection policy.

The selected pools changed materially: off/on NBA props were 952/845 binary-graded leg occurrences, NHL props 174/340, and NFL props 53/69. All selected binary-graded legs in this replay were props. NHL points NO contributed 173 off and 339 on; their off/on model-minus-ask Brier was +0.00091 / +0.00166 and LL +0.00504 / +0.00619. These off/on aggregates use different selections and are not a paired effect. Complete means, scores, intervals and counts are in [results.json](results.json); paired differences are in [paired.json](paired.json).

[verify.py](verify.py) checked frozen input hashes, selected source rows, switch arithmetic, optimizer eligibility, game and player grouping, target attainment, exact-side grades, ticket counts and score arithmetic. The four switch tests in [test_replay.py](test_replay.py) passed, including the ≥0.95 boundary, NHL exception, rollback and invalid-input behavior. Verification checks selected outputs and arithmetic; it does not independently prove optimizer optimality, quote execution, source timestamp custody or settlement provenance. No inputs were invalid under the replay's input check. No live database, daemon, order, RFQ, Firecrawl call or production configuration was changed; no model or policy was promoted.

Next, keep the switch default-off and NHL points NO excluded from the NHL blend. For any enablement, first evaluate a genuinely untouched, preregistered held-out cohort against both raw and same-side asks on Brier and log loss, confirm route and void semantics, and pass the unchanged promotion and certification gates. Continue with another eligible queue item; do not re-audit locked P1.

VERDICT_SUMMARY: DONE; 1,621 exposed real-Kalshi comparisons across 147 games and 16 dates, 0 independently verified held-out OOS comparisons, and 0 models or policies promoted; confidence: high.
