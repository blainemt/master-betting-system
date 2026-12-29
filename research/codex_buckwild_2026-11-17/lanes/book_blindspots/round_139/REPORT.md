# Head coach — round 138 review

The last round's next-day ladder did not list, and its same-day fallback threw away the entire slate because some games were no longer pregame. That protected the holdout but produced no economic result. This round kept individually pregame fixtures and used native displayed asks. It found no positive fee-adjusted guaranteed-payout bound in one snapshot. **NEEDS_FORWARD_DATA; confidence high in the narrow recorded arithmetic, unknown in any profitable edge.** No model was promoted.

## CBB actual-price screen

The [preregistration and collector](PREREG.md) were committed as `592d414f3` before the target prices were requested. From **1:52:01–1:52:05 AM PT on Dec 1**, a public read-only snapshot returned 56 same-date winner, 56 spread and 56 total events, and 65 sanitized pregame schedule fixtures. Forty-three games matched uniquely to two priced winner teams and survived the 95-minute cutoff. Five winner events had ambiguous schedule matches and eight did not have two valid priced winner teams. Spread and total matching each excluded 13 events without an eligible winner. The collector excluded 79 spread and two total rows for its strict quote checks.

| Dec 1 pregame CBB | Adjacent nonoverlapping pairs | Games | Positive fee-adjusted lower bounds | Best lower-bound margin | Best after +1¢ on each leg |
|---|---:|---:|---:|---:|---:|
| Spread | 258 | 43 | 0 | −4.40¢ | −6.39¢ |
| Total | 353 | 43 | 0 | −6.47¢ | −8.46¢ |

The lower bound buys the easier YES and the harder NO; it depends on binary, consistent settlements, not independently established legal equivalence. The opposite construction has a payout **at most** $1, so a positive `1 − cost` there is not a profit guarantee: spread reverse margins ranged −65.66¢ to +10.97¢, total −98.14¢ to +4.54¢. All 611 pairs have positive listed easier-YES ask size and harder-YES bid size in their retained responses, but those are simultaneous-looking listing fields, not verified order-book history or proof that either side could fill. Prices are response-time indications, with the smooth fee proxy `0.07 × p × (1 − p)`; actual per-order rounding, cancellation, latency, depth and execution are unverified. The responses covered about four seconds, not an injury-hour or day-long watch.

For the earlier F138-1 quote prediction, 57 narrow spread pairs (gap ≤2 points, 24 games) had mean reverse cost **$1.00788**, while 75 wide pairs (gap ≥5, 28 games) averaged **$1.01325**, a raw difference of **+0.54¢**. These are selected rungs in overlapping games, potentially different strike locations and distributions, not independent samples; wider gap inherently changes the underlying event probability. Neither a confidence interval nor a causal, adjusted or settled edge follows. F138-1 is a descriptive directional observation, still **OPEN** for its preregistered multi-date test.

The [retained compressed receipts](receipt.json.gz), [selected prices](capture.json) and [verification](verification.json) check response hashes, selected ticker membership and quotes, fee arithmetic, non-reuse, schedule identity and time gate. The verifier shares the provider and identity helper, and did not reconstruct selection completeness, independently authenticate event rules or schedule, establish exchange quote times or prove fills. The original ESPN schedule response may contain other outcomes and was intentionally not stored; only pregame identities, teams and start times were retained. No current-season outcome, sealed pool or settlement was inspected.

## Candidates, extrapolation and inference

- **B139-1:** a +0.54¢ wide-versus-narrow reverse-cost difference is a descriptive **LEAD on price structure**, not an economic edge; no matched or adjusted comparison.
- **B139-2:** **NULL for a positive conditional bound in this snapshot only**; this is neither a market-wide null nor a settled-return result.
- **B139-3–5:** **UNTESTABLE** here without independently timestamped news, depth changes, and lineup/coach data.
- [F139-1–3](EXTRAPOLATION.md) are open predictions grounded in update costs, feed adoption and thin-market attention. F1/P1–P3, C8.7/B18, B25 and F12 received no newly eligible independent evidence and remain unchanged; no earlier claim was confirmed or refuted.

Six slots were specified, **zero settled or inferential tests** were run. Thus effect CIs, p-values and BH/BY q-values are unavailable. The prior cumulative count-only lower bound remains **433,547**; complete historical p-values and concurrent-test counts are unavailable, so a cumulative corrected q-value cannot honestly be computed. This did not meet the request for a settled economic score: current-season outcomes are held out and the prospective window has not been released. Next, prospectively acquire more dates and news-to-depth clocks, freeze one game-level selection, then grade a separately authorized independent outcome cohort with authentic rules, sizes, costs, clustering and multiplicity; do not recycle this one snapshot as a winner.

## Scoreboard and operational boundaries

New independent model-forecast legs graded: **0**. CBB spread and total model-versus-ask log loss, calibration and paper ROI are **unknown**, including both 75–<85% and 85–<95% bins. [Local scoreboard entry](SCOREBOARD_ENTRY.md) records the round without altering prior values. Round-built 750x+ paper constructions, maker-priced tickets, verified positive-EV tickets, settled tickets and hits: **0 / 0 / 0 / 0 / 0**; day-wide counts, actual fill haircut and calibrated joint probability are unknown. The gross joint break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before further costs.

Firecrawl credits spent this round **0**; the guard reported **51,202 remaining** and a **15,000** floor, a concurrent point-in-time balance. The requested shared `harvest.py` was not run because its writes are outside this round's authorized folder. No external research page or hidden agent instruction was consumed. Local predictions and claim were retained in this lane because the narrower round-only write scope prohibits editing the shared evolution/playbook files. No bets, orders, RFQs, venue tickets, pushes, file deletions or protected-service changes were made.
