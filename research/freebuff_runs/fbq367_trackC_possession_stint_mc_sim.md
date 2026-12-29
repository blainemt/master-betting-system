# FBQ-367: Possession- & Stint-Level Game-Script Monte Carlo Simulator (NBA & NHL)

- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- **Generated:** 2026-12-23T13:13:54-0800
- **Simulator settings:** N=2000 trajectories/game; NBA 12x4-min stints; NHL 6x10-min stints + empty-net/OT; vectorized NumPy; folds F1/F2 expanding chronological; Nov 28-29 excluded; B=1000 game/date cluster bootstrap; BH/Holm over 54 tests.

## 1. Data & coverage audit

- NBA panel: `fs_nba_base.parquet` rows=73146, gids=1284, seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}; Nov 28-29 excluded.
- NHL panel: `fs_nhl_dataset.parquet` rows=161297, gids=4481, seasons={'2025-26': 47231, '2024-25': 47225, '2023-24': 47221, '2026-27': 19620}; `fs_nhl_contracts_features.parquet` rows=14198.
- 2026-27 box coverage: NBA `data/raw/nba_box/` games=228 dates=['2026-11-18', '2026-12-22']; NHL 2026-27 dataset rows=19620, max date=2026-12-15.
- Coverage note: NBA F1/F2 pregame team anchor uses rating-derived spread_proxy_home + pace_game (no historical closing team spread/total field in local derived tables); NHL uses closing close_p_ml and close_tot. NHL F1/F2 contracts cover points & SOG only (no goals prop market rows locally); goals simulated and evaluated on Dec-2026 Kalshi panel where KXNHLGOAL legs exist.

## 2. Structural parameters (fitted on each fold's training seasons only)

- **NBA F1** train=['2023-24']: total=a+b*pace -355.19+5.797*pace (sd 18.24); margin=a+b*spread 0.13+0.679*spread (sd 14.28); beta_ot=[-1.228, -0.226]; pull_k=0.030; bench_k=0.053; dispersion={'pts': (6.0, 0.982), 'reb': (30.0, 1.002), 'ast': (15.0, 0.995), 'tpm': (20.0, 0.986)}.
- **NBA F2** train=['2023-24', '2024-25']: total=a+b*pace -385.61+6.095*pace (sd 17.82); margin=a+b*spread -0.22+0.679*spread (sd 13.92); beta_ot=[-1.179, -0.236]; pull_k=0.030; bench_k=0.036; dispersion={'pts': (6.0, 0.989), 'reb': (30.0, 1.005), 'ast': (20.0, 0.996), 'tpm': (20.0, 1.002)}.
- **NHL F1** train=['2023-24']: total=a+b*close_tot 4.58+0.259*close_tot; goal diff=c0+c1*sqrt(mu)*z(p_home) 0.01+0.954*(sd 2.55); dispersion={'goals': (4.0, 0.995), 'assists': (6.0, 1.051), 'sog': (10.0, 0.945)}.
- **NHL F2** train=['2023-24', '2024-25']: total=a+b*close_tot 4.43+0.273*close_tot; goal diff=c0+c1*sqrt(mu)*z(p_home) 0.06+0.916*(sd 2.53); dispersion={'goals': (5.0, 0.993), 'assists': (6.0, 1.046), 'sog': (10.0, 0.936)}.

## 3. Out-of-sample marginal props vs closing market B1

| Sport | Fold | n contracts | Brier model | Brier B1 | LL model | LL B1 | dBrier | dBrier gid CI95 | dBrier date CI95 | dLL | dLL gid CI95 | dLL date CI95 |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|
| NBA | F1 | 333151 | 0.13832 | 0.12957 | 0.41993 | 0.39689 | +0.00875 | [+0.00770, +0.00991] | [+0.00752, +0.01010] | +0.02305 | [+0.01968, +0.02642] | [+0.01890, +0.02802] |
| NBA | F2 | 315344 | 0.14019 | 0.13068 | 0.42550 | 0.40002 | +0.00951 | [+0.00842, +0.01065] | [+0.00838, +0.01061] | +0.02548 | [+0.02227, +0.02917] | [+0.02225, +0.02908] |
| NHL | F1 | 6016 | 0.25655 | 0.24421 | 0.70974 | 0.68137 | +0.01234 | [+0.00618, +0.01808] | [+0.00630, +0.01823] | +0.02837 | [+0.01711, +0.04096] | [+0.01528, +0.04118] |
| NHL | F2 | 6124 | 0.24774 | 0.24106 | 0.68985 | 0.67494 | +0.00668 | [+0.00171, +0.01139] | [+0.00189, +0.01152] | +0.01491 | [+0.00397, +0.02640] | [+0.00426, +0.02648] |

### Per-stat marginal OOS (dBrier vs B1)

| Sport | Fold | stat | n | Brier model | Brier B1 | dBrier | dLL |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | F1 | pts | 102686 | 0.20610 | 0.18981 | +0.01629 | +0.04490 |
| NBA | F1 | reb | 88582 | 0.12373 | 0.11641 | +0.00732 | +0.01813 |
| NBA | F1 | ast | 76831 | 0.10556 | 0.10107 | +0.00449 | +0.00861 |
| NBA | F1 | tpm | 65052 | 0.08988 | 0.08603 | +0.00384 | +0.01229 |
| NBA | F2 | pts | 99248 | 0.20715 | 0.18888 | +0.01827 | +0.04924 |
| NBA | F2 | reb | 85036 | 0.12280 | 0.11707 | +0.00573 | +0.01396 |
| NBA | F2 | ast | 70334 | 0.11010 | 0.10233 | +0.00777 | +0.02081 |
| NBA | F2 | tpm | 60726 | 0.08996 | 0.08745 | +0.00250 | +0.00821 |
| NHL | F1 | sog | 3022 | 0.25468 | 0.24621 | +0.00848 | +0.01929 |
| NHL | F1 | points | 2994 | 0.25844 | 0.24220 | +0.01624 | +0.03754 |
| NHL | F2 | points | 3104 | 0.24228 | 0.23931 | +0.00297 | +0.00781 |
| NHL | F2 | sog | 3020 | 0.25334 | 0.24285 | +0.01049 | +0.02219 |

## 4. Joint same-game SGP survival calibration vs independence baseline

| Sport | Fold | Joint type | n pairs | Brier model | Brier indep | LL model | LL indep | dBrier | dBrier gid CI95 | dLL | dLL gid CI95 |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| NBA | F1 | teammate_pairs | 13038 | 0.18037 | 0.17444 | 0.55839 | 0.53179 | +0.00593 | [+0.00277, +0.00966] | +0.02661 | [+0.01206, +0.04160] |
| NBA | F1 | spread_x_prop | 12863 | 0.19428 | 0.19289 | 0.58380 | 0.57403 | +0.00139 | [-0.00106, +0.00403] | +0.00977 | [+0.00203, +0.01815] |
| NBA | F2 | teammate_pairs | 12816 | 0.17914 | 0.17091 | 0.55725 | 0.52436 | +0.00823 | [+0.00452, +0.01177] | +0.03290 | [+0.01920, +0.04639] |
| NBA | F2 | spread_x_prop | 12618 | 0.19953 | 0.19447 | 0.59802 | 0.57736 | +0.00506 | [+0.00220, +0.00763] | +0.02066 | [+0.01123, +0.03063] |
| NHL | F1 | teammate_pairs | 4877 | 0.20063 | 0.19239 | 0.59150 | 0.57096 | +0.00825 | [-0.00000, +0.01581] | +0.02054 | [+0.00197, +0.03990] |
| NHL | F1 | team_x_prop | 1429 | 0.22486 | 0.21461 | 0.65851 | 0.62469 | +0.01025 | [+0.00652, +0.01433] | +0.03382 | [+0.02413, +0.04397] |
| NHL | F2 | teammate_pairs | 5405 | 0.18538 | 0.16750 | 0.55828 | 0.51593 | +0.01788 | [+0.01012, +0.02543] | +0.04235 | [+0.02336, +0.06112] |
| NHL | F2 | team_x_prop | 1460 | 0.20679 | 0.20068 | 0.61189 | 0.59121 | +0.00611 | [+0.00270, +0.00962] | +0.02068 | [+0.01076, +0.03062] |

## 5. Zero-refit Dec-2026 real Kalshi ceil-fee ask check

- **nba**: n=768, liquid (spread<=0.05, non-live, non-DNP) legs, model-selected trades=174; model-side Brier=0.12079192675781249, ask Brier=0.10666328124999998; all-liquid ROI=-0.02549919636263595; selected ROI gid=-0.011456628477905085 CI=[-0.08934263729805768, 0.048704124041885344] (clusters=21), date=-0.011456628477905085 CI=[-0.18158567774936063, 0.023649841157783236] (clusters=4).
- **nhl**: n=158, liquid (spread<=0.05, non-live, non-DNP) legs, model-selected trades=33; model-side Brier=0.08749377056962025, ask Brier=0.07070063291139242; all-liquid ROI=0.011781011781011765; selected ROI gid=0.03817816476892161 CI=[-0.05630701478452344, 0.11358574610244987] (clusters=5), date=0.03817816476892161 CI=[0.025097207493814055, 0.2738853503184713] (clusters=2).
- **combined**: n=926, liquid (spread<=0.05, non-live, non-DNP) legs, model-selected trades=207; model-side Brier=0.11511038390928727, ask Brier=0.10052710583153347; all-liquid ROI=-0.019055946149884432; selected ROI gid=-0.00334045233010241 CI=[-0.07692234214470363, 0.048794322605110296] (clusters=26), date=-0.00334045233010241 CI=[-0.14772727272727276, 0.028029877118303705] (clusters=4).

## 6. Multiplicity (BH / Holm)

- Tests=54, BH q<=0.05: 0, Holm<=0.05: 0, min BH q=0.053946053946053944.

| test | estimate | p | q_BH | p_Holm |
|---|---:|---:|---:|---:|
| NBA|F1|marginal|dBrier_gid | 0.00875409682254645 | 1.0 | 1.0 | 1.0 |
| NBA|F1|marginal|dBrier_date | 0.00875409682254645 | 1.0 | 1.0 | 1.0 |
| NBA|F2|marginal|dBrier_gid | 0.009511945916720018 | 1.0 | 1.0 | 1.0 |
| NBA|F2|marginal|dBrier_date | 0.009511945916720018 | 1.0 | 1.0 | 1.0 |
| NHL|F1|marginal|dLogLoss_gid | 0.028373717240855544 | 1.0 | 1.0 | 1.0 |
| NHL|F1|marginal|dLogLoss_date | 0.028373717240855544 | 1.0 | 1.0 | 1.0 |
| NHL|F2|marginal|dLogLoss_gid | 0.01490518463010609 | 0.997002997002997 | 1.0 | 1.0 |
| NHL|F2|marginal|dLogLoss_date | 0.01490518463010609 | 0.998001998001998 | 1.0 | 1.0 |
| NBA|F3_dec2026_primary|roi_gid | -0.011456628477905085 | 0.6243756243756243 | 1.0 | 1.0 |
| NBA|F3_dec2026_primary|roi_date | -0.011456628477905085 | 0.6213786213786214 | 1.0 | 1.0 |
| NHL|F3_dec2026_primary|roi_gid | 0.03817816476892161 | 0.1998001998001998 | 1.0 | 1.0 |
| NHL|F3_dec2026_primary|roi_date | 0.03817816476892161 | 0.000999000999000999 | 0.053946053946053944 | 0.053946053946053944 |
| NBA+NHL|F3_dec2026_primary|roi_gid | -0.00334045233010241 | 0.5264735264735265 | 1.0 | 1.0 |
| NBA+NHL|F3_dec2026_primary|roi_date | -0.00334045233010241 | 0.5564435564435565 | 1.0 | 1.0 |

## 7. Gate decision

- beats_B1 NBA F1=False, NBA F2=False, NHL F1=False, NHL F2=False, positive Dec-2026 F3 ROI=False.
- Verdict: **NO EDGE**.

## 8. Mechanism & honest limitations

- The simulator implements genuine endogenous game-script feedback: team margin/total stint paths drive Q4 blowout bench-pull and TOI reduction; NBA foul accumulation removes players; player per-minute NB2 counts scale with simulated team score/pace; NHL goals/shots scale with simulated team totals and empty-net/OT stints; joint probabilities come from the same simulated trajectories, not product-of-marginals.
- Limitations: no historical closing team spread/total columns exist in the local NBA derived table, so NBA F1/F2 anchors use the pregame rating-derived `spread_proxy_home` and `pace_game` (documented above); NBA F3 uses box-derived causal team rating/pace proxies. NHL F1/F2 contracts only contain points and SOG markets locally; goals are simulated and tested on the Dec-2026 Kalshi legs where KXNHLGOAL exists. Direct player-level off-court substitution schedules are approximated by role-based stint patterns because no local per-possession lineup/on-off stints table exists in the read-only derived inputs.
- No SQLite database was opened; no bets, live APIs, credentials, or git push.
