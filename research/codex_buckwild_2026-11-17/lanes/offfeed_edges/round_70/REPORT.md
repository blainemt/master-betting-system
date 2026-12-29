# Head coach: round 69 found a weak rink model, not a betting edge

The NHL rink adjustment lost to a sensible general correction and had no independently frozen prices. The next drill was to close the evidence gap: finish settlement matching and compare the same windy-game contract bought early and late. We recovered the remaining request errors and identified a settlement-type problem, but the timing comparison is far too small to decide. Next, preserve both entry times and exact contract identity for many more games; separately get independently timed goalie announcements and usable asks.

## Early versus late wind entries: NEEDS_FORWARD_DATA

We committed the [plan](PREREG.md) as `6cade0270a81a14b7e1dcd54cb6b0f9f584c6b52` before this round's outcome calculations. It asks whether buying the **same** under earlier or later earned more after a fee proxy; either direction could win. This is a replay of a previously examined forward cohort, not a fresh blind test. The pre-set minimum was 20 matched games per sport for this comparison.

| Same game, same contract | Settled pairs | Early / later average ask | Early minus later net per contract | 95% game interval |
|---|---:|---:|---:|---:|
| NFL | 1 | 53¢ / 53¢ | 0.00¢ | unavailable |
| College football | 3 | 50.00¢ / 50.67¢ | +0.665¢ | [0.00¢, +1.994¢] |

Both entries on each pair have the same result; their economic difference is the entry price and fee. The college sample's 1¢-worse stress changed the paired difference to +0.664¢ per contract. The bootstrap interval from three games is unstable and cannot establish a durable difference. Two sports were planned; **zero of two formal tests ran** below the minimum. The registered BH/BY family uses p=1 for unavailable tests; no observed p or q is claimed. The coach's requirement for a completed, adequately powered economic test was **not met** this round. [Pairs and code](paired_wind_results.json).

## Frozen forward paper tests

The cohort runs Nov 25 through Nov 28 **5:24 PM PT**. We used prior saved receipts and queried the remaining or previously unresolved markets, then retried the two request errors: all **2,841 unique planned tickers** have a response. **95 returned a final `scalar` result**, not binary YES/NO; we did not guess how those should grade. The affected late S1L subset includes 74 such records. Games after the cutoff were excluded even if they have now finished. The exposed samples overlap earlier rounds and are not independent fresh results. Exact-event/ticker matching does not by itself prove player/game mapping, quote size, availability, fee rounding, or a fill. [Reconciliation](reconciliation.json), [receipts](settlement_receipts.json), [ask scores](ask_scores.json).

| Paper strategy | Matched result | Fee-proxy ROI at recorded ask | At 1¢ worse |
|---|---:|---:|---:|
| NFL W1a late windy under | 2 wins / 2 games | +98.50% | +94.57% |
| NFL W1e early windy under | 2 / 2 | +81.97% | +78.67% |
| NFL W1a2 stadium-adjusted under | 1 / 1 | +85.39% | +81.97% |
| CFB W1a late windy under | 7 / 11 | +22.66% | +20.28% |
| CFB W1e early windy under | 10 / 18 | +4.82% | +2.82% |
| CFB W1a2 stadium-adjusted under | 7 / 11 | +22.66% | +20.28% |
| NFL W1m model rungs | 27 / 32 rungs, 2 games | +58.82% | +55.85% |
| CFB W1m model rungs | 97 / 181 rungs, 11 games | +6.12% | +4.00% |
| NBA S1P scorekeeper picks | 8 / 21 picks, 11 games | −20.95% | −22.63% |

These are indicative paper returns, not verified execution. W1m rungs within a game overlap. For CFB late under, the game-clustered 95% ROI interval is **−32.12% to +78.00%**; for NBA S1P it is **−46.51% to +9.80%**. Two-game NFL intervals are not reliable evidence of an edge. Wind requires at least **40 windy games per sport** and its other frozen criteria. Scorekeeper S1 requires its original 150-leg and other eligibility checks. The 150 count alone does not solve the excluded scalar outcomes, overlapping rungs and unverified mapping. **All economic verdicts: NEEDS_FORWARD_DATA.**

For NBA S1L, **2,505 rungs across 24 games** had binary final results: model versus market-mid log loss **0.459918 vs 0.459574**, difference **+0.000344** [−0.000740, +0.001392] by game. Mean model/mid/actual probabilities were **41.92% / 42.00% / 42.36%**. Mid is not an executable ask. The S1L paper record saved the midpoint as its price, so ask log loss for those rungs is unavailable.

For the separate 21 NBA S1P picks, recorded-ask versus model log loss was **0.59758 vs 0.62461**, Brier **0.20456 vs 0.21728**; observed hit rate **38.10%**, average ask **46.14%**, model **50.86%**. Model-minus-ask log-loss 95% interval is **[−0.00547, +0.05008]**. This is a selected, small, exposed paper subset, not a new model certification. N1b still has **0 signals and 0 verified 30-minute follow-ups**, versus 100 required. Its CLV is unknown. The collector database itself still records zero grades; the local [status run](results/STATUS.md) is read-only and its displayed generic quote moves are not verified CLV.

## Goalie source and next drill

The read-only goalie-page parser now finds **381 repeated confirmed observations, 68 unique page/game/name candidates**, across 35 pages; nine of those had no recognized matchup format; page-side and player identity are provisional. Receipt time and page-reported confirmation do not prove when news first became public. No first-public time, exact team/contract identity, displayed size, or actionable N1c signal was validated here; native quote matching was **not refreshed**. The earlier round 52 had 0/60 valid signals. [Parser output](goalie_candidates.json). Five new ranked ideas and an open claim are in [the local handoff](IDEAS_AND_CLAIM.md); the shared catalog and playbook are outside this round's permitted write scope.

Next, distinguish `scalar` final results using the exact contract rules and authoritative payout data before grading; independently verify event/player identity and ask size; collect a new forward paired cohort with a common ticker. For goalie news, preserve an independent first-public receipt and the immediately preceding expectation before matching the next native quote. No shadow feature was promoted or changed.

## Parlay readiness and resources

This round built **0** paper 750x+ combinations, observed **0** maker prices and settled **0/0**. Full-day counts, model joint chance and fill haircut are unknown. Gross break-even probability is **0.1333% at 750x** and **0.1000% at 1000x** before costs; the model-to-break-even gap is unknown. No newly independent calibrated legs were verified in the 75–<85% or 85–<95% buckets. [Scoreboard entry](SCOREBOARD_ENTRY.md).

Firecrawl used **0 credits** this round; live remaining was **59,187 at 9:59 PM PT Nov 28**, above the 15,000 reserve, subject to concurrent use. The collector was running and was not edited. No bets, orders, RFQs, exchange tickets, pushes or protected-service changes. The sealed historical 2026–27 season and named holdouts were not opened.
