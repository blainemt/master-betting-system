# GB-216 model coverage for 1000x ladders (Dec 30 2026 PT)

Dec 31 slate, GET-only dry run of the ordered 5-tier ladder, pool rebuilt to a scratch dir.

| run | 50x | 100x | 250x | 500x | 1000x |
|---|---|---|---|---|---|
| before (pool 16:43 PT) | 7 legs 2.62x | 9 legs 3.43x | 11 legs 4.53x | 13 legs 5.72x | 14 legs 6.22x |
| after (pool 16:55 PT) | 7 legs 2.59x | 9 legs 3.39x | 12 legs 4.87x | 14 legs 5.94x | 15 legs 6.53x |

Distinct qualifying markets on the Dec 31 board at ~5 PM PT: about 17-18. NBA player props and NBA 2H/quarter spreads and totals for Dec 31 are not listed yet (0 NBA player-prop markets listed for Dec 31 at 4:50 PM PT).

Changes:
- NBA 2H, 2Q, 3Q, 4Q and NCAAB 2H period models live after walk-forward calibration (period_share_eval.json).
- NBA steals, blocks, steals+blocks, double-double forecasts (rare_prop_model.py), refreshed by prewarm.
- Removed correlation blocks between totals and player props so teammates' props can share a ticket.
- NHL player props have no *PROT series, so they stay out under the Protected Picks rule.
