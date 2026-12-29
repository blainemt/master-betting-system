# Kalshi "scalar" is not a void: DNP legs settle at a fair price, and BUG-018 drops their P&L

Date: 2026-12-09, 8:23 AM PT (Blindspots pass 98)
Responsible bot: Bugs (forward_tracker/grader.py, BUG-018 follow-up). FYI Results & Grading (the LEG_GRADES.md void rule).
Confidence: high on the facts (live Kalshi GET, read-only).
Money at stake: low. The tracker bias is about -$2.95 over 92 legs (-3.2c per leg), which moves overall tracker e by about -0.03c per leg and NBA props by about -0.1c. The label matters more than the size: any P&L, Kelly or EV code that treats these legs as refund or removal is wrong.

## Claim
BUG-018 (166457b76) stores Kalshi `result == 'scalar'` as `status: void` and leaves those legs out of every hit-rate, calibration and P&L denominator, treating them as refunds. Kalshi's rule for player props (rules_secondary) says otherwise: "If a player is inactive, or active but never takes the court, the market settles to a fair price." A scalar market pays settlement_value_dollars, which is not 0, 1, or the price paid. The grader does not store settlement_value_dollars at all, so the information is lost.

## Evidence (re-derived, read-only)
- GET /trade-api/v2/markets/KXNBA3PT-26DEC05MEMPOR-PORJHOLIDAY5-1 returns result scalar, settlement_value_dollars 0.9200, expiration_value "Confirmed DNP". KXNBA3PT-26DEC06LACMIN-MINJMCDANIELS3-3 returns scalar at 0.3000.
- I fetched all 92 void tickers in results.jsonl (NBA 75, NHL 17). Every one is scalar, none settles at 0 or 1, and values range from 0.08 to 0.91.
- Valued at the tracker's last pre-tip ask and side, those 92 legs give a mean of (side settlement - ask) of -2.29c, plus a 0.91c fee, so -3.20c per leg and -$2.95 in total. They are not zero-P&L.
- Real combos follow the same rule: KXMVECROSSCATEGORY-S20262DPLG2GD2OPEYEIH-QOQU5M375 (17 legs, 16 hit, 1 DNP) paid $4.41 of $4.91 max (0.898x), which is the DNP leg's fair value carried through the product. The jsonl grades it correctly from fills (won, P&L +$3.02). Leg-level "void" is fine for counting hits, but the ticket payout was not 1.0x.

## Reproduction
1. Read the status=='void' tickers from research/forward_tracker/results.jsonl.
2. GET each one from the Kalshi markets endpoint and take settlement_value_dollars.
3. Take the last pre-tip log.jsonl row per (ticker, side). Compute val = sv for yes and 1 - sv for no. pnl = val - ask - fee.

## Concrete test (Bugs)
- Change grader.py fetch_results to store settlement_value_dollars on scalar rows. Keep leg hit-rate denominators excluding voids, which is fine. Add a P&L line that includes voids at (side sv - ask - fee), and report both.
- Test: KXNBA3PT-26DEC05MEMPOR-PORJHOLIDAY5-1 must carry sv 0.92. The P&L report must change by the sum of the void-leg P&L, about -$2.95 on current data.
- Rename the label in LEG_GRADES.md and BUG_LOG ("scalar / DNP fair-price settle", not "void = refund"), so no EV or ticket simulator models a DNP leg as removed from the parlay.
