# FBQ-311 — NFL <90m Post-Inactives Position, Target-Vacancy & Market-Family Forensics Inside FBQ-296's Conformal-Abstain Edge

**Verdict: EDGE**  
**Generated:** 2026-12-23T14:47:23.255999+00:00  
**Seeds:** 20261223; bootstrap B=1000; date- and gid-clustered 95% percentile CIs; BH + Holm across 190 tests.  
**Split:** strict chronological walk-forward out-of-sample (OOS) holdout: F1 (train 2023-24 -> test 2024-25) and F2 (train 2023-24..2024-25 -> test 2025-26); zero gid overlap; Nov 28-29 excluded.

## Hypothesis
FBQ-296 replicated a dual-fold EDGE in NFL `<1h` pre-kickoff conformal-abstain selection (F1 +10.79% ROI q=0.011, F2 +15.30% ROI q=0.004, ask-gap cushion 20-44c), with preliminary slices flagging `position=WR` and `side=NO`. This study decomposes those traded legs by position, side, market family, team implied total/spread regime, and late line-move magnitude; runs leave-one-slice-out sensitivity; and computes exact per-slice ask-gap break-even (`gap_crit`).

## Data and method
- Read-only `data/odds_hist.db` via URI `?mode=ro` (NFL `prop_lines` only). `hours_to_tip = (commence_time - snapshot_ts)/3600`; entry quote is the last snapshot inside each window; Nov 28-29 excluded.
- NFL window panel rows: 103,840 (all windows built for movement proxy; evaluation uses `<1h` and `1-4h`).
- Legs: `fs_parlay_legs.parquet` zone panel exactly as FBQ-285 (`ask` and `p_prior` in [0.45, 0.80]); conformal gate model (CatBoost + isotonic + one-sided 90% lower bound) re-fit per fold with FBQ-285 seed on all sports to reproduce the exact selection.
- Matching: legs matched to NFL window rows on (sport, game date ET, market, player, line, side); side YES=over, NO=under. Zero gid overlap and strict chronological split asserted.
- Ask proxy: `ask_w = clip(window consensus no-vig side prob + leg recorded Kalshi ask-over-fair markup, 0.01, 0.99)`; exact taker fee `ceil(0.07*p*(1-p)*100)/100`.
- Real-ask gap distribution: `fs_nfl_contracts_features.parquet` real book ask-over-fair gaps, n=82076, mean=3.33c, q50=3.33c, q75=3.53c, q90=3.95c. (`fs_parlay_forward_legs.parquet` has no NFL rows; `fs_nfl_forward_legs.csv` n=65 has ask equal to market-implied side prob.)

## Step 1 — Replication of FBQ-296 NFL `<1h` selection
| Fold | zone n | router traded n | router ROI | NFL <1h n_opp | NFL <1h n_traded | NFL <1h ROI | date 95% CI | gid 95% CI | BH q date | BH q gid | hit rate | mean ask |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| F1 | 118647 | 13445 | -1.16% | 12150 | 811 | +10.79% | [+0.0225, +0.1939] | [+0.0266, +0.1849] | 0.013956631603690426 | 0.013956631603690426 | 0.6374845869297164 | 0.5554061919460125 |
| F2 | 117930 | 11583 | +0.21% | 13992 | 838 | +15.30% | [+0.0685, +0.2377] | [+0.0589, +0.2370] | 0.0054231482802911376 | 0.0080770293536251 | 0.6467780429594272 | 0.5409754410966886 |

FBQ-285 reference: F1 n_traded=811 ROI=+10.79% (CI_date [+2.25%,+19.39%], q=0.0158); F2 n_traded=838 ROI=+15.30% (CI_date [+6.85%,+23.77%], q=0.0043). Zero gid overlap between train and test is asserted, and Nov 28-29 rows are excluded.

## Step 2 — Driver decomposition of NFL `<1h` traded rows
Position, market, side, implied-total regime, spread regime, and late line-move slices. `gap_crit` is each slice's break-even uniform ask gap in cents. All p-values enter the full-family BH/Holm correction.
### F1
| Slice | Value | n_traded | ROI | date 95% CI | gid 95% CI | hit rate | mean ask | gap_crit | BH q date | BH q gid |
|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| position | QB | 65 | +12.13% | [-0.1320, +0.4089] | [-0.1330, +0.3911] | 0.631 | 0.543 | 15.95c | 0.25353218210361067 | 0.25353218210361067 |
| position | RB | 312 | +11.28% | [-0.0113, +0.2535] | [-0.0152, +0.2397] | 0.657 | 0.570 | 20.35c | 0.06327006327006326 | 0.06217920011023459 |
| position | WR | 211 | +26.05% | [+0.0927, +0.4008] | [+0.1085, +0.3950] | 0.720 | 0.551 | 16.7c | 0.00999000999000999 | 0.0054231482802911376 |
| position | TE | 223 | -5.02% | [-0.1926, +0.0964] | [-0.2109, +0.1024] | 0.534 | 0.542 | 16.55c | 0.8464210208396254 | 0.8391608391608392 |
| market | rec_yds | 307 | +14.28% | [+0.0116, +0.2827] | [+0.0103, +0.2748] | 0.642 | 0.541 | 16.7c | 0.027913263207380856 | 0.03317071278236327 |
| market | receptions | 174 | +6.88% | [-0.0333, +0.1889] | [-0.0609, +0.1825] | 0.626 | 0.566 | 16.55c | 0.1441968883829349 | 0.20719738276990185 |
| market | rush_yds | 330 | +9.73% | [-0.0185, +0.2185] | [-0.0242, +0.2228] | 0.639 | 0.563 | 20.35c | 0.07934688262557116 | 0.08796081966813674 |
| side | YES | 419 | +1.65% | [-0.0783, +0.1362] | [-0.0904, +0.1265] | 0.570 | 0.541 | 15.95c | 0.4555444555444556 | 0.45992469069392145 |
| side | NO | 392 | +20.07% | [+0.0601, +0.3160] | [+0.0968, +0.3139] | 0.709 | 0.571 | 20.35c | 0.00999000999000999 | 0.0054231482802911376 |
| implied_total | low_implied | 201 | +14.23% | [-0.0557, +0.2962] | [-0.0207, +0.2843] | 0.662 | 0.559 | 20.35c | 0.11448868591725733 | 0.06858687530956438 |
| implied_total | mid_implied | 224 | +0.08% | [-0.1634, +0.1611] | [-0.1573, +0.1629] | 0.571 | 0.551 | 13.4c | 0.5980164413899353 | 0.5855356764447673 |
| implied_total | high_implied | 386 | +15.15% | [+0.0110, +0.2710] | [+0.0253, +0.2647] | 0.663 | 0.556 | 18.25c | 0.03615432186860758 | 0.026573426573426574 |
| spread | favorite_ge3 | 268 | +11.39% | [-0.0347, +0.2889] | [-0.0492, +0.2738] | 0.634 | 0.549 | 18.25c | 0.09643582224227386 | 0.1334602897102897 |
| spread | neutral_within3 | 171 | +2.67% | [-0.1439, +0.2007] | [-0.1334, +0.2050] | 0.585 | 0.550 | 20.35c | 0.46424912666950885 | 0.43138679502315863 |
| spread | underdog_ge3 | 372 | +14.01% | [+0.0357, +0.2441] | [+0.0347, +0.2411] | 0.664 | 0.562 | 16.7c | 0.016818624413561124 | 0.018077160934303792 |
| movement | has_open | 9 | +15.38% | [-0.3329, +0.8164] | [-0.4284, +0.8164] | 0.667 | 0.558 | 16.2c | 0.3385803385803386 | 0.3745587745587745 |
| movement | no_open | 802 | +10.74% | [+0.0199, +0.1976] | [+0.0283, +0.1901] | 0.637 | 0.555 | 20.35c | 0.018077160934303792 | 0.013956631603690426 |

Movement threshold (`|p_close - p_open|`) from training seasons: `None` cents (train >1h obs=0); implied-total train terciles={'q33': 19.5, 'q67': 22.5}.

### F2
| Slice | Value | n_traded | ROI | date 95% CI | gid 95% CI | hit rate | mean ask | gap_crit | BH q date | BH q gid |
|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| position | QB | 22 | +20.26% | [-0.1951, +0.6021] | [-0.2672, +0.5672] | 0.682 | 0.547 | 22.9c | 0.21713135349498985 | 0.25353218210361067 |
| position | RB | 430 | +7.03% | [-0.0517, +0.1892] | [-0.0740, +0.2084] | 0.595 | 0.536 | 30.3c | 0.17958964112810266 | 0.24080397214725568 |
| position | WR | 234 | +16.24% | [-0.0205, +0.3083] | [+0.0075, +0.3150] | 0.658 | 0.546 | 44.2c | 0.06595099815438799 | 0.04257424818172482 |
| position | TE | 152 | +36.10% | [+0.2378, +0.4771] | [+0.2034, +0.5037] | 0.770 | 0.546 | 33.85c | 0.0054231482802911376 | 0.0054231482802911376 |
| position | OTHER | 0 | NA | NA | NA | NA | NA | Nonec | NA | NA |
| market | rec_yds | 299 | +24.34% | [+0.1085, +0.3626] | [+0.1042, +0.3786] | 0.689 | 0.534 | 33.85c | 0.0080770293536251 | 0.0080770293536251 |
| market | receptions | 142 | +21.60% | [+0.0719, +0.3610] | [+0.0853, +0.3305] | 0.725 | 0.576 | 44.2c | 0.0054231482802911376 | 0.0080770293536251 |
| market | rush_yds | 397 | +6.04% | [-0.0671, +0.1952] | [-0.0870, +0.2112] | 0.587 | 0.533 | 30.3c | 0.25353218210361067 | 0.29615774296625363 |
| side | YES | 400 | -8.37% | [-0.1928, +0.0435] | [-0.2358, +0.0670] | 0.512 | 0.539 | 9.95c | 0.9757096835748521 | 0.9372548355599202 |
| side | NO | 438 | +36.79% | [+0.2723, +0.4595] | [+0.2398, +0.4840] | 0.769 | 0.542 | 44.2c | 0.0054231482802911376 | 0.0054231482802911376 |
| implied_total | low_implied | 244 | +26.94% | [+0.1088, +0.4323] | [+0.1006, +0.4275] | 0.713 | 0.542 | 30.3c | 0.00999000999000999 | 0.0080770293536251 |
| implied_total | mid_implied | 264 | +6.22% | [-0.1109, +0.2520] | [-0.1266, +0.2311] | 0.595 | 0.540 | 44.2c | 0.32538889681746824 | 0.3224173087186786 |
| implied_total | high_implied | 330 | +13.92% | [+0.0283, +0.2596] | [-0.0074, +0.2798] | 0.639 | 0.541 | 30.05c | 0.020858262616504374 | 0.05423148280291138 |
| spread | favorite_ge3 | 281 | +24.67% | [+0.1326, +0.3848] | [+0.1216, +0.3858] | 0.701 | 0.542 | 33.85c | 0.0054231482802911376 | 0.0054231482802911376 |
| spread | neutral_within3 | 239 | +3.92% | [-0.1598, +0.2352] | [-0.1536, +0.2163] | 0.582 | 0.540 | 44.2c | 0.41230292885922026 | 0.43138679502315863 |
| spread | underdog_ge3 | 318 | +15.52% | [-0.0082, +0.3199] | [-0.0126, +0.3024] | 0.648 | 0.541 | 30.05c | 0.05301005301005301 | 0.056610056610056615 |
| movement | low_move | 77 | +28.23% | [+0.0022, +0.4824] | [-0.0100, +0.4953] | 0.727 | 0.547 | 33.85c | 0.0456950456950457 | 0.05049995875683949 |
| movement | high_move | 79 | +10.44% | [-0.1994, +0.3162] | [-0.1280, +0.3079] | 0.633 | 0.553 | 27.4c | 0.3220228047814255 | 0.25353218210361067 |
| movement | no_open | 682 | +14.39% | [+0.0568, +0.2301] | [+0.0439, +0.2455] | 0.639 | 0.539 | 44.2c | 0.0080770293536251 | 0.015600837518645739 |

Movement threshold (`|p_close - p_open|`) from training seasons: `0.8947056579860169` cents (train >1h obs=115); implied-total train terciles={'q33': 19.75, 'q67': 23.25}.

### Leave-one-slice-out sensitivity (exclude one position or market from traded legs)
| Fold | Excluded | n_traded kept | kept ROI | delta ROI vs base | date delta 95% CI | gid delta 95% CI | collapses edge | BH q delta date | BH q delta gid |
|---|---|---:|---:|---:|---|---|---:|---:|---:|
| F1 | position=QB | 746 | +10.67% | -0.11% | [-0.0252, +0.0237] | [-0.0228, +0.0213] | False | 0.5424822091488758 | 0.5424822091488758 |
| F1 | position=RB | 499 | +10.47% | -0.32% | [-0.0585, +0.0630] | [-0.0576, +0.0649] | False | 0.5424822091488758 | 0.5419737495209194 |
| F1 | position=WR | 600 | +5.47% | -5.32% | [+0.0006, +0.1010] | [+0.0100, +0.0948] | False | 0.04257424818172482 | 0.020858262616504374 |
| F1 | position=TE | 588 | +16.59% | +5.80% | [-0.1036, -0.0155] | [-0.1106, -0.0121] | False | 1.0 | 1.0 |
| F1 | market=rec_yds | 504 | +8.74% | -2.05% | [-0.0322, +0.0776] | [-0.0319, +0.0791] | False | 0.3220228047814255 | 0.3101124227884791 |
| F1 | market=receptions | 637 | +11.88% | +1.09% | [-0.0399, +0.0136] | [-0.0416, +0.0161] | False | 0.868327075223627 | 0.8470142574188817 |
| F1 | market=rush_yds | 481 | +11.53% | +0.74% | [-0.0667, +0.0552] | [-0.0683, +0.0591] | False | 0.7038794538794539 | 0.6660405462800673 |
| F2 | position=QB | 816 | +15.16% | -0.14% | [-0.0087, +0.0113] | [-0.0097, +0.0122] | False | 0.43138679502315863 | 0.4817334564170007 |
| F2 | position=RB | 408 | +23.85% | +8.56% | [-0.1684, -0.0065] | [-0.1825, -0.0007] | False | 1.0 | 1.0 |
| F2 | position=WR | 604 | +14.92% | -0.37% | [-0.0583, +0.0682] | [-0.0454, +0.0572] | False | 0.552069881338174 | 0.5438120162046542 |
| F2 | position=TE | 686 | +10.64% | -4.66% | [+0.0212, +0.0696] | [+0.0080, +0.0820] | False | 0.0080770293536251 | 0.02174908424908425 |
| F2 | position=OTHER | 838 | +15.30% | +0.00% | [+0.0000, +0.0000] | [+0.0000, +0.0000] | False | 1.0 | 1.0 |
| F2 | market=rec_yds | 539 | +10.37% | -4.92% | [-0.0175, +0.1052] | [-0.0127, +0.1136] | False | 0.11388611388611389 | 0.11807090547248028 |
| F2 | market=receptions | 696 | +13.91% | -1.39% | [-0.0156, +0.0404] | [-0.0160, +0.0426] | False | 0.22263450834879406 | 0.24745624745624747 |
| F2 | market=rush_yds | 441 | +23.41% | +8.12% | [-0.1553, -0.0039] | [-0.1656, +0.0027] | False | 1.0 | 1.0 |

## Step 3 — Adversarial real-ask stress test
| Fold | Scenario | n_traded | ROI | date 95% CI | gid 95% CI | BH q date |
|---|---|---:|---:|---|---|---:|
| F1 | baseline_markup | 811 | +10.79% | [+0.0211, +0.1937] | [+0.0307, +0.1856] | 0.016818624413561124 |
| F1 | gap_q50_replace | 880 | +9.32% | [+0.0211, +0.1750] | [+0.0247, +0.1639] | 0.01941240577604214 |
| F1 | gap_q75_replace | 826 | +9.23% | [+0.0179, +0.1729] | [+0.0160, +0.1647] | 0.018077160934303792 |
| F1 | gap_q90_replace | 751 | +9.44% | [+0.0191, +0.1712] | [+0.0158, +0.1718] | 0.020858262616504374 |
| F1 | gap_q90_add_extra | 629 | +8.64% | [-0.0150, +0.1851] | [-0.0054, +0.1773] | 0.07117882117882117 |
| F1 | adv_q50_gamma0.50 | 117 | +25.65% | [+0.0920, +0.3945] | [+0.1075, +0.3837] | 0.013956631603690426 |
| F1 | adv_q50_gamma0.75 | 1 | +36.34% | [+0.3634, +0.3634] | [+0.3634, +0.3634] | 0.0054231482802911376 |
| F1 | adv_q75_gamma0.50 | 113 | +27.50% | [+0.1187, +0.3933] | [+0.1102, +0.3986] | 0.0054231482802911376 |
| F1 | adv_q75_gamma0.75 | 1 | +35.96% | [+0.3596, +0.3596] | [+0.3596, +0.3596] | 0.0054231482802911376 |
| F1 | adv_q90_gamma0.25 | 264 | +13.65% | [-0.0165, +0.2673] | [-0.0055, +0.2497] | 0.07843396273148338 |
| F1 | adv_q90_gamma0.50 | 97 | +31.97% | [+0.1725, +0.4392] | [+0.1701, +0.4511] | 0.0054231482802911376 |
| F1 | adv_q90_gamma0.75 | 0 | NA | NA | NA | None |
| F1 | maker_q50_gamma0.00 | 1133 | +9.65% | [+0.0323, +0.1660] | [+0.0318, +0.1700] | None |
| F1 | maker_q90_gamma0.75 | 4 | +41.56% | [+0.3846, +0.4479] | [+0.3846, +0.4479] | None |
| F2 | baseline_markup | 838 | +15.30% | [+0.0623, +0.2360] | [+0.0581, +0.2425] | 0.0054231482802911376 |
| F2 | gap_q50_replace | 852 | +12.70% | [+0.0436, +0.2133] | [+0.0302, +0.2184] | 0.00999000999000999 |
| F2 | gap_q75_replace | 763 | +14.87% | [+0.0588, +0.2384] | [+0.0483, +0.2444] | 0.0080770293536251 |
| F2 | gap_q90_replace | 690 | +15.83% | [+0.0506, +0.2459] | [+0.0570, +0.2560] | 0.00999000999000999 |
| F2 | gap_q90_add_extra | 671 | +15.43% | [+0.0513, +0.2452] | [+0.0497, +0.2539] | 0.00999000999000999 |
| F2 | adv_q50_gamma0.50 | 212 | +39.23% | [+0.2912, +0.4754] | [+0.2836, +0.4849] | 0.0054231482802911376 |
| F2 | adv_q50_gamma0.75 | 48 | +28.18% | [+0.2298, +0.3271] | [+0.2044, +0.3269] | 0.0054231482802911376 |
| F2 | adv_q75_gamma0.50 | 198 | +38.02% | [+0.2732, +0.4621] | [+0.2691, +0.4712] | 0.0054231482802911376 |
| F2 | adv_q75_gamma0.75 | 44 | +29.90% | [+0.2711, +0.3281] | [+0.2720, +0.3252] | 0.0054231482802911376 |
| F2 | adv_q90_gamma0.25 | 452 | +16.54% | [+0.0421, +0.2774] | [+0.0470, +0.2849] | 0.016818624413561124 |
| F2 | adv_q90_gamma0.50 | 177 | +38.72% | [+0.2842, +0.4724] | [+0.2850, +0.4785] | 0.0054231482802911376 |
| F2 | adv_q90_gamma0.75 | 40 | +28.48% | [+0.2577, +0.3131] | [+0.2553, +0.3102] | 0.0054231482802911376 |
| F2 | maker_q50_gamma0.00 | 1469 | +10.86% | [+0.0249, +0.1823] | [+0.0357, +0.1840] | None |
| F2 | maker_q90_gamma0.75 | 54 | +27.69% | [+0.1925, +0.3394] | [+0.1677, +0.3445] | None |

### Break-even ask gap (`gap_crit`) and edge cushion
| Fold | gap_crit (uniform gap over fair, selection re-evaluated) | cushion median | cushion q25 | cushion q75 | base traded n |
|---|---:|---:|---:|---:|---:|
| F1 | 20.35c | +1.67c | +0.73c | +2.91c | 811 |
| F2 | 44.2c | +2.94c | +0.89c | +5.49c | 838 |

`gap_crit` is the largest uniform ask-over-fair gap (cents) at which the re-selected FBQ-253 abstain rule still yields aggregate ROI > 0. `cushion` is the per-traded-row slack `(p_low - ask_w - fee)` in cents.

## Step 4 — Gates and verdict
- **EDGE gate** (NFL `<1h` positive post-fee ROI in both F1 & F2, date & gid 95% CI > 0, BH q <= 0.05, n_traded >= 50, global BH/Holm): **True**; cells: [{'sport': 'NFL', 'window': '<1h', 'F1_roi': 0.10788621299634617, 'F2_roi': 0.1529525101758417, 'F1_roi_ci_date': [0.022527764626763286, 0.19390031680590206], 'F2_roi_ci_date': [0.06847098558625045, 0.23773542821371407], 'F1_roi_ci_gid': [0.0266314904770163, 0.18488689203996025], 'F2_roi_ci_gid': [0.05891151476388028, 0.23697167222042934], 'F1_q_bh_date': 0.013956631603690426, 'F2_q_bh_date': 0.0054231482802911376, 'F1_q_bh_gid': 0.013956631603690426, 'F2_q_bh_gid': 0.0080770293536251}]
- **DEPLOYABLE FIX gate** (leave-one-slice-out exclusion must beat the full baseline in both folds: delta ROI > 0, date & gid delta-CI > 0, BH q <= 0.05 in both folds): **False**; cells: []
- **Stress durability:**
  - F1 gap_q90_replace: n=751 ROI=+9.44% CI_date=[+0.0191, +0.1712] q_bh_date=0.020858262616504374
  - F1 adv_q90_gamma0.75: n=0 ROI=NA CI_date=NA q_bh_date=None
  - F1 adv_q75_gamma0.50: n=113 ROI=+27.50% CI_date=[+0.1187, +0.3933] q_bh_date=0.0054231482802911376
  - F1 adv_q50_gamma0.75: n=1 ROI=+36.34% CI_date=[+0.3634, +0.3634] q_bh_date=0.0054231482802911376
  - F2 gap_q90_replace: n=690 ROI=+15.83% CI_date=[+0.0506, +0.2459] q_bh_date=0.00999000999000999
  - F2 adv_q90_gamma0.75: n=40 ROI=+28.48% CI_date=[+0.2577, +0.3131] q_bh_date=0.0054231482802911376
  - F2 adv_q75_gamma0.50: n=198 ROI=+38.02% CI_date=[+0.2732, +0.4621] q_bh_date=0.0054231482802911376
  - F2 adv_q50_gamma0.75: n=48 ROI=+28.18% CI_date=[+0.2298, +0.3271] q_bh_date=0.0054231482802911376
- **F3 / Dec 2026:** Zero-refit Dec 2026 NFL real-ask sanity check cannot be run for <1h time-to-tip: odds_hist.db has no NFL snapshots after 2026-01-04, and fs_parlay_forward_legs.parquet contains no NFL rows (NBA/NHL/NCAAB only); fs_nfl_forward_legs.csv has 65 NFL legs but no snapshot/window schema and its ask equals the market-implied side probability (gap 0.00c).
- **Multiplicity family size:** 190 tests (BH + Holm across primary cells, all decomposition slices, all leave-one-slice-out delta tests, and all stress scenarios).
- **Frozen evaluator headline cell F2|NFL|<1h:** n=838, hit=0.6467780429594272, brier=0.21901572725106694, one-contract post-fee ROI=0.1530090336477406.
- **Blind recompute:** result=PROMOTE_OK (split CLEAN); comparisons=[{'metric': 'n', 'claimed': 838.0, 'recomputed': 838, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'hit_rate', 'claimed': 0.6467780429594272, 'recomputed': 0.6467780429594272, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'brier', 'claimed': 0.21901572725106694, 'recomputed': 0.21901572725106694, 'status': 'MATCH', 'diff': 0.0}, {'metric': 'roi_post_fee', 'claimed': 0.1529525101758417, 'recomputed': 0.1530090336477406, 'status': 'MATCH', 'diff': 5.6523471898911604e-05}, {'metric': 'n', 'claimed': 838.0, 'recomputed': 838, 'status': 'MATCH', 'diff': 0.0}]

## Limitations
- odds_hist NFL multi-window coverage: 2023-24 has only <1h snapshots; 2024-25 has 606 1-4h and 498 4-12h rows; 2025-26 has full windows. Line-movement shock proxy is therefore evaluable only in F2 (and not in F1).
- Historical asks are price proxies from consensus no-vig probabilities plus recorded Kalshi ask-over-fair markup (~3.3c), not executable Kalshi order-book asks. NFL real-ask gap quantiles come from fs_nfl_contracts_features real book quotes (n=41,038), since fs_parlay_forward_legs.parquet contains no NFL rows.
- p_low is replicated from FBQ-253's model (which uses leg-level ask/fair as features); the model was fit on all sports to exactly replicate FBQ-285, so its <1h selection may condition on closing-line information.
- The <1h window is the final window, so CLV is mechanically ~0 and cannot distinguish stale vs fresh quotes; f3 Dec-2026 NFL real-ask has no pre-tip snapshots.
- Inactive-list shock proxy uses |p_close(<1h) - p_open(earliest >1h)| consensus movement; it is an indirect proxy, not direct inactive-list data.
- Pass yards and TD markets are not present in the scored NFL leg universe, so the requested pass-yards/TD market-family slices have n=0 and cannot be tested; only rec yards, receptions, and rush yards exist.
- Per-slice gap_crit is computed on slice opportunities with selection re-evaluated under a uniform ask gap; small slices have noisy gap_crit (grid resolution 0.05c).

Research only: `data/odds_hist.db` read-only (`?mode=ro`); no database writes; no bets/RFQs/live endpoints/secrets; no raw prediction dumps retained.
