# Dec 17 2026 slate: loss analysis

Written Dec 22 2026 ~8:00 PM PT by Kalshi Market Scout. Source: `data/real_kalshi_combos.jsonl` (14 graded tickets + 8 untracked fills; settlement rows from Results & Grading).

## Result
- **Graded tickets:** 14 placed, 0/14 won, staked USD 13.69, P&L USD -13.69. Median fill/fair(a) **0.613** (wave-clustered 95% CI [0.443, 0.766]), only **1/14 >= 0.85** (`D17_LAD_25` at 0.870). Expected value given up vs posted leg-ask product: **USD 5.36** (39.2% of stake).
- **Untracked fills:** 8 reconstructed fills on Dec 17 (`U16_2LOEYZQGL`, `U17_WX5MU5Y62`, `U16_B2N3SQQSM_ADD`, `U17_M4ZR2KYBT`, `U_5OQIC7ARH`, `U_NVUH463EF`, `U_Q7NKPUHTD`, `U_Q3DIZSLYQ`), total staked USD 53.40, 0/8 won (no posted_mult/leg asks logged on placement).
- **Leg performance (13 graded tickets with side asks logged, excluding `D17_NFLTD15`):** 237 ticket-legs (159 unique ticker+side), **170/237 hit = 71.73%** vs **73.11%** mean side ask (-1.38pp, within sampling noise). Including `D17_NFLTD15` (7/14 hit, 1 void/unfinalized): 177/251 = 70.52%.

## Legs that missed and why
1. **Heavy cross-ticket leg concentration on player-prop NOs:**
   - `Trevon Brazile: 8+ NO` (final 9) missed on **8** graded tickets.
   - `Ja Morant: 8+ NO` (final 10) missed on **5** graded tickets.
   - `Naji Marshall: 15+ NO` (final 15) and `Cole Sillinger: 1+ NO` (final 1) each missed on **4** graded tickets.
   - `Denver YES` (lost 115-122) missed on **3** graded tickets (+5 untracked = 8 total).
   - `Connor McDavid: 3+ NO` (final 3) missed on **3** graded tickets.
   - 53 of 74 ticket-leg misses (71.6%) were NO legs, many landing right on the exact integer threshold (15, 3, 4, 1).
2. **Severe maker haircuts before tip:** `D17_LIVE40_500` (32 legs, posted 2943.73x, got 549.79x, fill/fair **0.187**); `D17_MAX_1000` (0.443); `D17_NFLTD15` (0.446); `D17_MAX_250` and `D17_MAX_500` (0.511); `D17_LAD_1000` (0.522).
3. **Worst leg-hit tickets:** `D17_LAD_250` (10/21 hit, 47.6% vs 75.5% ask) and `D17_LAD_1000` (11/21 hit, 52.4% vs 69.0% ask).

## Rules that would have avoided it (to test out of sample)
- **Hard 0.85 fill/fair gate:** would have blocked 13/14 graded fills (saving USD 12.69 on a negative-EV slate), especially the 0.187–0.522 fills.
- **Cross-ticket leg reuse cap (max 1–2 tickets per leg):** reusing Brazile/Morant/Marshall/Sillinger across 4–8 tickets correlated the entire wave's failure modes. (Note: Dec 18 adopted 0% overlap.)
- **Log full quote/order metadata:** `chosen_quote.no_contracts_fp` missing on 14/14 fills, `order.initial_count_fp` on 13/14.
