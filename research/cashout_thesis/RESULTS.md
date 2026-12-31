# Current result: H9 shadow default (Dec 30, 2026, 22:02 PT)

Preregistered in PREREG_ADDENDUM_2.md. Near-max 90% with thesis veto; below that, cash out only for one player leg at
<= 25% with a specific thesis reason, when the cash-out locks a profit. Live auto-cash-out is OFF.

| backfill | graded tickets | H9 cash-outs | H9 vs holding | previous default on the same data |
|---|---|---|---|---|
| Sale moments | 22 of 26 sold tickets | 8 | -$0.30 | -$532.42 (21 cash-outs) |
| Dec 30 RFQ timeline | 20 | 11 | -$0.58 | -$177.83 (19 cash-outs) |

The only dead-leg cash-out in each backfill was D30_PM_LADDER_R2_1000X: Shamet at 20%, foul trouble and close-game
rotation, +$14.06. The earlier D30_PM_LADDER_R2_50X sale is no longer matched because Shamet was at 35.2%.
Another lane corrected the D30_MAX ticket receipts at 9:50 PM PT, so some comparison-rule totals differ slightly from the
historical results below. These reruns reuse data already seen; forward shadow results decide go-live. Bar not met.

---
# GB-218 thesis-driven cash-out: results so far (Dec 30, 2026, ~9:50 PM PT)

SHADOW ONLY. Live auto-cash-out is OFF. Nothing was sold by this system.

## Decision inputs
- Our live leg probability from in-game state (ESPN play-by-play and box score as of that moment): score and margin,
  time left, player stat vs line, minutes played and projected remaining, starter/bench, fouls, close-game rotation or
  blowout risk, pace/usage, in-game injury/DNP (Protected Pick DNP falls back to pregame model p). Each leg gets a one-line thesis.
- Ticket live p = product of unsettled legs (won legs = 1). Hold EV = ticket live p x max payout.
- Cash-out value = best observed sell offer net of fees. Combo order books are empty, so the offer comes from RFQ quotes
  our account requested, recorded read-only by the Kalshi listener (quote_feed.py). No RFQ is sent by this system.
  No offer -> NO_SELL_VALUE, hold.
- Rules: near-max payout (H1 75%, H2 80%, H3 85% = Blaine's start, H4 90%, H5 80/85 band = shadow default base),
  EV/thesis (H6), EV-consistent near-max (H7), context floor (H8). Thesis veto holds only when our live p >= ratio + 5pp.

## Timeline backfill (Dec 30 tickets with recorded RFQ quotes)
20 tickets had recorded quotes (18 Blaine sold, 2 held and lost: D30_PM_LADDER_100X/250X). All 20 settled.
Each rule is scored at its FIRST cash-out moment while the ticket was still held; delta = cash-out net - hold payout.

| rule | fired | total delta | fired on winners | fired on losers |
|---|---|---|---|---|
| shadow default (H5 band + EV/thesis) | 19 | -$195.28 | 16 | 3 |
| H1 75% | 16 | -$33.73 | 16 | 0 |
| H2 80% | 16 | -$33.73 | 16 | 0 |
| H3 85% (Blaine start) | 16 | -$33.10 | 16 | 0 |
| H4 90% | 10 | -$16.45 | 10 | 0 |
| H5 80/85 band | 16 | -$33.73 | 16 | 0 |
| H6 EV/thesis | 19 | -$195.28 | 16 | 3 |
| H7 | 16 | -$33.73 | 16 | 0 |
| H8 | 16 | -$33.73 | 16 | 0 |
| Blaine's actual cash-outs | 18 | -$12.10 | 16 | 2 |

No rule passes BH q=0.10. Tickets share legs, so they are not independent.

Reading:
- Dec 30 near-max cash-outs were on tickets that went on to win (RERUN tickets settled scalar 0.92 because Durant was a
  Protected Pick DNP). Cashing near max gave up about $0.03-$6.47 per ticket. 90% gives up the least because it fires latest.
- The thesis/dead-leg saves were real: Blaine's Shamet cash-outs on D30_PM_LADDER_R2_50X/1000X saved $6.29 + $14.06, and the
  EV/thesis rule would also have cashed the held D30_PM_LADDER_100X for +$3.45.
- The EV/thesis rule (H6) is the problem: it cashes when the product of several still-live legs is low, even with no leg
  thesis-dead (e.g. TRUEMAX_1000X at 19:04 PT, our p 0.14, cash-out 23% of max, ticket won: -$45.35). Same failure on
  Dec 27 YES90 (-$205.84 and -$798.10).

## Sale-moment backfill (all 26 past cash-outs, graded at Blaine's sale time)
H4 90%: 7 fired, -$14.36. H1/H2/H3/H5: 14 fired, -$32.48. H7/H8: 13 fired, -$30.64. H6: 12 fired, -$511.64.
Near-max agreement with Blaine's near-max sales: H1/H2/H3/H5 14/15, H7/H8 13/15, H4 7/15.

## Which threshold looks best
Among the near-max thresholds, 90% (H4) loses the least against holding on both views, but no threshold beats holding on
this sample, and the sample is one slate of correlated tickets. Near-max rules never catch a sketchy leg early (Shamet
tickets were at 12-26% of max), so the dead-leg thesis rule is still needed, but only when a specific leg is thesis-dead,
not when the product of live legs is low. That change is a candidate for a later preregistered addendum, not applied.

## Shadow daemon
Running under the fleet supervisor (gb218_cashout_thesis_shadow). It started at 8:44 PM PT, after Blaine had sold most
tickets, and the combo books were empty, so it made 0 cash-out recommendations. 15 tickets graded with no recommendation.
It now also reads recorded RFQ quotes up to 10 minutes old.

## Go-live bar (PREREG.md, unchanged)
>= 30 graded recommended tickets, mean delta > 0, one-sided bootstrap p < 0.05, total delta > 0, big-upside guardrail clean,
dry-run sell tests pass. Status: NOT MET (0 shadow recommendations graded; backfill deltas negative).

## To flip on (not done)
1. Bar met on forward shadow recommendations.
2. Create research/cashout_thesis/LIVE_CASHOUT_ENABLED, set GB218_LIVE_CASHOUT=1, write golive_gate.json {"passed": true}.
3. Record the flip; live auto-cash-out is otherwise OFF by the Dec 26 standing rule.
Also needed for live use: a current cash-out offer. Today that means requesting an RFQ quote (a Kalshi write), which the
shadow does not do; the sell path itself requests quotes only when live.
