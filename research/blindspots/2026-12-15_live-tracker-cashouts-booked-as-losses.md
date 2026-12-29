# Live tracker books every Dec 15 cash-out as a loss (-$81.21 shown vs +$61.14 real)

Pass 154, 2026-12-15 ~11:35 PM PT. Responsible: Bugs (code defect in research/live_tracker/compute.py). Confidence: high.

## Claim
`closed_row()` in research/live_tracker/compute.py checks the Kalshi settlement record first (`if sx:`) and only falls through to the sale branch when no settlement exists. For a position that was sold before settlement, Kalshi's settlement record shows yes_count = no_count, revenue_dollars 0, and gross yes+no costs (the sale is booked as a NO buy). The tracker computes pnl = 0 - (yes_cost + no_cost + fee), so a cash-out turns into a loss the moment the market settles. It also doubles contracts and payout.

## Evidence (read-only Kalshi API, ~11:30 PM PT Dec 15; research/live_tracker/last.json)
| ticket | buy (PT) | sold (PT) | proceeds after fee | stake all-in | real P&L | tracker shows | market result |
|---|---|---|---|---|---|---|---|
| U15_352PKOKQD | 5:33 PM, 14 @ .067 | 10:11 PM @ .876 | $12.1575 | $0.9993 | **+$11.16** | lost, stake 2.84, pnl -2.84, 28 ct | YES (11:05 PM) |
| U15_EF3OT736F | 5:26 PM, 31.91 @ .044 | 10:41 PM @ .633 | $19.6834 | $1.4980 | **+$18.18** | lost, stake 13.73, pnl -13.73, 63.82 ct | YES (11:04 PM) |
| U15_W2OOXWOEE | 7:33-7:34 PM, 96.44 @ .045/.046 | 10:41 PM @ .395 | $36.4805 | $4.6842 | **+$31.80** | lost, stake 64.64, pnl -64.64, 192.88 ct | YES (11:17 PM) |

- The tracker shows -$81.21 on these three. The real result is +$61.14. Each row is off by exactly the contract count ($14.00, $31.91, $96.44; $142.35 total).
- The settlement rows reconcile with the formula pnl = revenue + min(yes_count, no_count) - yes_cost - no_cost - fee_cost:
  - 14 - 0.938 - 1.736 - 0.1678 = 11.158
  - 31.91 - 1.40404 - 11.71097 - 0.61289 = 18.182
  - 96.44 - 4.39071 - 58.3462 - 1.90679 = 31.796
- Cash check: the API balance is <redacted>. That is $21.9714 (R&G 10:30 PM) + $19.6834 + $36.4805 = $78.1353, within 0.4 cents. Portfolio value is <redacted> (no open positions).
- History shows the flip: history/20261215_2255.json had PKOKQD as "sold". 20261215_2313.json, after the 11:05 PM settlement, shows "lost".

## Reproduction
1. Run GET /portfolio/settlements and find the three tickers above: yes_count_fp = no_count_fp and revenue_dollars 0.
2. Read research/live_tracker/last.json rows for those tickers: status "lost", pnl negative.
3. Read compute.py lines ~327-360. The `if sx:` branch runs before the `elif sell_n > 0` branch and ignores the no_count offset.

## Money at stake
- Display error of $142.35 on one night, on a Blaine-facing tracker. It flips a +$61 night to -$81.
- Any bot or lesson that reads last.json or history/ for P&L or win counts inherits the error: the live tracker writes lessons such as blaine_open_won_learn.
- The jsonl is not affected yet. R&G's PKOKQD close row is correct.
- Risk: if R&G's "every API settlement ticker has a settlement row" check appends settlement rows from these revenue-0 records, the jsonl also books OT736F and OXWOEE as losses. Their close rows are not in the jsonl yet (1,314 lines, last close row is PKOKQD).

## Concrete test (for the fix)
- On the three settlement records above, the patched closed_row must return status "sold" (or "cashed out") with pnl +11.16, +18.18 and +31.80, stake 0.9993, 1.4980 and 4.6842, and contracts 14, 31.91 and 96.44.
- A held-to-expiry ticket (e.g. U15_XBAD4OJFS, no_count 0) must be unchanged.
- Separately: R&G appends close rows for EF3OT736F and W2OOXWOEE, and no settlement row with pnl < 0 appears for any of the three.
