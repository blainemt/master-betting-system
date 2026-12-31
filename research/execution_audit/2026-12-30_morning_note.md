# Execution audit, Dec 30 2026 morning note (new waves D30_AM, D30_RERUN, D30_MAX; Dec 29 final)

Written Dec 30 2026 ~9:55 AM PT. Sources: data/real_kalshi_combos.jsonl (read-only), execution_audit.py --date 2026-12-30 and --date 2026-12-29 (rerun). Per-fill tables: 2026-12-30.md, 2026-12-29.md.

## Script fix
execution_audit.py now grades each order by its own order.fill_count_fp when logged. Before the fix, D30_MAX_1000X was graded on the logged position (65.18 contracts, $4.998), which showed a false 1.605 fill/fair. Real order: 32.59 contracts at $0.072, fill/fair 0.803.

## Dec 30 (13 distinct orders, $32.48, all unsettled, all fast_parlay_placer.py)
- Median fill/fair(a) 0.845 (iid 95% CI 0.829-0.86); 6/13 at or above 0.85; range 0.77-1.018. 100% of posted size filled, 0 slippage vs quote, fee 2.3-6.2% of stake. EV given up vs posted: $4.53.
- **Rungs don't match their tags.** Posted multiples run from 1.44x to 19.35x on tickets tagged 50X-1000X:
  - D30_AM: 50X/100X/250X are 17 legs at 4.9-5.6x posted. 500X/1000X are 4-5 legs at 1.44x/1.60x, so they posted lower than the 50X rung.
  - D30_RERUN: all 5 rungs are 21-22 legs at 13.7-17.4x posted (all-in 11.7-14.4x). These are near-copies of the same ticket, not a ladder.
  - D30_MAX: 19.35x and 16.25x posted.
  - Under the 85% leg floor and a ~0.85 maker cut, today's eligible pool topped out near 15x all-in.
- **Logging errors (placer: fast_parlay_placer.py).** There are 15 combo_fill rows but only 13 real orders:
  - D30_MAX_50X repeats D30_MAX_250X (same client_order_id, ticker ...3JGUDC4TQ).
  - D30_MAX_500X repeats D30_MAX_100X (same client_order_id, ticker ...NSPZGIE4J).
  - D30_MAX_1000X is a second order on the same 20-leg combo as D30_MAX_100X, and its row logs the combined position.
  - Net effect: the MAX wave is 2 distinct combos, with $5.00 on one 20-leg ticket at 13.0x all-in. The 50X and 500X rungs were never placed as their own tickets.

## Dec 29 final (rerun picks up 10 late LIVE/LIVE80 fills not in the 7:55 PM audit)
- 37 graded fills: 1 won (D29_RINSER_NBA), P&L -$96.85 on $102.78 tracked stake. Across all 36 settlement rows, including RINSER stakes, P&L is -$149.00.
- LIVE/LIVE80 (10 tickets, posted 1.9-10.4x, fill/fair 0.76-0.96) all lost. Live legs account for 14 of 116 missed leg-instances.
- Shared-leg concentration (H33 evidence, descriptive only; H33 is scored Jan 11 2027). Most of it came from one game, MIA at DAL (DAL 115-99):
  - Flagg 4+ 3PT NO missed on 6 tickets.
  - MIA team total over 101.5 YES missed on 5 tickets.
  - Aldama 20+ pts NO missed on 4 tickets.
  - Other legs that each killed 4 tickets: Baylor -54.5 NO, Iowa St -54.5 NO, Penn-MSU total 173.5 NO, CAR-PIT over 9.5 NO.
  - Per-leg cause and filter rankings are in research/loss_autopsy/autopsies/autopsy_2026-12-30.md (not repeated here).

## Recommendations (fill rule respected; nothing here blocks a fill)
1. Bet Placer: give each rung its own leg set or label it with its real posted multiple. When the pool caps near 15x, place one ticket at the best quote instead of 5 near-copies tagged 50X-1000X, because the copies multiply correlated exposure without adding payout.
2. Bet Placer: log per-order contracts, cost and fee (from order.fill_count_fp and taker_fill_cost_dollars), not the ticker position. Never write a duplicate combo_fill row under a second tag.
3. Legs shared across many tickets: cap of 2 tickets per leg per wave stays a paper test until H33 is scored Jan 11.

Confidence: high on execution numbers and the duplicate-row finding (same client_order_id and created_time in the log). Ladder-cap explanation: medium.
