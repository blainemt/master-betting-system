# Round 160 — holdout check and restored-record clock diagnostic

The strongest counterargument is that this round has **no new comparison against a real Kalshi price**. The clock results reuse a selected, previously studied sample of reconstructed historical events with no synchronized live asks. Even a correct final box match does not establish what was observable at the quoted moment; these results cannot establish a market edge.

**Verdict: WAITING for additional eligible November 29 holdout settlements. No model or policy promoted. Confidence: high in the checked counts and arithmetic; unknown whether the clock-aware probability beats live Kalshi asks.**

At 4:36 p.m. Pacific on November 30, the unchanged [holdout protocol](../holdout_2026-11-29/PREREG.md) produced **0 new held-out OOS real-Kalshi paper-side comparisons, 0 new exposed real-Kalshi comparisons, and 0 new timed live-ask comparisons**. Of 5,374 included candidate sides belonging to final games in the returned schedules, 5,262 had already been scored. The remaining 112 sides represented 62 tickers, all with finalized scalar results, which the frozen binary rule excludes. An independent second request found no change in those tickers' status, result or settlement time. The rule and production hashes, preregistration and four forecast seals matched the freeze. This checks saved candidates and returned schedules, not a complete market census; a recorded native ask is not a fill. CURRENT 4 stays OPEN. See [candidate partition](absence_verification.json), [results](results.json), [independent recheck](verification.json), [schedules](schedule_check.json) and [freeze verification](freeze_verification.json).

The corrected [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already written on November 29 and was not rerun. The [frozen live-clock test](../live_clock_2026-11-29/PREREG.md) was previously scored on unpriced, exposed historical NBA data in [round 125](../round_125/REPORT.md); [round 158](../round_158/REPORT.md) corrected shot values for a selected 40-game sample. It did not supply timed live asks.

I separated the corrected 40-game replay into the records already reconciled before the shot-value correction and those restored by it. Forecasts, outcomes, four snapshots per record, and scoring formulas were already fixed by the prior replay; this is a post-hoc selection diagnostic, not a fresh prospective test. Negative clock-minus-ignore loss favors the clock-aware probability.

| Corrected historical sample | Snapshots | Player-game-market records | Games | Clock-minus-ignore Brier | Clock-minus-ignore log loss |
|---|---:|---:|---:|---:|---:|
| Previously included | 15,416 | 3,854 | 40 | -0.05024 | -0.13111 |
| Restored by correction | 1,156 | 289 | 33 | -0.00498 | +0.05226 |
| Combined | 16,572 | 4,143 | 40 | -0.04708 | -0.11832 |

The restored records weaken the combined clock advantage by +0.00316 Brier and +0.01279 log loss. Their Brier difference still favors the clock method slightly, but their log-loss difference favors the clock-ignoring method. Broken out by market, restored points (388 snapshots) had Brier / log-loss differences of -0.01239 / +0.02858, points-rebounds-assists (380) -0.01660 / +0.04529, and made threes (388) +0.01381 / +0.08276. No assists or rebounds records were restored. These overlapping snapshots share players, games and outcomes; they are descriptive, not independent bets. The changed selection depends on final-box reconciliation and final participation, and the sample is neither representative nor independently priced.

The [calculation](selection_diagnostic.py), [market breakdown](selection_results.json), and [independent verifier](selection_verification.json) preserve the results. The verifier joined transition records independently, checked the previously included snapshots against the original replay, and recalculated every market count and score. No November 29 live-ticket settlements were opened to fit or choose a rule.

Next, continue the frozen holdout without recounting prior sides. A meaningful live-market test still needs contemporaneous player-state observations and synchronized native asks, with event ordering resolved. No production change, certification, bet, order, RFQ, spending, Firecrawl use or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 1156 restored unpriced historical snapshots across 33 games, and 0 models or policies promoted; confidence: high
