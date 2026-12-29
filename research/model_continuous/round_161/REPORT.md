# Round 161 — holdout check and clock-replay selection uncertainty

The strongest counterargument is that there are **no new real-Kalshi price comparisons** here. The historical clock replay uses selected, previously studied records, reconstructed events and no synchronized live asks. Its intervals cannot establish what was observable at the time or whether either estimate beats a market price.

**Verdict: WAITING for further eligible November 29 holdout settlements. The restored historical records show a smaller clock advantage than the previously included records, but this is not a live trading result. No model or policy promoted. Confidence: high in the checked counts and arithmetic; unknown for a live Kalshi edge.**

At 5:30 p.m. Pacific on November 30, the unchanged [holdout protocol](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons, 0 new exposed real-Kalshi comparisons and 0 new timed live-ask comparisons**. Among 5,374 included paper candidate sides in the returned final-game schedules, 5,262 had already been scored. The other 112 sides represent 62 tickers with finalized scalar results; the frozen rule excludes them from binary scoring. A second request rechecked the 62 tickers and found no changes in status, result or settlement time. The first holdout commit, production rule and configuration hashes, and four forecast seals matched their freeze. This is a check of saved candidates and returned schedules, not a complete market census; a recorded native ask is not a fill. CURRENT 4 remains OPEN. See the [candidate partition](absence_verification.json), [results](results.json), [independent recheck](verification.json), [schedule](schedule_check.json), and [freeze verification](freeze_verification.json).

The corrected [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) already existed for November 29 and was not rerun. The [frozen live-clock test](../live_clock_2026-11-29/PREREG.md) has been explored on unpriced historical NBA events in [round 125](../round_125/REPORT.md), with shot-value corrections for a 40-game sample in [round 158](../round_158/REPORT.md). This remains an exposed historical calibration diagnostic, not the preregistered timestamp-authenticated live-ask test.

I calculated game-clustered uncertainty for the two groups identified in [round 160](../round_160/REPORT.md): records already included before the shot-value correction and records restored by it. Negative clock-minus-ignore loss favors the clock-aware estimate. Intervals are 95% percentile intervals from 10,000 joint resamples of the 40 games; means are weighted by the number of snapshots in each resampled game. The four snapshots per player-game-market record share an outcome and are not independent bets.

| Historical group | Snapshots / records / games | Clock minus ignore Brier [95% interval] | Clock minus ignore log loss [95% interval] |
|---|---:|---:|---:|
| Previously included | 15,416 / 3,854 / 40 | -0.05024 [-0.05782, -0.04286] | -0.13111 [-0.15894, -0.10386] |
| Restored | 1,156 / 289 / 33 | -0.00498 [-0.02389, +0.01656] | +0.05226 [-0.02976, +0.15940] |
| Restored minus previously included | — | +0.04525 [+0.02548, +0.06765] | +0.18337 [+0.10264, +0.28559] |

The restored group alone has intervals spanning zero for both losses. The joint resampling shows a positive difference between the groups on both metrics in this sample: the clock estimate's apparent advantage was smaller for restored records. That difference is descriptive, not a causal effect of the correction. Reconciliation and final participation determine selection; restored and previously included records may differ in other ways. All intervals address game sampling only, not archived event ordering, live availability, selection, source errors or missing prices. No new estimates were fitted and no November 29 live-ticket settlements were opened to choose a rule.

The [calculation and output](clock_uncertainty.py) and [independent vectorized verification](clock_verification.json) reproduce the group counts, point estimates and intervals. The verifier recomputed losses and bootstrap weights separately; all estimates and endpoints matched within 1e-12. No bootstrap draw lacked a group.

Next, keep the frozen holdout open without recounting prior sides. A meaningful live-market comparison still needs pre-end player-state observations paired with synchronized native asks and independently recorded outcomes. Production settings and certification gates remain unchanged. No bet, order, RFQ, spending, Firecrawl use or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 1156 restored unpriced historical snapshots across 33 games, and 0 models or policies promoted; confidence: high
