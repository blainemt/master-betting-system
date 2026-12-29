# FBQ-598: NBA Same-Game Correlated Script Copula vs H29 RFQ

Generated: 2026-12-26T01:20:51.482036Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Scripts and hypotheses
- `S1_TT`: Team-Total Alt-OVER (favorite team, +4.5 above implied closing team total) + Primary-Scorer PTS YES (favorite team top main-line scorer).
- `S1_GT`: Game-Total Alt-OVER proxy (+4.0 above total; F3 uses nearest Kalshi ladder rung to main+4) + Primary-Scorer PTS YES.
- `S2_3L`: Favorite-ML + Under + Big-REB (favorite team frontcourt rebounder main line); plus pairwise sub-cells `S2_ML_UND`, `S2_ML_REB`, `S2_UND_REB`.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real Kalshi asks (17 ET slate dates, 109 games quoted, 104 box-matched).
- Models: `CLA_B1`, `GUM_B1`, `T_B1` (Clayton/Gumbel/Student-t copulas anchored to baseline marginals), `RES_INDEP` (marginal residual logistic product), `RES_T` / `CRE_T` (residual + copula with base / creative `t2735u` feature sets).

## Coverage and guardrail audit
- Historical games: 1283 ({'2023-24': 420, '2024-25': 435, '2025-26': 428}); star legs=2564, big-reb legs=2555; 1,297 base gids before Nov 28-29/spread-zero exclusions.
- Real-vig audit: consensus_main YES main rows=73943; fair==ask rate=0.0; translated_main_fair rows audited=631421 (fair==ask=1.0), used=0; base unmatched=0; max |fair-nv_over|=2.9801331180578927e-08.
- F3 global: quote rows=2995618, results settled yes/no=30437, Dec ET dates=20, valid ticker-sides=57450, full gate=True.
- F3 NBA local: entries=18590 over 17 ET dates; box-matched games=104 over 16 ET dates; props settled=7297, main=2710, unmatched=1, DNP=0.
- F3 legs: {'favorite_ml': 104, 'under': 104, 'game_total_alt_over': 104, 'primary_scorer_pts_yes': 104, 'big_reb_yes': 103}; KXNBATEAMTOTAL quote rows=0 (present=False); descriptive S1_TT rows=104.
- ET slate dates converted from UTC via America/New_York; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; RFQ cut 1.0854 per extra leg; B=2000 gid/ET-date clustered bootstrap; BH/Holm across all formal tests.

## Regime thresholds (train-fold median closing total)
- F1: threshold=228.0; train=['2023-24']; test=2024-25
- F2: threshold=227.0; train=['2023-24', '2024-25']; test=2025-26
- F3: threshold=228.5; train=['2023-24', '2024-25', '2025-26']; test=2026-27

## OOS F1/F2 joint calibration vs B1_market_close (real-vig props + closing-line-implied game legs)
| fold | script | cell | n | hit | mean_mkt | lift | d_brier T_B1 | d_brier RES_T | d_brier CRE_T |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | S1_TT | ALL | 435 | 0.1379 | 0.1464 | -0.0085 | 0.0017 | 0.0043 | 0.0046 |
| F1 | S1_TT | SHOOTOUT | 178 | 0.1124 | 0.1530 | -0.0407 | 0.0001 | -0.0003 | 0.0000 |
| F1 | S1_TT | SLOW_GRIND | 257 | 0.1556 | 0.1418 | 0.0138 | 0.0016 | 0.0083 | 0.0086 |
| F1 | S1_GT | ALL | 435 | 0.1908 | 0.1898 | 0.0010 | 0.0024 | 0.0055 | 0.0057 |
| F1 | S1_GT | SHOOTOUT | 178 | 0.1629 | 0.1897 | -0.0267 | 0.0052 | 0.0004 | 0.0005 |
| F1 | S1_GT | SLOW_GRIND | 257 | 0.2101 | 0.1898 | 0.0203 | 0.0005 | 0.0091 | 0.0103 |
| F1 | S2_3L | ALL | 432 | 0.2014 | 0.1831 | 0.0182 | -0.0002 | -0.0006 | -0.0002 |
| F1 | S2_3L | SHOOTOUT | 177 | 0.2486 | 0.1835 | 0.0650 | -0.0021 | -0.0058 | -0.0043 |
| F1 | S2_3L | SLOW_GRIND | 255 | 0.1686 | 0.1829 | -0.0142 | 0.0017 | 0.0034 | 0.0031 |
| F1 | S2_ML_UND | ALL | 435 | 0.3586 | 0.3710 | -0.0124 | 0.0000 | 0.0013 | 0.0028 |
| F1 | S2_ML_UND | SHOOTOUT | 178 | 0.4045 | 0.3704 | 0.0341 | 0.0006 | -0.0019 | 0.0009 |
| F1 | S2_ML_UND | SLOW_GRIND | 257 | 0.3268 | 0.3714 | -0.0445 | 0.0001 | 0.0040 | 0.0048 |
| F1 | S2_ML_REB | ALL | 432 | 0.3866 | 0.3663 | 0.0203 | -0.0000 | 0.0064 | 0.0063 |
| F1 | S2_ML_REB | SHOOTOUT | 177 | 0.4181 | 0.3671 | 0.0510 | -0.0002 | 0.0058 | 0.0044 |
| F1 | S2_ML_REB | SLOW_GRIND | 255 | 0.3647 | 0.3657 | -0.0010 | 0.0000 | 0.0068 | 0.0082 |
| F1 | S2_UND_REB | ALL | 432 | 0.2662 | 0.2470 | 0.0193 | 0.0001 | 0.0014 | 0.0029 |
| F1 | S2_UND_REB | SHOOTOUT | 177 | 0.3220 | 0.2479 | 0.0741 | -0.0043 | -0.0072 | -0.0035 |
| F1 | S2_UND_REB | SLOW_GRIND | 255 | 0.2275 | 0.2463 | -0.0188 | 0.0031 | 0.0068 | 0.0069 |
| F2 | S1_TT | ALL | 428 | 0.1939 | 0.1488 | 0.0451 | -0.0010 | -0.0007 | -0.0003 |
| F2 | S1_TT | SHOOTOUT | 287 | 0.2021 | 0.1505 | 0.0516 | -0.0002 | 0.0015 | 0.0020 |
| F2 | S1_TT | SLOW_GRIND | 141 | 0.1773 | 0.1454 | 0.0319 | -0.0010 | -0.0011 | -0.0009 |
| F2 | S1_GT | ALL | 428 | 0.2173 | 0.1887 | 0.0286 | -0.0007 | -0.0003 | -0.0000 |
| F2 | S1_GT | SHOOTOUT | 287 | 0.2195 | 0.1888 | 0.0307 | -0.0009 | -0.0016 | -0.0011 |
| F2 | S1_GT | SLOW_GRIND | 141 | 0.2128 | 0.1885 | 0.0242 | 0.0001 | 0.0028 | 0.0025 |
| F2 | S2_3L | ALL | 426 | 0.1995 | 0.1791 | 0.0204 | -0.0002 | 0.0004 | 0.0005 |
| F2 | S2_3L | SHOOTOUT | 285 | 0.2000 | 0.1769 | 0.0231 | -0.0005 | 0.0001 | 0.0005 |
| F2 | S2_3L | SLOW_GRIND | 141 | 0.1986 | 0.1834 | 0.0152 | -0.0001 | 0.0011 | 0.0006 |
| F2 | S2_ML_UND | ALL | 428 | 0.3364 | 0.3626 | -0.0261 | -0.0004 | 0.0014 | 0.0029 |
| F2 | S2_ML_UND | SHOOTOUT | 287 | 0.3240 | 0.3572 | -0.0332 | 0.0001 | -0.0004 | 0.0015 |
| F2 | S2_ML_UND | SLOW_GRIND | 141 | 0.3617 | 0.3735 | -0.0118 | -0.0003 | 0.0051 | 0.0056 |
| F2 | S2_ML_REB | ALL | 426 | 0.3638 | 0.3582 | 0.0057 | 0.0004 | 0.0055 | 0.0061 |
| F2 | S2_ML_REB | SHOOTOUT | 285 | 0.3719 | 0.3539 | 0.0181 | -0.0001 | 0.0064 | 0.0069 |
| F2 | S2_ML_REB | SLOW_GRIND | 141 | 0.3475 | 0.3669 | -0.0193 | 0.0022 | 0.0045 | 0.0052 |
| F2 | S2_UND_REB | ALL | 426 | 0.2653 | 0.2471 | 0.0181 | -0.0002 | -0.0009 | -0.0012 |
| F2 | S2_UND_REB | SHOOTOUT | 285 | 0.2702 | 0.2479 | 0.0223 | -0.0002 | -0.0018 | -0.0021 |
| F2 | S2_UND_REB | SLOW_GRIND | 141 | 0.2553 | 0.2456 | 0.0098 | -0.0001 | 0.0023 | 0.0017 |

## F3 Dec-2026 real Kalshi asks: calibration, RFQ tax, and ROI
| script | cell | n | dates | hit | mean_mkt | lift | mean_combo_ask | ask/mid | winner | RFQ_ALL ROI | RFQ_ALL CI_date | RFQ_ALL p_le0 | RFQ_ALL q_bh | MODEL_EDGE n | MODEL_EDGE ROI | MODEL_EDGE p_le0 | MODEL_EDGE q_bh |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|
| S1_GT | ALL | 104 | 16 | 0.2115 | 0.1657 | 0.0458 | 0.1867 | 1.1264 | GUM_B1 | 0.0560 | [-0.1912, 0.3589] | 0.3978 | 1.0000 | 65 | 0.2689 | 0.2189 | 1.0000 |
| S1_GT | SHOOTOUT | 27 | 11 | 0.1481 | 0.1659 | -0.0178 | 0.1868 | 1.1256 | GUM_B1 | -0.2637 | [-0.8173, 0.3637] | 0.8136 | 1.0000 | 13 | -0.2997 | 0.7416 | 1.0000 |
| S1_GT | SLOW_GRIND | 77 | 16 | 0.2338 | 0.1657 | 0.0681 | 0.1866 | 1.1266 | GUM_B1 | 0.1687 | [-0.1486, 0.5661] | 0.2264 | 1.0000 | 55 | 0.3852 | 0.1509 | 1.0000 |
| S2_3L | ALL | 103 | 16 | 0.1456 | 0.1167 | 0.0289 | 0.1431 | 1.2259 | GUM_B1 | -0.0624 | [-0.5164, 0.4379] | 0.6157 | 1.0000 | 0 | - | - | - |
| S2_3L | SHOOTOUT | 27 | 11 | 0.1481 | 0.1200 | 0.0282 | 0.1470 | 1.2252 | GUM_B1 | -0.0738 | [-1.0000, 0.8060] | 0.6012 | 1.0000 | 0 | - | - | - |
| S2_3L | SLOW_GRIND | 76 | 16 | 0.1447 | 0.1156 | 0.0292 | 0.1417 | 1.2261 | GUM_B1 | -0.0582 | [-0.5308, 0.4556] | 0.6257 | 1.0000 | 0 | - | - | - |
| S2_ML_UND | ALL | 104 | 16 | 0.2692 | 0.3271 | -0.0579 | 0.3622 | 1.1072 | GUM_B1 | -0.2956 | [-0.4926, -0.1073] | 0.9965 | 1.0000 | 0 | - | - | - |
| S2_ML_UND | SHOOTOUT | 27 | 11 | 0.3333 | 0.3271 | 0.0062 | 0.3624 | 1.1077 | GUM_B1 | -0.1282 | [-0.5615, 0.2375] | 0.7661 | 1.0000 | 0 | - | - | - |
| S2_ML_UND | SLOW_GRIND | 77 | 16 | 0.2468 | 0.3271 | -0.0804 | 0.3621 | 1.1070 | GUM_B1 | -0.3543 | [-0.6206, -0.0792] | 0.9955 | 1.0000 | 0 | - | - | - |
| S2_ML_REB | ALL | 103 | 16 | 0.2330 | 0.2345 | -0.0015 | 0.2618 | 1.1163 | GUM_B1 | -0.1682 | [-0.4423, 0.2199] | 0.8711 | 1.0000 | 1 | - | - | - |
| S2_ML_REB | SHOOTOUT | 27 | 11 | 0.2593 | 0.2418 | 0.0175 | 0.2697 | 1.1153 | GUM_B1 | -0.0945 | [-0.6219, 0.4345] | 0.6547 | 1.0000 | 0 | - | - | - |
| S2_ML_REB | SLOW_GRIND | 76 | 16 | 0.2237 | 0.2319 | -0.0082 | 0.2590 | 1.1166 | GUM_B1 | -0.1951 | [-0.4804, 0.2060] | 0.8806 | 1.0000 | 8 | - | - | - |
| S2_UND_REB | ALL | 103 | 16 | 0.1942 | 0.1786 | 0.0156 | 0.2001 | 1.1204 | GUM_B1 | -0.0954 | [-0.3649, 0.1888] | 0.7651 | 1.0000 | 0 | - | - | - |
| S2_UND_REB | SHOOTOUT | 27 | 11 | 0.1481 | 0.1848 | -0.0367 | 0.2069 | 1.1195 | GUM_B1 | -0.3284 | [-1.0000, 0.3480] | 0.8636 | 1.0000 | 2 | - | - | - |
| S2_UND_REB | SLOW_GRIND | 76 | 16 | 0.2105 | 0.1764 | 0.0341 | 0.1977 | 1.1207 | GUM_B1 | -0.0095 | [-0.3364, 0.2960] | 0.5492 | 1.0000 | 0 | - | - | - |

## F3 Team-Total Alt-OVER descriptive (no KXNBATEAMTOTAL quotes; no ROI claim)
- KXNBATEAMTOTAL quotes absent; outcome-only descriptive joint rates (no Kalshi mid/ask, no ROI claim)
- ALL: n=104, games=104, dates=16, joint hit=0.1250, TT alt hit=0.2981, star pts hit=0.4231
- SHOOTOUT: n=27, games=27, dates=11, joint hit=0.0370, TT alt hit=0.3333, star pts hit=0.2963
- SLOW_GRIND: n=77, games=77, dates=16, joint hit=0.1558, TT alt hit=0.2857, star pts hit=0.4675

## Creative t2735u feature test and marginal residual models
- Creative features: pace_x_total, shootout_x_spread, rest_x_spread, blowout_x_total, b2b_x_total, rest_adv_x_total, line_ratio, prior_min_x_line; tested WF via `CRE_T` vs `RES_T` in every formal cell above.
- F2 leg residual fit sizes: team_total_alt_over:n=855, game_total_alt_over:n=855, favorite_ml:n=855, under:n=848, primary_scorer_pts_yes:n=855, big_reb_yes:n=852
- F2 primary_scorer_pts_yes top |creative coef|: b2b_x_total=1.684, b2b=-1.682, pace_x_total=-1.235
- F2 big_reb_yes top |creative coef|: abs_spread=-1.335, rest_adv_x_total=1.216, line=0.889
- F2 team_total_alt_over top |creative coef|: rest_adv_x_total=0.735, pace_x_total=0.468, rest_adv=-0.389
- F2 game_total_alt_over top |creative coef|: pace_x_total=0.210, b2b_x_total=0.189, opp_b2b=-0.153
- F3 leg residual fit sizes: team_total_alt_over:n=1283, game_total_alt_over:n=1283, favorite_ml:n=1283, under:n=1276, primary_scorer_pts_yes:n=1283, big_reb_yes:n=1278
- F3 primary_scorer_pts_yes top |creative coef|: pace_x_total=-1.930, total_line=1.012, b2b_x_total=0.906
- F3 big_reb_yes top |creative coef|: line=1.017, b2b_x_total=0.990, b2b=-0.971
- F3 team_total_alt_over top |creative coef|: rest_adv_x_total=0.854, rest_adv=-0.531, pace_x_total=0.413
- F3 game_total_alt_over top |creative coef|: abs_spread=-0.690, shootout_x_spread=0.475, blowout_x_total=0.475

## Gates, multiplicity, verification
- Formal tests=729; BH q<=0.05=0; Holm q<=0.05=0.
- Winner by pooled F1/F2 ALL-cell log-loss: `GUM_B1` (scores: CLA_B1=0.5547, GUM_B1=0.5547, T_B1=0.5549, RES_INDEP=0.5610, RES_T=0.5598, CRE_T=0.5611).
- Single-baseline feasible passes: hist B1=0, F3 Kalshi mid=0, F3 ROI (15+ dates)=0, F3 ROI (any dates)=0.
- Baseline availability: {'F1_F2_Kalshi_mid': False, 'F3_B1_market_close': False, 'F3_KXNBATEAMTOTAL_real_asks': False, 'strict_dual_baseline_gate_possible': False, 'note': 'Strict EDGE/DEPLOYABLE_FIX requires BOTH B1_market_close and Kalshi mid OOS on F1/F2 and F3; historical Kalshi mid (starts Dec-2026) and F3 B1_market_close/team-total asks are not available locally. Single-baseline feasible passes are reported separately.'}
- Strict gate: **NO EDGE**; EDGE=False, DEPLOYABLE_FIX=False because strict dual-baseline (BOTH B1_market_close and Kalshi mid on F1/F2/F3) is not estimable locally (historical Kalshi mid absent; F3 B1/team-total closes absent).
- Frozen evaluator primary panel=S2_3L: rows=103, metrics={'n': 103, 'hit_rate': 0.14563106796116504, 'brier': 0.11602190429850799, 'log_loss': 0.3850695533009034, 'brier_model': 0.11602190429850799, 'brier_market': 0.11536080950936267, 'brier_skill_vs_market': -0.005730670510695868, 'roi_post_fee': -0.06240818410450612, 'p_value_roi_post_fee_le0': 0.6116941529235382}, error=None; blind_recompute=REPRO_OK_NO_EDGE.
- Maker diagnostic: cache_rows=9989, filtered NBA rows=5536, dates=9, maker_claim_allowed=False; shadow_sim.parquet dates < 15 and props-only: diagnostic only; 0 maker ROI/EDGE claim.

## Artifacts and hard limits
- Script `fbq598_corr_nba_team_total_star_pts_copula_vs_rfq`, report `fbq598_corr_nba_team_total_star_pts_copula_vs_rfq.md`, metrics `fbq598_corr_nba_team_total_star_pts_copula_vs_rfq.json`, 5-line append to `MASTER_FINDINGS.md`.
- Research only; zero live wiring/bets/API/secrets/SQLite writes/git push; temp prediction dumps deleted after frozen evaluator; no existing tracked report overwritten.

