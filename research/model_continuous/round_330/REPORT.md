The strongest counterargument is that all 84 sides were already studied, and event order does not establish an inbound possession, a coach's intent, or the availability of the feed before the quote. The interaction coefficients are arbitrary. **Verdict: no market edge or model change is justified; confidence is high in the verified arithmetic and low in generalizing this proxy.**

The [preregistration](PREREG.md) was committed as `3effdd9f3` before feature extraction and rescoring. For the player's team, the first feature counts its prior identified offensive-foul groups with a same-clock substitution before the next recognized basketball event. For its opponent, the second counts prior opposing offensive-foul groups followed by the first recognized event being a made shot by that opponent within 24 game-clock seconds. The additive control and opposite-signed interaction sensitivities are fixed, arbitrary perturbations of the recorded model probability, not fitted models. They do not measure whether an inbound actually occurred or whether a coach substituted because of the foul.

All **84 of 84** previously studied ticket-associated NBA player-points sides passed the frozen filters: **39 ticker-identified games**, **11 dates**, **70 hits**, **57 YES** and **27 NO**. These are **84 newly calculated exposed sensitivity comparisons on reused real-Kalshi sides**, with **0 newly sourced sides**; they are not held-out OOS. Ticket-associated recorded asks are not verified individual fills. Across the 491 unique named historical game files read, the parser collapsed **1,310** same-team, same-clock offensive-foul occurrences after their first occurrence; this is an operational deduplication, not proof that every collapsed occurrence was the same foul.

The first feature ranged **0.05882–0.42857**, with **14–38** identified foul groups and **1–12** substitution responses per side. The second ranged **0.07692–0.50000**, with **13–53** identified opponent-foul groups and **2–17** subsequent makes per side. All **84** sides had a nonzero interaction. Historical dates alone do not establish prequote data custody.

| Forecast on the same sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.83016 | 0.12726 | 0.40642 |
| Recorded Kalshi ask | 0.80179 | 0.12366 | 0.40345 |
| Additive control | 0.83492 | 0.12948 | 0.41155 |
| Positive interaction | 0.83599 | 0.13026 | 0.41350 |
| Negative interaction | 0.83378 | 0.12874 | 0.40975 |

Lower scores are better. Paired differences and 95% whole-game bootstrap intervals:

| Comparison | Brier difference | Log-loss difference |
|---|---:|---:|
| Model minus ask | +0.003602 [−0.012938, +0.023913] | +0.002969 [−0.041295, +0.053798] |
| Control minus ask | +0.005815 [−0.011539, +0.027309] | +0.008102 [−0.038708, +0.062420] |
| Positive minus ask | +0.006600 [−0.011015, +0.028470] | +0.010049 [−0.037860, +0.065617] |
| Negative minus ask | +0.005082 [−0.011956, +0.026384] | +0.006296 [−0.039736, +0.059311] |
| Positive minus control | +0.000784 [+0.000173, +0.001531] | +0.001947 [+0.000125, +0.004127] |
| Negative minus control | −0.000733 [−0.001474, −0.000119] | −0.001806 [−0.003958, +0.000011] |

All candidate-minus-ask intervals cross zero. The negative sensitivity's apparent Brier improvement over the arbitrary control is an exposed, selected-research result and does not establish that the original coaching mechanism works. The **5,000** paired draws omit date dependence, repeated research, feed and execution uncertainty.

The [analysis](analyze.py), [row evidence](rows.jsonl), [results and input hashes](results.json), and separately written [verifier](verify.py) preserve the work. The [verification](verification.json) reconstructed **84 rows** over **780 unique game-team histories**, checked **493 input hashes**, and reproduced feature counts, scores and intervals. The verifier exposed a first-pass omission of offensive-charge events; the parser was corrected and both programs rerun. Verification did not independently authenticate original settlements, historical feed completeness or receipt times, asks or fills.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d pending new synchronized player state and timed asks: **0 newly scored timed live-ask comparisons**. The November 29 holdout remains blocked by later queue direction and was not reopened: **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 6 waits during the protected-source offload and CURRENT 9 for the separately owned union ledger. CURRENT 13 was not polled before its next permitted time, **5:39:50 AM Pacific December 2**, so **0 newly scored prospective comparisons** were produced.

A new review-and-lineup hypothesis was appended to the queue, shared backlog and playbook. The backlog and playbook already contained unrelated uncommitted changes; those shared-file changes are left uncommitted to avoid including another job's work. Next, do not repeat this proxy as a test of the original claim. A useful test needs authenticated possessions, foul context, coach and lineup continuity, prequote custody and a separately frozen cohort against timed, sized exact-side asks after fees. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred.

VERDICT_SUMMARY: DONE with 84 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
