# FBQ-614: Opening-vs-Closing Kalshi Pricing Lag Half-Life (T-12h/T-4h vs T-60m) by Liquidity Tier

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; read-only inputs; zero bets/API/secrets/live wiring. seed=6142026, B=2000 gid+ET-date clustered bootstrap, runtime=56.2s.

## 1. Data, fixed split & CoS-064 guardrails
- Global F3 quote_time_log Dec-2026 coverage: rows=2,991,000, unique legs=65,583, ET dates=24 (Nov 28-29 excluded; coverage gate=True); results.jsonl counts={"yes": 11897, "no": 18528, "scalar": 365, "void": 0, "other": 12}.
- F3 featured NBA props window panel: tickers=13,423, rows=50,071, ET dates=17 (train first 7=['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-10']; OOS=10 dates 2026-12-11..2026-12-25).
- Window rows={"T12_6": 10855, "T6_2": 12931, "T2_30": 13311, "T30_0": 12974}; model_p coverage={"T12_6": 0.775, "T6_2": 0.778, "T2_30": 1.0, "T30_0": 1.0}; FBQ399 p_cal coverage={"T12_6": 0.804, "T6_2": 0.817, "T2_30": 0.816, "T30_0": 0.816}; T60 close share=0.998 (fallback last pre-tip snapshot).
- OOS liquidity tiers: spread={"1c": 17603, "2c": 9405, "3-5c": 5586}; composite={"MID": 17004, "THIN": 11270, "TIGHT": 4320}.
- Historical odds_hist real-vig panel: raw rows=684,707; book-line groups with early open (>T-60m) + close (<=T-60m)=34,754; same-line open/close keys=8,417; main-line player-market pairs=6,111; outcome-matched rows=6,151 (73.08%).
- Guardrails: translated_main_fair rows used=0; ET slate_date from UTC game_start_utc; Nov 28-29 excluded; DNP/scalar/void results excluded; real Kalshi yes/no asks & mids only; exact ceil taker fee 0.07; spread<=0.05.

## 2. Kalshi-mid Brier/LogLoss decay from open to T-60m and pricing-lag half-life
| window | tier | n | Brier(mid) | Brier(T60) | LL(mid) | LL(T60) | dBrier(mid-T60) | dLL | CI_gid_dBrier | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| T12_6 | ALL | 6765 | 0.13470 | 0.13430 | 0.43127 | 0.43040 | 0.00040 | 0.00087 | [-0.00023, 0.00105] | 1.0000 |
| T12_6 | spread:1c | 3534 | 0.13914 | 0.13867 | 0.44272 | 0.44156 | 0.00047 | 0.00116 | [-0.00043, 0.00137] | 1.0000 |
| T12_6 | spread:2c | 2154 | 0.13050 | 0.12998 | 0.41895 | 0.41758 | 0.00052 | 0.00138 | [-0.00024, 0.00140] | 1.0000 |
| T12_6 | spread:3-5c | 1077 | 0.12852 | 0.12861 | 0.41834 | 0.41943 | -0.00010 | -0.00110 | [-0.00097, 0.00080] | 1.0000 |
| T6_2 | ALL | 8506 | 0.13460 | 0.13413 | 0.43133 | 0.43012 | 0.00047 | 0.00121 | [0.00008, 0.00092] | 0.7272 |
| T6_2 | spread:1c | 5524 | 0.14195 | 0.14129 | 0.45008 | 0.44851 | 0.00065 | 0.00157 | [0.00019, 0.00117] | 0.3470 |
| T6_2 | spread:2c | 2257 | 0.11692 | 0.11672 | 0.38681 | 0.38580 | 0.00020 | 0.00101 | [-0.00033, 0.00070] | 1.0000 |
| T6_2 | spread:3-5c | 725 | 0.13371 | 0.13375 | 0.42706 | 0.42801 | -0.00004 | -0.00095 | [-0.00114, 0.00103] | 1.0000 |
| T2_30 | ALL | 8807 | 0.13415 | 0.13415 | 0.42991 | 0.42991 | 0.00000 | 0.00000 | [0.00000, 0.00000] | 1.0000 |
| T2_30 | spread:1c | 4967 | 0.14083 | 0.14083 | 0.44716 | 0.44716 | 0.00000 | 0.00000 | [0.00000, 0.00000] | 1.0000 |
| T2_30 | spread:2c | 2579 | 0.12336 | 0.12336 | 0.40281 | 0.40281 | 0.00000 | 0.00000 | [0.00000, 0.00000] | 1.0000 |
| T2_30 | spread:3-5c | 1261 | 0.12988 | 0.12988 | 0.41737 | 0.41737 | 0.00000 | 0.00000 | [0.00000, 0.00000] | 1.0000 |
| T30_0 | ALL | 8516 | 0.13479 | 0.13528 | 0.43169 | 0.43307 | -0.00049 | -0.00138 | [-0.00097, -0.00012] | 1.0000 |
| T30_0 | spread:1c | 3578 | 0.15031 | 0.15064 | 0.47031 | 0.47139 | -0.00033 | -0.00108 | [-0.00075, 0.00006] | 1.0000 |
| T30_0 | spread:2c | 2415 | 0.12270 | 0.12329 | 0.40209 | 0.40353 | -0.00059 | -0.00144 | [-0.00108, -0.00018] | 1.0000 |
| T30_0 | spread:3-5c | 2523 | 0.12437 | 0.12498 | 0.40524 | 0.40699 | -0.00062 | -0.00175 | [-0.00157, 0.00014] | 1.0000 |

- Half-life exponential fit (OOS snapshots, mt in (60,720] min, gap vs T-60m mid): MAE_mid=6.85h (slope=0.1012/h, R2=0.886); Brier_gap=4.55h (slope=0.1522/h, R2=0.586).
- Two-point window ratio check (T-12h..6h vs T-4h MAE vs T-60m): n=6763, MAE_W1=0.01389, MAE_W2=0.00847, dt=4.81h -> half_life=6.74h.

## 3. CLV diagnostic by entry window & liquidity tier (OOS; ex-post, not tradable)
| window | tier | n | CLV_yes(c) | CLV_no(c) | CLV_best(c) | CI_gid(c) | CI_date(c) | q_BH |
|---|---|---|---|---|---|---|---|---|
| T12_6 | ALL | 6765 | -0.72 | -0.97 | 0.55 | [0.39, 0.71] | [0.42, 0.67] | 0.0217 |
| T12_6 | spread:1c | 3534 | -0.31 | -0.69 | 0.96 | [0.78, 1.14] | [0.80, 1.11] | 0.0217 |
| T12_6 | spread:2c | 2154 | -1.01 | -0.99 | 0.25 | [0.14, 0.38] | [0.15, 0.35] | 0.0217 |
| T12_6 | spread:3-5c | 1077 | -1.47 | -1.83 | -0.21 | [-0.42, 0.08] | [-0.40, -0.03] | 1.0000 |
| T12_6 | liq:TIGHT | 1204 | -0.16 | -0.84 | 1.11 | [0.86, 1.39] | [0.86, 1.31] | 0.0217 |
| T12_6 | liq:MID | 3421 | -0.69 | -0.82 | 0.59 | [0.45, 0.73] | [0.49, 0.70] | 0.0217 |
| T12_6 | liq:THIN | 2140 | -1.08 | -1.28 | 0.15 | [-0.04, 0.36] | [0.02, 0.25] | 1.0000 |
| T6_2 | ALL | 8506 | -0.84 | -0.64 | 0.17 | [0.08, 0.25] | [0.10, 0.26] | 0.0217 |
| T6_2 | spread:1c | 5524 | -0.59 | -0.41 | 0.36 | [0.28, 0.46] | [0.27, 0.45] | 0.0217 |
| T6_2 | spread:2c | 2257 | -1.09 | -0.91 | -0.11 | [-0.20, -0.01] | [-0.17, -0.03] | 1.0000 |
| T6_2 | spread:3-5c | 725 | -1.91 | -1.52 | -0.46 | [-0.65, -0.25] | [-0.59, -0.25] | 1.0000 |
| T6_2 | liq:TIGHT | 1525 | -0.76 | -0.24 | 0.42 | [0.32, 0.53] | [0.34, 0.49] | 0.0217 |
| T6_2 | liq:MID | 4832 | -0.79 | -0.59 | 0.18 | [0.10, 0.27] | [0.11, 0.25] | 0.0217 |
| T6_2 | liq:THIN | 2149 | -0.98 | -1.02 | -0.03 | [-0.17, 0.11] | [-0.20, 0.17] | 1.0000 |
| T2_30 | ALL | 8807 | -0.82 | -0.82 | -0.82 | [-0.86, -0.79] | [-0.88, -0.75] | 1.0000 |
| T2_30 | spread:1c | 4967 | -0.50 | -0.50 | -0.50 | [-0.50, -0.50] | [-0.50, -0.50] | 1.0000 |
| T2_30 | spread:2c | 2579 | -1.00 | -1.00 | -1.00 | [-1.00, -1.00] | [-1.00, -1.00] | 1.0000 |
| T2_30 | spread:3-5c | 1261 | -1.72 | -1.72 | -1.72 | [-1.75, -1.68] | [-1.74, -1.69] | 1.0000 |
| T2_30 | liq:TIGHT | 1025 | -0.50 | -0.50 | -0.50 | [-0.50, -0.50] | [-0.50, -0.50] | 1.0000 |
| T2_30 | liq:MID | 4905 | -0.72 | -0.72 | -0.72 | [-0.73, -0.71] | [-0.74, -0.69] | 1.0000 |
| T2_30 | liq:THIN | 2877 | -1.11 | -1.11 | -1.11 | [-1.20, -1.02] | [-1.23, -0.95] | 1.0000 |
| T30_0 | ALL | 8516 | -0.84 | -1.22 | -0.38 | [-0.46, -0.29] | [-0.48, -0.21] | 1.0000 |
| T30_0 | spread:1c | 3578 | -0.41 | -0.59 | -0.03 | [-0.11, 0.08] | [-0.11, 0.08] | 1.0000 |
| T30_0 | spread:2c | 2415 | -0.87 | -1.13 | -0.37 | [-0.43, -0.30] | [-0.40, -0.33] | 1.0000 |
| T30_0 | spread:3-5c | 2523 | -1.41 | -2.18 | -0.89 | [-0.98, -0.79] | [-1.00, -0.70] | 1.0000 |
| T30_0 | liq:TIGHT | 566 | -0.21 | -0.79 | 0.29 | [0.06, 0.58] | [0.12, 0.54] | 0.1446 |
| T30_0 | liq:MID | 3846 | -0.65 | -0.84 | -0.17 | [-0.24, -0.10] | [-0.21, -0.12] | 1.0000 |
| T30_0 | liq:THIN | 4104 | -1.09 | -1.63 | -0.67 | [-0.75, -0.57] | [-0.79, -0.44] | 1.0000 |

## 4. F3 OOS early-entry signals vs contemporaneous Kalshi mid AND closing Kalshi mid (T-60m)
- Formal tests=434, p-values=434, BH q<=0.05=10, Holm q<=0.05=0, min_p=0.00050, min_q=0.0217.
Top F3 score cells by BH q:
| window | market | model | pop | n | dBrier_mid | dLL_mid | dBrier_close | dLL_close | q_BH | pass_both_mid+close |
|---|---|---|---|---|---|---|---|---|---|---|
| T30_0 | POOLED | M_STEAM | main_yes | 3335 | -0.00018 | -0.00038 | -0.00101 | -0.00220 | 0.1502 | False |
| T30_0 | POOLED | M_STEAM | all_yes | 8516 | -0.00008 | -0.00020 | -0.00057 | -0.00158 | 0.1859 | False |
| T12_6 | pts | PROCESS_CAL | main_yes | 442 | -0.00001 | -0.00003 | -0.00089 | -0.00317 | 1.0000 | False |
| T2_30 | reb | PROCESS_CAL | main_yes | 886 | -0.00039 | -0.00075 | -0.00039 | -0.00075 | 1.0000 | False |
| T6_2 | pts | PROCESS_CAL | all_yes | 1449 | -0.00044 | -0.00124 | -0.00022 | -0.00108 | 1.0000 | False |
| T30_0 | POOLED | M_SPREADW | all_yes | 8516 | -0.00006 | -0.00013 | -0.00054 | -0.00151 | 1.0000 | False |
| T2_30 | pts | FBQ399_PCAL | main_yes | 682 | -0.00043 | -0.00106 | -0.00043 | -0.00106 | 1.0000 | False |
| T12_6 | tpm | FBQ399_PCAL | all_yes | 1246 | -0.00098 | -0.00257 | -0.00044 | -0.00164 | 1.0000 | False |
| T30_0 | reb | PROCESS_CAL | main_yes | 881 | -0.00026 | -0.00047 | -0.00100 | -0.00196 | 1.0000 | False |
| T30_0 | reb | PROCESS_CAL | all_yes | 2380 | -0.00011 | -0.00024 | -0.00061 | -0.00133 | 1.0000 | False |
| T12_6 | tpm | FBQ399_PCAL | main_yes | 419 | -0.00149 | -0.00333 | -0.00030 | -0.00114 | 1.0000 | False |
| T2_30 | tpm | FBQ399_PCAL | all_yes | 1714 | -0.00044 | -0.00120 | -0.00044 | -0.00120 | 1.0000 | False |
- Score pass counts (q<=0.05 & both metrics CI<0): vs mid=0, vs close(Kalshi mid)=0, vs BOTH Kalshi mid+close=0.
- Structural baseline limit: real-vig B1_market_close is unavailable for Dec-2026 F3 (odds_hist ends pre-Dec-2026; slq037 F3 prices are closing Kalshi, not book close) -> B1_F3_available=False; strict dual-baseline EDGE cannot be certified.

## 5. F3 real-ask taker ROI (OOS, exact ceil fee) & maker fill-conditional diagnostic
Top F3 real-ask taker ROI arms by BH q:
| arm | n | games | dates | hit | ROI_post_fee | CI_gid | CI_date | CLV(c) | q_BH | pass_roi |
|---|---|---|---|---|---|---|---|---|---|---|
| F3_ROI_TIER / T12_6 / FBQ399_PCAL / main_35_70 / spread:2c / edge01 | 38 | 26 | 7 | 78.95% | 20.77% | [1.45%, 38.25%] | [4.55%, 33.33%] | 1.93 | 0.4745 | False |
| F3_ROI_TIER / T30_0 / PROCESS_MICRO / main_35_70 / liq:TIGHT / edge01 | 38 | 23 | 9 | 73.68% | 20.79% | [-3.53%, 43.34%] | [-2.80%, 39.34%] | -0.41 | 1.0000 | False |
| F3_ROI_TIER / T2_30 / PROCESS_MICRO / main_35_70 / liq:TIGHT / edge01 | 74 | 43 | 9 | 67.57% | 11.41% | [-5.04%, 27.30%] | [-3.39%, 24.22%] | -0.50 | 1.0000 | False |
| F3_ROI_TIER / T12_6 / FBQ399_PCAL / main_35_70 / liq:MID / edge01 | 78 | 39 | 8 | 69.23% | 9.85% | [-3.44%, 22.58%] | [-5.96%, 28.44%] | 2.56 | 1.0000 | False |
| F3_ROI / T6_2 / PROCESS_CAL / all / edge01 | 386 | 48 | 8 | 51.30% | 10.84% | [-5.10%, 25.08%] | [-0.70%, 33.13%] | -0.34 | 1.0000 | False |
| F3_ROI_TIER / T30_0 / PROCESS_CAL / main_35_70 / liq:THIN / edge01 | 49 | 29 | 8 | 67.35% | 10.11% | [-7.02%, 28.82%] | [-3.08%, 22.01%] | -1.64 | 1.0000 | False |
| F3_ROI_TIER / T2_30 / PROCESS_CAL / main_35_70 / liq:TIGHT / edge01 | 60 | 37 | 9 | 66.67% | 10.65% | [-8.69%, 31.30%] | [-11.40%, 32.28%] | -0.50 | 1.0000 | False |
| F3_ROI / T6_2 / FBQ399_PCAL / all / edge01 | 2798 | 56 | 8 | 84.02% | 0.67% | [-1.00%, 2.26%] | [-0.68%, 2.60%] | 0.12 | 1.0000 | False |
| F3_ROI_TIER / T6_2 / PROCESS_CAL / main_35_70 / liq:MID / edge01 | 60 | 28 | 7 | 66.67% | 8.14% | [-12.81%, 26.12%] | [-12.86%, 27.92%] | -0.67 | 1.0000 | False |
| F3_ROI_TIER / T2_30 / PROCESS_CAL / main_35_70 / liq:THIN / edge01 | 33 | 25 | 8 | 66.67% | 8.53% | [-14.63%, 32.49%] | [-24.67%, 24.84%] | -0.98 | 1.0000 | False |
| F3_ROI / T12_6 / FBQ399_PCAL / main_35_70 / edge01 | 166 | 42 | 8 | 66.87% | 4.27% | [-7.15%, 15.28%] | [-6.31%, 15.14%] | 2.37 | 1.0000 | False |
| F3_ROI / T12_6 / PROCESS_CAL / all / edge01 | 136 | 28 | 4 | 51.47% | 8.59% | [-16.64%, 32.04%] | [1.39%, 31.80%] | -0.81 | 1.0000 | False |
- ROI pass count (q<=0.05, ROI>0, both gid+date 95% CI>0)=0.
Primary/process model ROI by liquidity tier (main_35_70, edge01):
| model | window | tier | n | ROI_post_fee | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|
| MICRO_FULL | T2_30 | liq:MID | 47 | -26.42% | [-53.29%, 2.20%] | [-40.62%, -15.36%] | 1.0000 |
| MICRO_FULL | T2_30 | spread:1c | 56 | -20.54% | [-43.41%, -1.93%] | [-40.90%, -2.88%] | 1.0000 |
| MICRO_FULL | T30_0 | liq:MID | 46 | -32.18% | [-59.58%, -5.02%] | [-57.26%, 20.40%] | 1.0000 |
| MICRO_FULL | T30_0 | spread:1c | 65 | -3.10% | [-28.04%, 22.33%] | [-28.40%, 40.43%] | 1.0000 |
| PROCESS_MICRO | T12_6 | liq:MID | 60 | -6.84% | [-28.95%, 15.04%] | [-33.80%, 6.59%] | 1.0000 |
| PROCESS_MICRO | T12_6 | spread:1c | 70 | 2.82% | [-18.67%, 23.00%] | [-37.85%, 21.54%] | 1.0000 |
| PROCESS_MICRO | T12_6 | spread:2c | 34 | -9.91% | [-38.79%, 17.10%] | [-41.57%, 14.98%] | 1.0000 |
| PROCESS_MICRO | T2_30 | liq:MID | 175 | -15.00% | [-28.71%, -0.89%] | [-31.14%, -6.90%] | 1.0000 |
| PROCESS_MICRO | T2_30 | liq:THIN | 74 | -8.43% | [-26.79%, 8.97%] | [-28.00%, 2.00%] | 1.0000 |
| PROCESS_MICRO | T2_30 | liq:TIGHT | 74 | 11.41% | [-5.04%, 27.30%] | [-3.39%, 24.22%] | 1.0000 |
| PROCESS_MICRO | T2_30 | spread:1c | 236 | -7.17% | [-16.99%, 2.69%] | [-17.77%, 0.56%] | 1.0000 |
| PROCESS_MICRO | T2_30 | spread:2c | 55 | -17.72% | [-40.57%, 4.94%] | [-45.80%, 1.18%] | 1.0000 |
| PROCESS_MICRO | T2_30 | spread:3-5c | 32 | 6.64% | [-18.31%, 33.49%] | [-15.41%, 31.05%] | 1.0000 |
| PROCESS_MICRO | T30_0 | liq:MID | 149 | -17.96% | [-32.78%, -2.06%] | [-34.04%, -4.97%] | 1.0000 |
| PROCESS_MICRO | T30_0 | liq:THIN | 105 | 2.18% | [-10.42%, 14.56%] | [-11.66%, 12.35%] | 1.0000 |
| PROCESS_MICRO | T30_0 | liq:TIGHT | 38 | 20.79% | [-3.53%, 43.34%] | [-2.80%, 39.34%] | 1.0000 |
| PROCESS_MICRO | T30_0 | spread:1c | 159 | -1.83% | [-14.91%, 13.38%] | [-14.98%, 9.50%] | 1.0000 |
| PROCESS_MICRO | T30_0 | spread:2c | 74 | -16.07% | [-32.49%, 2.63%] | [-26.83%, -6.85%] | 1.0000 |
| PROCESS_MICRO | T30_0 | spread:3-5c | 59 | -2.94% | [-20.47%, 14.04%] | [-9.35%, 2.26%] | 1.0000 |
| PROCESS_MICRO | T6_2 | liq:MID | 102 | -3.67% | [-20.74%, 13.43%] | [-27.39%, 10.25%] | 1.0000 |
| PROCESS_MICRO | T6_2 | liq:THIN | 31 | 7.47% | [-18.03%, 33.82%] | [-26.10%, 39.39%] | 1.0000 |
| PROCESS_MICRO | T6_2 | liq:TIGHT | 62 | 0.83% | [-20.13%, 22.01%] | [-17.65%, 30.60%] | 1.0000 |
| PROCESS_MICRO | T6_2 | spread:1c | 159 | -3.23% | [-16.42%, 10.69%] | [-22.50%, 15.73%] | 1.0000 |
- Maker fill-conditional diagnostic: shadow_sim rows=9989, NBA rows=5536, dates=10 (<15 => diagnostic_only=True); arms matched>=30=6.
| arm | trades | matched | fill_bid | y_fill_bid | AS_bid | ROI_maker_bid | CI_gid | CI_date | AS_bid1c | ROI_maker_bid1c |
|---|---|---|---|---|---|---|---|---|---|---|
| F3_ROI / T6_2 / FBQ399_PCAL / all / edge01 | 2798 | 871 | 0.145 | 0.794 | -0.065 | -0.07% | [-9.51%, 8.99%] | [-3.92%, 5.51%] | -0.035 | 0.56% |
| F3_ROI / T6_2 / FBQ399_PCAL / main_35_70 / edge01 | 179 | 78 | 0.282 | 0.682 | 0.054 | 8.54% | [-21.88%, 36.62%] | [-13.38%, 41.46%] | 0.029 | 4.17% |
| F3_ROI / T6_2 / PROCESS_CAL / all / edge01 | 386 | 87 | 0.080 | 0.857 | 0.213 | 63.04% | [-14.29%, 107.92%] | [56.25%, 68.54%] | 0.079 | 42.39% |
| F3_ROI / T6_2 / PROCESS_CAL / main_35_70 / edge01 | 115 | 30 | 0.167 | 0.800 | 0.133 | 41.34% | [-57.26%, 81.35%] | [-100.00%, 68.54%] | 0.083 | 29.31% |
| F3_ROI / T6_2 / PROCESS_MICRO / all / edge01 | 776 | 182 | 0.088 | 0.438 | -0.161 | -27.84% | [-64.16%, 22.70%] | [-48.45%, 16.73%] | -0.053 | -8.15% |
| F3_ROI / T6_2 / PROCESS_MICRO / main_35_70 / edge01 | 195 | 54 | 0.167 | 0.667 | 0.093 | 16.28% | [-33.89%, 79.93%] | [-16.67%, 60.77%] | -0.045 | -12.88% |

## 6. Historical F1/F2 open-vs-close validation (odds_hist.db real-vig, ET slate_date)
Movement from opening book consensus to closing consensus:
| sport | pairs | events | line_move_rate | abs_line_move | mean_abs_p_move(c) | median_abs_p_move(c) | share>=1c | share>=1.5c | disp_open | disp_close |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 2281.0 | 98.0 | 0.303 | 0.383 | 2.54 | 1.40 | 0.612 | 0.477 | 0.0116 | 0.0122 |
| NFL | 2287.0 | 98.0 | 0.406 | 0.826 | 1.53 | 0.40 | 0.312 | 0.233 | 0.0101 | 0.0104 |
| NHL | 1543.0 | 100.0 | 0.032 | 0.032 | 1.48 | 0.51 | 0.331 | 0.220 | 0.0124 | 0.0111 |
By number of books quoted at open (thin vs liquid):
| books_at_open | pairs | mean_abs_p_move(c) | share>=1.5c | disp_open | disp_close |
|---|---|---|---|---|---|
| <=2 | 1604.0 | 2.12 | 0.311 | 0.0085 | 0.0092 |
| 3-4 | 1362.0 | 1.70 | 0.288 | 0.0109 | 0.0113 |
| 5+ | 3145.0 | 1.86 | 0.340 | 0.0119 | 0.0119 |
- 3-snapshot (open ~24h -> mid ~6h -> close ~10m) movement capture at mid: n=15990, mean_capture=-34.98%, median_capture=20.07%, mt_open_med=1439m, mt_mid_med=364m.
F1/F2 OOS OPEN real-vig consensus vs B1_market_close (closing real-vig consensus; positive d = open worse):
| fold | group | n | Brier_open | Brier_close(B1) | dBrier | dLL | CI_gid_dBrier | q_BH | open_worse_sig |
|---|---|---|---|---|---|---|---|---|---|
| F1 | POOLED | 1066 | 0.24325 | 0.24353 | -0.00028 | -0.00065 | [-0.00136, 0.00086] | 1.0000 | False |
| F1 | NBA | 662 | 0.24356 | 0.24426 | -0.00070 | -0.00151 | [-0.00226, 0.00086] | 1.0000 | False |
| F1 | NFL | 72 | 0.24432 | 0.24297 | 0.00135 | 0.00241 | [-0.00470, 0.00614] | 1.0000 | False |
| F1 | NHL | 332 | 0.24240 | 0.24220 | 0.00020 | 0.00040 | [-0.00082, 0.00129] | 1.0000 | False |
| F2 | POOLED | 5085 | 0.24726 | 0.24600 | 0.00125 | 0.00255 | [0.00047, 0.00199] | 0.0789 | False |
| F2 | NBA | 1152 | 0.24577 | 0.24168 | 0.00408 | 0.00829 | [0.00204, 0.00620] | 0.0217 | True |
| F2 | NFL | 3375 | 0.24790 | 0.24733 | 0.00057 | 0.00117 | [-0.00026, 0.00143] | 1.0000 | False |
| F2 | NHL | 558 | 0.24641 | 0.24690 | -0.00049 | -0.00100 | [-0.00144, 0.00035] | 1.0000 | False |
Historical OPEN_CAL (open real-vig + open-time dispersion/books/time) vs B1_market_close:
| fold | n | Brier_open_cal | Brier_B1 | dBrier | dLL | q_BH | pass_B1 |
|---|---|---|---|---|---|---|---|
| F2 | 5085 | 0.24837 | 0.24600 | 0.00236 | 0.00488 | 1.0000 | False |

## 7. Gates, verdict & interpretation
- Gates: {"F3_coverage_gate": true, "hist_open_vs_B1_open_worse_sig_cells": 1, "hist_open_cal_beats_B1_cells": 0, "F3_score_pass_mid": 0, "F3_score_pass_close": 0, "F3_score_pass_both_kalshi": 0, "F3_roi_pass_both_cluster": 0, "B1_market_close_F3_available": false, "strict_dual_baseline_certified": false, "kalshi_only_edge_signal": false, "kalshi_only_deployable_fix": false, "EDGE": false, "DEPLOYABLE_FIX": false, "verdict": "NO EDGE", "maker_diagnostic_only": true, "frozen_eval_present": true, "blind_recompute_result": "PROMOTE_OK"}.
- Verdict: **NO EDGE**. Kalshi-only pass flags: edge_signal=False, deployable_fix=False; strict dual-baseline gate is False because real-vig B1_market_close is unavailable for Dec-2026 F3 (and historical OPEN_CAL does not beat B1).
- Why it missed: F3 early signals did not show q<=0.05 OOS Brier+LogLoss improvement over BOTH contemporaneous and T-60m closing Kalshi mid and/or positive post-fee real-ask taker ROI with both gid+date CIs; historical real-vig opening lines are worse than B1 close (lag premise confirmed but not exploitable without real-vig B1 F3 baseline); maker shadow cache covers only 10 ET dates (<15).
- Next hypothesis: Capture live real-vig closing consensus (B1_market_close) for Dec-2026 F3 alongside quote_time_log and test whether thin-book early stale asks plus cross-book steam produce >=1.5c CLV before T-60m; target finer 5-10 minute snapshot cadence and injury-news timestamps for spread-widening signals.
- Limit: Historical Kalshi mid does not exist in local allowed inputs; F3 uses real Kalshi mid/asks, historical validation uses real-vig odds_hist open/close; real-vig B1_market_close is unavailable for Dec-2026 F3, so strict both-baseline EDGE/DEPLOYABLE_FIX cannot be certified.
- Limit: F3 quote_time_log snapshots are ~30-minute cadence; T-60m close reference is the nearest snapshot to 60 minutes (mean ~52m), with fallback to last pre-tip snapshot for 0.8% of tickers.
- Limit: Served model_p coverage at early windows is ~77% at T-12h..6h and T-6h..2h (missing on several OOS dates); microstructure models include has_model; process-only models use available-row subsets.
- Limit: Maker shadow cache covers 10 ET dates (<15) so maker fill-conditional results are diagnostic only and never qualify EDGE/DEPLOYABLE_FIX.
- Limit: SLQ-037 F3 p_cal covers ~49-70% of window rows and only 15 dates (ends Dec 22); missing rows are excluded from FBQ399_PCAL arms.
- Limit: Historical 2023-24 odds_hist prop snapshots include only near-tip quotes (no early open >T-60m), so F1 open-vs-close validation is evaluated on the F1 test season (2024-25) and F1 OPEN_CAL model calibration is skipped cleanly (no 2023-24 early-open training rows); F2 OPEN_CAL trains on 2024-25 early opens.

## 8. Artifacts, frozen verification & guardrails
- Artifacts: `fbq614_kalshi_early_vs_close_lag.py`, `fbq614_kalshi_early_vs_close_lag.json`, `fbq614_kalshi_early_vs_close_lag.md`, `fbq614_kalshi_early_vs_close_lag_preds.parquet` (OOS T-4h primary model rows=8506); MASTER_FINDINGS 5-line summary appended.
- frozen_evaluator: variant=F3_NBA_MICRO_FULL_T4h_oos, metrics={"n": 8506, "brier": 0.13470581519578168, "brier_model": 0.13470581519578168, "brier_market": 0.13476513049612038, "brier_skill_vs_market": 0.0004401383363807909, "log_loss": 0.43177079351268305, "ece_10bin": 0.010544185200986468, "roi_pre_fee": -0.0732163476388407, "roi_post_fee": -0.11427758892265558, "hit_rate": 0.3953679755466729, "p_value_roi_post_fee_le0": 1.0}.
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 8506, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-11 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 8506, "claimed": 8506.0, "units": "count", "recomputed": 8506, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.13470581519578168, "claimed": 0.13470581519578168, "units": "fraction", "recomputed": 0.13470581519578168, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.43177079351268305, "claimed": 0.43177079351268305, "units": "fraction", "recomputed": 0.43177079351268305, "diff": 0.0, "sta.
- Guardrails: read-only SQLite URI mode=ro (odds_hist); no writes to any DB; no live wiring/bets/API/secrets; translated_main_fair used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; exact ceil fees; maker sim diagnostic-only; temp frozen/blind CSVs deleted; probe scripts removed; no git push.
