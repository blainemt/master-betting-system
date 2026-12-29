## SLQ-017 — Audit & real-ask spread / small-bankroll stress test of FBQ-237 late-stage partial hedge (2026-12-23)

**Verdict: DEPLOYABLE FIX** (EDGE=True, DEPLOYABLE FIX=True). Confidence: reproduction high (matches FBQ-237 four-decimal dlogw); gate moderate-high given finite sample and proxy ask-gap.

### Strongest counterargument (addressed first)
- FBQ-237 priced the opposite hedge leg at no-vig fair `(1-p_K)+fee` with **zero ask-gap**, ignored cash-reserve caps, ignored integer $1 contracts at small bankrolls, and only evaluated **conditional** log-wealth after legs 1..K-1 won.
- Data finding: in `fs_parlay_forward_legs.parquet` the `fair` column equals the real Kalshi `ask` identically (literal `ask - fair` = 0 on all 7146 NBA rows). The available empirical Dec-2026 ask-gap is `ask - f_p_model` (FBQ-215 proxy gap): mean 0.0068, p75 0.0081, p90 0.0148, max 0.1446 on NBA by p_K decile. The wider historical NBA consensus ask-fair from `fs_parlay_legs` has mean 0.0343 and max 0.0796; we stress both.
- Stress results below show whether hedging survives larger spreads, small-bankroll integer truncation, cash-reserve caps, and unconditional entry drag. The binding counterarguments are the small-bankroll integer/cash caps and unconditional entry EV, not the 3-15c spread on the 20x-1000x conditional ticket.

### 1. Reproduction of FBQ-237 baseline (spread = 0, x >= 1)
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded; zero `gid`/date overlap. Test tickets: 4,800 per fold (14,400 total across seasons).
| Fold | Fee | n | n_days | date range | FBQ-237 dLogW | Computed dLogW | abs diff | 4dp match |
|---|---|---|---|---|---|---|---|---|
| F1 | maker | 4800 | 32 | 2024-10-27..2025-04-06 | +0.2684 | +0.2684 | 0.00e+00 | True |
| F1 | taker | 4800 | 32 | 2024-10-27..2025-04-06 | +0.2591 | +0.2591 | 0.00e+00 | True |
| F2 | maker | 4800 | 40 | 2025-10-26..2026-04-07 | +0.2848 | +0.2848 | 0.00e+00 | True |
| F2 | taker | 4800 | 40 | 2025-10-26..2026-04-07 | +0.2750 | +0.2750 | 0.00e+00 | True |
- Max absolute difference across the four baseline cells: 0.000e+00; exact four-decimal match: **True**.

### 2. Closed-form & empirical spread break-even frontier
- Cost formula: `c = min(0.99, (1-p_K)+spread + fee(min(0.99, 1-p_K+spread)))`; hedging improves `E[log W]` over riding iff `x > x*(p_K, fee, spread) = (1-s0)*[p_K*c/((1-p_K)*(1-c)) - 1]`.

Break-even spread (max spread at which hedging still beats riding), by p_K and x:
| Fee | p_K | x=1 | x=2 | x=5 | x=10 | x=25 | x=50 | x=100 |
|---|---|---|---|---|---|---|---|---|
| maker | 0.10 | +0.040 | +0.057 | +0.073 | +0.980 | +0.980 | +0.980 | +0.980 |
| maker | 0.25 | +0.104 | +0.146 | +0.192 | +0.213 | +0.229 | +0.980 | +0.980 |
| maker | 0.40 | +0.150 | +0.219 | +0.298 | +0.338 | +0.367 | +0.378 | +0.980 |
| maker | 0.50 | +0.169 | +0.253 | +0.358 | +0.414 | +0.456 | +0.473 | +0.980 |
| maker | 0.60 | +0.175 | +0.272 | +0.404 | +0.480 | +0.540 | +0.564 | +0.577 |
| maker | 0.75 | +0.153 | +0.258 | +0.426 | +0.541 | +0.646 | +0.690 | +0.714 |
| maker | 0.90 | +0.080 | +0.154 | +0.311 | +0.464 | +0.652 | +0.753 | +0.816 |
| taker | 0.10 | +0.040 | +0.057 | +0.073 | +0.980 | +0.980 | +0.980 | +0.980 |
| taker | 0.25 | +0.104 | +0.146 | +0.192 | +0.213 | +0.229 | +0.980 | +0.980 |
| taker | 0.40 | +0.140 | +0.209 | +0.298 | +0.338 | +0.367 | +0.378 | +0.980 |
| taker | 0.50 | +0.159 | +0.243 | +0.358 | +0.414 | +0.456 | +0.473 | +0.980 |
| taker | 0.60 | +0.165 | +0.262 | +0.394 | +0.480 | +0.540 | +0.564 | +0.577 |
| taker | 0.75 | +0.143 | +0.248 | +0.416 | +0.531 | +0.646 | +0.690 | +0.714 |
| taker | 0.90 | +0.073 | +0.144 | +0.301 | +0.454 | +0.642 | +0.753 | +0.816 |

Per-ticket break-even spread, OOS test tickets:
| Fold | Fee | n | p10 | median | p90 | frac positive @ spread 0 | @0.04 | @0.10 |
|---|---|---|---|---|---|---|---|---|
| F1 | maker | 4800 | 0.2798 | 0.4310 | 0.9800 | 1.0000 | 1.0000 | 1.0000 |
| F1 | taker | 4800 | 0.2702 | 0.4308 | 0.9800 | 1.0000 | 1.0000 | 1.0000 |
| F2 | maker | 4800 | 0.2794 | 0.4317 | 0.9800 | 1.0000 | 1.0000 | 1.0000 |
| F2 | taker | 4800 | 0.2700 | 0.4315 | 0.9800 | 1.0000 | 1.0000 | 1.0000 |

Empirical Dec-2026 NBA forward ask-gap (`max(0, ask - f_p_model)`) by p_K price decile:
| Decile | n | fair range | mean gap | p50 | p75 | p90 | max |
|---|---|---|---|---|---|---|---|
| 0 | 754 | 0.390-0.710 | 0.0015 | 0.0000 | 0.0016 | 0.0064 | 0.0149 |
| 1 | 715 | 0.720-0.740 | 0.0076 | 0.0058 | 0.0129 | 0.0181 | 0.0389 |
| 2 | 738 | 0.750-0.780 | 0.0066 | 0.0035 | 0.0097 | 0.0170 | 0.0792 |
| 3 | 847 | 0.790-0.820 | 0.0066 | 0.0033 | 0.0089 | 0.0149 | 0.0979 |
| 4 | 732 | 0.830-0.850 | 0.0056 | 0.0028 | 0.0079 | 0.0140 | 0.0980 |
| 5 | 603 | 0.860-0.870 | 0.0063 | 0.0033 | 0.0085 | 0.0152 | 0.0952 |
| 6 | 937 | 0.880-0.900 | 0.0066 | 0.0037 | 0.0079 | 0.0137 | 0.1097 |
| 7 | 610 | 0.910-0.920 | 0.0093 | 0.0035 | 0.0077 | 0.0178 | 0.1119 |
| 8 | 557 | 0.930-0.940 | 0.0096 | 0.0042 | 0.0086 | 0.0249 | 0.1086 |
| 9 | 653 | 0.950-0.990 | 0.0103 | 0.0053 | 0.0074 | 0.0124 | 0.1446 |

Fixed spread stress (x >= 1, test tickets; Kalshi exact maker/taker fees):
| Fold | Fee | Spread | n | mean dLogW | Date CI | Game CI | dSharpe | Hedge maxDD | Ride maxDD | MC ruin hedge | MC ruin ride |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | maker | 0.00 | 4800 | +0.2684 | [+0.2601, +0.2755] | [+0.2588, +0.2778] | +22.5774 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F1 | maker | 0.02 | 4800 | +0.2499 | [+0.2423, +0.2568] | [+0.2410, +0.2586] | +20.9694 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F1 | maker | 0.034_consensus | 4800 | +0.2373 | [+0.2297, +0.2443] | [+0.2287, +0.2455] | NA | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F1 | maker | 0.04 | 4800 | +0.2320 | [+0.2247, +0.2387] | [+0.2235, +0.2407] | +19.4440 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F1 | maker | 0.06 | 4800 | +0.2149 | [+0.2079, +0.2215] | [+0.2064, +0.2225] | +17.9958 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F1 | maker | 0.08 | 4800 | +0.1983 | [+0.1914, +0.2044] | [+0.1910, +0.2060] | +16.6189 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F1 | maker | 0.10 | 4800 | +0.1824 | [+0.1760, +0.1884] | [+0.1753, +0.1895] | +15.3038 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F1 | maker | 0.15 | 4800 | +0.1452 | [+0.1396, +0.1503] | [+0.1390, +0.1513] | +12.2732 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F1 | taker | 0.00 | 4800 | +0.2591 | [+0.2512, +0.2664] | [+0.2499, +0.2683] | +21.7624 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F1 | taker | 0.02 | 4800 | +0.2409 | [+0.2333, +0.2479] | [+0.2317, +0.2493] | +20.1968 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F1 | taker | 0.034_consensus | 4800 | +0.2285 | [+0.2212, +0.2354] | [+0.2205, +0.2370] | NA | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F1 | taker | 0.04 | 4800 | +0.2234 | [+0.2160, +0.2301] | [+0.2154, +0.2311] | +18.7114 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F1 | taker | 0.06 | 4800 | +0.2065 | [+0.1995, +0.2131] | [+0.1987, +0.2143] | +17.3011 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F1 | taker | 0.08 | 4800 | +0.1903 | [+0.1839, +0.1968] | [+0.1830, +0.1975] | +15.9573 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F1 | taker | 0.10 | 4800 | +0.1747 | [+0.1687, +0.1805] | [+0.1673, +0.1819] | +14.6713 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F1 | taker | 0.15 | 4800 | +0.1383 | [+0.1331, +0.1434] | [+0.1324, +0.1442] | +11.7072 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F2 | maker | 0.00 | 4800 | +0.2848 | [+0.2724, +0.2965] | [+0.2729, +0.2965] | +23.1213 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F2 | maker | 0.02 | 4800 | +0.2654 | [+0.2538, +0.2766] | [+0.2540, +0.2769] | +21.4823 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F2 | maker | 0.034_consensus | 4800 | +0.2523 | [+0.2410, +0.2633] | [+0.2416, +0.2631] | NA | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F2 | maker | 0.04 | 4800 | +0.2468 | [+0.2352, +0.2574] | [+0.2365, +0.2572] | +19.9272 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F2 | maker | 0.06 | 4800 | +0.2289 | [+0.2182, +0.2391] | [+0.2188, +0.2389] | +18.4511 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F2 | maker | 0.08 | 4800 | +0.2116 | [+0.2018, +0.2214] | [+0.2023, +0.2210] | +17.0432 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F2 | maker | 0.10 | 4800 | +0.1949 | [+0.1850, +0.2037] | [+0.1859, +0.2042] | +15.6992 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F2 | maker | 0.15 | 4800 | +0.1557 | [+0.1470, +0.1633] | [+0.1483, +0.1634] | +12.5820 | 0.0000 | 0.2710 | 0.0000 | 0.0000 |
| F2 | taker | 0.00 | 4800 | +0.2750 | [+0.2628, +0.2857] | [+0.2631, +0.2870] | +22.2906 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F2 | taker | 0.02 | 4800 | +0.2561 | [+0.2442, +0.2669] | [+0.2454, +0.2674] | +20.6945 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F2 | taker | 0.034_consensus | 4800 | +0.2432 | [+0.2320, +0.2538] | [+0.2328, +0.2537] | NA | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F2 | taker | 0.04 | 4800 | +0.2378 | [+0.2266, +0.2478] | [+0.2274, +0.2477] | +19.1810 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F2 | taker | 0.06 | 4800 | +0.2202 | [+0.2098, +0.2298] | [+0.2104, +0.2301] | +17.7402 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F2 | taker | 0.08 | 4800 | +0.2032 | [+0.1938, +0.2122] | [+0.1942, +0.2122] | +16.3642 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F2 | taker | 0.10 | 4800 | +0.1868 | [+0.1779, +0.1954] | [+0.1780, +0.1959] | +15.0512 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |
| F2 | taker | 0.15 | 4800 | +0.1483 | [+0.1401, +0.1559] | [+0.1410, +0.1556] | +11.9999 | 0.0000 | 0.2710 | 0.0000 | 0.0010 |

### 3. Small-bankroll integer-contract & cash-reserve stress
- Grid: `B0 in {$10,$25,$100,$500,$2500}`, stake `$1` or `max($1, 0.10*B0)`, `max_cash_frac in {0.25,0.50,0.75,1.00}`, orderbook depth cap in `{$25,$100,$500}` dollar hedge spend, both fee schedules, spread 0 and empirical.
- Minimum tested bankroll with a strictly positive date-clustered-CI cell: **$10**.

Grid summary: 960/960 cells have positive mean dLogW; 952/960 have date-clustered 95% CI lower bound > 0. Representative cells (maker, spread 0, depth $100; both folds):
| Fold | Fee | B0 | Stake rule | Cash cap | Depth | Spread | n | mean dLogW | Date CI | frac hedged | min x active |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | maker | $10 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0820 | [+0.0797, +0.0842] | 1.000 | +1.7081 |
| F1 | maker | $10 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.2633 | [+0.2552, +0.2710] | 1.000 | +1.7081 |
| F1 | maker | $10 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0820 | [+0.0796, +0.0842] | 1.000 | +1.7081 |
| F1 | maker | $10 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.2633 | [+0.2553, +0.2707] | 1.000 | +1.7081 |
| F1 | maker | $25 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0748 | [+0.0720, +0.0775] | 1.000 | +0.6833 |
| F1 | maker | $25 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.2146 | [+0.2052, +0.2230] | 1.000 | +0.6833 |
| F1 | maker | $25 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0871 | [+0.0846, +0.0892] | 1.000 | +1.7081 |
| F1 | maker | $25 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.2664 | [+0.2581, +0.2743] | 1.000 | +1.7081 |
| F1 | maker | $100 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0499 | [+0.0464, +0.0529] | 1.000 | +0.1708 |
| F1 | maker | $100 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.1297 | [+0.1215, +0.1367] | 1.000 | +0.1708 |
| F1 | maker | $100 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0898 | [+0.0873, +0.0921] | 1.000 | +1.7081 |
| F1 | maker | $100 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.2679 | [+0.2597, +0.2756] | 1.000 | +1.7081 |
| F1 | maker | $500 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0183 | [+0.0159, +0.0203] | 0.958 | +0.0419 |
| F1 | maker | $500 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.0183 | [+0.0160, +0.0203] | 0.958 | +0.0419 |
| F1 | maker | $500 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0815 | [+0.0791, +0.0836] | 1.000 | +1.7081 |
| F1 | maker | $500 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.0815 | [+0.0791, +0.0836] | 1.000 | +1.7081 |
| F1 | maker | $2500 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0012 | [+0.0007, +0.0016] | 0.624 | +0.0411 |
| F1 | maker | $2500 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.0012 | [+0.0007, +0.0016] | 0.624 | +0.0411 |
| F1 | maker | $2500 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0179 | [+0.0174, +0.0183] | 1.000 | +1.7081 |
| F1 | maker | $2500 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.0179 | [+0.0174, +0.0183] | 1.000 | +1.7081 |
| F2 | maker | $10 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0868 | [+0.0830, +0.0901] | 1.000 | +1.6386 |
| F2 | maker | $10 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.2794 | [+0.2677, +0.2904] | 1.000 | +1.6386 |
| F2 | maker | $10 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0868 | [+0.0830, +0.0899] | 1.000 | +1.6386 |
| F2 | maker | $10 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.2794 | [+0.2667, +0.2912] | 1.000 | +1.6386 |
| F2 | maker | $25 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0806 | [+0.0761, +0.0844] | 1.000 | +0.6554 |
| F2 | maker | $25 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.2299 | [+0.2173, +0.2426] | 1.000 | +0.6554 |
| F2 | maker | $25 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0922 | [+0.0881, +0.0958] | 1.000 | +1.6386 |
| F2 | maker | $25 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.2826 | [+0.2705, +0.2942] | 1.000 | +1.6386 |
| F2 | maker | $100 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0555 | [+0.0510, +0.0596] | 1.000 | +0.1639 |
| F2 | maker | $100 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.1384 | [+0.1268, +0.1493] | 1.000 | +0.1639 |
| F2 | maker | $100 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0951 | [+0.0911, +0.0987] | 1.000 | +1.6386 |
| F2 | maker | $100 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.2842 | [+0.2721, +0.2961] | 1.000 | +1.6386 |
| F2 | maker | $500 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0201 | [+0.0166, +0.0233] | 0.956 | +0.0421 |
| F2 | maker | $500 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.0201 | [+0.0167, +0.0233] | 0.956 | +0.0421 |
| F2 | maker | $500 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0863 | [+0.0823, +0.0897] | 1.000 | +1.6386 |
| F2 | maker | $500 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.0863 | [+0.0827, +0.0897] | 1.000 | +1.6386 |
| F2 | maker | $2500 | stake_1 | 0.25 | $100 | spread0 | 4800 | +0.0012 | [+0.0005, +0.0019] | 0.626 | +0.0411 |
| F2 | maker | $2500 | stake_1 | 1.00 | $100 | spread0 | 4800 | +0.0012 | [+0.0004, +0.0019] | 0.626 | +0.0411 |
| F2 | maker | $2500 | stake_max1_10pct | 0.25 | $100 | spread0 | 4800 | +0.0189 | [+0.0181, +0.0197] | 1.000 | +1.6386 |
| F2 | maker | $2500 | stake_max1_10pct | 1.00 | $100 | spread0 | 4800 | +0.0189 | [+0.0182, +0.0196] | 1.000 | +1.6386 |

- Exact minimum payout multiple x with an executed positive integer hedge across the positive grid cells: **+0.0411**; theoretical continuous threshold `x*` is lowest around 0.037 (maker, p_K=0.5) and ranges 0.04-0.24 by p_K. By fold/fee/spread: {'F1|maker|spread0': 0.0411, 'F1|maker|empirical': 0.0411, 'F1|taker|spread0': 0.0848, 'F1|taker|empirical': 0.0848, 'F2|maker|spread0': 0.0411, 'F2|maker|empirical': 0.0411, 'F2|taker|spread0': 0.0853, 'F2|taker|empirical': 0.0863}.

### 4. Unconditional portfolio check (full ticket lifecycle + entry RFQ haircuts)
- Entry EV identity: with fair odds product `1/M_odds`, unconditional entry EV per stake = `H - 1`. Late-stage hedging acts only on the fraction `p_early = 1/(M_odds*p_final)` that reaches leg K, so it cannot change entry EV and cannot rescue a negative-EV stream (H<1).
- Result: hedging improves unconditional mean log-wealth only by the small reached-leg increment `p_early * conditional dLogW` (~+0.004 to +0.006 per ticket). Absolute unconditional log-wealth stays deeply negative for H<1 (e.g. H=0.75: ride -0.0859 vs hedge -0.0810), entry EV gap H-1 (-25pp at H=0.75) is untouched, and unconditional MC ruin stays ~99-100% for both ride and hedge. **Hedging cannot rescue a negative-EV entry stream.**

| Fold | Fee | H | Spread | mean p_early | entry EV/stake | ride uncond logW | hedge uncond logW | dLogW uncond | Date CI | hedge EV drag/ticket |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | maker | 0.65 | spread0 | 0.0253 | -0.35 | -0.0863 | -0.0825 | +0.0038 | [+0.0034, +0.0042] | 0.000399 |
| F1 | maker | 0.65 | empirical | 0.0253 | -0.35 | -0.0863 | -0.0825 | +0.0038 | [+0.0034, +0.0041] | 0.000457 |
| F1 | maker | 0.75 | spread0 | 0.0253 | -0.25 | -0.0849 | -0.0807 | +0.0041 | [+0.0038, +0.0045] | 0.000421 |
| F1 | maker | 0.75 | empirical | 0.0253 | -0.25 | -0.0849 | -0.0808 | +0.0041 | [+0.0038, +0.0045] | 0.000483 |
| F1 | maker | 0.90 | spread0 | 0.0253 | -0.10 | -0.0831 | -0.0784 | +0.0046 | [+0.0043, +0.0050] | 0.000437 |
| F1 | maker | 0.90 | empirical | 0.0253 | -0.10 | -0.0831 | -0.0785 | +0.0046 | [+0.0042, +0.0050] | 0.000502 |
| F1 | maker | 1.00 | spread0 | 0.0253 | +0.00 | -0.0820 | -0.0771 | +0.0049 | [+0.0045, +0.0053] | 0.000442 |
| F1 | maker | 1.00 | empirical | 0.0253 | +0.00 | -0.0820 | -0.0771 | +0.0049 | [+0.0045, +0.0053] | 0.000508 |
| F1 | taker | 0.65 | spread0 | 0.0253 | -0.35 | -0.0863 | -0.0827 | +0.0036 | [+0.0032, +0.0039] | 0.000774 |
| F1 | taker | 0.65 | empirical | 0.0253 | -0.35 | -0.0863 | -0.0827 | +0.0035 | [+0.0032, +0.0039] | 0.000828 |
| F1 | taker | 0.75 | spread0 | 0.0253 | -0.25 | -0.0849 | -0.0810 | +0.0039 | [+0.0036, +0.0043] | 0.000819 |
| F1 | taker | 0.75 | empirical | 0.0253 | -0.25 | -0.0849 | -0.0810 | +0.0039 | [+0.0035, +0.0043] | 0.000878 |
| F1 | taker | 0.90 | spread0 | 0.0253 | -0.10 | -0.0831 | -0.0787 | +0.0044 | [+0.0041, +0.0048] | 0.000855 |
| F1 | taker | 0.90 | empirical | 0.0253 | -0.10 | -0.0831 | -0.0787 | +0.0044 | [+0.0040, +0.0048] | 0.000917 |
| F1 | taker | 1.00 | spread0 | 0.0253 | +0.00 | -0.0820 | -0.0773 | +0.0047 | [+0.0043, +0.0050] | 0.000865 |
| F1 | taker | 1.00 | empirical | 0.0253 | +0.00 | -0.0820 | -0.0774 | +0.0046 | [+0.0043, +0.0050] | 0.000928 |
| F2 | maker | 0.65 | spread0 | 0.0253 | -0.35 | -0.0872 | -0.0827 | +0.0045 | [+0.0040, +0.0049] | 0.000398 |
| F2 | maker | 0.65 | empirical | 0.0253 | -0.35 | -0.0872 | -0.0828 | +0.0044 | [+0.0040, +0.0049] | 0.000459 |
| F2 | maker | 0.75 | spread0 | 0.0253 | -0.25 | -0.0859 | -0.0810 | +0.0049 | [+0.0044, +0.0053] | 0.000420 |
| F2 | maker | 0.75 | empirical | 0.0253 | -0.25 | -0.0859 | -0.0811 | +0.0048 | [+0.0044, +0.0053] | 0.000485 |
| F2 | maker | 0.90 | spread0 | 0.0253 | -0.10 | -0.0842 | -0.0788 | +0.0054 | [+0.0049, +0.0059] | 0.000438 |
| F2 | maker | 0.90 | empirical | 0.0253 | -0.10 | -0.0842 | -0.0789 | +0.0053 | [+0.0048, +0.0058] | 0.000506 |
| F2 | maker | 1.00 | spread0 | 0.0253 | +0.00 | -0.0832 | -0.0775 | +0.0056 | [+0.0052, +0.0061] | 0.000443 |
| F2 | maker | 1.00 | empirical | 0.0253 | +0.00 | -0.0832 | -0.0776 | +0.0056 | [+0.0051, +0.0061] | 0.000512 |
| F2 | taker | 0.65 | spread0 | 0.0253 | -0.35 | -0.0872 | -0.0830 | +0.0042 | [+0.0038, +0.0046] | 0.000772 |
| F2 | taker | 0.65 | empirical | 0.0253 | -0.35 | -0.0872 | -0.0830 | +0.0042 | [+0.0038, +0.0046] | 0.000829 |
| F2 | taker | 0.75 | spread0 | 0.0253 | -0.25 | -0.0859 | -0.0813 | +0.0046 | [+0.0042, +0.0051] | 0.000818 |
| F2 | taker | 0.75 | empirical | 0.0253 | -0.25 | -0.0859 | -0.0813 | +0.0046 | [+0.0042, +0.0050] | 0.000879 |
| F2 | taker | 0.90 | spread0 | 0.0253 | -0.10 | -0.0842 | -0.0791 | +0.0051 | [+0.0047, +0.0056] | 0.000856 |
| F2 | taker | 0.90 | empirical | 0.0253 | -0.10 | -0.0842 | -0.0791 | +0.0051 | [+0.0046, +0.0055] | 0.000921 |
| F2 | taker | 1.00 | spread0 | 0.0253 | +0.00 | -0.0832 | -0.0778 | +0.0054 | [+0.0049, +0.0059] | 0.000868 |
| F2 | taker | 1.00 | empirical | 0.0253 | +0.00 | -0.0832 | -0.0778 | +0.0053 | [+0.0049, +0.0058] | 0.000934 |

Unconditional MC ruin (B0=$100, stake=$10, 500 paths, spread=0):
| Fold | Fee | H | Policy | Ruin prob |
|---|---|---|---|---|
| F1 | maker | H1.00 | ride | 0.9900 |
| F1 | maker | H1.00 | hedge | 0.9960 |
| F1 | maker | H0.75 | ride | 0.9980 |
| F1 | maker | H0.75 | hedge | 1.0000 |
| F1 | taker | H1.00 | ride | 0.9900 |
| F1 | taker | H1.00 | hedge | 0.9880 |
| F1 | taker | H0.75 | ride | 0.9980 |
| F1 | taker | H0.75 | hedge | 1.0000 |
| F2 | maker | H1.00 | ride | 0.9940 |
| F2 | maker | H1.00 | hedge | 0.9880 |
| F2 | maker | H0.75 | ride | 1.0000 |
| F2 | maker | H0.75 | hedge | 1.0000 |
| F2 | taker | H1.00 | ride | 0.9920 |
| F2 | taker | H1.00 | hedge | 0.9880 |
| F2 | taker | H0.75 | ride | 1.0000 |
| F2 | taker | H0.75 | hedge | 0.9980 |

### 5. Strict multiplicity & deployability gate
- Multiplicity across ALL tested cells: 1096 tests; BH q<=0.05 (date) = 1088; Holm q<=0.05 (date) = 1037; BH q<=0.05 (game) = 1088; Holm q<=0.05 (game) = 1032. (Bootstrap p-values are two-sided tests of difference != 0, so significantly negative cells also count; gate cells require positive direction, CI>0 and q<=0.05.)
- Gate: pre-specified spread-aware Kelly rule with explicit `max_spread` / `x_min` / `cash_cap` guardrails must beat riding under empirical Dec-2026 ask-gap with date AND game clustered 95% CI > 0 and BH/Holm q<=0.05 in BOTH F1 and F2, both fee schedules.

| Rule | max_spread | x_min | cash_cap | Fold|Fee | n | n_days | frac active | mean dLogW | Date CI | Game CI | BH q date | Holm q date | BH q game | Holm q game | Pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R_always | 1.00 | 1.0 | 1.00 | F1|maker | 4800 | 32 | 1.000 | +0.2670 | [+0.2588, +0.2744] | [+0.2580, +0.2763] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_always | 1.00 | 1.0 | 1.00 | F1|taker | 4800 | 32 | 1.000 | +0.2576 | [+0.2493, +0.2650] | [+0.2481, +0.2665] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_always | 1.00 | 1.0 | 1.00 | F2|maker | 4800 | 40 | 1.000 | +0.2832 | [+0.2703, +0.2949] | [+0.2718, +0.2948] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_always | 1.00 | 1.0 | 1.00 | F2|taker | 4800 | 40 | 1.000 | +0.2734 | [+0.2612, +0.2844] | [+0.2619, +0.2849] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons1_4c_x2_cash50 | 0.04 | 2.0 | 0.50 | F1|maker | 4800 | 32 | 0.972 | +0.1587 | [+0.1538, +0.1631] | [+0.1532, +0.1644] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons1_4c_x2_cash50 | 0.04 | 2.0 | 0.50 | F1|taker | 4800 | 32 | 0.972 | +0.1527 | [+0.1478, +0.1572] | [+0.1470, +0.1582] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons1_4c_x2_cash50 | 0.04 | 2.0 | 0.50 | F2|maker | 4800 | 40 | 0.968 | +0.1668 | [+0.1592, +0.1739] | [+0.1596, +0.1738] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons1_4c_x2_cash50 | 0.04 | 2.0 | 0.50 | F2|taker | 4800 | 40 | 0.968 | +0.1606 | [+0.1532, +0.1671] | [+0.1541, +0.1673] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons2_6c_x1_cash75 | 0.06 | 1.0 | 0.75 | F1|maker | 4800 | 32 | 1.000 | +0.2191 | [+0.2126, +0.2250] | [+0.2114, +0.2264] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons2_6c_x1_cash75 | 0.06 | 1.0 | 0.75 | F1|taker | 4800 | 32 | 1.000 | +0.2112 | [+0.2047, +0.2169] | [+0.2042, +0.2183] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons2_6c_x1_cash75 | 0.06 | 1.0 | 0.75 | F2|maker | 4800 | 40 | 1.000 | +0.2322 | [+0.2220, +0.2414] | [+0.2234, +0.2419] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons2_6c_x1_cash75 | 0.06 | 1.0 | 0.75 | F2|taker | 4800 | 40 | 1.000 | +0.2239 | [+0.2139, +0.2326] | [+0.2148, +0.2327] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons3_2c_x5_cash25 | 0.02 | 5.0 | 0.25 | F1|maker | 4800 | 32 | 0.800 | +0.0773 | [+0.0742, +0.0801] | [+0.0744, +0.0805] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons3_2c_x5_cash25 | 0.02 | 5.0 | 0.25 | F1|taker | 4800 | 32 | 0.800 | +0.0744 | [+0.0715, +0.0770] | [+0.0713, +0.0773] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons3_2c_x5_cash25 | 0.02 | 5.0 | 0.25 | F2|maker | 4800 | 40 | 0.806 | +0.0813 | [+0.0775, +0.0845] | [+0.0778, +0.0849] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons3_2c_x5_cash25 | 0.02 | 5.0 | 0.25 | F2|taker | 4800 | 40 | 0.806 | +0.0782 | [+0.0746, +0.0816] | [+0.0748, +0.0815] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons4_10c_x1_cash100 | 0.10 | 1.0 | 1.00 | F1|maker | 4800 | 32 | 1.000 | +0.2670 | [+0.2590, +0.2745] | [+0.2574, +0.2758] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons4_10c_x1_cash100 | 0.10 | 1.0 | 1.00 | F1|taker | 4800 | 32 | 1.000 | +0.2576 | [+0.2498, +0.2650] | [+0.2490, +0.2666] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons4_10c_x1_cash100 | 0.10 | 1.0 | 1.00 | F2|maker | 4800 | 40 | 1.000 | +0.2832 | [+0.2710, +0.2947] | [+0.2711, +0.2951] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |
| R_cons4_10c_x1_cash100 | 0.10 | 1.0 | 1.00 | F2|taker | 4800 | 40 | 1.000 | +0.2734 | [+0.2614, +0.2844] | [+0.2620, +0.2844] | +0.0000 | +0.0000 | +0.0000 | +0.0000 | True |

- Any pre-specified rule passes all gate cells: **True**. **Verdict: DEPLOYABLE FIX**.

### Limitations / caveats
- fs_parlay_forward_legs.parquet has ask == fair identically (fair is the real Kalshi ask); literal ask-fair is zero. Primary empirical gap uses ask - f_p_model by p_K decile; historical NBA consensus ask-fair in fs_parlay_legs (mean 3.4c, max 8c) is reported as a wider-spread cross-check.
- Historical NBA fs_nba_base has seasons 2023-24..2025-26 only; no 2026-27 priced NBA panel. Dec 2026 forward panel is used only to calibrate spread distribution, matching FBQ-215.
- Hedge price for stress cells uses no-vig opposite probability (1-p_K) plus spread plus exact Kalshi fee; no queue/fill probability model beyond fee schedule.
- Small-bankroll integer grid treats ticket payout multiples continuously and hedge contracts as integer; orderbook depth caps treated as maximum dollar hedge spend.
- Unconditional lifecycle uses analytic p_early=1/(M_odds*p_final) from fair odds product and realized leg K outcome; MC ruin uses 500 paths (secondary diagnostic).

### Artifacts
- `research/freebuff_runs/slq017_late_stage_hedge_real_ask_spread_cash_floor_stress.py`, `.json`, `.md`. No raw prediction dumps written; only JSON/MD/script remain.
