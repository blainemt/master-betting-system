# Head coach: round 139 saw two frames, not the play

Round 139 proved quote arithmetic but did not observe the intervening book or establish a fill. This round sampled seven frames and verified the retained prices against raw responses; it still cannot identify a queue position, a complete order lifetime, a settlement return, or a model edge. The next drill is independently scheduled capture across many dates with trade aggressor and queue evidence, official rules and final settlements. Do not call an observed crossing a fill or recycle a college result as NBA proof.

## Verdict: NEEDS_FORWARD_DATA

Confidence is **high** in the verified arithmetic for the retained endpoints and **unknown** for maker profitability. On Dec 1, the prospective public-book capture matched **42 NCAAB games, 84 team markets and 168 contract sides**. All 84 books appeared in each of seven batches over approximately **181.7–181.9 seconds** per side. Of **512 eligible rule-labeled paper intentions**, **zero** had a sampled same-side ask strictly below the hypothetical bid. This is an observed endpoint count, not a fill rate. Missing moves between snapshots, queue, arrival, halts, counterfactual book effects and execution remain unknown. All 512 paths end censored after this short observation; none is proven unfilled. Side complements, two team markets and duplicate price rules overlap; 512 is not an independent-sample count.

The latest sampled ask was unchanged for **166 of 168 unique sides**, up for one and down for one; only two sides had any sampled ask change during the path. This is one early-morning slate and cannot characterize normal daily liquidity. The original size was below 100 contracts for **14 sides** and at least 100 for **154 sides**. Across 16 side × rule × depth cells, no observed through indication occurred in either depth bucket; these tiny and overlapping groups cannot establish a depth effect. The [full cell table](summary.json) includes each group and its game count.

**Scored settled economic tests: 0 of 16 preregistered slots; eligible evidenced fills: 0; settled games: 0.** The required economic test could not be completed without violating the overlapping prior cohort's settlement embargo. There is no hit rate, fill time, adverse-selection estimate, fee-adjusted EV, ROI, confidence interval or corrected p-value. Price savings are not profit. No promotion is justified. Discovery, independent validation and 20-date gates remain unmet; the protocol's short fixed windows cannot reach the gate without a separately preregistered extension. The Dec 1 slate overlaps previously observed R139 and is exploratory, not fresh independent confirmation. The 2026–27 NBA maker season seal and all other sealed pools remain untouched.

## What the quoted prices say

These are one-contract **initial ask minus paper bid** comparisons in cents, not executable fill prices or expected returns. The fee-stress columns subtract the preregistered unrounded `0.07 × P × (1−P)` from the paper bid; +1¢ recomputes this stress and includes only bids that remain passive and at or below the midpoint. The +/- cells describe sides, not two independent games.

| Side / paper rule | Intentions | Mean ask minus bid | Mean after 0.07 fee stress | +1¢ eligible; mean after stress | Sampled through |
|---|---:|---:|---:|---:|---:|
| YES midpoint floor | 84 | 1.00¢ | −0.238¢ | 0; — | 0 |
| NO midpoint floor | 84 | 1.00¢ | −0.239¢ | 0; — | 0 |
| YES midpoint −1¢ | 81 | 2.00¢ | +0.717¢ | 81; −0.282¢ | 0 |
| NO midpoint −1¢ | 81 | 2.00¢ | +0.717¢ | 81; −0.282¢ | 0 |
| YES midpoint −2¢ | 79 | 3.00¢ | +1.685¢ | 79; +0.687¢ | 0 |
| NO midpoint −2¢ | 79 | 3.00¢ | +1.684¢ | 79; +0.686¢ | 0 |
| YES bid +1¢ | 12 | 1.00¢ | −0.407¢ | 0; — | 0 |
| NO bid +1¢ | 12 | 1.00¢ | −0.407¢ | 0; — | 0 |

The [published Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf), effective July 7, 2026, specifies a default maker multiplier of zero with named exceptions; its general taker formula uses the 0.07 factor. The [current fee page](https://kalshi.com/fee-schedule) separately lists maker fees for most combos, but its dynamic non-standard series table was not independently recoverable here. The 0.07 expression above is a stress, not a verified actual maker fee; exact series, account, date, contract count and rounding still require verification.

## Custody and next test

[Preregistration](PREREG.md), [coaching board](COACH_PROMPTS.md) and [capture code](capture.py) were committed before the first request as `5b3cd5fcb`. ESPN schedule plus fully paginated public Kalshi event listings yielded 56 date-coded events; nine lacked two valid priced markets and five lacked a unique schedule match. Eligibility also required at least one hour to scheduled tip and both priced sides. Thus the 42 matched games are a filtered sample, not the full market. No orders or RFQs were sent.

[Compressed raw receipts](receipt.json.gz) retain the response bytes, hashes, URLs and request timestamps. [Independent reconciliation](verification.json), reproducible with [verify.py](verify.py), checked 23 response hashes and all 512 stored quote, size, rule, path and fee calculations against the recorded book endpoints. It did not independently verify selection completeness, the ESPN-to-Kalshi mapping, venue-clock synchronization, venue halts, events between polls, fills, injury news, or settlements. Captured public snapshots are not a continuous trade feed. Analysis and raw data occupy under 2 MB.

Next, acquire separately preregistered, independent prospective slates with contemporaneous exact series fees, venue-clock and book-status evidence, aggressor trades and queue-ahead/arrival records; log coverage gaps and expiry as distinct from nonfills. Score official cash settlements after all applicable embargoes. Cluster by game and whole date, preserve all 16 cells in BY correction, and require the fixed sample minima and fee/+1¢ stress gates. Record injury receipt times only where independently available. An extension needs a new protocol committed before new data, with enough independent dates. No news effect was tested here.

## Scoreboard and parlay readiness

| Sport / market | New priced sides / settled legs | Model / ask log loss | Calibration; paper ROI at ask |
|---|---:|---|---|
| NCAAB game winners | 168 / 0 | Unknown / unknown | Unknown; unknown |
| NBA player props | 0 / 0 | Unknown / unknown | Unknown; unknown |
| Other sport and market types | Not assessed | Unknown | Unknown |

The exposed selected mixed-sport Nov 13–15 reference remains n=473, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**; it is not this study. New independently graded 75–<85% / 85–<95% model legs: **0 / 0**. This round built **0** paper 750x+ tickets, observed **0** combo fill prices and recorded **0/0** new settled-ticket hits; day-wide totals, actual payout-implied chances and model joint probabilities remain unknown. Before costs, a 750x / 1000x gross payout breaks even at **0.133333% / 0.100000%**, respectively; no valid estimated joint or EV gap was produced.

[OURS, OPEN] Thin displayed depth can predict strict-through indications in either direction without predicting executable maker profit, because replenishment and priority govern the missing fill mechanism. Falsify with the fixed depth comparison and independently evidenced executions on separately registered future dates; this round supplies no inferential result for the claim.
