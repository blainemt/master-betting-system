# Round 144 — holdout check and clock-loss concentration

The strongest counterargument is that the historical clock replay has no synchronized Kalshi asks or authenticated live receipt times. Its improvement over the clock-ignoring estimate does not establish an edge over a live price. The concentration analysis also ranks observations using their eventual outcomes, so it cannot be used as a live selection rule.

**Verdict: WAITING for further qualifying holdout settlements; no model or policy promoted. Confidence: high in the checked counts and arithmetic; unknown for a live Kalshi edge.**

At 4:17 a.m. Pacific on November 30, the unchanged [November 29 holdout](../holdout_2026-11-29/PREREG.md) yielded **0 new held-out OOS real-Kalshi paper-side comparisons**, **0 exposed real-Kalshi comparisons**, and **0 new timed live-ask comparisons**. Earlier eligible games have already been scored, so WAITING refers to new sides within this checked universe.

The returned final-game schedules contained **5,374** included candidate sides: **5,262** had already been scored and the remaining **112** had finalized scalar results, excluded by the frozen binary-settlement rule. A second market request rechecked all **62** underlying tickers with no status or result changes. The schedule and saved-candidate universe are not a census of Kalshi markets; college schedule coverage may be incomplete. The original T0, rule hashes, and four forecast seals matched. Native recorded asks are prices, not verified fills. The [results](results.json), [independent recheck](verification.json), [candidate partition](absence_verification.json), [schedule](schedule_check.json), and [freeze verification](freeze_verification.json) document the check. CURRENT 4 remains OPEN.

The assigned [printed Model % reliability report](../reliability_2026-11-29/REPORT.md) was already completed for November 29 and was not rerun or counted as new evidence. It covers **4,174** previously scored sides across **13** games on one date and **0** live-timed model probabilities; multiple sides and rungs are dependent.

The frozen [clock paper test](../live_clock_2026-11-29/PREREG.md) was scored in [round 125](../round_125/REPORT.md): **484,280** historical observations across **1,232** NBA games and **166** dates, with **0** synchronized asks. This round adds **0** replay observations. Clock minus ignore Brier was **−0.04876**, and clipped log loss was **−0.13626**. These are exposed historical calibration differences, not held-out OOS or real-Kalshi price comparisons.

To see how much the historical result depends on unusually large individual loss differences, we ranked the existing observations by absolute clock-minus-ignore log-loss difference. Ties use their original row order. The first 1% is rounded up to a whole observation; negative differences favor the clock estimate.

| Observations removed after ranking | Share of total signed log-loss difference contributed by removed rows | Clock minus ignore Brier on remaining rows | Clock minus ignore log loss on remaining rows |
|---|---:|---:|---:|
| 4,843, approximately 1% | 8.38% | −0.04641 | −0.12611 |
| 24,214, exactly 5% | 32.54% | −0.03519 | −0.09676 |

Removing the largest differences still leaves lower average losses for the clock estimate, but this is an outcome-dependent sensitivity calculation on the same selected replay, not an independently validated strategy. Shares are signed contributions to the net loss difference, not fractions of absolute error. Observations repeat within games and player-market records. The replay also conditions on eventual positive-minute appearance and reconciliation, uses regulation time as a possession proxy, and lacks reliable on-floor states. The [calculation](concentration.py), [results](concentration.json), and independently written [streaming check](concentration_verification.json) agree. No November 29 live ticket settlement was opened for this analysis.

Next, check later eligible binary settlements without recounting sides, and evaluate the frozen clock method on authenticated pre-end player states paired with contemporaneously timestamped native live asks and later settlements. Paper only; no bets, orders, RFQs, spending, Firecrawl, live database writes, or production changes.

VERDICT_SUMMARY: WAITING with 0 exposed real-Kalshi comparisons, 0 new held-out OOS real-Kalshi paper-side comparisons, 0 new timed live-ask comparisons, 484280 previously scored clock-replay observations across 1232 games and 166 dates with 0 asks, 24214 largest-loss-difference observations contributing 32.54% of the signed log-loss improvement, and 0 models or policies promoted; confidence: high
