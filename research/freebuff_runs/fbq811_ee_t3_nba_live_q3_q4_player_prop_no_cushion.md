# FBQ-811: EE all-sport boosters T3 — NBA live Q3/Q4 player-prop NO cushion boosters

**Generated:** 2026-12-27T11:34:53.261197+00:00 | **Verdict:** **INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; available-folds verdict=NO EDGE; live_prop_price_found=False)

Research only. Read-only inputs; zero SQLite writes; zero bets/APIs/live wiring; no maker-ROI claim; no translated_main_fair rows used; exact ceil taker fee applied to reference pregame asks.

## 1. Objective, hypothesis and strongest counterargument first
- **Hypothesis:** Live Q3/Q4 NO legs on player props whose current stat is well below the pregame line hit more often than the live ask when the player has 4+ fouls, is benched in a blowout, or the game pace collapses.
- **Strongest counterargument first (decisive):** **no live player-prop Kalshi prices exist in `research/live_game/`**. Joined ladder batches hold markets ['SPREAD', 'TOTAL'] with series ['KXNBASPREAD', 'KXNBATOTAL', 'KXNFLSPREAD', 'KXNFLTOTAL', 'KXNHLSPREAD', 'KXNHLTOTAL']; forward grids hold ['KXNBAGAME', 'KXNBASPREAD', 'KXNBATOTAL', 'ML', 'SPREAD', 'TOTAL']; prop-series rows sampled = 0; live_state_v1 capture is team-level only (NBA box keys ['fga', 'flagrant', 'fouls', 'fta', 'oreb', 'poss_est', 'tech', 'tov']). Therefore the study can measure only outcome lock-in rates by live state, not live-ask ROI. In addition, the F1/F2 formal 85-98c historical real-vig NO band is nearly empty (F1 n=13, F2 n=2, both <50) and 2023-24/2024-25 have no in-game PBP live states. Every pregame-ask ROI below is a reference diagnostic, not a live-ask ROI claim.

## 2. Data, coverage and guardrails
- **Live price audit (named files only):** capture files=17 (NBA rows=15348); joined_ladder batches=5 rungs=26953 markets=['SPREAD', 'TOTAL']; forward grids=15 series=['KXNBAGAME', 'KXNBASPREAD', 'KXNBATOTAL', 'ML', 'SPREAD', 'TOTAL']; capture/joined markets={'ML': 446, 'SPREAD': 446, 'TOTAL': 446}; prop_series_seen=[]; live_prop_price_found=False.
- **Box panel:** box_all rows=90951 games=4146 seasons={'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 11846} dates=2023-10-24..2026-12-23; 2026-27 raw summaries games=344 dates=2026-10-20..2026-12-25; box27 meta names=12181; all dates converted UTC -> America/New_York (ET slate_date).
- **PBP live-state reconstruction:** slim 2025-26 games parsed=1231, raw 2026-27 games parsed=344; validation vs box: slim players=25846 exact-match rate={'slim_pts': 0.9778, 'slim_tpm': 0.9787, 'slim_reb': 0.9922, 'slim_ast': 0.9966}, raw players=7363 exact-match rate={'raw_ast': 0.9952, 'raw_reb': 0.9921, 'raw_pts': 0.9997}, minutes MAE=0.329 min. Player states are reconstructed from strictly prior plays at Q3 6:00 (sec_rem=1080), Q4 start (720) and Q4 6:00 (360): current stat, fouls, minutes, margin, on-court, pace ratio.
- **Historical real-vig prices (F1/F2, `fs_nba_base` consensus_main):** F1 2024-25 rows=25009 games=435 dates=161 spread<=0.06; max NO ask=0.9848; 85-98c band n=13; ask>=0.70 n=418; ask>=0.65 n=1497. F2 2025-26 rows=23514 games=428 dates=159; max NO ask=0.8571; band n=2; ask>=0.70 n=280; ask>=0.65 n=1313. Nov 28-29 excluded (F1=240, F2=427); translated_main_fair rows used=0.
- **F3 Dec-2026 Kalshi prop panel (`_fbq760_work/f3_raw_cache.parquet`, pregame snapshots only):** raw rows=443645 tickers=24789; last-pregame settled valid tickers=14118 (scalar/void snapshot rows excluded=10631); valid spread<=0.05 NO legs=14118 games=109 ET dates=17; band 0.85-0.98 legs=4891 games=109 dates=17 by market={'tpm': 1405, 'pts': 1274, 'reb': 1206, 'ast': 1006}; player-meta unmatched excluded=0; 15-date gate=True; legs gate=True; settlement-vs-box checked=14118 mismatch=3; results coverage={'results_total': 31540, 'results_dec_rows': 31540, 'results_dec_dates': 24, 'results_scalar': 387, 'results_dec_scalar': 387, 'dec_dates_list': ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25', '2026-12-26']}.
- **Live-state coverage:** F2 2025-26 legs with state=23514 games=428 dates=159; F3 band 85-98 legs with state=3987 games=88 dates=15 (dates=['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-25']).
- **Guardrails:** exact ceil fee ceil(7p(1-p))/100; pregame reference asks only (live ask absent); no maker claim; no paid-feed lookahead (single 2026-12-26 09:25 PT snapshots not used as features); pull thresholds estimated on strictly prior PBP games only (F3 frozen: league=14.00, team thresholds for 30 teams from 3252 prior events; F2 expanding per date, fallback=18.0).

## 3. F1/F2 formal booster band (85-98c) status
| Fold | Test season | Real-vig NO legs spread<=0.06 | 85-98c NO legs | Max NO ask | Status |
|---|---|---:|---:|---:|---|
| F1 | 2024-25 | 25009 | 13 | 0.9848 | INCONCLUSIVE |
| F2 | 2025-26 | 23514 | 2 | 0.8571 | INCONCLUSIVE |

- **Why INCONCLUSIVE:** real-vig main-line NO asks almost never reach the 85-98c booster band (F1/F2 band n=13/2, <50 bets), F1 test 2024-25 has no PBP live states, and the historical F2 live-state model cannot be fitted on PBP training (2023-24/2024-25 have no PBP); only a pre-specified structural adjustment and state-free baseline are evaluated on F2.

## 4. Live Q3/Q4 state lock-in rates (outcome only; live ask absent)
Pregame side ask and fee-adjusted ROI below are **reference diagnostics at the pregame ask**, not live-ask ROI. They are mechanically inflated when conditioning on a favorable Q4 live state (you cannot buy at the pregame ask after tipoff; a live market ask would be near the lock-in probability). They must never be read as tradable ROI. Blowup rate = share of legs where NO loses (final stat over the line).
### 4.1 F3 frozen (Dec-2026 Kalshi pregame NO 85-98c band, Q4 start)
| Fold | Band | CP | Cell | n | Games | Dates | Hit | Pregame ask | Hit-ask | Fee | Ref ROI | Blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F3_frozen | band_85_98 | Q4_start | all_legs | 3987 | 88 | 15 | 0.9052 | 0.9122 | -0.70% | 0.0100 | -1.85% | 0.0948 |
| F3_frozen | band_85_98 | Q4_start | cushion_ge0 | 3836 | 88 | 15 | 0.9408 | 0.9128 | +2.80% | 0.0100 | +1.95% | 0.0592 |
| F3_frozen | band_85_98 | Q4_start | cushion_ge1 | 3630 | 88 | 15 | 0.9573 | 0.9133 | +4.40% | 0.0100 | +3.68% | 0.0427 |
| F3_frozen | band_85_98 | Q4_start | stat_pts | 1038 | 88 | 15 | 0.9008 | 0.9092 | -0.84% | 0.0100 | -2.01% | 0.0992 |
| F3_frozen | band_85_98 | Q4_start | stat_reb | 979 | 88 | 15 | 0.9030 | 0.9123 | -0.93% | 0.0100 | -2.10% | 0.0970 |
| F3_frozen | band_85_98 | Q4_start | stat_ast | 824 | 88 | 15 | 0.9029 | 0.9156 | -1.27% | 0.0100 | -2.46% | 0.0971 |
| F3_frozen | band_85_98 | Q4_start | stat_tpm | 1146 | 88 | 15 | 0.9127 | 0.9124 | +0.03% | 0.0100 | -1.05% | 0.0873 |
| F3_frozen | band_85_98 | Q4_start | cushion_0_1 | 657 | 88 | 15 | 0.7960 | 0.9046 | -10.85% | 0.0100 | -12.96% | 0.2040 |
| F3_frozen | band_85_98 | Q4_start | cushion_2_4 | 1756 | 88 | 15 | 0.9698 | 0.9160 | +5.38% | 0.0100 | +4.73% | 0.0302 |
| F3_frozen | band_85_98 | Q4_start | cushion_5_9 | 823 | 88 | 15 | 0.9648 | 0.9113 | +5.35% | 0.0100 | +4.72% | 0.0352 |
| F3_frozen | band_85_98 | Q4_start | cushion_10p | 600 | 88 | 15 | 0.9817 | 0.9147 | +6.70% | 0.0100 | +6.16% | 0.0183 |
| F3_frozen | band_85_98 | Q4_start | foul_ge4 | 253 | 50 | 13 | 0.9723 | 0.9180 | +5.43% | 0.0100 | +4.77% | 0.0277 |
| F3_frozen | band_85_98 | Q4_start | foul_ge5 | 22 | 5 | 5 | 1.0000 | 0.9305 | +6.95% | 0.0100 | +6.33% | 0.0000 |
| F3_frozen | band_85_98 | Q4_start | blowout | 1550 | 39 | 12 | 0.9477 | 0.9126 | +3.51% | 0.0100 | +2.72% | 0.0523 |
| F3_frozen | band_85_98 | Q4_start | starter_off | 1352 | 88 | 15 | 0.9578 | 0.9107 | +4.71% | 0.0100 | +4.03% | 0.0422 |
| F3_frozen | band_85_98 | Q4_start | locked_any | 2381 | 88 | 15 | 0.9467 | 0.9115 | +3.51% | 0.0100 | +2.73% | 0.0533 |
| F3_frozen | band_85_98 | Q4_start | locked_any_cushion_ge2 | 1979 | 88 | 15 | 0.9712 | 0.9131 | +5.81% | 0.0100 | +5.21% | 0.0288 |
| F3_frozen | band_85_98 | Q4_start | locked_any_cushion_ge_expected | 2190 | 88 | 15 | 0.9735 | 0.9125 | +6.10% | 0.0100 | +5.53% | 0.0265 |

### 4.2 F3 frozen checkpoint comparison (all band legs, cushion>=0)
| Fold | Band | CP | Cell | n | Games | Dates | Hit | Pregame ask | Hit-ask | Fee | Ref ROI | Blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F3_frozen | band_85_98 | Q3_6 | cushion_ge0 | 3900 | 88 | 15 | 0.9254 | 0.9127 | +1.27% | 0.0100 | +0.29% | 0.0746 |
| F3_frozen | band_85_98 | Q4_start | cushion_ge0 | 3836 | 88 | 15 | 0.9408 | 0.9128 | +2.80% | 0.0100 | +1.95% | 0.0592 |
| F3_frozen | band_85_98 | Q4_6 | cushion_ge0 | 3750 | 88 | 15 | 0.9624 | 0.9132 | +4.92% | 0.0100 | +4.24% | 0.0376 |

### 4.3 F2 fixed (2025-26 real-vig available band, Q4 start; pregame ask ~0.54, NOT 85-98c booster band)
**Band: all_avail**
| Fold | Band | CP | Cell | n | Games | Dates | Hit | Pregame ask | Hit-ask | Fee | Ref ROI | Blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F2_fixed | all_avail | Q4_start | all_legs | 23514 | 428 | 159 | 0.5227 | 0.5409 | -1.82% | 0.0200 | -6.80% | 0.4773 |
| F2_fixed | all_avail | Q4_start | cushion_ge0 | 16081 | 428 | 159 | 0.7643 | 0.5468 | +21.75% | 0.0200 | +34.85% | 0.2357 |
| F2_fixed | all_avail | Q4_start | stat_pts | 6286 | 428 | 159 | 0.5108 | 0.5339 | -2.30% | 0.0200 | -7.77% | 0.4892 |
| F2_fixed | all_avail | Q4_start | stat_reb | 6140 | 428 | 159 | 0.5221 | 0.5414 | -1.93% | 0.0200 | -7.00% | 0.4779 |
| F2_fixed | all_avail | Q4_start | stat_ast | 5631 | 428 | 159 | 0.5196 | 0.5392 | -1.96% | 0.0200 | -7.08% | 0.4804 |
| F2_fixed | all_avail | Q4_start | stat_tpm | 5457 | 428 | 159 | 0.5402 | 0.5500 | -0.98% | 0.0200 | -5.22% | 0.4598 |
| F2_fixed | all_avail | Q4_start | cushion_0_1 | 9346 | 428 | 159 | 0.6992 | 0.5485 | +15.07% | 0.0200 | +22.99% | 0.3008 |
| F2_fixed | all_avail | Q4_start | cushion_2_4 | 4395 | 428 | 159 | 0.8416 | 0.5480 | +29.37% | 0.0200 | +48.19% | 0.1584 |
| F2_fixed | all_avail | Q4_start | cushion_5_9 | 1872 | 425 | 159 | 0.8649 | 0.5376 | +32.72% | 0.0200 | +55.09% | 0.1351 |
| F2_fixed | all_avail | Q4_start | foul_ge4 | 1004 | 241 | 133 | 0.7938 | 0.5467 | +24.72% | 0.0200 | +40.09% | 0.2062 |
| F2_fixed | all_avail | Q4_start | blowout | 6296 | 209 | 126 | 0.7838 | 0.5468 | +23.70% | 0.0200 | +38.30% | 0.2162 |
| F2_fixed | all_avail | Q4_start | starter_off | 5866 | 428 | 159 | 0.8058 | 0.5451 | +26.07% | 0.0200 | +42.59% | 0.1942 |
| F2_fixed | all_avail | Q4_start | locked_any | 10152 | 428 | 159 | 0.7787 | 0.5457 | +23.30% | 0.0200 | +37.65% | 0.2213 |
| F2_fixed | all_avail | Q4_start | locked_any_cushion_ge2 | 4325 | 428 | 159 | 0.8680 | 0.5436 | +32.44% | 0.0200 | +54.01% | 0.1320 |

**Band: ask_ge_0_70**
| Fold | Band | CP | Cell | n | Games | Dates | Hit | Pregame ask | Hit-ask | Fee | Ref ROI | Blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F2_fixed | ask_ge_0_70 | Q4_start | all_legs | 280 | 201 | 127 | 0.6929 | 0.7306 | -3.78% | 0.0196 | -7.65% | 0.3071 |
| F2_fixed | ask_ge_0_70 | Q4_start | cushion_ge0 | 220 | 167 | 111 | 0.8818 | 0.7294 | +15.24% | 0.0196 | +17.72% | 0.1182 |
| F2_fixed | ask_ge_0_70 | Q4_start | stat_pts | 11 | 11 | 10 | 0.5455 | 0.7263 | -18.08% | 0.0200 | -26.91% | 0.4545 |
| F2_fixed | ask_ge_0_70 | Q4_start | stat_reb | 7 | 7 | 7 | 0.8571 | 0.7298 | +12.73% | 0.0200 | +14.31% | 0.1429 |
| F2_fixed | ask_ge_0_70 | Q4_start | stat_ast | 34 | 32 | 30 | 0.5588 | 0.7057 | -14.68% | 0.0200 | -22.99% | 0.4412 |
| F2_fixed | ask_ge_0_70 | Q4_start | stat_tpm | 228 | 178 | 119 | 0.7149 | 0.7346 | -1.97% | 0.0196 | -5.20% | 0.2851 |
| F2_fixed | ask_ge_0_70 | Q4_start | cushion_0_1 | 207 | 161 | 110 | 0.8792 | 0.7296 | +14.96% | 0.0196 | +17.35% | 0.1208 |
| F2_fixed | ask_ge_0_70 | Q4_start | cushion_2_4 | 5 | 5 | 5 | 1.0000 | 0.7270 | +27.30% | 0.0200 | +33.86% | 0.0000 |
| F2_fixed | ask_ge_0_70 | Q4_start | cushion_5_9 | 7 | 6 | 6 | 0.8571 | 0.7282 | +12.89% | 0.0200 | +14.56% | 0.1429 |
| F2_fixed | ask_ge_0_70 | Q4_start | foul_ge4 | 11 | 11 | 11 | 1.0000 | 0.7233 | +27.67% | 0.0191 | +34.70% | 0.0000 |
| F2_fixed | ask_ge_0_70 | Q4_start | blowout | 79 | 67 | 61 | 0.8354 | 0.7262 | +10.93% | 0.0197 | +12.00% | 0.1646 |
| F2_fixed | ask_ge_0_70 | Q4_start | starter_off | 56 | 51 | 48 | 0.8750 | 0.7194 | +15.56% | 0.0196 | +18.39% | 0.1250 |
| F2_fixed | ask_ge_0_70 | Q4_start | locked_any | 115 | 98 | 79 | 0.8696 | 0.7249 | +14.47% | 0.0197 | +16.79% | 0.1304 |
| F2_fixed | ask_ge_0_70 | Q4_start | locked_any_cushion_ge2 | 5 | 5 | 5 | 0.8000 | 0.7291 | +7.09% | 0.0200 | +6.80% | 0.2000 |

## 5. Booster accounting: vetoed vs unvetoed and price-matched placebo (F3 band, Q4 start)
Cells are all 85-98c NO cushion legs (cushion>=0) in the market; each veto removes flagged (non-lock) legs. `ROI` columns are pregame-ask reference only; live ask absent -> live ROI INCONCLUSIVE. Placebo ROI is the flagged (veto-removed) group in the same market/price band.
| parent | veto | n unvet | hit unvet | ask unvet | blowup unvet | n kept | hit kept | ask kept | hit-ask kept | ref ROI kept | ROI CI gid | blowup kept | n flagged | blowup flagged | blowup lift p (BH q) | ROI-not-lower p | placebo ref ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|
| F3band_all_cushion_ge0 | v_foul_trouble_4p | 3836 | 0.9408 | 0.9128 | 0.0592 | 253 | 0.9723 | 0.9180 | +5.43% | +4.77% | [+1.97%, +6.81%] | 0.0277 | 3583 | 0.0614 | 0.0070 (0.014) | 0.0190 | +1.75% |
| F3band_all_cushion_ge0 | v_foul_trouble_5p | 3836 | 0.9408 | 0.9128 | 0.0592 | 22 | 1.0000 | 0.9305 | +6.95% | +6.33% | [+5.66%, +7.60%] | 0.0000 | 3814 | 0.0595 | 0.0010 (0.002) | 0.0080 | +1.92% |
| F3band_all_cushion_ge0 | v_blowout_pull | 3836 | 0.9408 | 0.9128 | 0.0592 | 1550 | 0.9477 | 0.9126 | +3.51% | +2.72% | [+1.30%, +4.10%] | 0.0523 | 2286 | 0.0639 | 0.0889 (0.147) | 0.0769 | +1.43% |
| F3band_all_cushion_ge0 | v_starter_offcourt | 3836 | 0.9408 | 0.9128 | 0.0592 | 1352 | 0.9578 | 0.9107 | +4.71% | +4.03% | [+2.78%, +5.20%] | 0.0422 | 2484 | 0.0684 | 0.0010 (0.002) | 0.0010 | +0.82% |
| F3band_all_cushion_ge0 | v_any_lock | 3836 | 0.9408 | 0.9128 | 0.0592 | 2381 | 0.9467 | 0.9115 | +3.51% | +2.73% | [+1.65%, +3.81%] | 0.0533 | 1455 | 0.0687 | 0.0460 (0.083) | 0.0200 | +0.69% |
| F3band_pts | v_foul_trouble_4p | 1009 | 0.9267 | 0.9095 | 0.0733 | 73 | 0.9589 | 0.9170 | +4.19% | +3.44% | [-1.72%, +7.78%] | 0.0411 | 936 | 0.0759 | 0.0849 (0.144) | 0.1239 | +0.57% |
| F3band_pts | v_foul_trouble_5p | 1009 | 0.9267 | 0.9095 | 0.0733 | 6 | 1.0000 | 0.9383 | +6.17% | +5.45% | [+4.60%, +7.07%] | 0.0000 | 1003 | 0.0738 | 0.0010 (0.002) | 0.0060 | +0.75% |
| F3band_pts | v_blowout_pull | 1009 | 0.9267 | 0.9095 | 0.0733 | 415 | 0.9181 | 0.9094 | +0.86% | -0.15% | [-3.21%, +2.97%] | 0.0819 | 594 | 0.0673 | 0.7962 (0.960) | 0.7882 | +1.43% |
| F3band_pts | v_starter_offcourt | 1009 | 0.9267 | 0.9095 | 0.0733 | 333 | 0.9429 | 0.9043 | +3.87% | +3.14% | [+0.31%, +5.62%] | 0.0571 | 676 | 0.0814 | 0.0859 (0.144) | 0.0370 | -0.37% |
| F3band_pts | v_any_lock | 1009 | 0.9267 | 0.9095 | 0.0733 | 623 | 0.9213 | 0.9072 | +1.42% | +0.45% | [-2.00%, +2.94%] | 0.0787 | 386 | 0.0648 | 0.8082 (0.960) | 0.6713 | +1.30% |
| F3band_reb | v_foul_trouble_4p | 947 | 0.9335 | 0.9126 | 0.0665 | 58 | 0.9655 | 0.9121 | +5.34% | +4.71% | [-1.12%, +8.70%] | 0.0345 | 889 | 0.0686 | 0.1079 (0.173) | 0.1199 | +0.95% |
| F3band_reb | v_foul_trouble_5p | 947 | 0.9335 | 0.9126 | 0.0665 | 6 | 1.0000 | 0.9250 | +7.50% | +6.95% | [+5.63%, +7.99%] | 0.0000 | 941 | 0.0670 | 0.0010 (0.002) | 0.0080 | +1.14% |
| F3band_reb | v_blowout_pull | 947 | 0.9335 | 0.9126 | 0.0665 | 390 | 0.9538 | 0.9128 | +4.10% | +3.36% | [+1.48%, +5.24%] | 0.0462 | 557 | 0.0808 | 0.0100 (0.020) | 0.0050 | -0.35% |
| F3band_reb | v_starter_offcourt | 947 | 0.9335 | 0.9126 | 0.0665 | 341 | 0.9531 | 0.9116 | +4.15% | +3.42% | [+1.09%, +5.50%] | 0.0469 | 606 | 0.0776 | 0.0330 (0.061) | 0.0280 | -0.08% |
| F3band_reb | v_any_lock | 947 | 0.9335 | 0.9126 | 0.0665 | 594 | 0.9461 | 0.9115 | +3.46% | +2.67% | [+1.13%, +4.30%] | 0.0539 | 353 | 0.0878 | 0.0280 (0.054) | 0.0220 | -1.33% |
| F3band_ast | v_foul_trouble_4p | 787 | 0.9454 | 0.9168 | 0.0546 | 52 | 1.0000 | 0.9229 | +7.71% | +7.19% | [+6.13%, +8.49%] | 0.0000 | 735 | 0.0585 | 0.0010 (0.002) | 0.0010 | +1.64% |
| F3band_ast | v_foul_trouble_5p | 787 | 0.9454 | 0.9168 | 0.0546 | 4 | 1.0000 | 0.9125 | +8.75% | +8.40% | [+5.26%, +12.04%] | 0.0000 | 783 | 0.0549 | 0.0010 (0.002) | 0.0180 | +1.97% |
| F3band_ast | v_blowout_pull | 787 | 0.9454 | 0.9168 | 0.0546 | 309 | 0.9515 | 0.9150 | +3.65% | +2.87% | [+0.61%, +5.15%] | 0.0485 | 478 | 0.0586 | 0.2158 (0.311) | 0.1948 | +1.45% |
| F3band_ast | v_starter_offcourt | 787 | 0.9454 | 0.9168 | 0.0546 | 295 | 0.9492 | 0.9158 | +3.34% | +2.53% | [-0.45%, +5.12%] | 0.0508 | 492 | 0.0569 | 0.3227 (0.432) | 0.2807 | +1.69% |
| F3band_ast | v_any_lock | 787 | 0.9454 | 0.9168 | 0.0546 | 492 | 0.9512 | 0.9155 | +3.57% | +2.78% | [+0.70%, +4.65%] | 0.0488 | 295 | 0.0644 | 0.1409 (0.215) | 0.0949 | +0.72% |
| F3band_tpm | v_foul_trouble_4p | 1093 | 0.9570 | 0.9132 | 0.0430 | 70 | 0.9714 | 0.9204 | +5.10% | +4.41% | [-1.14%, +7.77%] | 0.0286 | 1023 | 0.0440 | 0.2268 (0.319) | 0.3427 | +3.60% |
| F3band_tpm | v_foul_trouble_5p | 1093 | 0.9570 | 0.9132 | 0.0430 | 6 | 1.0000 | 0.9400 | +6.00% | +5.26% | [+5.26%, +5.26%] | 0.0000 | 1087 | 0.0432 | 0.0011 (0.002) | 0.0470 | +3.65% |
| F3band_tpm | v_blowout_pull | 1093 | 0.9570 | 0.9132 | 0.0430 | 436 | 0.9679 | 0.9138 | +5.41% | +4.77% | [+2.64%, +6.64%] | 0.0321 | 657 | 0.0502 | 0.0909 (0.149) | 0.0909 | +2.91% |
| F3band_tpm | v_starter_offcourt | 1093 | 0.9570 | 0.9132 | 0.0430 | 383 | 0.9817 | 0.9116 | +7.01% | +6.52% | [+4.95%, +7.87%] | 0.0183 | 710 | 0.0563 | 0.0010 (0.002) | 0.0010 | +2.11% |
| F3band_tpm | v_any_lock | 1093 | 0.9570 | 0.9132 | 0.0430 | 672 | 0.9673 | 0.9127 | +5.45% | +4.83% | [+3.14%, +6.31%] | 0.0327 | 421 | 0.0594 | 0.0380 (0.070) | 0.0320 | +1.79% |

## 6. OOS model vs baselines (pregame dual baseline and state-free live baseline)
F2 fixed uses a pre-specified structural live model (no train PBP); F3 frozen uses a logistic model trained on 2025-26 live states (all legs) and tested on Dec-2026; F2 chrono is a secondary within-2025-26 walk-forward. Negative delta means the model has lower loss than the baseline.
| fold | cell | baseline | model | metric | n | model loss | base loss | delta | CI gid | p raw | lower-loss sig (NOT gate) | BH q | Holm p | gate_eligible |
|---|---|---|---|---|---:|---:|---:|---:|---|---:|---|---:|---:|---|
| F3_frozen | band_85_98 | B1_market_close_Kalshi_mid | live_logit_full | brier | 3987 | 0.04610 | 0.08470 | -0.03859 | [-0.0455, -0.0326] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98 | B1_market_close_Kalshi_mid | live_logit_full | logloss | 3987 | 0.19217 | 0.30702 | -0.11485 | [-0.1367, -0.0927] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98 | state_free_baseline | live_logit_full | brier | 3987 | 0.04610 | 0.04234 | 0.00376 | [0.0021, 0.0053] | 0.0010 | False | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98 | state_free_baseline | live_logit_full | logloss | 3987 | 0.19217 | 0.15967 | 0.03250 | [0.0229, 0.0432] | 0.0010 | False | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98 | B1_market_close_Kalshi_mid | state_free_baseline | brier | 3987 | 0.04234 | 0.08470 | -0.04236 | [-0.0487, -0.0365] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98 | B1_market_close_Kalshi_mid | state_free_baseline | logloss | 3987 | 0.15967 | 0.30702 | -0.14735 | [-0.1669, -0.1285] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98 | B1_market_close_Kalshi_mid | structural_live | brier | 3987 | 0.04413 | 0.08470 | -0.04057 | [-0.0466, -0.0350] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98 | B1_market_close_Kalshi_mid | structural_live | logloss | 3987 | 0.20001 | 0.30702 | -0.10700 | [-0.1345, -0.0766] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98_pts | B1_market_close_Kalshi_mid | live_logit_full | brier | 1038 | 0.05334 | 0.08796 | -0.03462 | [-0.0472, -0.0227] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98_pts | B1_market_close_Kalshi_mid | live_logit_full | logloss | 1038 | 0.27146 | 0.31499 | -0.04353 | [-0.1114, 0.0289] | 0.1289 | False | 0.1999 | 1.0000 | False |
| F3_frozen | band_85_98_reb | B1_market_close_Kalshi_mid | live_logit_full | brier | 979 | 0.04609 | 0.08635 | -0.04026 | [-0.0514, -0.0289] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98_reb | B1_market_close_Kalshi_mid | live_logit_full | logloss | 979 | 0.16338 | 0.31239 | -0.14901 | [-0.1837, -0.1127] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98_ast | B1_market_close_Kalshi_mid | live_logit_full | brier | 824 | 0.03890 | 0.08649 | -0.04759 | [-0.0606, -0.0359] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98_ast | B1_market_close_Kalshi_mid | live_logit_full | logloss | 824 | 0.14633 | 0.31198 | -0.16565 | [-0.2031, -0.1298] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98_tpm | B1_market_close_Kalshi_mid | live_logit_full | brier | 1146 | 0.04473 | 0.07903 | -0.03430 | [-0.0465, -0.0221] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | band_85_98_tpm | B1_market_close_Kalshi_mid | live_logit_full | logloss | 1146 | 0.17790 | 0.29164 | -0.11374 | [-0.1502, -0.0796] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | all_spread_le_0.05 | B1_market_close_Kalshi_mid | live_logit_full | brier | 11456 | 0.07065 | 0.13340 | -0.06274 | [-0.0671, -0.0579] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | all_spread_le_0.05 | B1_market_close_Kalshi_mid | live_logit_full | logloss | 11456 | 0.26119 | 0.42801 | -0.16682 | [-0.1806, -0.1502] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F3_frozen | all_spread_le_0.05 | state_free_baseline | live_logit_full | brier | 11456 | 0.07065 | 0.06379 | 0.00687 | [0.0057, 0.0080] | 0.0010 | False | 0.0023 | 0.1209 | False |
| F3_frozen | all_spread_le_0.05 | state_free_baseline | live_logit_full | logloss | 11456 | 0.26119 | 0.21413 | 0.04705 | [0.0410, 0.0537] | 0.0010 | False | 0.0023 | 0.1209 | False |
| F2_fixed | all_avail | B1_market_close | structural_live | brier | 23514 | 0.10960 | 0.24553 | -0.13593 | [-0.1398, -0.1319] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | all_avail | B1_market_close | structural_live | logloss | 23514 | 0.40102 | 0.68413 | -0.28311 | [-0.3006, -0.2640] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | all_avail | state_free_baseline | structural_live | brier | 23514 | 0.10960 | 0.10599 | 0.00361 | [0.0014, 0.0059] | 0.0020 | False | 0.0042 | 0.1319 | False |
| F2_fixed | all_avail | state_free_baseline | structural_live | logloss | 23514 | 0.40102 | 0.33752 | 0.06350 | [0.0502, 0.0767] | 0.0010 | False | 0.0023 | 0.1209 | False |
| F2_fixed | all_avail | B1_market_close | state_free_baseline | brier | 23514 | 0.10599 | 0.24553 | -0.13954 | [-0.1422, -0.1368] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | all_avail | B1_market_close | state_free_baseline | logloss | 23514 | 0.33752 | 0.68413 | -0.34661 | [-0.3560, -0.3371] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | ask_ge_0_70 | B1_market_close | structural_live | brier | 280 | 0.08231 | 0.21372 | -0.13140 | [-0.1572, -0.1036] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | ask_ge_0_70 | B1_market_close | structural_live | logloss | 280 | 0.31774 | 0.61897 | -0.30123 | [-0.4064, -0.1654] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | ask_ge_0_70 | state_free_baseline | structural_live | brier | 280 | 0.08231 | 0.07987 | 0.00244 | [-0.0040, 0.0103] | 0.2438 | False | 0.3390 | 1.0000 | False |
| F2_fixed | ask_ge_0_70 | state_free_baseline | structural_live | logloss | 280 | 0.31774 | 0.29525 | 0.02249 | [-0.0063, 0.0578] | 0.0709 | False | 0.1244 | 1.0000 | False |
| F2_fixed | ask_ge_0_70 | B1_market_close | state_free_baseline | brier | 280 | 0.07987 | 0.21372 | -0.13385 | [-0.1589, -0.1074] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | ask_ge_0_70 | B1_market_close | state_free_baseline | logloss | 280 | 0.29525 | 0.61897 | -0.32372 | [-0.4183, -0.2030] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | ask_ge_0_65 | B1_market_close | structural_live | brier | 1313 | 0.08523 | 0.22412 | -0.13890 | [-0.1497, -0.1271] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | ask_ge_0_65 | B1_market_close | structural_live | logloss | 1313 | 0.29367 | 0.64051 | -0.34684 | [-0.3832, -0.3094] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | ask_ge_0_65 | state_free_baseline | structural_live | brier | 1313 | 0.08523 | 0.08383 | 0.00139 | [-0.0014, 0.0044] | 0.1738 | False | 0.2534 | 1.0000 | False |
| F2_fixed | ask_ge_0_65 | state_free_baseline | structural_live | logloss | 1313 | 0.29367 | 0.27828 | 0.01539 | [0.0022, 0.0292] | 0.0130 | False | 0.0258 | 0.7922 | False |
| F2_fixed | ask_ge_0_65 | B1_market_close | state_free_baseline | brier | 1313 | 0.08383 | 0.22412 | -0.14029 | [-0.1507, -0.1293] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_fixed | ask_ge_0_65 | B1_market_close | state_free_baseline | logloss | 1313 | 0.27828 | 0.64051 | -0.36224 | [-0.3930, -0.3313] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_chrono | all_avail | B1_market_close | live_logit_full | brier | 11139 | 0.11962 | 0.24551 | -0.12590 | [-0.1296, -0.1220] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_chrono | all_avail | B1_market_close | live_logit_full | logloss | 11139 | 0.40188 | 0.68409 | -0.28222 | [-0.2957, -0.2690] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_chrono | all_avail | state_free_baseline | live_logit_full | brier | 11139 | 0.11962 | 0.10871 | 0.01090 | [0.0093, 0.0125] | 0.0010 | False | 0.0023 | 0.1209 | False |
| F2_chrono | all_avail | state_free_baseline | live_logit_full | logloss | 11139 | 0.40188 | 0.34545 | 0.05643 | [0.0494, 0.0631] | 0.0010 | False | 0.0023 | 0.1209 | False |
| F2_chrono | all_avail | B1_market_close | state_free_baseline | brier | 11139 | 0.10871 | 0.24551 | -0.13680 | [-0.1408, -0.1328] | 0.0010 | True | 0.0023 | 0.1209 | False |
| F2_chrono | all_avail | B1_market_close | state_free_baseline | logloss | 11139 | 0.34545 | 0.68409 | -0.33865 | [-0.3526, -0.3247] | 0.0010 | True | 0.0023 | 0.1209 | False |

**Note:** the F3 and F2 market baselines are pregame probabilities (Kalshi mid / real-vig fair), not live prices; a live model that sees Q4 in-game state will mechanically lower pregame baseline loss, so those rows are NOT an EDGE condition. The relevant live diagnostic is `live_logit_full` / `structural_live` vs `state_free_baseline` (both live); the live model does NOT beat the state-free cushion baseline OOS (positive deltas in F3_frozen, F2_fixed, F2_chrono, all p=0.001 in the worse direction). No live Kalshi prop mid exists, so the dual-baseline live-price gate cannot be passed.

## 7. Feature discovery: new candidate variables, walk-forward OOS tests, BH/Holm
Candidate variables: `nv_foul_trouble_4p` (>=4 personal fouls at Q4 start); `nv_blowout_pull` (|margin| >= prior-season coach pull threshold); `nv_starter_offcourt` (starter off court at Q4 start); `nv_pace_collapse` (live pace < 0.92 x first-half pace); `nv_foul_minutes_shock` (fouls per minute played); `nv_live_minutes_ratio` (live minutes / (prior min_pg x 0.75)); `nv_team_trailing_10` (player team trailing by >=10)

| fold | variable | metric | n train | n test | loss with feat | loss base only | delta | CI gid | p raw | improves | BH q | Holm p | flagged blowup | unflagged blowup | lift p |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|---:|---:|---:|
| F3_frozen | nv_foul_trouble_4p | brier | 23514 | 3987 | 0.04701 | 0.04705 | -0.00004 | [-0.0001, 0.0000] | 0.0300 | True | 0.0567 | 1.0000 | 0.0787 | 0.0960 | 0.8172 |
| F3_frozen | nv_foul_trouble_4p | logloss | 23514 | 3987 | 0.19651 | 0.19660 | -0.00009 | [-0.0003, 0.0001] | 0.1419 | False | 0.2146 | 1.0000 | 0.0787 | 0.0960 | 0.8172 |
| F3_frozen | nv_blowout_pull | brier | 23514 | 3987 | 0.04691 | 0.04705 | -0.00014 | [-0.0004, 0.0001] | 0.1089 | False | 0.1734 | 1.0000 | 0.0932 | 0.0959 | 0.6174 |
| F3_frozen | nv_blowout_pull | logloss | 23514 | 3987 | 0.19626 | 0.19660 | -0.00034 | [-0.0010, 0.0003] | 0.1648 | False | 0.2432 | 1.0000 | 0.0932 | 0.0959 | 0.6174 |
| F3_frozen | nv_starter_offcourt | brier | 23514 | 3987 | 0.04665 | 0.04705 | -0.00041 | [-0.0011, 0.0003] | 0.1289 | False | 0.1999 | 1.0000 | 0.0835 | 0.1010 | 0.9471 |
| F3_frozen | nv_starter_offcourt | logloss | 23514 | 3987 | 0.19520 | 0.19660 | -0.00140 | [-0.0033, 0.0004] | 0.0619 | False | 0.1102 | 1.0000 | 0.0835 | 0.1010 | 0.9471 |
| F3_frozen | nv_pace_collapse | brier | 23514 | 3987 | 0.04705 | 0.04705 | 0.00000 | [0.0000, 0.0000] | 1.0000 | False | 1.0000 | 1.0000 | NA | 0.0948 | NA |
| F3_frozen | nv_pace_collapse | logloss | 23514 | 3987 | 0.19660 | 0.19660 | 0.00000 | [0.0000, 0.0000] | 1.0000 | False | 1.0000 | 1.0000 | NA | 0.0948 | NA |
| F3_frozen | nv_foul_minutes_shock | brier | 23514 | 3987 | 0.04704 | 0.04705 | -0.00001 | [-0.0001, 0.0000] | 0.2468 | False | 0.3393 | 1.0000 | 0.0967 | 0.0929 | 0.3706 |
| F3_frozen | nv_foul_minutes_shock | logloss | 23514 | 3987 | 0.19657 | 0.19660 | -0.00003 | [-0.0001, 0.0001] | 0.2977 | False | 0.4047 | 1.0000 | 0.0967 | 0.0929 | 0.3706 |
| F3_frozen | nv_live_minutes_ratio | brier | 23514 | 3987 | 0.04658 | 0.04705 | -0.00047 | [-0.0010, 0.0000] | 0.0280 | True | 0.0537 | 1.0000 | 0.1172 | 0.0723 | 0.0010 |
| F3_frozen | nv_live_minutes_ratio | logloss | 23514 | 3987 | 0.19392 | 0.19660 | -0.00268 | [-0.0041, -0.0012] | 0.0010 | True | 0.0023 | 0.1209 | 0.1172 | 0.0723 | 0.0010 |
| F3_frozen | nv_team_trailing_10 | brier | 23514 | 3987 | 0.04703 | 0.04705 | -0.00002 | [-0.0002, 0.0002] | 0.4156 | False | 0.5293 | 1.0000 | 0.0708 | 0.1035 | 0.9950 |
| F3_frozen | nv_team_trailing_10 | logloss | 23514 | 3987 | 0.19657 | 0.19660 | -0.00004 | [-0.0006, 0.0006] | 0.4715 | False | 0.5882 | 1.0000 | 0.0708 | 0.1035 | 0.9950 |
| F2_chrono | nv_foul_trouble_4p | brier | 12375 | 11139 | 0.12263 | 0.12263 | -0.00000 | [-0.0001, 0.0001] | 0.4695 | False | 0.5882 | 1.0000 | 0.4025 | 0.4773 | 1.0000 |
| F2_chrono | nv_foul_trouble_4p | logloss | 12375 | 11139 | 0.41384 | 0.41387 | -0.00004 | [-0.0002, 0.0001] | 0.3247 | False | 0.4317 | 1.0000 | 0.4025 | 0.4773 | 1.0000 |
| F2_chrono | nv_blowout_pull | brier | 12375 | 11139 | 0.12254 | 0.12263 | -0.00009 | [-0.0001, -0.0000] | 0.0020 | True | 0.0042 | 0.1319 | 0.4506 | 0.4891 | 1.0000 |
| F2_chrono | nv_blowout_pull | logloss | 12375 | 11139 | 0.41358 | 0.41387 | -0.00029 | [-0.0004, -0.0002] | 0.0010 | True | 0.0023 | 0.1209 | 0.4506 | 0.4891 | 1.0000 |
| F2_chrono | nv_starter_offcourt | brier | 12375 | 11139 | 0.12102 | 0.12263 | -0.00161 | [-0.0022, -0.0010] | 0.0010 | True | 0.0023 | 0.1209 | 0.4528 | 0.4864 | 0.9980 |
| F2_chrono | nv_starter_offcourt | logloss | 12375 | 11139 | 0.40886 | 0.41387 | -0.00501 | [-0.0066, -0.0034] | 0.0010 | True | 0.0023 | 0.1209 | 0.4528 | 0.4864 | 0.9980 |
| F2_chrono | nv_pace_collapse | brier | 12375 | 11139 | 0.12263 | 0.12263 | 0.00000 | [0.0000, 0.0000] | 1.0000 | False | 1.0000 | 1.0000 | NA | 0.4730 | NA |
| F2_chrono | nv_pace_collapse | logloss | 12375 | 11139 | 0.41387 | 0.41387 | 0.00000 | [0.0000, 0.0000] | 1.0000 | False | 1.0000 | 1.0000 | NA | 0.4730 | NA |
| F2_chrono | nv_foul_minutes_shock | brier | 12375 | 11139 | 0.12263 | 0.12263 | -0.00000 | [-0.0000, 0.0000] | 0.3516 | False | 0.4625 | 1.0000 | 0.4598 | 0.4863 | 0.9860 |
| F2_chrono | nv_foul_minutes_shock | logloss | 12375 | 11139 | 0.41385 | 0.41387 | -0.00002 | [-0.0001, 0.0000] | 0.2268 | False | 0.3191 | 1.0000 | 0.4598 | 0.4863 | 0.9860 |
| F2_chrono | nv_live_minutes_ratio | brier | 12375 | 11139 | 0.12138 | 0.12263 | -0.00126 | [-0.0021, -0.0004] | 0.0060 | True | 0.0125 | 0.3836 | 0.5224 | 0.4236 | 0.0010 |
| F2_chrono | nv_live_minutes_ratio | logloss | 12375 | 11139 | 0.40749 | 0.41387 | -0.00638 | [-0.0088, -0.0040] | 0.0010 | True | 0.0023 | 0.1209 | 0.5224 | 0.4236 | 0.0010 |
| F2_chrono | nv_team_trailing_10 | brier | 12375 | 11139 | 0.12250 | 0.12263 | -0.00013 | [-0.0004, 0.0001] | 0.1538 | False | 0.2298 | 1.0000 | 0.4042 | 0.4963 | 1.0000 |
| F2_chrono | nv_team_trailing_10 | logloss | 12375 | 11139 | 0.41340 | 0.41387 | -0.00048 | [-0.0011, 0.0002] | 0.0809 | False | 0.1399 | 1.0000 | 0.4042 | 0.4963 | 1.0000 |

- **Multiplicity:** 121 formal tests (score + veto blowup + feature); BH q<=0.05=61, Holm p<=0.05=0.

## 8. Verdict and counter-evidence
- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; available-folds verdict=NO EDGE).
- **Why INCONCLUSIVE:** required field live player-prop ask is absent (live player-prop Kalshi prices absent in research/live_game (only SPREAD/TOTAL/ML); live-ask ROI INCONCLUSIVE; F1/F2 formal 85-98c real-vig NO band insufficiency: F1 n=13, F2 n=2 (<50); no in-game PBP exists for 2023-24/2024-25 so F1 test 2024-25 has no live states and F2 fixed split has no PBP train seasons (2025-26 only); F3 live-state PBP missing dates (raw summary absent): state dates=15 of band dates=17 (Dec 22-23 summaries absent); band legs with state=3987 of 4891). The EDGE gate requires fee-adjusted taker ROI at the real ask > 0 with game/date clustered CI lower bounds > 0 and BH q<=0.05 on both dual baselines; with no live ask and F1/F2 band quotes <50, no EDGE or DEPLOYABLE FIX claim is possible.
- **Available-fold evidence:** score rows=44, lower-loss vs pregame baseline (not a gate)=see table; live model vs state-free baseline better with BH q<=0.05=0 (raw p<=0.05: 0); feature rows=28, variables improving OOS with BH q<=0.05=7; veto rows=25. The full live model does NOT beat the state-free live baseline OOS (positive delta = worse); feature-add tests show small OOS calibration gains from nv_live_minutes_ratio (F3 logloss BH q<=0.05; F2_chrono logloss/brier BH q<=0.05), starter-off/blowout in F2_chrono only, and marginal nv_foul_trouble_4p Brier gain (BH q>0.05); no candidate survives Holm (0/121 Holm<=0.05, 61/121 BH<=0.05, and most BH hits are pregame-baseline or mechanical cushion comparisons) and no live-ask ROI can be computed.
- **Counter-evidence from state cells:** in the F3 85-98c band at Q4 start, all legs hit 0.9052 at mean pregame ask 0.9122 (hit-ask -0.70%, pregame-ask ref ROI -1.85%); the cushion>=0 subset hits 0.9408 at 0.9128 (ref ROI +1.95%) and the foul>=4 subset hits 0.9723 (n=253), blowout subset hits 0.9477 (n=1550). These lock subsets do show higher lock-in rates than the pregame ask, but the pregame ask is NOT the live ask: after a Q4 cushion builds, a live market ask would be near the lock-in probability, so the pregame reference ROI is not a live-ask ROI claim. F2 available-band legs are priced near 0.541 (hit 0.5227) and are not the 85-98c booster band.
- **Stakes/P&L:** stake and P&L in the JSON/cell tables are computed at the pregame reference ask (sum cost, sum pnl); live-ask stake is unavailable -> live P&L INCONCLUSIVE.

## 9. Artifacts and hygiene
- Script: `research/freebuff_runs/fbq811_ee_t3_nba_live_q3_q4_player_prop_no_cushion.py`
- Metrics: `research/freebuff_runs/fbq811_ee_t3_nba_live_q3_q4_player_prop_no_cushion.json`
- Report: `research/freebuff_runs/fbq811_ee_t3_nba_live_q3_q4_player_prop_no_cushion.md`
- OOS predictions path (spec): `research/freebuff_runs/fbq811_ee_t3_nba_live_q3_q4_player_prop_no_cushion_preds.csv` — removed per FBQ-667/disk hygiene because verdict is INCONCLUSIVE (not EDGE/DEPLOYABLE FIX); intermediate work dumps removed.
- Verified 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
- No SQLite database opened or written; no paid-feed use; no maker-ROI claim; no bets/APIs/secrets/live wiring; no git commit/push.
