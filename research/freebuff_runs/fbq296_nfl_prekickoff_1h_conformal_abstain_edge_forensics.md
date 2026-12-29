# FBQ-296 — NFL Pre-Kickoff (<1h) Conformal Abstain Edge Forensics & Real-Ask Stress Durability

**Verdict: EDGE**  
**Generated:** 2026-12-23T12:23:59.826171+00:00  
**Seeds:** 20261223; bootstrap B=1000; date- and gid-clustered 95% percentile CIs; BH + Holm across 154 tests.

## Hypothesis
FBQ-285's standout cell was NFL `<1h` pre-kickoff under the FBQ-253 conformal abstain rule (`p_low > ask + fee`): F1 n=811 ROI +10.79%, F2 n=838 ROI +15.30%. This study audits whether that edge is driven by structural pre-kickoff events (inactive-list drops 90 min before kickoff, late weather/wind updates) or is an artifact of the ask-proxy markup assumption, and tests durability under empirical and adversarial real ask gaps.

## Data and method
- Read-only `data/odds_hist.db` via URI `?mode=ro` (NFL `prop_lines` only). `hours_to_tip = (commence_time - snapshot_ts)/3600`; entry quote is the last snapshot inside each window; Nov 28-29 excluded.
- NFL window panel rows: 103,840 (all windows built for movement proxy; evaluation uses `<1h` and `1-4h`).
- Legs: `fs_parlay_legs.parquet` zone panel exactly as FBQ-285 (`ask` and `p_prior` in [0.45, 0.80]); conformal gate model (CatBoost + isotonic + one-sided 90% lower bound) re-fit per fold with FBQ-285 seed on all sports to reproduce the exact selection.
- Matching: legs matched to NFL window rows on (sport, game date ET, market, player, line, side); side YES=over, NO=under. Zero gid overlap and strict chronological split asserted.
- Ask proxy: `ask_w = clip(window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup, 0.01, 0.99)`; exact taker fee `ceil(0.07*p*(1-p)*100)/100`.
- Real-ask gap distribution: `fs_nfl_contracts_features.parquet` real book ask-over-fair gaps, n=82076, mean=3.33c, q50=3.33c, q75=3.53c, q90=3.95c. (`fs_parlay_forward_legs.parquet` has no NFL rows; `fs_nfl_forward_legs.csv` n=65 has ask equal to market-implied side prob.)

## Step 1 — Replication of FBQ-285 NFL `<1h` selection
| Fold | zone n | router traded n | router ROI | NFL <1h n_opp | NFL <1h n_traded | NFL <1h ROI | date 95% CI | gid 95% CI | BH q date | BH q gid | hit rate | mean ask |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| F1 | 118647 | 13445 | -1.16% | 12150 | 811 | +10.79% | [+0.0225, +0.1939] | [+0.0266, +0.1849] | 0.011481056257175661 | 0.011481056257175661 | 0.6374845869297164 | 0.5554061919460125 |
| F2 | 117930 | 11583 | +0.21% | 13992 | 838 | +15.30% | [+0.0685, +0.2377] | [+0.0589, +0.2370] | 0.004395604395604396 | 0.006688963210702342 | 0.6467780429594272 | 0.5409754410966886 |

FBQ-285 reference: F1 n_traded=811 ROI=+10.79% (CI_date [+2.25%,+19.39%], q=0.0158); F2 n_traded=838 ROI=+15.30% (CI_date [+6.85%,+23.77%], q=0.0043). Zero gid overlap between train and test is asserted, and Nov 28-29 rows are excluded.

## Step 2 — Driver decomposition of NFL `<1h` traded rows
### F1
| Slice | Value | n_traded | ROI | date 95% CI | gid 95% CI | hit rate | mean ask | BH q date |
|---|---|---:|---:|---|---|---:|---:|---:|
| position | QB | 65 | +12.13% | [-0.1320, +0.4089] | [-0.1330, +0.3911] | 0.631 | 0.543 | 0.21631000578369 |
| position | RB | 312 | +11.28% | [-0.0113, +0.2535] | [-0.0152, +0.2397] | 0.657 | 0.570 | 0.05357142857142857 |
| position | WR | 211 | +26.05% | [+0.0927, +0.4008] | [+0.1085, +0.3950] | 0.720 | 0.551 | 0.008391608391608392 |
| position | TE | 223 | -5.02% | [-0.1926, +0.0964] | [-0.2109, +0.1024] | 0.534 | 0.542 | 0.8082191780821918 |
| market | rec_yds | 307 | +14.28% | [+0.0116, +0.2827] | [+0.0103, +0.2748] | 0.642 | 0.541 | 0.023547880690737835 |
| market | receptions | 174 | +6.88% | [-0.0333, +0.1889] | [-0.0609, +0.1825] | 0.626 | 0.566 | 0.12460267005721551 |
| market | rush_yds | 330 | +9.73% | [-0.0185, +0.2185] | [-0.0242, +0.2228] | 0.639 | 0.563 | 0.06706114398422092 |
| side | YES | 419 | +1.65% | [-0.0783, +0.1362] | [-0.0904, +0.1265] | 0.570 | 0.541 | 0.40589198036006546 |
| side | NO | 392 | +20.07% | [+0.0601, +0.3160] | [+0.0968, +0.3139] | 0.709 | 0.571 | 0.008391608391608392 |
| wind | calm_lt12 | 674 | +7.70% | [-0.0357, +0.1791] | [-0.0121, +0.1726] | 0.619 | 0.554 | 0.12435897435897435 |
| wind | wind_ge12 | 137 | +25.86% | [+0.0927, +0.4125] | [+0.0912, +0.4150] | 0.730 | 0.560 | 0.006688963210702342 |
| week_phase | early_1_6 | 301 | +8.60% | [-0.1363, +0.2878] | [-0.0526, +0.2329] | 0.628 | 0.558 | 0.24045584045584045 |
| week_phase | mid_7_12 | 297 | +13.30% | [+0.0459, +0.2443] | [-0.0064, +0.2664] | 0.650 | 0.554 | 0.010256410256410256 |
| week_phase | late_13_18 | 213 | +10.41% | [+0.0094, +0.2050] | [-0.0217, +0.2434] | 0.634 | 0.554 | 0.02641802641802642 |
| movement | has_gt4h | 9 | +15.38% | [-0.3329, +0.8164] | [-0.4284, +0.8164] | 0.667 | 0.558 | 0.2954292084726867 |
| movement | no_gt4h | 802 | +10.74% | [+0.0176, +0.1939] | [+0.0253, +0.1870] | 0.637 | 0.555 | 0.017482517482517484 |

Line-movement threshold (`|p_<1h - p_>4h|`) from training seasons: `None` cents (train >4h obs=0).

### F2
| Slice | Value | n_traded | ROI | date 95% CI | gid 95% CI | hit rate | mean ask | BH q date |
|---|---|---:|---:|---|---|---:|---:|---:|
| position | QB | 22 | +20.26% | [-0.1951, +0.6021] | [-0.2672, +0.5672] | 0.682 | 0.547 | 0.1814903846153846 |
| position | RB | 430 | +7.03% | [-0.0517, +0.1892] | [-0.0740, +0.2084] | 0.595 | 0.536 | 0.15018315018315018 |
| position | WR | 234 | +16.24% | [-0.0205, +0.3083] | [+0.0075, +0.3150] | 0.658 | 0.546 | 0.055820285908781485 |
| position | TE | 152 | +36.10% | [+0.2378, +0.4771] | [+0.2034, +0.5037] | 0.770 | 0.546 | 0.004395604395604396 |
| market | rec_yds | 299 | +24.34% | [+0.1085, +0.3626] | [+0.1042, +0.3786] | 0.689 | 0.534 | 0.006688963210702342 |
| market | receptions | 142 | +21.60% | [+0.0719, +0.3610] | [+0.0853, +0.3305] | 0.725 | 0.576 | 0.004395604395604396 |
| market | rush_yds | 397 | +6.04% | [-0.0671, +0.1952] | [-0.0870, +0.2112] | 0.587 | 0.533 | 0.21631000578369 |
| side | YES | 400 | -8.37% | [-0.1928, +0.0435] | [-0.2358, +0.0670] | 0.512 | 0.539 | 0.9384615384615385 |
| side | NO | 438 | +36.79% | [+0.2723, +0.4595] | [+0.2398, +0.4840] | 0.769 | 0.542 | 0.004395604395604396 |
| wind | calm_lt12 | 690 | +13.81% | [+0.0497, +0.2321] | [+0.0336, +0.2439] | 0.638 | 0.540 | 0.004395604395604396 |
| wind | wind_ge12 | 148 | +22.19% | [+0.0651, +0.3364] | [+0.0039, +0.4068] | 0.689 | 0.544 | 0.0150093808630394 |
| week_phase | early_1_6 | 292 | +7.55% | [-0.0429, +0.2534] | [-0.0934, +0.2476] | 0.599 | 0.537 | 0.13907692307692307 |
| week_phase | mid_7_12 | 311 | +18.28% | [+0.0663, +0.2853] | [+0.0424, +0.3071] | 0.666 | 0.543 | 0.004395604395604396 |
| week_phase | late_13_18 | 235 | +20.88% | [+0.0073, +0.3460] | [+0.0282, +0.3835] | 0.681 | 0.543 | 0.03286034353995519 |
| movement | low_move | 75 | +16.29% | [-0.1033, +0.3852] | [-0.1113, +0.4035] | 0.667 | 0.553 | 0.13619167717528372 |
| movement | high_move | 81 | +21.87% | [-0.0126, +0.3908] | [+0.0236, +0.3935] | 0.691 | 0.547 | 0.04415954415954416 |

Line-movement threshold (`|p_<1h - p_>4h|`) from training seasons: `0.6088685117157433` cents (train >4h obs=115).

## Step 3 — Adversarial real-ask stress test
| Fold | Scenario | n_traded | ROI | date 95% CI | gid 95% CI | BH q date |
|---|---|---:|---:|---|---|---:|
| F1 | baseline_markup | 811 | +10.79% | [+0.0211, +0.1937] | [+0.0307, +0.1856] | 0.013986013986013986 |
| F1 | gap_q50_replace | 880 | +9.32% | [+0.0211, +0.1750] | [+0.0247, +0.1639] | 0.016100178890876567 |
| F1 | gap_q75_replace | 826 | +9.23% | [+0.0179, +0.1729] | [+0.0160, +0.1647] | 0.0150093808630394 |
| F1 | gap_q90_replace | 751 | +9.44% | [+0.0191, +0.1712] | [+0.0158, +0.1718] | 0.017482517482517484 |
| F1 | gap_q90_add_extra | 629 | +8.64% | [-0.0150, +0.1851] | [-0.0054, +0.1773] | 0.06072874493927125 |
| F1 | adv_q50_gamma0.50 | 117 | +25.65% | [+0.0920, +0.3945] | [+0.1075, +0.3837] | 0.011481056257175661 |
| F1 | adv_q50_gamma0.75 | 1 | +36.34% | [+0.3634, +0.3634] | [+0.3634, +0.3634] | 0.004395604395604396 |
| F1 | adv_q75_gamma0.50 | 113 | +27.50% | [+0.1187, +0.3933] | [+0.1102, +0.3986] | 0.004395604395604396 |
| F1 | adv_q75_gamma0.75 | 1 | +35.96% | [+0.3596, +0.3596] | [+0.3596, +0.3596] | 0.004395604395604396 |
| F1 | adv_q90_gamma0.25 | 264 | +13.65% | [-0.0165, +0.2673] | [-0.0055, +0.2497] | 0.06631299734748011 |
| F1 | adv_q90_gamma0.50 | 97 | +31.97% | [+0.1725, +0.4392] | [+0.1701, +0.4511] | 0.004395604395604396 |
| F1 | adv_q90_gamma0.75 | 0 | NA | NA | NA | None |
| F1 | maker_q50_gamma0.00 | 1133 | +9.65% | [+0.0323, +0.1660] | [+0.0318, +0.1700] | None |
| F1 | maker_q90_gamma0.75 | 4 | +41.56% | [+0.3846, +0.4479] | [+0.3846, +0.4479] | None |
| F2 | baseline_markup | 838 | +15.30% | [+0.0623, +0.2360] | [+0.0581, +0.2425] | 0.004395604395604396 |
| F2 | gap_q50_replace | 852 | +12.70% | [+0.0436, +0.2133] | [+0.0302, +0.2184] | 0.008391608391608392 |
| F2 | gap_q75_replace | 763 | +14.87% | [+0.0588, +0.2384] | [+0.0483, +0.2444] | 0.006688963210702342 |
| F2 | gap_q90_replace | 690 | +15.83% | [+0.0506, +0.2459] | [+0.0570, +0.2560] | 0.008391608391608392 |
| F2 | gap_q90_add_extra | 671 | +15.43% | [+0.0513, +0.2452] | [+0.0497, +0.2539] | 0.008391608391608392 |
| F2 | adv_q50_gamma0.50 | 212 | +39.23% | [+0.2912, +0.4754] | [+0.2836, +0.4849] | 0.004395604395604396 |
| F2 | adv_q50_gamma0.75 | 48 | +28.18% | [+0.2298, +0.3271] | [+0.2044, +0.3269] | 0.004395604395604396 |
| F2 | adv_q75_gamma0.50 | 198 | +38.02% | [+0.2732, +0.4621] | [+0.2691, +0.4712] | 0.004395604395604396 |
| F2 | adv_q75_gamma0.75 | 44 | +29.90% | [+0.2711, +0.3281] | [+0.2720, +0.3252] | 0.004395604395604396 |
| F2 | adv_q90_gamma0.25 | 452 | +16.54% | [+0.0421, +0.2774] | [+0.0470, +0.2849] | 0.013986013986013986 |
| F2 | adv_q90_gamma0.50 | 177 | +38.72% | [+0.2842, +0.4724] | [+0.2850, +0.4785] | 0.004395604395604396 |
| F2 | adv_q90_gamma0.75 | 40 | +28.48% | [+0.2577, +0.3131] | [+0.2553, +0.3102] | 0.004395604395604396 |
| F2 | maker_q50_gamma0.00 | 1469 | +10.86% | [+0.0249, +0.1823] | [+0.0357, +0.1840] | None |
| F2 | maker_q90_gamma0.75 | 54 | +27.69% | [+0.1925, +0.3394] | [+0.1677, +0.3445] | None |

### Break-even ask gap (`gap_crit`) and edge cushion
| Fold | gap_crit (uniform gap over fair, selection re-evaluated) | cushion median | cushion q25 | cushion q75 | base traded n |
|---|---:|---:|---:|---:|---:|
| F1 | 20.35c | +1.67c | +0.73c | +2.91c | 811 |
| F2 | 44.2c | +2.94c | +0.89c | +5.49c | 838 |

`gap_crit` is the largest uniform ask-over-fair gap (cents) at which the re-selected FBQ-253 abstain rule still yields aggregate ROI > 0. `cushion` is the per-traded-row slack `(p_low - ask_w - fee)` in cents.

## Step 4 — Gates and verdict
- **EDGE gate** (NFL `<1h` positive post-fee ROI in both F1 & F2, date & gid 95% CI > 0, BH q <= 0.05, n_traded >= 50, global BH/Holm): **True**; cells: [{'sport': 'NFL', 'window': '<1h', 'F1_roi': 0.10788621299634617, 'F2_roi': 0.1529525101758417, 'F1_roi_ci_date': [0.022527764626763286, 0.19390031680590206], 'F2_roi_ci_date': [0.06847098558625045, 0.23773542821371407], 'F1_roi_ci_gid': [0.0266314904770163, 0.18488689203996025], 'F2_roi_ci_gid': [0.05891151476388028, 0.23697167222042934], 'F1_q_bh_date': 0.011481056257175661, 'F2_q_bh_date': 0.004395604395604396, 'F1_q_bh_gid': 0.011481056257175661, 'F2_q_bh_gid': 0.006688963210702342}]
- **DEPLOYABLE FIX gate** (no new selection rule proposed in this forensic study; stress is a cost scenario): **False**
- **Stress durability:**
  - F1 gap_q90_replace: n=751 ROI=+9.44% CI_date=[+0.0191, +0.1712] q_bh_date=0.017482517482517484
  - F1 adv_q90_gamma0.75: n=0 ROI=NA CI_date=NA q_bh_date=None
  - F1 adv_q75_gamma0.50: n=113 ROI=+27.50% CI_date=[+0.1187, +0.3933] q_bh_date=0.004395604395604396
  - F1 adv_q50_gamma0.75: n=1 ROI=+36.34% CI_date=[+0.3634, +0.3634] q_bh_date=0.004395604395604396
  - F2 gap_q90_replace: n=690 ROI=+15.83% CI_date=[+0.0506, +0.2459] q_bh_date=0.008391608391608392
  - F2 adv_q90_gamma0.75: n=40 ROI=+28.48% CI_date=[+0.2577, +0.3131] q_bh_date=0.004395604395604396
  - F2 adv_q75_gamma0.50: n=198 ROI=+38.02% CI_date=[+0.2732, +0.4621] q_bh_date=0.004395604395604396
  - F2 adv_q50_gamma0.75: n=48 ROI=+28.18% CI_date=[+0.2298, +0.3271] q_bh_date=0.004395604395604396
- **F3 / Dec 2026:** Zero-refit Dec 2026 NFL real-ask sanity check cannot be run for <1h time-to-tip: odds_hist.db has no NFL snapshots after 2026-01-04, and fs_parlay_forward_legs.parquet contains no NFL rows (NBA/NHL/NCAAB only); fs_nfl_forward_legs.csv has 65 NFL legs but no snapshot/window schema and its ask equals the market-implied side probability (gap 0.00c).
- **Multiplicity family size:** 154 tests (BH + Holm across primary cells, all decomposition slices, and all stress scenarios).
- **Frozen evaluator headline cell F2|NFL|<1h:** n=838, hit=0.6467780429594272, brier=0.21901572725106694, one-contract post-fee ROI=0.1530090336477406.
- **Blind recompute:** result=PROMOTE_OK (split CLEAN); comparisons=[{'metric': 'n', 'claimed': 838.0, 'recomputed': 838, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'hit_rate', 'claimed': 0.6467780429594272, 'recomputed': 0.6467780429594272, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'brier', 'claimed': 0.21901572725106694, 'recomputed': 0.21901572725106694, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'roi_post_fee', 'claimed': 0.1529525101758417, 'recomputed': 0.1530090336477406, 'status': 'MATCH', 'diff': 5.6523471898911604e-05}, {'metric': 'n', 'claimed': 838.0, 'recomputed': 838, 'status': 'MATCH', 'diff': 0.0}]

## Limitations
- odds_hist NFL multi-window coverage: 2023-24 has only <1h snapshots; 2024-25 has 606 1-4h and 498 4-12h rows; 2025-26 has full windows. Line-movement shock proxy is therefore evaluable only in F2 (and not in F1).
- Historical asks are price proxies from consensus no-vig probabilities plus recorded Kalshi ask-over-fair markup (~3.3c), not executable Kalshi order-book asks. NFL real-ask gap quantiles come from fs_nfl_contracts_features real book quotes (n=41,038), since fs_parlay_forward_legs.parquet contains no NFL rows.
- p_low is replicated from FBQ-253's model (which uses leg-level ask/fair as features); the model was fit on all sports to exactly replicate FBQ-285, so its <1h selection may condition on closing-line information.
- The <1h window is the final window, so CLV is mechanically ~0 and cannot distinguish stale vs fresh quotes; f3 Dec-2026 NFL real-ask has no pre-tip snapshots.
- Inactive-list shock proxy uses |p_<1h - p_>4h| consensus movement; it is an indirect proxy, not direct inactive-list data.

Research only: `data/odds_hist.db` read-only (`?mode=ro`); no database writes; no bets/RFQs/live endpoints/secrets; no raw prediction dumps retained.
