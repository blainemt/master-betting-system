# Round 140 — frozen holdout and clock replay absolute scores

The strongest counterargument is that the clock replay has no synchronized Kalshi asks and no authenticated historical live receipt times. Its apparent calibration improvement cannot establish an edge over the market. It also uses a reconstructed archive that selects later positive-minute appearances and excludes PBP-to-box reconciliation failures.

**Verdict: WAITING for new eligible holdout settlements. The previously scored clock replay favors the clock-aware estimate over the clock-ignoring estimate, but does not establish a market edge. No model or policy was promoted. Confidence: high in the checked counts and arithmetic; unknown for a live Kalshi edge.**

## Frozen November 29 holdout

At 12:04 a.m. Pacific on November 30, the unchanged [holdout protocol](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 exposed real-Kalshi comparisons**, **0 ticket-associated comparisons**, and **0 new timed live-ask comparisons**. Prior eligible games have already been scored; WAITING refers to the absence of *new* eligible binary-settled sides, not a claim that no qualifying game has ever settled.

The returned final-game schedules contained **5,374** included candidate sides, of which **5,262** were previously scored. The remaining **112** sides had finalized scalar results and were excluded under the frozen binary-settlement rule. All **62** distinct remaining tickers were independently rechecked, with no change in status or result. This is the included paper-candidate universe in the returned schedules, not all Kalshi markets; college schedule coverage may be incomplete. Recorded native asks are prices, not verified fills. The original T0, rule hashes, and four forecast seals matched. See [results](results.json), [independent market recheck](verification.json), [candidate partition](absence_verification.json), [schedule](schedule_check.json), and [freeze verification](freeze_verification.json). CURRENT 4 remains OPEN.

The assigned [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) already exists and was not rerun or counted as new. It describes **4,174** previously scored sides from **13** games on one date, with **0** live-timed model probabilities. Opposite sides and multiple rungs are dependent.

## Frozen live-clock paper test

The [frozen test](../live_clock_2026-11-29/PREREG.md) was scored in [round 125](../round_125/REPORT.md). This round computes absolute losses for those same previously scored rows; it adds **0 newly scored replay observations** and **0 synchronized asks**. The observations span **1,232** NBA games and **166** dates, and repeat each player-game-market across four clock states. Negative clock-minus-ignore differences favor the clock estimate. Log loss clips probabilities to [0.001, 0.999].

| Previously scored states | Observations | Hits | Mean clock / ignore p | Clock / ignore Brier | Clock / ignore log loss |
|---|---:|---:|---:|---:|---:|
| All | 484,280 | 255,248 | 0.53491 / 0.63055 | 0.09195 / 0.14071 | 0.30622 / 0.44248 |
| Line not yet reached | 326,460 | 97,428 | 0.31007 / 0.45195 | 0.13640 / 0.20874 | 0.45377 / 0.65590 |
| Line already reached | 157,820 | 157,820 | 1.00000 / 1.00000 | 0 / 0 | 0.00100 / 0.00100 |

The pooled clock-minus-ignore differences are **−0.04876 Brier** and **−0.13626 log loss**. When the line is already reached, both estimates equal 1 and their differences are zero. The larger differences in the unresolved subset are partly a mechanical consequence of dropping those tied states, as [round 131](../round_131/REPORT.md) explained; this is not an independent replication. The absolute scores and differences were recalculated independently and checked against rounds 125 and 131 ([calculation](clock_absolute.py), [results](clock_absolute.json), [verification](clock_verification.json)).

The replay uses regulation time as a possession proxy, has no reliable live on-floor state, and cannot establish when the reconstructed PBP prefix was originally observed. It is exposed historical calibration, not held-out OOS or a real-Kalshi price comparison. No November 29 live ticket settlements were opened for this analysis.

Next, check later qualifying binary settlements under the unchanged holdout without recounting sides. Evaluate the frozen clock method on authenticated pre-end player states paired with contemporaneous native live asks and subsequent settlements before drawing a market conclusion. Paper only; no bets, orders, RFQs, spending, Firecrawl, live database writes, or production changes.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks and clock-minus-ignore Brier −0.04876 and log loss −0.13626, and 0 models or policies promoted; confidence: high
