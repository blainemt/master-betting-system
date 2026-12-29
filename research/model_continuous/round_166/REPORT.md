# Round 166 — holdout check and clock replay by game

The strongest counterargument is that there are **no new comparisons against a real Kalshi price**. The clock sensitivity uses selected, previously studied historical snapshots with no synchronized live asks. Beating a clock-ignoring baseline does not establish an edge over the market or prove that the reconstructed inputs were available in real time.

**Verdict: WAITING for additional eligible November 29 holdout settlements and an authenticated live-ask clock comparison. No model or policy was promoted. Confidence: high in the independently checked counts and arithmetic; unknown whether the clock estimate beats a live Kalshi ask.**

At 9:29 p.m. Pacific on November 30, the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons and 0 new exposed real-Kalshi comparisons**. The returned final-game schedules contained 5,374 included candidate sides, of which 5,262 had been scored previously. The remaining 112 sides represented 62 tickers, all with finalized scalar results excluded by the frozen binary rule. A second public market request rechecked all 62 tickers and found no changes in status, result or settlement time. The original preregistration, production rule and configuration hashes and four forecast seals matched the freeze. This check covers saved included candidates and returned schedules, not all Kalshi markets; a recorded native ask is not a fill. CURRENT 4 remains OPEN. See the [results](results.json), [candidate partition](absence_verification.json), [market recheck](verification.json), [schedules](schedule_check.json), and [freeze verification](freeze_verification.json).

The corrected [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already written for November 29, so it was not repeated or counted as new work.

For the [frozen clock paper test](../live_clock_2026-11-29/PREREG.md), I examined game weighting and concentration on the [round 158 corrected replay](../round_158/REPORT.md): **16,572 previously scored unpriced snapshots across 40 games, with 0 live asks**. Each player-game-market record contributes four snapshots sharing one final outcome; these are not independent bets. Negative clock-minus-ignore loss favors the clock estimate. Log loss clips probabilities to [0.001, 0.999].

| Measure | Snapshot-weighted clock minus ignore | Equal-game clock minus ignore | Games favoring clock / ignore | Range after leaving out one game |
|---|---:|---:|---:|---:|
| Brier | -0.04708 | -0.04722 | 39 / 1 | [-0.04871, -0.04593] |
| Log loss | -0.11832 | -0.12005 | 37 / 3 | [-0.12403, -0.11445] |

Game sizes range from 312 to 512 snapshots. Equal weighting and each single-game removal retain the apparent advantage in this sample, but this is an exposed sensitivity analysis, not independent replication or a confidence interval. The replay conditions on final participation and box-score reconciliation, and event ordering, live information custody and on-floor status remain uncertain. The missing live asks prevent any market comparison. No new live snapshots were scored and no November 29 live-ticket settlement was opened to fit or choose a rule. The [calculation](clock_games.py), [game results](clock_games.json), and [independent verification](clock_verification.json) agree to 1e-12.

Next, keep the frozen holdout open without recounting earlier sides. The clock method needs synchronized pre-end player state and native live asks, defensible pregame rates, and independently recorded outcomes before market performance can be assessed. No production change, certification, bet, order, RFQ, spending, Firecrawl use or live database write was made.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 16572 previously scored unpriced historical snapshots across 40 games analyzed by game, and 0 models or policies promoted; confidence: high
