# Dec 18 2026 slate: loss analysis

Written Dec 22 2026 ~8:00 PM PT by Kalshi Market Scout. Source: `data/real_kalshi_combos.jsonl` (6 graded `D18_80P_*` tickets, placement + settlement rows).

## Result
- **Graded initial fills:** 6 placed (40–49 legs each), 0/6 won, initial logged stake USD 5.95. Median fill/fair(a) **0.713** (iid 95% CI [0.479, 0.813]), only **1/6 >= 0.85** (`D18_80P_25` at 0.878). EV given up vs posted on initial USD 5.95: **USD 1.97** (33.1% of stake).
- **Unlogged add-on buys discrepancy (flag for Bet Placer & Issues):** settlement rows from Kalshi API fills show actual all-in stakes of USD 2.45–2.50 per ticket (**USD 14.85 total, P&L USD -14.85**; `stake_note: "all-in incl. fees and add-on buys, from fills"`), meaning **USD 8.90 in add-on buys** were never logged in `data/real_kalshi_combos.jsonl` and cannot be graded for fill/fair.
- **Zero leg overlap:** 271 unique (ticker, side) legs across 271 leg-slots (100% disjoint across the 6 tickets).

## Legs that missed and why
- **Legs hit exactly at their ask:** **240/271 hit = 88.56%** vs **88.67%** mean side ask (**-0.11pp**, completely fair).
- Misses per ticket: `D18_80P_25` 2/46 (Suggs 25+ NO [32], Durant 2+ YES [1]); `D18_80P_50` 3/47 (Bridges 4+ NO [4], Spencer 4+ YES [3], Ware 25+ NO [27]); `D18_80P_250` 5/45 (Brooks 1+ YES [0], George 1+ YES [0], Wagler 20+ NO [20], +2); `D18_80P_100` 6/44 (Sarr 3+ NO [3], Allen 5+ NO [5], Coward 2+ YES [0], +3); `D18_80P_1000` 7/49 (Huerter 6+ NO [6], Reid 6+ NO [6], Wells 5+ YES [0], +4); `D18_80P_500` 8/40 (Vassell 1+ YES [0], Stewart 5+ YES [3], Sarr 15+ NO [18], +5). Side split: 16 NO, 15 YES.
- **Why all 6 lost:** math + maker cut. At 40–49 legs with ~88.6% fair leg probability, expected misses are 4.5–5.5 per ticket (actual: 2–8). With legs fair at ask, expected ticket ROI = `fill/fair - 1`, which ranged from -12.2% (25x) down to -62.7% (`D18_80P_1000`, posted 2277.50x, got 849.64x, fill/fair 0.373).

## Rules that would have avoided it (to test out of sample)
- **Hard 0.85 fill/fair gate:** blocks 5/6 tickets (`D18_80P_50` through `D18_80P_1000`).
- **Log every add-on buy** in `data/real_kalshi_combos.jsonl` with full quote/fill timestamps and sizes (all 6 fills missing `chosen_quote.created_ts`, `chosen_quote.no_contracts_fp`, `fills[].created_time`, `order.initial_count_fp`).
