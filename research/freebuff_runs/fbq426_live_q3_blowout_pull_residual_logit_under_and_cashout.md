# FBQ-426 — Live Q3-End Blowout-Pull Residual-Over-Market-Logit Starter UNDER & Cash-Out Frontier

**Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True). See gate table for exact pass/fail per fold/bucket/metric.

## 1. Data & Split Audit
- Starter prop rows after filters: 47,543 (1,284 games, 472 ET dates); Nov 28-29 excluded: 489.
- Seasons: {'2023-24': 16174, '2024-25': 16076, '2025-26': 15293}. Under rate=0.5178, mean pre-tip real-vig market under prob=0.5051, mean vig=0.0683; vig<=0.05 rows=6.
- Fixed chronological walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Zero gid/date overlap asserted.
- Panel uses only fs_nba_base real-vig consensus po/pu/nv_over; no translated_main_fair rows used for any claim.

## 2. OOS Metrics by Fold and abs(margin_q3) Bucket
### F1
Train n=16,174, test n=16,076 (games=435, dates=161); coach pull train-only global=0.208, team sd=0.077; tiers=27.57/32.73 min.
| group | n | under% | market Brier | spread Brier | resid Brier | market LL | spread LL | resid LL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| pooled | 16076 | 51.28 | 0.2455 | 0.2456 | 0.2441 | 0.6839 | 0.6842 | 0.6810 |
| <12 | 9663 | 49.54 | 0.2459 | 0.2467 | 0.2460 | 0.6847 | 0.6864 | 0.6850 |
| 12-17 | 2914 | 50.58 | 0.2456 | 0.2459 | 0.2451 | 0.6843 | 0.6850 | 0.6833 |
| 18-23 | 1737 | 54.69 | 0.2451 | 0.2440 | 0.2413 | 0.6830 | 0.6808 | 0.6752 |
| >=24 | 1762 | 58.57 | 0.2435 | 0.2406 | 0.2343 | 0.6800 | 0.6741 | 0.6611 |
| ge18 | 3499 | 56.64 | 0.2443 | 0.2423 | 0.2378 | 0.6815 | 0.6774 | 0.6681 |

### F2
Train n=32,250, test n=15,293 (games=428, dates=159); coach pull train-only global=0.201, team sd=0.063; tiers=27.37/32.50 min.
| group | n | under% | market Brier | spread Brier | resid Brier | market LL | spread LL | resid LL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| pooled | 15293 | 51.53 | 0.2458 | 0.2457 | 0.2438 | 0.6847 | 0.6844 | 0.6807 |
| <12 | 8633 | 49.57 | 0.2468 | 0.2473 | 0.2468 | 0.6868 | 0.6877 | 0.6867 |
| 12-17 | 2959 | 51.77 | 0.2453 | 0.2451 | 0.2445 | 0.6836 | 0.6833 | 0.6820 |
| 18-23 | 2334 | 53.38 | 0.2440 | 0.2432 | 0.2401 | 0.6810 | 0.6794 | 0.6731 |
| >=24 | 1367 | 60.28 | 0.2436 | 0.2410 | 0.2301 | 0.6803 | 0.6750 | 0.6529 |
| ge18 | 3701 | 55.93 | 0.2438 | 0.2424 | 0.2364 | 0.6807 | 0.6778 | 0.6656 |

## 3. Clustered Bootstrap Tests (game+date two-way, B=1000)
Diffs are baseline minus residual model (positive = residual better). BH/Holm applied across all formal cells.
| fold | group | metric | vs | n | diff | 95% CI | p | BH q | Holm q |
|---|---|---|---|---:|---:|---|---:|---:|---:|
| F1 | pooled | brier | market | 16076 | +0.00139 | [+0.00040, +0.00258] | 0.001998 | 0.00685 | 0.0959 |
| F1 | pooled | brier | spread | 16076 | +0.00152 | [+0.00077, +0.00237] | 0.001998 | 0.00685 | 0.0959 |
| F1 | pooled | logloss | market | 16076 | +0.00288 | [+0.00084, +0.00527] | 0.001998 | 0.00685 | 0.0959 |
| F1 | pooled | logloss | spread | 16076 | +0.00312 | [+0.00158, +0.00485] | 0.001998 | 0.00685 | 0.0959 |
| F1 | ge18 | brier | market | 3499 | +0.00651 | [+0.00225, +0.01062] | 0.003996 | 0.008719 | 0.1359 |
| F1 | ge18 | brier | spread | 3499 | +0.00451 | [+0.00141, +0.00758] | 0.003996 | 0.008719 | 0.1359 |
| F1 | ge18 | logloss | market | 3499 | +0.01341 | [+0.00474, +0.02182] | 0.003996 | 0.008719 | 0.1359 |
| F1 | ge18 | logloss | spread | 3499 | +0.00933 | [+0.00291, +0.01573] | 0.003996 | 0.008719 | 0.1359 |
| F1 | 18-23 | brier | market | 1737 | +0.00380 | [-0.00099, +0.00903] | 0.1119 | 0.1343 | 1 |
| F1 | 18-23 | brier | spread | 1737 | +0.00274 | [-0.00037, +0.00627] | 0.08991 | 0.1136 | 1 |
| F1 | 18-23 | logloss | market | 1737 | +0.00782 | [-0.00199, +0.01851] | 0.1099 | 0.1343 | 1 |
| F1 | 18-23 | logloss | spread | 1737 | +0.00563 | [-0.00071, +0.01277] | 0.08591 | 0.1115 | 1 |
| F1 | >=24 | brier | market | 1762 | +0.00918 | [+0.00227, +0.01642] | 0.00999 | 0.01844 | 0.2398 |
| F1 | >=24 | brier | spread | 1762 | +0.00625 | [+0.00109, +0.01195] | 0.01998 | 0.03425 | 0.4396 |
| F1 | >=24 | logloss | market | 1762 | +0.01892 | [+0.00484, +0.03388] | 0.00999 | 0.01844 | 0.2398 |
| F1 | >=24 | logloss | spread | 1762 | +0.01299 | [+0.00224, +0.02444] | 0.01998 | 0.03425 | 0.4396 |
| F2 | pooled | brier | market | 15293 | +0.00196 | [+0.00091, +0.00319] | 0.001998 | 0.00685 | 0.0959 |
| F2 | pooled | brier | spread | 15293 | +0.00182 | [+0.00101, +0.00274] | 0.001998 | 0.00685 | 0.0959 |
| F2 | pooled | logloss | market | 15293 | +0.00398 | [+0.00186, +0.00649] | 0.001998 | 0.00685 | 0.0959 |
| F2 | pooled | logloss | spread | 15293 | +0.00372 | [+0.00203, +0.00560] | 0.001998 | 0.00685 | 0.0959 |
| F2 | ge18 | brier | market | 3701 | +0.00741 | [+0.00346, +0.01155] | 0.001998 | 0.00685 | 0.0959 |
| F2 | ge18 | brier | spread | 3701 | +0.00593 | [+0.00281, +0.00906] | 0.001998 | 0.00685 | 0.0959 |
| F2 | ge18 | logloss | market | 3701 | +0.01509 | [+0.00703, +0.02353] | 0.001998 | 0.00685 | 0.0959 |
| F2 | ge18 | logloss | spread | 3701 | +0.01212 | [+0.00576, +0.01859] | 0.001998 | 0.00685 | 0.0959 |
| F2 | 18-23 | brier | market | 2334 | +0.00388 | [+0.00037, +0.00720] | 0.03796 | 0.05359 | 0.6074 |
| F2 | 18-23 | brier | spread | 2334 | +0.00307 | [+0.00045, +0.00537] | 0.02797 | 0.04331 | 0.5195 |
| F2 | 18-23 | logloss | market | 2334 | +0.00788 | [+0.00092, +0.01462] | 0.03796 | 0.05359 | 0.6074 |
| F2 | 18-23 | logloss | spread | 2334 | +0.00626 | [+0.00102, +0.01089] | 0.02597 | 0.04156 | 0.5195 |
| F2 | >=24 | brier | market | 1367 | +0.01344 | [+0.00519, +0.02122] | 0.001998 | 0.00685 | 0.0959 |
| F2 | >=24 | brier | spread | 1367 | +0.01083 | [+0.00439, +0.01695] | 0.003996 | 0.008719 | 0.1359 |
| F2 | >=24 | logloss | market | 1367 | +0.02741 | [+0.01036, +0.04354] | 0.001998 | 0.00685 | 0.0959 |
| F2 | >=24 | logloss | spread | 1367 | +0.02213 | [+0.00902, +0.03478] | 0.003996 | 0.008719 | 0.1359 |

## 4. Live Break-Even Spread Frontier (Q3-end UNDER entry & cash-out)
Frontier uses OOS predictions (F1+F2 test seasons) against pre-tip real-vig market mid as no-update benchmark. Fee = ceil(0.07*p*(1-p)*100)/100 taker; cash-out maker sensitivity fee=0.0175. **Not executable ROI** because live Q3 quotes are unavailable.
| bucket | n | under% | mean mkt pU | mean resid pU | mean edge pU | med s* UNDER | frac s*>0.03 | med s* cash-out | frac s*cash>0.03 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| pooled_oos | 31369 | 51.40 | 0.5061 | 0.5235 | +0.0174 | -0.0217 | 0.146 | -0.0217 | 0.146 |
| <12 | 18296 | 49.55 | 0.5059 | 0.5113 | +0.0054 | -0.0300 | 0.000 | -0.0300 | 0.000 |
| 12-17 | 5873 | 51.18 | 0.5066 | 0.5210 | +0.0144 | -0.0108 | 0.002 | -0.0108 | 0.002 |
| 18-23 | 4071 | 53.94 | 0.5061 | 0.5474 | +0.0413 | +0.0434 | 0.541 | +0.0434 | 0.541 |
| >=24 | 3129 | 59.32 | 0.5064 | 0.5687 | +0.0623 | +0.0923 | 0.759 | +0.0923 | 0.759 |
| ge18_oos | 7200 | 56.28 | 0.5062 | 0.5566 | +0.0504 | +0.0676 | 0.636 | +0.0676 | 0.636 |

Note: taker UNDER-entry and taker cash-out frontiers are exact mirrors when YES/NO prices are complementary and fee_ceil(p) is symmetric in p<->1-p; maker-fee cash-out (0.0175) is wider (ge18 median s*=+0.0876, frac>0.03=0.748).

Q3 blowout (>=18) spread grid:
| live spread | UNDER entry mean EV | UNDER pos frac | cash-out vs hold mean EV | cash-out pos frac |
|---:|---:|---:|---:|---:|
| 0.00 | +0.0304 | 0.813 | +0.0304 | 0.813 |
| 0.01 | +0.0254 | 0.748 | +0.0254 | 0.748 |
| 0.02 | +0.0204 | 0.685 | +0.0204 | 0.685 |
| 0.03 | +0.0154 | 0.636 | +0.0154 | 0.636 |
| 0.04 | +0.0104 | 0.579 | +0.0104 | 0.579 |
| 0.05 | +0.0054 | 0.555 | +0.0054 | 0.555 |
| 0.08 | -0.0096 | 0.415 | -0.0096 | 0.415 |
| 0.10 | -0.0196 | 0.245 | -0.0196 | 0.245 |

## 5. Dec-2026 F3 Coverage & Live-Quote Availability
- results.jsonl Dec-2026: all legs=28,643, dates=21; NBA prop legs=12,029, dates=16.
- quote_time_log NBA props: rows=863,730, dates=18, games=109, unique tickers=22,663, min minutes_to_tip=16.71, live rows=0.
- coverage_gate(15+ dates, 23k+ legs)=True; shadow_quotes.db present=False; f3_live_q3_panel_available=False.
- Reason no live Q3 verification: shadow_quotes.db absent; quote_time_log all NBA rows pregame=true (min minutes_to_tip=16.71); no Dec-2026 pbp margin_q3 (pbp_team gid max=401909090, Dec games gid>=401910089).
- F3 pregame real-Kalshi calibration (matched tickers=11,942, dates=15, under_rate=0.6110): mid Brier=0.1378, logloss=0.4398, mean spread=0.0246, median=0.0200, p90=0.0400.

## 6. Gate & Verdict
- Residual model beats market+spread baselines on pooled OOS Brier & log-loss in both folds (CI>0, BH q<=0.05): True / True (market / spread baseline).
- Same in margin_q3 >= 18: True / True.
- Live cash-out timing EV vs hold (ge18, positive at 3c live spread): True.
- Live Dec-2026 Q3 spread+fee ROI gate: NOT ESTIMABLE (no live Q3 quotes/shadow db); EDGE requires it, so EDGE=False. Verdict: **DEPLOYABLE FIX**.

## 7. Hygiene
- Read-only derived parquet/pkl/json + DuckDB read-only parquet scan; shadow_quotes.db absent (not opened); no master.db/pm.db/snapshots.db/WAL/SHM touched.
- No raw prediction dumps written; only script, compact JSON and report.
- No bets, trading APIs, secrets, live process changes, git commit or push.
