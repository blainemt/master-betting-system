# CLONE-20261228-EE2-5AXIS — EE² 5-axis extrapolation sweep
**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; research only).
Generated: 2026-12-29T06:41:48Z UTC; sweep cells=48 (pre-registered=12); B=2000 cluster bootstrap.

## 1. Strongest counterargument first
- The three picked live mechanisms are all previously **NO EDGE / watchlist** near-misses, and the 5-axis cells are multiplicative tests over the same Dec-2026 window (multiplicity-controlled by global and family-level BH).
- Any synthetic leg-product stack is **not** a real combo ask; RFQ haircut stress h=0.834 is required for stacks, and maker claims are banned (maker simulator is diagnostic only).
- Pre-registered raw-gate winners: **0**; verified final winners (raw gate + blind PROMOTE_OK): **0**.

## 2. Top-3 live mechanisms from the ledger
- **M1**: NBA high-price rebound floor (FBQ-WIN85/W2-D27 KXNBAREB YES 3.5-4.5 85-90c) (ledger family `prop_markets_alt_lines`, study family `ee2_m1_prop_reb_floor`).
- **M2**: NBA period high-price total arm (MA-01 1H TEAMTOTAL YES 85-90c / SLQ-059) (ledger family `1q_1h_period_markets`, study family `ee2_m2_period_high_price`).
- **M3**: Same-game positive-correlation stacks (MA-03 1H total NO + 1Q total NO) (ledger family `correlation_parlay_tickets`, study family `ee2_m3_corr_stack`).

## 3. Data, split and guardrails
- **F3 real-ask panel**: 57566 side-rows, 28827 tickers, 858 games, 18 ET dates (2026-12-03..2026-12-25); ET mismatch=0; max spread=0.05; coverage gate (>=15 dates, >=23k legs)=True.
- **Period real-ask panel**: 79340 tickers, 49 ET dates (2026-11-06..2026-12-26); eval Dec-03..26 35467 tickers/24 dates; pre-Dec-02 train 43873 tickers/25 dates.
- **Quote reaction features**: 53598 ticker-sides from quote_time_log pregame real bid/ask (early ~T-180m, close <=60m), memory limit 300MB; early coverage 1.0.
- **Fixed split**: train/calibrate <= 2026-12-02; evaluate 2026-12-03..2026-12-26 ET; Dec 27+ sealed. Real Kalshi asks/bids only; exact taker fee; no `translated_main_fair`; no SQLite; no bets/APIs; no maker ROI/EDGE claim.
- **Data-gap horizontal cells**: NFL (2,282 pregame ask-valid tickers but 0 settled results), MLB/F5 (offseason, no quotes), WNBA/NCAAF (no quotes/outcomes) recorded as retired data-gaps, not ROI claims.

## 4. Pre-registered cells (<=12, gate-eligible)
| cell | mech | axis | n | dates | price | hit | ROI post-fee | ROI h=.834 | date t | BH q global | BH q family | CI gid lo | CI date lo | raw gate |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| C01_M1_REB_YES_35_45_85_90 | M1 | horizontal_base | 81 | 17 | 0.872 | 0.938 | +6.33% | -100.00% | 1.92 | 0.35 | 0.619 | +0.08% | +0.47% | False |
| C02_M1_REB_NO_85_90 | M1 | mirror_inverse | 456 | 17 | 0.870 | 0.857 | -2.65% | -100.00% | -2.57 | 1 | 1 | -6.05% | -5.43% | False |
| C03_M1_NBAPROP_YES_85_90_CALIB | M1 | vertical_calibration | 987 | 17 | 0.871 | 0.876 | -0.57% | -100.00% | -0.04 | 1 | 1 | -3.09% | -3.25% | False |
| C04_M1_NBAPROP_YES_85_90_MOM_POS | M1 | second_order_book_reaction | 305 | 17 | 0.870 | 0.879 | -0.35% | -100.00% | -0.33 | 1 | 1 | -5.04% | -5.48% | False |
| C05_M2_1HTT_YES_85_90 | M2 | horizontal_base | 244 | 22 | 0.872 | 0.898 | +1.77% | -100.00% | -0.11 | 1 | 0.9 | -2.64% | -2.36% | False |
| C06_M2_1H_TOTAL_NO_85_90 | M2 | mirror_inverse | 177 | 23 | 0.870 | 0.881 | +0.06% | -100.00% | 0.41 | 0.923 | 0.759 | -6.40% | -7.45% | False |
| C07_M2_1HTT_YES_STACK2_RFQ | M2 | self_compounding_loop_vertical_rfq | 64 | 21 | 0.769 | 0.828 | +5.67% | -11.00% | 0.73 | 0.807 | 0.759 | -6.34% | -4.89% | False |
| C08_M2_1Q_TOTAL_YES_85_90 | M2 | horizontal_period | 123 | 21 | 0.870 | 0.886 | +0.61% | -100.00% | -0.87 | 1 | 0.9 | -6.14% | -5.07% | False |
| C09_M3_1HTOT_1QTOT_NO | M3 | horizontal_base | 137 | 22 | 0.771 | 0.839 | +6.71% | -10.12% | 1.07 | 0.71 | 0.333 | -1.36% | -0.84% | False |
| C10_M3_1HTOT_1QTOT_YES | M3 | mirror_inverse | 136 | 22 | 0.783 | 0.816 | +2.25% | -15.29% | -0.73 | 1 | 0.962 | -6.01% | -7.73% | False |
| C11_M3_1HTEAM_1HTOT_NO | M3 | horizontal_pair | 275 | 23 | 0.771 | 0.825 | +4.95% | -11.96% | 2.67 | 0.147 | 0.0552 | -2.61% | -0.74% | False |
| C12_M3_K4_STACK_NO | M3 | self_compounding_loop | 64 | 20 | 0.594 | 0.719 | +16.93% | -1.87% | 2.43 | 0.151 | 0.0565 | -0.80% | +3.41% | False |

## 5. All formal cells (<=60; global + family BH q)
| cell | mech | axis | prereg | n | dates | price | hit | ROI post-fee | ROI h=.834 | date t | BH q global | BH q family | gate/pass |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| C01_M1_REB_YES_35_45_85_90 | M1 | horizontal_base | True | 81 | 17 | 0.872 | 0.938 | +6.33% | -100.00% | 1.92 | 0.35 | 0.619 | False |
| C02_M1_REB_NO_85_90 | M1 | mirror_inverse | True | 456 | 17 | 0.870 | 0.857 | -2.65% | -100.00% | -2.57 | 1 | 1 | False |
| C03_M1_NBAPROP_YES_85_90_CALIB | M1 | vertical_calibration | True | 987 | 17 | 0.871 | 0.876 | -0.57% | -100.00% | -0.04 | 1 | 1 | False |
| C04_M1_NBAPROP_YES_85_90_MOM_POS | M1 | second_order_book_reaction | True | 305 | 17 | 0.870 | 0.879 | -0.35% | -100.00% | -0.33 | 1 | 1 | False |
| C05_M2_1HTT_YES_85_90 | M2 | horizontal_base | True | 244 | 22 | 0.872 | 0.898 | +1.77% | -100.00% | -0.11 | 1 | 0.9 | False |
| C06_M2_1H_TOTAL_NO_85_90 | M2 | mirror_inverse | True | 177 | 23 | 0.870 | 0.881 | +0.06% | -100.00% | 0.41 | 0.923 | 0.759 | False |
| C07_M2_1HTT_YES_STACK2_RFQ | M2 | self_compounding_loop_vertical_rfq | True | 64 | 21 | 0.769 | 0.828 | +5.67% | -11.00% | 0.73 | 0.807 | 0.759 | False |
| C08_M2_1Q_TOTAL_YES_85_90 | M2 | horizontal_period | True | 123 | 21 | 0.870 | 0.886 | +0.61% | -100.00% | -0.87 | 1 | 0.9 | False |
| C09_M3_1HTOT_1QTOT_NO | M3 | horizontal_base | True | 137 | 22 | 0.771 | 0.839 | +6.71% | -10.12% | 1.07 | 0.71 | 0.333 | False |
| C10_M3_1HTOT_1QTOT_YES | M3 | mirror_inverse | True | 136 | 22 | 0.783 | 0.816 | +2.25% | -15.29% | -0.73 | 1 | 0.962 | False |
| C11_M3_1HTEAM_1HTOT_NO | M3 | horizontal_pair | True | 275 | 23 | 0.771 | 0.825 | +4.95% | -11.96% | 2.67 | 0.147 | 0.0552 | False |
| C12_M3_K4_STACK_NO | M3 | self_compounding_loop | True | 64 | 20 | 0.594 | 0.719 | +16.93% | -1.87% | 2.43 | 0.151 | 0.0565 | False |
| S01_M1_REB_YES_OTHER_LINES_85_90 | M1 | horizontal_lines | False | 259 | 17 | 0.872 | 0.842 | -4.67% | -100.00% | -0.57 | 1 | 1 | False |
| S02_M1_NBAPROP_NO_85_90 | M1 | mirror_markets | False | 1837 | 17 | 0.871 | 0.867 | -1.59% | -100.00% | -2.00 | 1 | 1 | False |
| S03_M1_NCAAB_TEAM_YES_85_90 | M1 | horizontal_sport | False | 693 | 17 | 0.869 | 0.847 | -3.73% | -100.00% | -1.39 | 1 | 1 | False |
| S04_M1_NCAAB_TEAM_NO_85_90 | M1 | horizontal_sport_mirror | False | 1171 | 17 | 0.871 | 0.869 | -1.39% | -100.00% | -0.99 | 1 | 1 | False |
| S05_M1_NHL_PROP_NO_85_90 | M1 | horizontal_sport | False | 469 | 14 | 0.870 | 0.870 | -1.19% | -100.00% | -0.35 | 1 | 1 | False |
| S06_M1_NHL_PROP_YES_85_90 | M1 | horizontal_sport | False | 1 | 1 | 0.860 | 1.000 | +15.13% | -100.00% | 0.00 | 1 | 1 | False |
| S07_M1_REB_YES_10_20_INVERSE | M1 | mirror_inverse_cheap | False | 279 | 17 | 0.145 | 0.147 | -7.13% | -22.29% | 0.24 | 0.974 | 1 | False |
| S08_M1_NBAPROP_YES_90_97 | M1 | horizontal_band | False | 1046 | 17 | 0.921 | 0.911 | -2.08% | -100.00% | -1.58 | 1 | 1 | False |
| S09_M1_NBAPROP_YES_80_85 | M1 | horizontal_band | False | 944 | 17 | 0.821 | 0.811 | -3.12% | -37.31% | -2.27 | 1 | 1 | False |
| S10_M1_NBAPROP_YES_85_90_MOM_NEG | M1 | book_reaction_inverse | False | 651 | 17 | 0.871 | 0.874 | -0.85% | -100.00% | 0.16 | 1 | 1 | False |
| S11_M1_NBAPROP_YES_85_90_SPREAD_TIGHT | M1 | book_reaction | False | 211 | 17 | 0.871 | 0.877 | -0.57% | -100.00% | -0.70 | 1 | 1 | False |
| S12_M1_NBAPROP_YES_STACK2_RFQ | M1 | vertical_rfq_self_compound | False | 0 | 0 | 0.000 | 0.000 | +0.00% | +0.00% | 0.00 | 1 | 1 | False |
| S13_M1_NCAAB_SPREAD_YES_90_96 | M1 | horizontal_extreme | False | 157 | 17 | 0.928 | 0.936 | -0.14% | -100.00% | 0.68 | 0.807 | 1 | False |
| S14_M2_1HTT_NO_85_90 | M2 | mirror | False | 251 | 23 | 0.871 | 0.857 | -2.75% | -100.00% | 1.31 | 0.612 | 0.759 | False |
| S15_M2_1Q_TOTAL_NO_85_90 | M2 | mirror_period | False | 130 | 22 | 0.871 | 0.838 | -4.90% | -100.00% | 0.39 | 0.923 | 0.759 | False |
| S16_M2_NBA_PERIOD_TOTALS_YES_85_90 | M2 | horizontal_period | False | 1020 | 24 | 0.870 | 0.877 | -0.36% | -100.00% | -0.95 | 1 | 0.9 | False |
| S17_M2_NBA_PERIOD_TOTALS_NO_85_90 | M2 | horizontal_period_mirror | False | 1097 | 24 | 0.870 | 0.865 | -1.76% | -100.00% | 0.73 | 0.807 | 0.759 | False |
| S18_M2_NHL_1P_TOTAL_YES_85_90 | M2 | horizontal_sport | False | 110 | 21 | 0.859 | 0.800 | -8.30% | -100.00% | -1.33 | 1 | 0.9 | False |
| S19_M2_NHL_1P_SPREAD_NO_85_90 | M2 | horizontal_sport_mirror | False | 103 | 21 | 0.875 | 0.874 | -1.23% | -100.00% | -1.21 | 1 | 0.9 | False |
| S20_M2_1HTT_YES_90_95 | M2 | horizontal_band | False | 198 | 22 | 0.916 | 0.939 | +1.56% | -100.00% | -0.59 | 1 | 0.9 | False |
| S21_M2_NBA_PERIOD_YES_85_90_CALIB | M2 | vertical_calibration | False | 1020 | 24 | 0.870 | 0.877 | -0.36% | -100.00% | -0.95 | 1 | 0.9 | False |
| S22_M2_1HTT_NO_STACK2_RFQ | M2 | self_compound_mirror | False | 65 | 21 | 0.767 | 0.738 | -5.52% | -20.42% | 0.91 | 0.744 | 0.759 | False |
| S23_M3_1HTEAM_1HTOT_YES | M3 | horizontal_pair_mirror | False | 274 | 23 | 0.782 | 0.828 | +3.82% | -13.27% | 0.37 | 0.923 | 0.598 | False |
| S24_M3_TEAMA_TEAMB_YES | M3 | horizontal_pair | False | 136 | 23 | 0.783 | 0.801 | +0.53% | -15.33% | -0.83 | 1 | 0.962 | False |
| S25_M3_TEAMA_TEAMB_NO | M3 | horizontal_pair_mirror | False | 134 | 23 | 0.772 | 0.761 | -3.31% | -18.57% | 1.34 | 0.612 | 0.293 | False |
| S26_M3_1H_2H_NO | M3 | horizontal_period | False | 120 | 22 | 0.772 | 0.792 | +0.61% | -16.07% | 0.35 | 0.923 | 0.598 | False |
| S27_M3_1H_2H_YES | M3 | horizontal_period_mirror | False | 113 | 19 | 0.781 | 0.779 | -2.52% | -20.47% | 0.99 | 0.732 | 0.336 | False |
| S28_M3_NHL_1P_2P_NO | M3 | horizontal_sport | False | 0 | 0 | 0.000 | 0.000 | +0.00% | +0.00% | 0.00 | 1 | 1 | False |
| S29_M3_NHL_1P_2P_YES | M3 | horizontal_sport_mirror | False | 109 | 21 | 0.782 | 0.706 | -11.50% | -25.46% | -1.21 | 1 | 0.991 | False |
| S30_M3_SAMEPLAYER_PTS_TPM_YES | M3 | horizontal_market_replication | False | 851 | 17 | 0.192 | 0.282 | +54.13% | +28.82% | 3.21 | 0.131 | 0.0493 | False |
| S31_M3_SAMEPLAYER_PTS_TPM_NO | M3 | horizontal_market_replication_mirror | False | 818 | 17 | 0.278 | 0.359 | +43.98% | +20.43% | 2.62 | 0.147 | 0.0552 | False |
| S32_M3_SAMEPLAYER_PTS_REB_YES | M3 | horizontal_market_replication | False | 902 | 17 | 0.195 | 0.213 | +10.37% | -7.75% | 1.37 | 0.612 | 0.293 | False |
| S33_M3_SAMEPLAYER_AST_PTS_YES | M3 | horizontal_market_replication | False | 616 | 17 | 0.189 | 0.200 | -5.63% | -21.12% | -0.87 | 1 | 0.962 | False |
| S34_M3_SAMEPLAYER_AST_REB_YES | M3 | horizontal_market_replication | False | 574 | 17 | 0.183 | 0.169 | -16.14% | -29.94% | -3.09 | 1 | 1 | False |
| S35_M3_K4_STACK_YES | M3 | self_compounding_loop_mirror | False | 63 | 20 | 0.611 | 0.651 | +3.66% | -12.89% | -0.55 | 1 | 0.962 | False |
| S36_M3_1HTOT_1QTOT_NO_WIDE_80_95 | M3 | horizontal_band | False | 137 | 22 | 0.771 | 0.839 | +6.71% | -10.12% | 1.07 | 0.71 | 0.333 | False |

## 6. Vertical / RFQ / maker / blind gates
- Primary cell `C01_M1_REB_YES_35_45_85_90` frozen_evaluator claims: n=81, hit_rate=0.9382716049382716, brier=0.06032149818476017, brier_skill_vs_market=0.025539707431927128, roi_post_fee=0.06327102089091412.
- blind_recompute primary: result=PROMOTE_OK, rc=0, promotion_edge=PASS, split={"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-25)", "train rows precede predictions: train_max 2026-04-12 00:00:00+00:00 < test_min 2026-12-03 00:00:00+00:00"]}.
- Maker diagnostic: cache rows=9989, maker rows=9989, arm=bid1c passive bid+1c capped at ask-1c; point={"n": 9989, "n_fill": 2508, "fill_rate": 0.2510761838021824, "y_all": 0.5056562218440285, "y_fill": 0.5103668261562998, "y_unfilled": 0.5040769950541372, "adverse_vs_all": 0.004710604312271327, "adverse_vs_unfilled": 0.006289831102162635, "mean_ask": 0.5140915006507158, "mean_p_cal": 0.5047916813510652, "n_p_cal": 9362, "p_cal_coverage": 0.9372309540494544, "realized_hit_rate": 0.5056562218440285,; no maker-priced ROI/EDGE claim.

## 7. Verdict & gate
- PASS requires pre-registered cell: n>=50, >=15 ET dates, real-fee positive EV, ROI h=.834 >0 for stacks, date-clustered t>=3.0, BH q<=0.05 (global + family), 95% bootstrap CI lower>0 (gid + date), and blind_recompute PROMOTE_OK. Raw winners=0; final winners=0.
- No promotion without Maya's 6-gate audit and real Blaine's explicit approval. Dec 27+ holdout remains sealed. All intermediate prediction dumps deleted; compact report/JSON/script kept.

## 8. Files
- `research/freebuff_runs/clone_ee2-5-axis-extrapolation-sweep.json`
- `research/freebuff_runs/clone_ee2-5-axis-extrapolation-sweep.md`
- `research/freebuff_runs/clone_ee2-5-axis-extrapolation-sweep.py`
