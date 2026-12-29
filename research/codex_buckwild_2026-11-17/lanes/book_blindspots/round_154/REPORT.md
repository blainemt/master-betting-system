# Head coach review — round 153

Round 153 caught an impossible date gate, but it still delivered no settled real-price result or model improvement. Another open cohort would make the backlog worse. This round formally reports existing studies and checks a fee-convention problem that can change how a narrow result is interpreted. **NEEDS_FORWARD_DATA; NOT_GO for promotion.** Confidence is high in the synthetic arithmetic, unknown in any actual betting edge. This is not a completed Kalshi economic score.

## A real scoring ambiguity, quantified without outcomes

The original [K1 precursor code](../../../../book_evolution/tests_k1.py) applies `ceil(100 × 0.07p(1−p) − 1e−9)/100` per contract. The requested analytic fee proxy is the unrounded `0.07p(1−p)`. The original K2 wording refers back to K1 but does not itself spell out fee rounding or resolve the confidence-bound ambiguity noted in [round 143](../round_143/REPORT.md). Preserve the historical implementation as the primary reproducibility convention when that study can legally be graded, disclose the unrounded requested proxy separately, and do not claim either is the authenticated fee charged on an actual order. Actual quantity and venue fee rules still need verification.

The committed [operational plan](PREREG.md) precedes a [fraction-arithmetic program](fee_grid.py) that checks all **98** fictional cent prices from 1¢ through 98¢, including both price tails and a one-cent adverse price step. The code's rounded per-contract fee exceeds the analytic proxy by **0.474¢ on average** across this uniform synthetic grid and at most **0.9668¢**, at 18¢ and 82¢. This is not a market-weighted estimate; real K2 prices and outcomes were not examined. [Exact output](fee_grid.json).

A one-cent rise in ask changes the rounded fee at just two grid points: at **17¢ → 18¢**, it rises from 1¢ to 2¢, so total assumed cost rises 2¢; at **82¢ → 83¢**, it falls from 2¢ to 1¢, so total assumed cost is unchanged at 84¢. These are properties of the original code's per-contract proxy, not a finding about venue fees or executable prices. The calculation verifies the floating implementation against exact fractions over the grid. No effect size, confidence interval, hit rate, ROI, p-value or BH/BY value for real markets can be inferred from it.

## Previously registered studies: formally reported

- **R136 NCAAB winner: OPEN / UNGRADED.** The 2026–27 outcomes are sealed and its original plan requires a separate prospective 2027–28 outcome cohort. Its entry rule has a previously demonstrated no-selection defect, while its forecast endpoints remain ungraded.
- **R139 NCAAB ladders: OPEN / UNGRADED** for its separately specified future independent outcome evaluation. Its previously reported 611-pair snapshot is price-only; no current-season outcome or fill is implied.
- **K2 NBA prop: OPEN / UNGRADED.** The Nov 25–Dec 21 prospective window is not complete, and the season holdout remains sealed. The original method's game-clustered 1.645 multiplier must not be silently replaced with a one-sided 90% multiplier. Check both-side ask, actual native settlement, chronology, fee convention and the original minimum-game gate after all applicable releases.
- **F23–F25:** the original discovery gate requires 30 distinct dates in a 15-date window, as established in [round 153](../round_153/REPORT.md); no hypothesis is thereby proven or refuted. **F1/P1–P3, B18/C8.7, B25/F6 and F12:** no eligible, mature, unsealed, matched native-ask and settlement cohort was identified in the reviewed lane material. This is not proof none exists elsewhere.

Three already-open studies are formally reported, **zero new economic preregs, zero newly scored, zero retired and zero newly graded legs**. This meets the open/close accounting rule through formal reporting, but does not satisfy the requested settled real-Kalshi score. The synthetic family has **m=0** inferential tests. The previously reported cumulative count-only lower bound is 433,547, subject to concurrent work; the complete p-value ledger is unavailable, so global BH/BY cannot be calculated. No frozen rule or model was changed; no C8 claim is newly confirmed or refuted.

The [three predictions](EXTRAPOLATION.md), [five candidates](BLINDSPOTS.csv), and [original claim](CLAIM_PROPOSAL.md) are unregistered proposals with unverified novelty, not new studies or test results. The round-only write restriction prevents updates to the shared book-evolution and playbook registries. The prescribed Firecrawl guard and harvest write outside this round's authorized directory, so they were not run. Firecrawl credits spent: **0**; live balance: **unknown**. No external source or hidden instruction was ingested.

Next drill: score an original prospective real-ask cohort only when its own window, release, settlement and identity gates all pass. If none can be established, do not repeatedly count status reports as scores or open more cohorts. Verify the actual fee schedule and quantity treatment before interpreting a genuinely near-zero economic estimate. Continue the Pinnacle-main, goalie and news-lag work when eligible data and lane capacity exist.

## Scoreboard and custody

New settled legs: **0**; model-versus-ask log loss, calibration, +1¢ results and paper ROI by sport and market are **unknown**; see [round scoreboard](SCOREBOARD_ENTRY.md). This round built **0** 750x+ paper tickets and observed **0** maker payouts, proven +EV tickets, newly settled tickets or hits. Whole-day counts, calibrated joint, actual payout and haircut are unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs. No executable 99%-versus-50% opportunity is established.

Plan committed locally as `e8ff007ec` before calculation. Paper only: no bets, orders, RFQs, venue tickets, pushes, deletions, protected-process changes, held-out outcome inspection, or model promotion.
