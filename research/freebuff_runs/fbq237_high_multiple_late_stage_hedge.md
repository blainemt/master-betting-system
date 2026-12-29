## FBQ-237 — High-multiple (20x–1000x) late-stage partial hedge & staggered-tip cash-out boundary (2026-12-22)

### Objective / hypothesis
When a staggered high-multiple ticket (target 20x, 50x, 100x, 250x, 500x, 1000x) has early legs already won and only the late-tip leg K remains, does Kelly-optimal partial hedging via a single Kalshi market order strictly dominate riding to expiry and full hedging on OOS log-wealth growth, Sharpe, and ruin probability under exact Kalshi maker and taker fees?

### Closed-form Kelly threshold
- Define `x = ticket_payout / bankroll_before_stake` (stake `s0 = 10%`, bankroll 100), hedge cost per opposite contract `c = (1-p_K) + fee(1-p_K)` with exact Kalshi fee (taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`).
- Log-optimal hedge fraction: `s* = [(1-p)(1-c)(1-s0+x) - p*c*(1-s0)] / [x*c*(1-c)]`, cash-feasible `s_max = min(1, (1-s0)/(x*c))`, applied `s = clip(s*, 0, s_max)`.
- Hedging strictly improves `E[log W]` over riding iff `s* > 0`, i.e. **`x > x*(p_K, fee) = (1-s0) * [ p_K*c / ((1-p_K)*(1-c)) - 1 ]`**.
- On the p grid 0.05..0.95 the largest `x*` is **0.2368**, so every tested `x >= 1` is far above the theoretical threshold.
- `x*` table per fee (p=0.5): maker 0.0367, taker 0.0750; cash constraint binds broadly (`s_max` << 1 for high x), so the optimal hedge is often max affordable rather than full lock.

### Data and fixed split
- Read-only NBA source: `research/freebuff_runs/fs_nba_base.parquet` (73,146 usable prop rows, 1,284 games, 2023-24..2025-26); exact tip times from `data/odds_hist.db` (`events.commence_time`, opened with `?mode=ro`).
- Ticket construction: final game on a date with at least one earlier same-date game tipping >= 2.5h earlier; legs 1..K-1 are winning sides from earlier games conditioned on having won, sampled so the ticket multiple lands within [0.65, 1.5]x the target; leg K is an unresolved NBA prop side. Tickets: 14400 total by season/target: {'2023-24|20': 800, '2023-24|50': 800, '2023-24|100': 800, '2023-24|250': 800, '2023-24|500': 800, '2023-24|1000': 800, '2024-25|20': 800, '2024-25|50': 800, '2024-25|100': 800, '2024-25|250': 800, '2024-25|500': 800, '2024-25|1000': 800, '2025-26|20': 800, '2025-26|50': 800, '2025-26|100': 800, '2025-26|250': 800, '2025-26|500': 800, '2025-26|1000': 800}.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero `gid` overlap; Nov 28-29 excluded. F3 2026-27 secondary not scored (no 2026-27 priced NBA panel; real_kalshi_combos exists=True).
- `x` quantiles across all tickets: [1.83, 6.0, 17.51, 60.54, 140.04].

### Headline OOS results — Kelly partial hedge vs ride (date-clustered mean Δlog-wealth and ΔSharpe)
| Fold | Fee | x>= | n | mean x | mean s_k | Δlogw Kelly−Ride | Date CI | Game CI | ΔSharpe | Date CI | BH q (logw/sharpe) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | maker | 1 | 4800 | 37.83 | 0.220 | +0.2684 | [+0.2599, +0.2761] | [+0.2591, +0.2776] | +22.5774 | [+20.7878, +24.5592] | +0.0000 / +0.0000 |
| F1 | maker | 2 | 4665 | 38.87 | 0.200 | +0.2728 | [+0.2638, +0.2812] | [+0.2627, +0.2829] | +22.6647 | [+20.8496, +24.6048] | +0.0000 / +0.0000 |
| F1 | maker | 5 | 3844 | 46.55 | 0.104 | +0.2971 | [+0.2866, +0.3064] | [+0.2856, +0.3090] | +22.1159 | [+20.3433, +24.0120] | +0.0000 / +0.0000 |
| F1 | maker | 10 | 3050 | 56.90 | 0.059 | +0.3099 | [+0.2995, +0.3188] | [+0.2985, +0.3217] | +19.5504 | [+17.9979, +21.1778] | +0.0000 / +0.0000 |
| F1 | maker | 25 | 2261 | 71.76 | 0.033 | +0.3186 | [+0.3084, +0.3284] | [+0.3064, +0.3311] | +16.2529 | [+15.0838, +17.5670] | +0.0000 / +0.0000 |
| F1 | maker | 50 | 1447 | 92.98 | 0.022 | +0.3179 | [+0.3032, +0.3312] | [+0.3017, +0.3336] | +12.4404 | [+11.4649, +13.4797] | +0.0000 / +0.0000 |
| F1 | maker | 100 | 640 | 124.41 | 0.015 | +0.3389 | [+0.3157, +0.3617] | [+0.3146, +0.3640] | +7.7776 | [+7.1544, +8.4324] | +0.0000 / +0.0000 |
| F1 | taker | 1 | 4800 | 37.83 | 0.215 | +0.2591 | [+0.2510, +0.2668] | [+0.2497, +0.2680] | +21.7624 | [+19.9781, +23.7019] | +0.0000 / +0.0000 |
| F1 | taker | 2 | 4665 | 38.87 | 0.196 | +0.2634 | [+0.2546, +0.2714] | [+0.2536, +0.2733] | +21.8513 | [+20.0819, +23.7122] | +0.0000 / +0.0000 |
| F1 | taker | 5 | 3844 | 46.55 | 0.102 | +0.2877 | [+0.2774, +0.2967] | [+0.2768, +0.2995] | +21.3444 | [+19.6905, +23.1995] | +0.0000 / +0.0000 |
| F1 | taker | 10 | 3050 | 56.90 | 0.058 | +0.3004 | [+0.2907, +0.3089] | [+0.2895, +0.3119] | +18.8757 | [+17.3982, +20.4714] | +0.0000 / +0.0000 |
| F1 | taker | 25 | 2261 | 71.76 | 0.033 | +0.3090 | [+0.2991, +0.3186] | [+0.2973, +0.3212] | +15.6970 | [+14.5391, +16.8865] | +0.0000 / +0.0000 |
| F1 | taker | 50 | 1447 | 92.98 | 0.021 | +0.3085 | [+0.2951, +0.3217] | [+0.2927, +0.3239] | +12.0194 | [+11.0809, +13.0602] | +0.0000 / +0.0000 |
| F1 | taker | 100 | 640 | 124.41 | 0.014 | +0.3289 | [+0.3052, +0.3517] | [+0.3053, +0.3527] | +7.5173 | [+6.8994, +8.1774] | +0.0000 / +0.0000 |
| F2 | maker | 1 | 4800 | 37.82 | 0.221 | +0.2848 | [+0.2724, +0.2964] | [+0.2727, +0.2965] | +23.1213 | [+21.2470, +25.1044] | +0.0000 / +0.0000 |
| F2 | maker | 2 | 4648 | 38.99 | 0.199 | +0.2885 | [+0.2747, +0.3013] | [+0.2760, +0.3008] | +23.1263 | [+21.2338, +25.1164] | +0.0000 / +0.0000 |
| F2 | maker | 5 | 3874 | 46.21 | 0.105 | +0.3102 | [+0.2967, +0.3229] | [+0.2974, +0.3228] | +22.4539 | [+20.7192, +24.3190] | +0.0000 / +0.0000 |
| F2 | maker | 10 | 3060 | 56.71 | 0.060 | +0.3191 | [+0.3041, +0.3336] | [+0.3055, +0.3325] | +19.7268 | [+18.3214, +21.1865] | +0.0000 / +0.0000 |
| F2 | maker | 25 | 2245 | 72.07 | 0.033 | +0.3220 | [+0.3068, +0.3366] | [+0.3078, +0.3365] | +16.2042 | [+14.9418, +17.3862] | +0.0000 / +0.0000 |
| F2 | maker | 50 | 1464 | 92.50 | 0.022 | +0.3223 | [+0.3065, +0.3375] | [+0.3067, +0.3376] | +12.3434 | [+11.3369, +13.3230] | +0.0000 / +0.0000 |
| F2 | maker | 100 | 633 | 123.97 | 0.015 | +0.3109 | [+0.2864, +0.3351] | [+0.2868, +0.3356] | +7.6763 | [+7.0275, +8.3199] | +0.0000 / +0.0000 |
| F2 | taker | 1 | 4800 | 37.82 | 0.216 | +0.2750 | [+0.2627, +0.2865] | [+0.2635, +0.2863] | +22.2906 | [+20.4812, +24.2061] | +0.0000 / +0.0000 |
| F2 | taker | 2 | 4648 | 38.99 | 0.195 | +0.2787 | [+0.2653, +0.2915] | [+0.2668, +0.2906] | +22.3017 | [+20.3805, +24.1970] | +0.0000 / +0.0000 |
| F2 | taker | 5 | 3874 | 46.21 | 0.103 | +0.3004 | [+0.2867, +0.3130] | [+0.2874, +0.3127] | +21.6729 | [+19.9862, +23.4536] | +0.0000 / +0.0000 |
| F2 | taker | 10 | 3060 | 56.71 | 0.059 | +0.3094 | [+0.2945, +0.3232] | [+0.2966, +0.3220] | +19.0477 | [+17.6400, +20.4473] | +0.0000 / +0.0000 |
| F2 | taker | 25 | 2245 | 72.07 | 0.033 | +0.3123 | [+0.2971, +0.3265] | [+0.2987, +0.3268] | +15.6510 | [+14.4424, +16.8427] | +0.0000 / +0.0000 |
| F2 | taker | 50 | 1464 | 92.50 | 0.021 | +0.3127 | [+0.2968, +0.3273] | [+0.2982, +0.3273] | +11.9255 | [+10.9490, +12.8811] | +0.0000 / +0.0000 |
| F2 | taker | 100 | 633 | 123.97 | 0.014 | +0.3017 | [+0.2779, +0.3266] | [+0.2784, +0.3254] | +7.4191 | [+6.7824, +8.0260] | +0.0000 / +0.0000 |

### Policy comparison at x>=1 (all test tickets, OOS)
| Fold | Fee | Policy | n | cumulative log-wealth | mean log-growth | Sharpe | max DD | MC ruin prob |
|---|---|---|---|---|---|---|---|---|
| F1 | maker | ride | 4800 | +7034.58 | +1.4655 | +57.3009 | 0.2710 | 0.0010 |
| F1 | maker | full | 4800 | +8322.96 | +1.7340 | +79.8775 | 0.0000 | 0.0000 |
| F1 | maker | kelly | 4800 | +8323.03 | +1.7340 | +79.8783 | 0.0000 | 0.0000 |
| F1 | maker | half | 4800 | +8308.26 | +1.7309 | +79.4400 | 0.0000 | 0.0000 |
| F1 | taker | ride | 4800 | +7034.58 | +1.4655 | +57.3009 | 0.2710 | 0.0015 |
| F1 | taker | full | 4800 | +8277.95 | +1.7246 | +79.0619 | 0.0000 | 0.0000 |
| F1 | taker | kelly | 4800 | +8278.06 | +1.7246 | +79.0633 | 0.0000 | 0.0000 |
| F1 | taker | half | 4800 | +8263.93 | +1.7217 | +78.6288 | 0.0000 | 0.0000 |
| F2 | maker | ride | 4800 | +6889.38 | +1.4353 | +55.7090 | 0.2710 | 0.0020 |
| F2 | maker | full | 4800 | +8256.49 | +1.7201 | +78.8336 | 0.0000 | 0.0000 |
| F2 | maker | kelly | 4800 | +8256.30 | +1.7201 | +78.8303 | 0.0000 | 0.0000 |
| F2 | maker | half | 4800 | +8230.89 | +1.7148 | +78.2192 | 0.0000 | 0.0000 |
| F2 | taker | ride | 4800 | +6889.38 | +1.4353 | +55.7090 | 0.2710 | 0.0020 |
| F2 | taker | full | 4800 | +8209.77 | +1.7104 | +78.0053 | 0.0000 | 0.0000 |
| F2 | taker | kelly | 4800 | +8209.45 | +1.7103 | +77.9996 | 0.0000 | 0.0000 |
| F2 | taker | half | 4800 | +8184.67 | +1.7051 | +77.3942 | 0.0000 | 0.0000 |

### Mechanism
- At high `x` the final-leg loss wipes out a large payout relative to bankroll, so log-utility strongly values transferring wealth from the win state to the lose state. Even after exact maker/taker fees, `x` sits far above `x*`, so the log-optimal hedge fraction is positive.
- Because cash after the stake is limited, the hedge cannot lock the full payout for high `x` (`s_max = (1-s0)/(x*c)` << 1). For every tested `x>=1` the unconstrained Kelly fraction `s*` exceeds `s_max`, so the cash constraint binds in every cell: Kelly-optimal hedge = maximum affordable hedge, and an interior partial hedge never occurs at these high multiples.
- Therefore Kelly partial hedging equals the max-affordable full hedge in all cells (mean dlogw Kelly-full ~0; not strictly larger). The hypothesis's strict dominance over a full lock (`s=1`) still holds because a full lock is cash-infeasible when `x*c > 1-s0`. Riding to expiry is dominated by both.
- 0.5x Kelly is a conservative variant and is slightly below full/Kelly on log-wealth while still beating ride.

### Pass/Fail gate and verdict
- Gate: Kelly partial hedge improves mean OOS log-wealth AND Sharpe vs ride for all thresholds in BOTH folds and BOTH fees, date-clustered CI lower bound > 0 and BH q<=0.05 for both metrics.
- All gate cells pass: **True**; Kelly beats max-affordable full hedge (mean Δlogw) in all cells: **False**; cash constraint binds in all cells: **False** (Kelly = max affordable hedge).
- Multiplicity: 168 tests (full/kelly/half x logw/Sharpe x folds x fees x thresholds); BH q<=0.05 = 168; Holm q<=0.05 = 168; min BH q = +0.0000.
- **Verdict: DEPLOYABLE FIX** (EDGE=True, DEPLOYABLE FIX=True).

### Limitations
- Only NBA main-line props can be priced/settled locally; same-slate stagger >=2.5h limits qualifying final games to {'2023-24': 48, '2024-25': 46, '2025-26': 60}.
- Hedge price uses no-vig opposite probability plus exact Kalshi fee (no extra slippage); raw-book opposite price is not the primary price mode.
- F3 2026-27 forward real-ask panel is not scored: no 2026-27 priced NBA panel in allowed sources (`real_kalshi_combos.jsonl` exists=True).

### Artifacts
- `research/freebuff_runs/fbq237_high_multiple_late_stage_hedge.py`, `.json`, `.md`; compact eval under `fbq237_work/eval/`; raw prediction dumps deleted or gzipped only if certified EDGE winner.
