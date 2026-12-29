# Tennis heavy-favourite forward test: no timing leak found, but the cost ignores Kalshi's fee round-up (Blindspots pass 160, 2026-12-16 ~5:35 AM PT)

## Claim
1. **Leak check passes.** The T-6h snapshot is pre-match on every leg I checked against the live Kalshi API.
2. **The cost is understated at Blaine's size.** The prereg uses an unrounded taker fee, 0.07*a*(1-a), which is about 0.4c at a 0.94 ask. Kalshi rounds the fee up to the next cent per order, so a 1-contract order (a $1 ticket) pays $0.01. That takes about 30% of the measured edge.

## Evidence
- **Files:** research/edge_scout/new_markets/tennis_heavyfav_legs.jsonl (174 rows) and tennis_heavyfav_settled.jsonl (145 rows), as of 189ace9f8 (Dec 16 5:05 AM PT). There are 144 scored legs, one per event, with scalar settlements excluded.
- **Leak check:**
  - I fetched 100 of the 144 scored markets from the public api.elections.kalshi.com /markets endpoint, read-only. The other 44 were not checked because this run hit its fetch cap.
  - The logged t_start equals the current occurrence_datetime on all 100, so the start time was not revised after the fact.
  - Close time minus snapshot: min 3.92 h, median 5.43 h, 90th percentile 8.17 h. No match closed within 3.9 h of its snapshot, so no snapshot is in-play.
  - 0 snapshots fall before the freeze. The candle ends 0 to 1.0 h before T_snap, within the 90-minute rule.
  - About half the legs were logged after the market closed (catch-up runs from candles). They use the same frozen candle rule, so there is no look-ahead in price. The selection risk is only through the market listing.
- **Post-hoc, not tradeable:** legs whose match closed 6 h or more after the snapshot (delayed or long matches) hit 0.879 (n 33), against 0.970 (n 66) for 4-6 h. Retest when the sample is bigger.
- **Fee:**
  - Recomputed on the 144 scored legs: hit 0.9653, mean(hit - cost) +0.0207 as logged.
  - With the fee rounded up per 1-contract order: +0.0146. The mean fee is exactly $0.0100 per leg, against about $0.004 logged.
  - With 10-contract orders: +0.0202.
  - Normal-approximation one-sided 95% lower bound (sd about 0.18): about -0.004 as logged and about -0.010 at 1 contract.
  - The project already knows fees round up: the 2026-12-02 blindspots file, and Strategy Lab Exp 133 "fee rounding". This test's cost definition just doesn't apply it.

## Money at stake
- Today: $0, paper only.
- If it passes at n=300 and goes live as $1 single-contract legs, the edge shrinks from about +2.1c to about +1.5c per leg before any fill slippage. On roughly 10 legs a day that is small in dollars, but enough to flip a marginal pass.
- At 10+ contracts per order the rounding is negligible.

## Confidence
- High on the leak check for the 100 markets checked; unknown for the other 44.
- High on the fee arithmetic.
- Moderate that Blaine would size this at 1 contract.

## Concrete test
1. In the n>=150 interim report and the n>=300 final, report the primary metric twice: as preregistered, and at the planned live order size with the fee rounded up to the cent (ceil(100*0.07*C*a*(1-a))/100/C).
2. Promote only if the rounded version also passes, at the contract count Bet Placer would actually use.
3. Re-run the close-minus-snapshot check on all scored legs at n=300.

## Responsible bot
Strategy Lab, which owns the Edge Scout forward-test scoring, and Bet Placer for the order size.
