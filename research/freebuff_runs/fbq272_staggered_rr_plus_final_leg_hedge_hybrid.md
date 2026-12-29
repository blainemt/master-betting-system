# FBQ-272 — Staggered-Tip Partial-Hedge Round-Robin Hybrid

**Verdict: NO EDGE** — Zero of 89382 eligible final-leg tickets crossed the closed-form x*(p_K, fee) threshold (max x/x*=0.821120226110335); C(N,2)/C(N,3) payouts are too small relative to bankroll for late-wave hedging to overcome fee drag, so hybrid is identical to unhedged RR and fails the strict dominance gate.

## Scope, data integrity, and fixed protocol
- Primary walk-forward folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24 + 2024-25 -> test 2025-26. Zero `gid` overlap and strict chronology verified.
- Source: `fs_nba_base.parquet` (AST/REB YES, six alt rungs, prior probability >=0.95), matching FBQ-233 exactly; tip waves from `data/odds_hist.db` (`events.commence_time`, opened read-only with `?mode=ro`). Nov 28-29 excluded.
- Conformal gate per fold: earliest 70% of training dates fit isotonic map; final 30% calibrate the one-sided 90% absolute-error lower bound; accept when `p_low > p_market + ceil(0.07*p*(1-p)*100)/100`.
- Qualifying slate: a test date with N>=4 accepted legs across >=2 distinct tip waves (distinct NBA tip timestamps).
- Historical single-leg prices are book-implied proxies, not executable Kalshi asks. No bets, RFQs, or live APIs were used.

## Daily qualifying multi-wave slate sizes
| Fold | Test high-p rows | Accepted legs | Dates N>=4 | Multi-wave N>=4 slates | Legs on qualifying slates | Tip-wave distribution |
|---|---:|---:|---:|---:|---:|---|
| F1_2024-25 | 9070 | 1442 | 130 | 95 | 1097 | 2:66, 3:25, 4:2, 5:1, 6:1 |
| F2_2025-26 | 9658 | 1829 | 144 | 112 | 1503 | 2:73, 3:37, 4:1, 5:1 |

## Hedge trigger diagnostics (FBQ-237 late-wave rule)
| Fold | Fee | Architecture | Tickets | Eligible final-leg tickets | Triggered | Max x | Min x* | Max x/x* | Mean s_h |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1_2024-25 | taker | rr_c2_hybrid | 7155 | 3253 | 0 | 0.0253 | 0.0697 | 0.3386 | n/a |
| F1_2024-25 | taker | rr_c3_hybrid | 35331 | 11387 | 0 | 0.0440 | 0.0691 | 0.5887 | n/a |
| F1_2024-25 | maker | rr_c2_hybrid | 7155 | 3253 | 0 | 0.0260 | 0.0410 | 0.4683 | n/a |
| F1_2024-25 | maker | rr_c3_hybrid | 35331 | 11387 | 0 | 0.0451 | 0.0411 | 0.8211 | n/a |
| F2_2025-26 | taker | rr_c2_hybrid | 11215 | 5529 | 0 | 0.0246 | 0.0709 | 0.2984 | n/a |
| F2_2025-26 | taker | rr_c3_hybrid | 62932 | 24522 | 0 | 0.0420 | 0.0709 | 0.5138 | n/a |
| F2_2025-26 | maker | rr_c2_hybrid | 11215 | 5529 | 0 | 0.0249 | 0.0426 | 0.3918 | n/a |
| F2_2025-26 | maker | rr_c3_hybrid | 62932 | 24522 | 0 | 0.0426 | 0.0426 | 0.6717 | n/a |

## Architecture OOS metrics by fold and fee schedule
| Fold | Fee | Architecture | Slates | ROI/$1 | ROI date 95% CI | Mean daily dLogW | dLogW date 95% CI | Sharpe | MaxDD ($100 chrono) | $10 ruin P | $100 ruin P |
|---|---|---|---:|---:|---|---:|---|---:|---:|---:|---:|
| F1_2024-25 | taker | rr_c2_unhedged | 95 | +0.1285 | [+0.0910, +0.1669] | +0.0126 | [+0.0086, +0.0164] | +6.124 | 0.093 | 0.0000 | 0.0000 |
| F1_2024-25 | taker | rr_c3_unhedged | 95 | +0.1948 | [+0.1229, +0.2602] | +0.0188 | [+0.0119, +0.0254] | +5.651 | 0.160 | 0.0010 | 0.0000 |
| F1_2024-25 | taker | rr_c2_hybrid | 95 | +0.1285 | [+0.0890, +0.1698] | +0.0126 | [+0.0083, +0.0163] | +6.124 | 0.093 | 0.0040 | 0.0000 |
| F1_2024-25 | taker | rr_c3_hybrid | 95 | +0.1948 | [+0.1263, +0.2596] | +0.0188 | [+0.0122, +0.0248] | +5.651 | 0.160 | 0.0010 | 0.0000 |
| F1_2024-25 | maker | rr_c2_unhedged | 95 | +0.1348 | [+0.0950, +0.1721] | +0.0132 | [+0.0091, +0.0174] | +6.393 | 0.088 | 0.0000 | 0.0000 |
| F1_2024-25 | maker | rr_c3_unhedged | 95 | +0.2048 | [+0.1353, +0.2715] | +0.0197 | [+0.0131, +0.0266] | +5.891 | 0.160 | 0.0010 | 0.0000 |
| F1_2024-25 | maker | rr_c2_hybrid | 95 | +0.1348 | [+0.0914, +0.1749] | +0.0132 | [+0.0091, +0.0172] | +6.393 | 0.088 | 0.0020 | 0.0000 |
| F1_2024-25 | maker | rr_c3_hybrid | 95 | +0.2048 | [+0.1372, +0.2724] | +0.0197 | [+0.0131, +0.0259] | +5.891 | 0.160 | 0.0000 | 0.0000 |
| F2_2025-26 | taker | rr_c2_unhedged | 112 | +0.1283 | [+0.0923, +0.1659] | +0.0125 | [+0.0088, +0.0163] | +6.545 | 0.137 | 0.0010 | 0.0000 |
| F2_2025-26 | taker | rr_c3_unhedged | 112 | +0.1990 | [+0.1385, +0.2611] | +0.0192 | [+0.0130, +0.0249] | +6.329 | 0.287 | 0.0020 | 0.0000 |
| F2_2025-26 | taker | rr_c2_hybrid | 112 | +0.1283 | [+0.0883, +0.1651] | +0.0125 | [+0.0089, +0.0166] | +6.545 | 0.137 | 0.0000 | 0.0000 |
| F2_2025-26 | taker | rr_c3_hybrid | 112 | +0.1990 | [+0.1396, +0.2582] | +0.0192 | [+0.0126, +0.0248] | +6.329 | 0.287 | 0.0010 | 0.0000 |
| F2_2025-26 | maker | rr_c2_unhedged | 112 | +0.1350 | [+0.0967, +0.1736] | +0.0132 | [+0.0095, +0.0170] | +6.829 | 0.131 | 0.0000 | 0.0000 |
| F2_2025-26 | maker | rr_c3_unhedged | 112 | +0.2098 | [+0.1512, +0.2701] | +0.0202 | [+0.0141, +0.0266] | +6.596 | 0.257 | 0.0010 | 0.0000 |
| F2_2025-26 | maker | rr_c2_hybrid | 112 | +0.1350 | [+0.0940, +0.1697] | +0.0132 | [+0.0093, +0.0172] | +6.829 | 0.131 | 0.0010 | 0.0000 |
| F2_2025-26 | maker | rr_c3_hybrid | 112 | +0.2098 | [+0.1427, +0.2705] | +0.0202 | [+0.0141, +0.0263] | +6.596 | 0.257 | 0.0000 | 0.0000 |

## Hybrid vs unhedged RR differences (paired date-cluster bootstrap)
| Fold | Fee | k | Sharpe hybrid | Sharpe unhedged | Sharpe diff | Sharpe diff 95% CI | Sharpe BH q | dLogW diff | dLogW diff 95% CI | dLogW BH q | MaxDD hybrid | MaxDD unhedged | MaxDD diff |
|---|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|
| F1_2024-25 | taker | C(N,2) | +6.124 | +6.124 | +0.000 | [+0.000, +0.000] | 1.000 | +0.00000 | [+0.00000, +0.00000] | 1.000 | 0.093 | 0.093 | +0.000 |
| F1_2024-25 | taker | C(N,3) | +5.651 | +5.651 | +0.000 | [+0.000, +0.000] | 1.000 | +0.00000 | [+0.00000, +0.00000] | 1.000 | 0.160 | 0.160 | +0.000 |
| F1_2024-25 | maker | C(N,2) | +6.393 | +6.393 | +0.000 | [+0.000, +0.000] | 1.000 | +0.00000 | [+0.00000, +0.00000] | 1.000 | 0.088 | 0.088 | +0.000 |
| F1_2024-25 | maker | C(N,3) | +5.891 | +5.891 | +0.000 | [+0.000, +0.000] | 1.000 | +0.00000 | [+0.00000, +0.00000] | 1.000 | 0.160 | 0.160 | +0.000 |
| F2_2025-26 | taker | C(N,2) | +6.545 | +6.545 | +0.000 | [+0.000, +0.000] | 1.000 | +0.00000 | [+0.00000, +0.00000] | 1.000 | 0.137 | 0.137 | +0.000 |
| F2_2025-26 | taker | C(N,3) | +6.329 | +6.329 | +0.000 | [+0.000, +0.000] | 1.000 | +0.00000 | [+0.00000, +0.00000] | 1.000 | 0.287 | 0.287 | +0.000 |
| F2_2025-26 | maker | C(N,2) | +6.829 | +6.829 | +0.000 | [+0.000, +0.000] | 1.000 | +0.00000 | [+0.00000, +0.00000] | 1.000 | 0.131 | 0.131 | +0.000 |
| F2_2025-26 | maker | C(N,3) | +6.596 | +6.596 | +0.000 | [+0.000, +0.000] | 1.000 | +0.00000 | [+0.00000, +0.00000] | 1.000 | 0.257 | 0.257 | +0.000 |

- Gate pass: **False**; verdict **NO EDGE**.
- Multiplicity: 72 tests; BH q<=0.05 = 48; Holm p<=0.05 = 0; min BH q = 0.001499.

## Frozen evaluator and blind recompute
- F1_2024-25: frozen rc=0, blind rc=0, blind result=PROMOTE_OK, n=1097, ROI post-fee=0.05641734729591.
- F2_2025-26: frozen rc=0, blind rc=0, blind result=PROMOTE_OK, n=1503, ROI post-fee=0.06135830854023833.

## Interpretation
- The closed-form threshold from FBQ-237 requires the live ticket payout relative to bankroll `x` to exceed `x*(p_K, fee)`. In a C(N,k) round-robin the per-ticket stake is a 1/T share of the 10% slate budget, so `x` falls as ticket count T grows.
- If no ticket triggers, the hybrid policy is observationally identical to the unhedged round-robin: the hedge cannot add log-growth, Sharpe, or drawdown improvement, and the strict dominance gate fails.
- This tests the combination on historical book-implied single-leg prices and reconstructed outcomes; executable Kalshi asks and fills are not observed.

## Artifacts
- `fbq272_staggered_rr_plus_final_leg_hedge_hybrid.py`
- `fbq272_staggered_rr_plus_final_leg_hedge_hybrid.json`
- `fbq272_staggered_rr_plus_final_leg_hedge_hybrid.md`
- `fbq272_work/eval/` (frozen evaluator + blind recompute JSONs; raw prediction CSVs deleted)
