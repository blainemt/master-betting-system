# Round 127 — newly finalized NBA sides and live-clock evidence

The strongest counterargument is that the 103 apparently favorable sides are all from one game, include 46 pairs of opposite sides of the same ticker, and were selected by which markets had finalized at the check. They cannot establish a betting edge or support promotion. The clock replay has no synchronized Kalshi asks and no authenticated historical live receipt times.

**Verdict: the recorded model and frozen production rule each beat the recorded ask on this narrow, dependent slice; neither is certified. Nothing was promoted. Confidence: high in the checked counts, timing and arithmetic; low that this selected one-game result generalizes. Confidence is unknown for a live-clock edge against Kalshi.**

## Frozen November 29 holdout

At 7:57 p.m. Pacific, **103 newly finalized held-out OOS paper-side comparisons** from Clippers at Warriors met the unchanged [holdout preregistration](../holdout_2026-11-29/PREREG.md). These are additional to the 88 and 46 sides from the same game scored in rounds 125 and 126. This round scored **0 exposed real-Kalshi comparisons** and **0 ticket-associated comparisons**. The prices are recorded native Kalshi asks, not fills.

| Frozen slice | Sides / games / dates | Hits | Mean model / R_prod / ask | Model minus ask Brier / log loss | R_prod minus ask Brier / log loss |
|---|---:|---:|---|---|---|
| Other NBA props, p < 0.95 | 103 / 1 / 1 | 46 | 0.45471 / 0.46666 / 0.46845 | −0.00782 / −0.01314 | −0.00154 / −0.00305 |
| NBA props p ≥ 0.95 | 0 / 0 / 0 | — | — | — | — |
| NHL player-points NO | 0 / 0 / 0 | — | — | — | — |
| NFL props p 0.80–0.90 | 0 / 0 / 0 | — | — | — | — |
| Other eligible sport/market slices | 0 / 0 / 0 | — | — | — | — |

Negative differences favor the model or rule. Log loss clips probabilities to [0.001, 0.999]; date- or game-clustered intervals are unavailable on one game and one date. The 103 sides include 64 with underlying market result NO and 39 YES; this mix describes the selected subset, not all game markets.

The checked final games contained 4,622 included candidate sides; 4,308 had been scored in earlier rounds. Of the remaining 314, 103 qualified and 211 did not: 77 had finalized scalar results and 134 remained active. All 176 distinct checked tickers were independently re-requested; no excluded status or result changed. See the [schedule](schedule_check.json), [candidate partition](absence_verification.json), [scored rows](results.json), and [independent verification](verification.json). Candidate and schedule coverage is not a census of all Kalshi markets, and college schedule coverage may be incomplete.

The original holdout commit, production-rule hashes and four forecast seals matched ([freeze verification](freeze_verification.json)). The candidate freeze observed the probabilities at 10:59 a.m. Pacific after T0 and the recorded asks preceded the 5:30 p.m. start. The underlying NBA forecast was generated at 6:29 p.m. Pacific on November 28, before T0: it meets the written observation-time rule but was not newly generated after T0. CURRENT 4 remains OPEN for later eligible settlements.

## Reliability and frozen live-clock paper test

The requested printed Model % reliability analysis was already completed and corrected today in the [reliability report](../reliability_2026-11-29/REPORT.md); it was not rerun or counted as new evidence. It used 4,174 previously scored sides from 13 games on one date and had 0 live-timed model probabilities. The pooled 80–90% bucket hit 322/382, and the 95%+ bucket hit 22/41. Repeated correlated sides limit the interpretation.

The [frozen live-clock test](../live_clock_2026-11-29/PREREG.md) was run in [round 125](../round_125/REPORT.md) and checked in [round 126](../round_126/REPORT.md). That exposed historical replay covered 484,280 snapshot-side observations across 1,232 NBA games and had 0 synchronized live asks. Clock-aware minus clock-ignoring Brier was −0.04876, with game-clustered 95% interval [−0.04992, −0.04759]; log loss was −0.13626 [−0.14026, −0.13201]. These are prior results, not new observations this round, and are calibration evidence rather than a held-out real-Kalshi comparison. Archived play sequences lack authenticated wall-clock receipt times; the replay used regulation time as a possession proxy, could not model on-floor state, and conditioned on later box appearances and reconciliation.

This round's [source check](clock_source_check.json) found no additional eligible timed live-ask join in the inspected C5, shadow-night, and saved NFL snapshot sources: **0 new scored live snapshots and 0 new timed live-ask comparisons**. C5 lacks embedded snapshot and quote receipt times; its candidate code can also substitute a model value for an illiquid ask. The saved NFL snapshot has a time field, but its collection code does not save the remaining play counts required by the frozen NFL rule, and the quote collector does not save an observation-time wrapper. This is a scoped source check, not proof that no qualifying data exist elsewhere. No November 29 live ticket settlement was opened.

Next, check the remaining candidates as they finalize without recounting earlier ticker-side pairs. For the clock model, obtain authenticated pre-end player states with the required remaining possessions or plays and contemporaneously timestamped real asks, then score the unchanged rule on eligible sessions. Keep production and promotion gates unchanged. Paper only: no bets, orders, RFQs, spending, Firecrawl calls or live database writes.

VERDICT_SUMMARY: 0 exposed real-Kalshi comparisons, 103 new held-out OOS real-Kalshi paper-side comparisons across 1 game, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high.
