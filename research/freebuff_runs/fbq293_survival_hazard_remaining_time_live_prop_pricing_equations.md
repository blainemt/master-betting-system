# FBQ-293 — Survival & Non-Homogeneous Hazard-Rate Remaining-Time Scoring Equations for Live In-Game Prop Pricing & Cash-Out Thresholds (NBA & NHL)

**Verdict: NO EDGE** — EDGE not certified (no executable live-ask/cash-out quote panel). Literal deployable-fix sub-gate (hazard vs linear-pace constant Poisson): **PASS** in both F1 and F2 for both sports. However, in NBA player props the same-state empirical logistic baseline (M3) beats the Poisson hazard OOS on both folds (yes), which triggers the NO EDGE clause.

## 1. Data audit (read-only, verified schemas)

- **NBA player props (primary):** `fs_nba_base.parquet` 73,943 rows, seasons ['2023-24', '2024-25', '2025-26']; merged with `data/nba_1q/player_q1.pkl` 81,132 rows (3772 games) at the end-of-Q1 checkpoint (t=12 min); merge fraction 1.000, y==over fraction 1.000. Open rows 54,915 (closed need<=0 excluded: 1,773); games 1297, dates 476; stats {'assists': 17103, 'points': 19030, 'rebounds': 18782}; OT games 181 (0.048). Q1 threes state is unavailable, so threes are excluded.

- **NHL team-level (supporting):** `nhl_pbp_cache` 4395 files -> 4380 games, 4080 matched to `fs_nhl_dataset.parquet` closing lines (`close_p_ml`,`close_tot`); PBP season coverage {'2023-24': 1312, '2024-25': 1312, '2025-26': 1312, '2026-27': 444}; lines {'2023-24': 1308, '2024-25': 1312, '2025-26': 1312, '2026-27': 148}; states 8160 (R=20 and R=40), open rows 8102. PBP goal timeline is team-level only (no player IDs), so NHL player-prop live state is unavailable; analysis is remaining-goals survival.

- **Live quotes:** no systematic executable live player-prop ask/bid panel exists (consistent with FBQ-028/FBQ-196). Cash-out/live-NO thresholds are evaluated against a transparent synthetic shrunk linear-pace proxy and labelled counterfactual; no EDGE is claimed.

## 2. Fixed walk-forward folds

| Fold | Train seasons | Test season | NBA test rows | NBA games | NBA gid overlap | NHL R=20 n | NHL gid overlap |
|---|---|---|---:|---:|---:|---:|---:|
| F1 | ['2023-24'] | ['2024-25'] | 18,701 | 439 | 0 | 1287 | 0 |
| F2 | ['2023-24', '2024-25'] | ['2025-26'] | 17,848 | 435 | 0 | 1296 | 0 |

Nov 28-29 excluded from fitting and OOS. Zero `gid` overlap asserted in code.

## 3. Models

- **M0:** Pregame-only prior: market no-vig over probability nv_over (NBA).
- **M1:** Naive linear-pace constant-rate Poisson: remaining rate = current checkpoint rate * R.
- **M1s:** Shrunk linear-pace constant-rate Poisson: current rate shrunk toward player prior mean rate (NBA, prior strength 12 min; NHL prior strength 20 min toward pregame total).
- **M2:** Non-homogeneous Poisson/Cox hazard: Poisson GLM on remaining scoring count with offset log(R) and state-dependent intensity exp(beta^T state), state = accumulated count, need, minutes/usage, pregame spread/pace/blowout, and (NHL) close-game/empty-net regime.
- **M3:** Empirical logistic regression baseline on the same state features predicting the over outcome directly.

## 4. NBA OOS survivor metrics (pooled across points/rebounds/assists)

| Fold | Model | n | Mean p | Event rate | Brier | Log-loss | ECE | Tail ECE (p>=0.7) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | P0 | 18,701 | 0.4959 | 0.4662 | 0.2472 | 0.6876 | 0.0296 | n/a |
| F1 | P1 | 18,701 | 0.4196 | 0.4662 | 0.2879 | 2.3002 | 0.2556 | 0.2598 |
| F1 | P1S | 18,701 | 0.4359 | 0.4662 | 0.2550 | 0.9235 | 0.1884 | 0.2073 |
| F1 | P2 | 18,701 | 0.5100 | 0.4662 | 0.2502 | 0.7457 | 0.1412 | 0.1896 |
| F1 | P3 | 18,701 | 0.4593 | 0.4662 | 0.2172 | 0.6258 | 0.0197 | 0.0361 |
| F2 | P0 | 17,848 | 0.4952 | 0.4668 | 0.2475 | 0.6882 | 0.0285 | n/a |
| F2 | P1 | 17,848 | 0.4302 | 0.4668 | 0.2779 | 2.1476 | 0.2414 | 0.2501 |
| F2 | P1S | 17,848 | 0.4471 | 0.4668 | 0.2500 | 0.8883 | 0.1809 | 0.2047 |
| F2 | P2 | 17,848 | 0.5108 | 0.4668 | 0.2446 | 0.7273 | 0.1315 | 0.1869 |
| F2 | P3 | 17,848 | 0.4687 | 0.4668 | 0.2143 | 0.6187 | 0.0283 | 0.0400 |

Per-stat Brier (F1 / F2):

| Stat | Fold | M1 | M1s | M2 | M3 | M0 |
|---|---|---:|---:|---:|---:|---:|
| points | F1 | 0.2989 | 0.2758 | 0.2492 | 0.2210 | 0.2492 |
| points | F2 | 0.2877 | 0.2685 | 0.2417 | 0.2159 | 0.2496 |
| rebounds | F1 | 0.2731 | 0.2452 | 0.2323 | 0.2143 | 0.2462 |
| rebounds | F2 | 0.2642 | 0.2390 | 0.2293 | 0.2125 | 0.2469 |
| assists | F1 | 0.2917 | 0.2429 | 0.2705 | 0.2162 | 0.2463 |
| assists | F2 | 0.2821 | 0.2410 | 0.2653 | 0.2145 | 0.2460 |

## 5. NBA bootstrap comparisons (pooled, game-clustered, B=1000)

| Fold | Comparison | Metric | Improvement | 95% CI | p | BH q (fold family) |
|---|---|---|---:|---|---:|---:|
| F1 | M2_vs_M1 | brier | +0.0377 | [+0.0330, +0.0422] | 0.002 | 0.00237 |
| F1 | M2_vs_M1 | log_loss | +1.5545 | [+1.4937, +1.6174] | 0.002 | 0.00237 |
| F1 | M2_vs_M1s | brier | +0.0048 | [+0.0013, +0.0085] | 0.012 | 0.0137 |
| F1 | M2_vs_M1s | log_loss | +0.1779 | [+0.1619, +0.1938] | 0.002 | 0.00237 |
| F1 | M2_vs_M3 | brier | -0.0330 | [-0.0356, -0.0298] | 0.002 | 0.00237 |
| F1 | M2_vs_M3 | log_loss | -0.1199 | [-0.1280, -0.1116] | 0.002 | 0.00237 |
| F1 | M2_vs_M0 | brier | -0.0029 | [-0.0066, +0.0007] | 0.138 | 0.145 |
| F1 | M2_vs_M0 | log_loss | -0.0581 | [-0.0695, -0.0476] | 0.002 | 0.00237 |
| F2 | M2_vs_M1 | brier | +0.0333 | [+0.0291, +0.0379] | 0.002 | 0.00228 |
| F2 | M2_vs_M1 | log_loss | +1.4203 | [+1.3633, +1.4791] | 0.002 | 0.00228 |
| F2 | M2_vs_M1s | brier | +0.0054 | [+0.0018, +0.0089] | 0.002 | 0.00228 |
| F2 | M2_vs_M1s | log_loss | +0.1610 | [+0.1451, +0.1774] | 0.002 | 0.00228 |
| F2 | M2_vs_M3 | brier | -0.0303 | [-0.0329, -0.0276] | 0.002 | 0.00228 |
| F2 | M2_vs_M3 | log_loss | -0.1086 | [-0.1173, -0.1013] | 0.002 | 0.00228 |
| F2 | M2_vs_M0 | brier | +0.0029 | [-0.0008, +0.0061] | 0.11 | 0.115 |
| F2 | M2_vs_M0 | log_loss | -0.0391 | [-0.0503, -0.0283] | 0.002 | 0.00228 |

Positive improvement = M2 better (lower loss). M2 beats linear-pace M1 and shrunk linear-pace M1s in both folds; M3 (empirical logistic) beats M2 in both folds.

## 6. NHL team-level remaining-goals OOS metrics

| Fold/R | Model | n | Mean p | Event rate | Brier | Log-loss | ECE |
|---|---|---:|---:|---:|---:|---:|---:|
| F1_R20 | P1 | 1,287 | 0.1545 | 0.2137 | 0.1182 | 0.4250 | 0.0635 |
| F1_R20 | P1S | 1,287 | 0.1655 | 0.2137 | 0.1159 | 0.3835 | 0.0505 |
| F1_R20 | P2 | 1,287 | 0.2063 | 0.2137 | 0.1137 | 0.3617 | 0.0209 |
| F1_R20 | P3 | 1,287 | 0.1980 | 0.2137 | 0.1152 | 0.3663 | 0.0185 |
| F2_R20 | P1 | 1,296 | 0.1551 | 0.2076 | 0.1214 | 0.4401 | 0.0667 |
| F2_R20 | P1S | 1,296 | 0.1663 | 0.2076 | 0.1190 | 0.3972 | 0.0567 |
| F2_R20 | P2 | 1,296 | 0.2077 | 0.2076 | 0.1156 | 0.3685 | 0.0305 |
| F2_R20 | P3 | 1,296 | 0.2014 | 0.2076 | 0.1163 | 0.3709 | 0.0352 |
| F1_R40 | P1 | 1,312 | 0.0294 | 0.2287 | 0.2128 | 0.8538 | 0.1992 |
| F1_R40 | P1S | 1,312 | 0.1098 | 0.2287 | 0.1828 | 0.5611 | 0.1189 |
| F1_R40 | P2 | 1,312 | 0.2310 | 0.2287 | 0.1668 | 0.5036 | 0.0167 |
| F1_R40 | P3 | 1,312 | 0.2230 | 0.2287 | 0.1669 | 0.5028 | 0.0184 |
| F2_R40 | P1 | 1,312 | 0.0260 | 0.2172 | 0.2030 | 0.7939 | 0.1912 |
| F2_R40 | P1S | 1,312 | 0.1045 | 0.2172 | 0.1742 | 0.5328 | 0.1130 |
| F2_R40 | P2 | 1,312 | 0.2220 | 0.2172 | 0.1585 | 0.4809 | 0.0096 |
| F2_R40 | P3 | 1,312 | 0.2137 | 0.2172 | 0.1583 | 0.4780 | 0.0111 |

NHL bootstrap comparisons (R=20 primary, game-clustered, B=1000):

| Fold | Comparison | Metric | Improvement | 95% CI | p | BH q (fold family) |
|---|---|---|---:|---|---:|---:|
| F1 | M2_vs_M1 | brier | +0.0045 | [+0.0016, +0.0078] | 0.00799 | 0.024 |
| F1 | M2_vs_M1 | log_loss | +0.0632 | [+0.0320, +0.0987] | 0.002 | 0.012 |
| F1 | M2_vs_M1s | brier | +0.0023 | [+0.0002, +0.0045] | 0.04 | 0.0685 |
| F1 | M2_vs_M1s | log_loss | +0.0218 | [+0.0055, +0.0400] | 0.012 | 0.024 |
| F1 | M2_vs_M3 | brier | +0.0015 | [-0.0003, +0.0035] | 0.13 | 0.134 |
| F1 | M2_vs_M3 | log_loss | +0.0046 | [-0.0003, +0.0096] | 0.0759 | 0.101 |
| F2 | M2_vs_M1 | brier | +0.0058 | [+0.0025, +0.0091] | 0.002 | 0.004 |
| F2 | M2_vs_M1 | log_loss | +0.0716 | [+0.0451, +0.1017] | 0.002 | 0.004 |
| F2 | M2_vs_M1s | brier | +0.0034 | [+0.0009, +0.0059] | 0.00599 | 0.0103 |
| F2 | M2_vs_M1s | log_loss | +0.0287 | [+0.0141, +0.0440] | 0.002 | 0.004 |
| F2 | M2_vs_M3 | brier | +0.0007 | [-0.0000, +0.0014] | 0.0579 | 0.0619 |
| F2 | M2_vs_M3 | log_loss | +0.0023 | [+0.0003, +0.0044] | 0.032 | 0.0426 |

## 7. Counterfactual cash-out / live-NO threshold evaluation

Signal: enter NO when model NO prob (1 - p_over) >= theta. Cost includes Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` and live-spread stress; synthetic market proxy = shrunk linear-pace Poisson (haircut 0.95). All rows are counterfactual, not executable edge.

| Fold | Model | Theta | Stress | n | Event rate | Mean cost | ROI | 95% CI (game) | p | BH q |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| F1 | M2 | 0.80 | 0.02 | 3604 | 0.2786 | 0.9858 | -0.2682 | [-0.2836, -0.2533] | 0.002 | 0.002 |
| F1 | M2 | 0.80 | 0.04 | 3604 | 0.2786 | 1.0058 | -0.2827 | [-0.2977, -0.2685] | 0.002 | 0.002 |
| F1 | M1 | 0.80 | 0.02 | 9129 | 0.3142 | 0.9377 | -0.2686 | [-0.2779, -0.2594] | 0.002 | 0.002 |
| F1 | M1 | 0.80 | 0.04 | 9129 | 0.3142 | 0.9577 | -0.2839 | [-0.2935, -0.2736] | 0.002 | 0.002 |
| F2 | M2 | 0.80 | 0.02 | 3390 | 0.2664 | 0.9855 | -0.2556 | [-0.2705, -0.2398] | 0.002 | 0.002 |
| F2 | M2 | 0.80 | 0.04 | 3390 | 0.2664 | 1.0055 | -0.2704 | [-0.2859, -0.2552] | 0.002 | 0.002 |
| F2 | M1 | 0.80 | 0.02 | 8447 | 0.3013 | 0.9380 | -0.2551 | [-0.2660, -0.2435] | 0.002 | 0.002 |
| F2 | M1 | 0.80 | 0.04 | 8447 | 0.3013 | 0.9580 | -0.2707 | [-0.2813, -0.2597] | 0.002 | 0.002 |

Threshold ROIs are strongly negative; with no real live-ask panel there is no executable cash-out/live-NO edge.

## 8. Statistical rigor & verdict

- Clustered bootstrap B=1000 on both `gid` (game) and `date_et` (date); seed 293293.
- Benjamini-Hochberg + Holm applied within fold-family and across all tests. NBA tests: 128 (BH<=0.05: 118); NHL tests: 48 (BH<=0.05: 33).
- **EDGE:** False — no real executable live ask/quote panel; counterfactual ROI negative.
- **DEPLOYABLE FIX:** literal sub-gate (hazard vs linear-pace constant Poisson, BH q<=0.05, CI>0 in F1 & F2) = True; overall verdict = **NO EDGE** because the same-state empirical logistic baseline M3 dominates the NBA Poisson hazard OOS.
- **NO EDGE condition:** linear-pace does not match hazard (hazard wins); empirical logistic M3 beats hazard in NBA (triggered: True).

## 9. Artifacts

- `fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.py`
- `fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.json`
- `fbq293_survival_hazard_remaining_time_live_prop_pricing_equations.md`
- No intermediate raw prediction dumps retained. No SQLite opened, no bets/APIs/secrets, no git commit or push.
