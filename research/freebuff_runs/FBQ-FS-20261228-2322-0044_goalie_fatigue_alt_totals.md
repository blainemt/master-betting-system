# FBQ-FS-20261228-2322-0044 — Goalie fatigue alt totals (new variants, NHL real alt odds + Dec-2026 Kalshi real asks)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** 2026-12-29T03:18:35-05:00  |  **Seed:** 20261228  |  **Bootstrap B:** 2000  |  **Primary new variant:** `N17_rest_le2_sa25`

Scope: hypothesis family `goalie_fatigue_alt_totals` (focus sport ALL -> goalie-specific mechanism is NHL only; no other sport has goalies). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files were written under `research/freebuff_runs/`.

## 1. Bottom line
- **18 new preregistered variants (N1..N18) plus 2 prior anchor controls (V0, V9) were tested walk-forward** on real sportsbook alternate-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Of **840 formal+diagnostic ledger rows (616 formal tests)**, **0** survive BH q<=0.05 by game or date; Holm = 0; family-wise BH = 0. Six formal cells have uncorrected p_gid<0.05, all q_bh=1.0.
- **New fatigue interactions and controls add no OOS calibration skill.** Primary `N17_rest_le2_sa25` coefficient estimates are tiny (-0.0538 F1, +0.0004 F2, +0.0039 F3); dBrier vs B1/Kalshi mid is +2.5e-06 (F1), +9.3e-07 (F2), +7.34e-06 (F3), all CIs cross 0 (p>=0.14). The best formal F3 dBrier (N14) is +0.000263 with CI crossing 0, q=1.0.
- **ROI is negative or insignificant.** Primary N17 real-price ROI is negative on all over and under cells in F1/F2 and on all/near-main F3 cells. F3 primary all-over: n=369 tickers / 42 games / 15 ET dates, hit 58.8%, post-fee ROI -1.97% (gid CI [-13.11%, +8.91%], p=0.63). F3 near-main over: +4.47% (CI [-14.47%, +23.74%], p=0.32), q=1.0. A few small uncorrected positives (e.g., N16 F3 below-main over +3.95%, p=0.018, q=1.0; V0 F1 below-main over +4.58%, p=0.024, q=1.0) do not survive multiplicity and have wide CIs.
- **Near-miss lines and the inverse UNDER side show no fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 23.39% vs 23.09% (diff +0.29pp, p=0.40), F2 19.48% vs 19.62% (diff -0.15pp, p=0.52), F3 21.14% vs 19.92% (diff +1.22pp, p=0.29). Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False) that inflate both sides; the inverse UNDER side is not positive after real prices/fees (F3 near-miss under -0.51%, F3 all-under -6.70%).
- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows**; no maker ROI/EDGE claim is made. Diagnostic on available NHL KXNHLPTS shadow legs only (6 dates, 564 rows): fill_rate 0.172, y_all 0.500, y_fill 0.351, adverse_vs_all -0.149, roi_fill_ceil -15.3% (under 15 dates).
- **Frozen evaluator + blind recompute:** F3 primary (N17) 2,264 side rows / 17 ET dates: hit 50.0%, post-fee ROI -6.27% (cluster CI [-15.93%, +4.74%], p(ROI<=0)=0.881), Brier model 0.140068 vs ask 0.140106 (skill +0.00027), logloss 0.43402, ECE 0.00919; blind recompute reproduces all 9 claims exactly, split CLEAN, result `PROMOTE_OK` (mechanical promotion-edge PASS only because Brier is 0.000037 below the ask price; vs Kalshi mid dBrier is +0.000007 with CI crossing 0 and ROI is strongly negative -> NO EDGE).

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **3,932** regular-season games, seasons {'2024-25': 1312, '2025-26': 1312, '2023-24': 1308}, dates 2023-10-10..2026-04-16; closing real-vig anchors `close_tot`/`close_p_over` from `games_analysis.pkl`; zero `translated_main_fair` rows loaded.
- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **22,670 game-line rows / 2,547 games** in {'2025-26': 12628, '2024-25': 10042} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **1,132 total tickers / 129 games / 17 ET dates (2026-12-03..2026-12-26)**; full panel 1,648 rows, markets {'total': 1132, 'spread': 516}. Feature coverage: date_mismatch=0, goalie_merge_ok=1.0, fatigue_any_share=0.046512, conf_ticker_share=0.166869.
- **Global F3 audit <= 2026-12-26:** quote_time_log 3,087,642 rows / 68,254 legs / 1,094 games / 24 ET dates; results.jsonl 34,399 rows / 24 settled dates; full 15+ date / 23k+ leg gate = **True**. (Files after 2026-12-26 excluded from analysis.)

### Leakage / validity guards
- Workload features are strictly prior starts (sorted by starter,date with shift(1)); no same-game or post-game information.
- ET `slate_date` joins everywhere: historical dates from `games_analysis` ET; F3 `sd` from `game_start_utc` converted to America/New_York; alt-odds `et_date` from `commence_time` converted to ET. No raw UTC `[:10]` slicing on box-score JSON; F3 date_mismatch=0.
- 2023-24 goalie workload uses `team_games.pkl` goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache), so F1 train sees a somewhat wider high-SA tail (documented limitation).
- No `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.

## 3. Variants tested (pre-registered; all counted in ledger)
| id | definition | F1/F2/F3 test trigger games |
|---|---|---|
| `V0_baseline_ge35_le2` | ANCHOR (prior 0020 baseline): either starter prev SA>=35 and rest<=2 | 103/89/6 |
| `V9_lowsv_rest2` | ANCHOR (prior 0020 primary): either starter rest<=2, prev SA>=25, prior3 save%<0.90 | 181/208/20 |
| `N1_both_rest_le2` | both starters rest<=2 (symmetric short rest) | 104/113/10 |
| `N2_one_tired_one_fresh5` | min starter rest<=2 and max starter rest>=5 (asymmetric tired vs fresh) | 230/239/25 |
| `N3_rest_diff_ge3` | abs(gw_prev_rest_home - gw_prev_rest_away) >= 3 (starter rest asymmetry) | 525/495/48 |
| `N4_shortrest_teamb2b` | either starter rest<=2 AND team b2b_any | 104/109/10 |
| `N5_shortrest_coldsv3` | either starter rest<=2 AND prior3 save%<0.88 | 154/213/16 |
| `N6_shortrest_hotsv3` | either starter rest<=2 AND prior3 save%>=0.92 (hot-goalie short-rest control) | 245/179/20 |
| `N7_shortrest_gsaa_neg` | either starter rest<=2 AND prior1 GSAA<-0.5 | 202/216/16 |
| `N8_sa5_31_rest2` | either starter mean last-5 SA>=31 AND rest<=2 | 115/87/6 |
| `N9_sa2_32_lowsp` | either starter mean last-2 SA>=32 AND prev save%<0.90 | 30/29/4 |
| `N10_sev_sum_ge8` | sum of both starters fatigue severity >=8 | 46/44/5 |
| `N11_sa3_31_rest2` | either starter mean last-3 SA>=31 AND rest<=2 | 130/115/11 |
| `N12_anti_rest4_ge35` | ANTI-CONTROL: either starter rest>=4 AND prev SA>=35 (fresh after heavy load) | 205/190/17 |
| `N13_anti_rest2_lowsa` | ANTI-CONTROL: either starter rest<=2 AND prev SA<=20 (tired but light workload) | 92/121/10 |
| `N14_rest_le2_hotsp` | either starter rest<=2 AND prev SA>=25 AND prev save%>=0.91 (inverse of V9 primary) | 277/228/21 |
| `N15_rest_le3_ge35` | either starter rest<=3 AND prev SA>=35 (relaxed rest baseline) | 178/156/12 |
| `N16_both_rest_le3` | both starters rest<=3 | 311/324/25 |
| `N17_rest_le2_sa25` | PRIMARY: either starter rest<=2 AND prev SA>=25 (short rest + moderate workload) | 452/426/42 |
| `N18_sa38_rest4` | either starter prev SA>=38 AND rest<=4 | 125/106/11 |

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. F1/F2 alternative-line probabilities use the B1 market-close empirical residual model; the variant adjustment is a 1-feature L2 logistic offset on logit(B1), fit only on training tickers (fair B1 0.10-0.90). ROI universes: all, near_main (|line-main|<=1.0), above_main (line-main>=1.5), below_main (line-main<=-1.5); both OVER and inverse UNDER sides.

## 4. Out-of-sample results
### 4a. Descriptive total-goal effect and calibration (all variants)
| variant | F1 trig | F1 mean-total diff [CI] p | F2 trig | F2 diff [CI] p | F3 trig | F3 diff [CI] p |
|---|---:|---|---:|---|---:|---|
| `V0_baseline_ge35_le2` | 103 | +0.386 [-0.38,0.40] p=0.9665 | 89 | -0.260 [-0.50,0.50] p=0.9575 | 6 | +0.085 [-2.19,2.31] p=0.9465 |
| `V9_lowsv_rest2` | 181 | +0.002 [-0.35,0.36] p=0.9745 | 208 | -0.050 [-0.33,0.34] p=0.9985 | 20 | +0.333 [-0.90,0.86] p=0.9845 |
| `N1_both_rest_le2` | 104 | -0.192 [-0.41,0.42] p=0.9995 | 113 | -0.171 [-0.45,0.48] p=0.9825 | 10 | +0.739 [-1.30,1.24] p=0.9305 |
| `N2_one_tired_one_fresh5` | 230 | +0.303 [-0.32,0.32] p=0.9835 | 239 | +0.196 [-0.32,0.33] p=0.9785 | 25 | -0.668 [-0.96,0.99] p=0.9995 |
| `N3_rest_diff_ge3` | 525 | +0.069 [-0.26,0.25] p=0.9965 | 495 | +0.186 [-0.26,0.26] p=0.9855 | 48 | -0.501 [-0.82,0.84] p=0.9985 |
| `N4_shortrest_teamb2b` | 104 | -0.286 [-0.41,0.45] p=0.9775 | 109 | +0.203 [-0.46,0.49] p=0.9915 | 10 | +0.522 [-1.25,1.25] p=0.9705 |
| `N5_shortrest_coldsv3` | 154 | +0.034 [-0.35,0.36] p=0.9775 | 213 | -0.096 [-0.34,0.34] p=0.9815 | 16 | +0.022 [-1.24,1.08] p=0.9365 |
| `N6_shortrest_hotsv3` | 245 | +0.116 [-0.33,0.32] p=0.9845 | 179 | -0.210 [-0.35,0.37] p=0.9445 | 20 | +0.333 [-1.18,1.26] p=0.9965 |
| `N7_shortrest_gsaa_neg` | 202 | -0.119 [-0.33,0.32] p=0.9775 | 216 | -0.149 [-0.29,0.34] p=0.9795 | 16 | -0.478 [-1.11,1.14] p=0.9855 |
| `N8_sa5_31_rest2` | 115 | -0.232 [-0.39,0.42] p=0.9815 | 87 | -0.198 [-0.44,0.49] p=0.9915 | 6 | +1.309 [-2.72,2.58] p=0.9865 |
| `N9_sa2_32_lowsp` | 30 | -0.117 [-0.68,0.71] p=0.9795 | 29 | -0.683 [-0.84,0.90] p=0.9925 | 4 | +1.116 [-2.04,2.49] p=0.9615 |
| `N10_sev_sum_ge8` | 46 | +0.164 [-0.60,0.57] p=0.9815 | 44 | -0.074 [-0.68,0.65] p=0.9965 | 5 | +0.397 [-2.70,2.69] p=0.9945 |
| `N11_sa3_31_rest2` | 130 | +0.209 [-0.40,0.39] p=0.9715 | 115 | -0.078 [-0.45,0.47] p=0.9715 | 11 | +1.033 [-1.62,1.62] p=0.9905 |
| `N12_anti_rest4_ge35` | 205 | +0.153 [-0.34,0.36] p=0.9525 | 190 | -0.088 [-0.35,0.33] p=0.9835 | 17 | -0.482 [-1.17,1.19] p=0.9765 |
| `N13_anti_rest2_lowsa` | 92 | +0.053 [-0.45,0.42] p=0.9975 | 121 | -0.125 [-0.42,0.44] p=1.0000 | 10 | -1.104 [-1.88,1.78] p=0.9825 |
| `N14_rest_le2_hotsp` | 277 | +0.314 [-0.32,0.33] p=0.9905 | 228 | +0.155 [-0.32,0.35] p=0.9995 | 21 | +0.467 [-0.94,1.00] p=0.9905 |
| `N15_rest_le3_ge35` | 178 | +0.297 [-0.33,0.34] p=0.9895 | 156 | -0.135 [-0.36,0.39] p=0.9675 | 12 | +0.090 [-1.52,1.49] p=0.9855 |
| `N16_both_rest_le3` | 311 | -0.131 [-0.28,0.28] p=0.9975 | 324 | -0.247 [-0.28,0.30] p=0.9875 | 25 | +0.920 [-0.97,0.98] p=0.9935 |
| `N17_rest_le2_sa25` | 452 | +0.147 [-0.26,0.27] p=0.9605 | 426 | +0.007 [-0.25,0.26] p=0.9515 | 42 | +0.156 [-0.88,0.88] p=0.9795 |
| `N18_sa38_rest4` | 125 | -0.045 [-0.41,0.43] p=0.9755 | 106 | -0.071 [-0.42,0.44] p=0.9735 | 11 | +0.636 [-1.49,1.33] p=0.9835 |

Direction is unstable: primary N17 diff is +0.147 (F1), +0.007 (F2), +0.156 (F3), all CIs wide and p>0.95. Anti-controls N12 (fresh after heavy load) and N13 (tired after light load) show no stable opposite effect either.

### 4b. Calibration (Brier / log-loss and ECE) — primary and anchors
| fold | variant | n tickers | coef b | Brier baseline | Brier model | dBrier | dBrier 95% CI (gid) | p | ECE baseline | ECE model |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| F1 | `V0_baseline_ge35_le2` | 7872 | 0.1169 | 0.18786 | 0.18775 | +0.000114 | [-0.00010,0.00032] | 0.1589 | 0.0180 | 0.0197 |
| F1 | `V9_lowsv_rest2` | 7872 | -0.1413 | 0.18786 | 0.18782 | +0.000041 | [-0.00032,0.00041] | 0.4053 | 0.0180 | 0.0150 |
| F1 | `N17_rest_le2_sa25` | 7872 | -0.0538 | 0.18786 | 0.18786 | +0.000002 | [-0.00021,0.00023] | 0.4838 | 0.0180 | 0.0154 |
| F2 | `V0_baseline_ge35_le2` | 7872 | 0.1903 | 0.18275 | 0.18288 | -0.000131 | [-0.00046,0.00019] | 0.7856 | 0.0162 | 0.0153 |
| F2 | `V9_lowsv_rest2` | 7872 | -0.0822 | 0.18275 | 0.18287 | -0.000117 | [-0.00034,0.00011] | 0.8386 | 0.0162 | 0.0186 |
| F2 | `N17_rest_le2_sa25` | 7872 | 0.0004 | 0.18275 | 0.18275 | +0.000001 | [-0.00000,0.00000] | 0.1414 | 0.0162 | 0.0162 |
| F3 | `V0_baseline_ge35_le2` | 785 | 0.1092 | 0.18298 | 0.18300 | -0.000025 | [-0.00060,0.00060] | 0.5352 | 0.0207 | 0.0242 |
| F3 | `V9_lowsv_rest2` | 785 | -0.0609 | 0.18298 | 0.18324 | -0.000265 | [-0.00076,0.00021] | 0.8706 | 0.0207 | 0.0219 |
| F3 | `N17_rest_le2_sa25` | 785 | 0.0039 | 0.18298 | 0.18297 | +0.000007 | [-0.00004,0.00005] | 0.3763 | 0.0207 | 0.0211 |

Real-price calibration comparison (all variants had near-zero model adjustment):
- F1 real alt rows (n=9,989, primary): batch Brier market consensus 0.153546 vs B1 0.153685 vs model 0.153662; logloss market 0.471593 vs B1 0.470615 vs model 0.470604.
- F2 real alt rows (n=10,243, primary): batch Brier market consensus 0.148731 vs B1 0.149058 vs model 0.149058; logloss market 0.459431 vs B1 0.459408 vs model 0.459406.
- F3 KXNHLTOTAL tickers (n=785, primary): Brier Kalshi mid 0.182978 vs model 0.182970; logloss mid 0.548228 vs model 0.548217; ECE mid 0.02073 vs model 0.02114. Calibration bins for N17 are roughly monotonic (e.g., bin 0.1 mean_p 0.159 vs y 0.168; bin 0.8 mean_p 0.853 vs y 0.857) but no improvement over market mid.

### 4c. Out-of-sample real-price ROI (primary N17; OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All cells have BH q=1.0.
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | all | over | 3438 | 433 | 150 | 0.503 | -7.57% | [-15.68%, +0.98%] | 0.9635 |
| F1 | all | under | 3438 | 433 | 150 | 0.497 | -14.06% | [-20.71%, -7.03%] | 1.0000 |
| F1 | near_main | over | 1299 | 433 | 150 | 0.499 | -6.12% | [-14.29%, +1.94%] | 0.9350 |
| F1 | near_main | under | 1299 | 433 | 150 | 0.501 | -2.54% | [-10.99%, +5.85%] | 0.7146 |
| F2 | all | over | 4087 | 418 | 139 | 0.433 | -7.78% | [-20.05%, +5.39%] | 0.8871 |
| F2 | all | under | 4087 | 418 | 139 | 0.567 | -6.90% | [-14.85%, +1.85%] | 0.9435 |
| F2 | near_main | over | 1250 | 418 | 139 | 0.513 | -3.89% | [-12.18%, +4.17%] | 0.8241 |
| F2 | near_main | under | 1250 | 418 | 139 | 0.487 | -7.94% | [-16.20%, +0.09%] | 0.9730 |
| F3 | all | over | 369 | 42 | 15 | 0.588 | -1.97% | [-13.11%, +8.91%] | 0.6282 |
| F3 | all | under | 369 | 42 | 15 | 0.412 | -6.70% | [-21.39%, +8.51%] | 0.7961 |
| F3 | near_main | over | 117 | 42 | 15 | 0.667 | +4.47% | [-14.47%, +23.74%] | 0.3158 |
| F3 | near_main | under | 117 | 42 | 15 | 0.333 | -19.07% | [-48.68%, +10.62%] | 0.8986 |

Line-regime cells above/below main are in the ledger and JSON. The best formal uncorrected ROI cells are all small-sample F3/F1 rungs that fail multiplicity: N16 F3 below_main over n=75 ROI +3.95% (p=0.018, q=1.0); V0 F1 below_main over n=230 ROI +4.58% (p=0.024, q=1.0); N11 F1 below_main over n=289 ROI +4.11% (p=0.025, q=1.0); N2 F3 above_main under n=75 ROI +10.79% (p=0.042, q=1.0); N9 F2 near_main under n=87 ROI +27.51% (p=0.044, q=1.0). None has CI strictly above 0 and none survives BH/Holm.

### 4d. Near-miss lines and inverse side (primary N17; trigger vs non-trigger)
| fold | group | n lines | near-miss share | just-miss over | just-make over | near-miss over hit | near-miss over ROI* | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | trigger | 3438 | +23.39% | +11.55% | +11.84% | +50.62% | +24.92% | +24.99% |
| F1 | non_trigger | 6604 | +23.09% | +11.49% | +11.60% | +50.23% | +22.49% | +33.89% |
| F2 | trigger | 4087 | +19.48% | +9.84% | +9.64% | +49.50% | +53.96% | +46.33% |
| F2 | non_trigger | 8541 | +19.62% | +9.79% | +9.83% | +50.12% | +59.73% | +25.87% |
| F3 | trigger | 369 | +21.14% | +10.57% | +10.57% | +50.00% | -8.02% | -0.51% |
| F3 | non_trigger | 763 | +19.92% | +9.83% | +10.09% | +50.66% | -9.79% | +2.08% |

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (formal=False): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss share difference (trigger minus non-trigger): F1 +0.29pp (CI [-0.43,+0.99]pp, p=0.40), F2 -0.15pp (CI [-0.56,+0.27]pp, p=0.52), F3 +1.22pp (CI [-1.05,+3.30]pp, p=0.29) -> no fatigue interaction. Across all variants, the largest diagnostic near-miss share difference is N8 F1 +1.34pp (p=0.004, formal=False); it is not in the formal multiplicity family.

### 4e. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary N17, 2,264 side rows / 17 ET dates): hit +50.00%, ROI pre-fee -2.55%, ROI post-fee -6.27% (cluster 95% CI [-15.93%, +4.74%], p(ROI<=0)=0.8806), Brier model 0.140068 vs ask 0.140106 (skill 0.000266), logloss 0.43402, ECE 0.00919, label_sanity OK.
- Blind recompute: **PROMOTE_OK**, reproduction_ok=True, promotion_edge=PASS, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}, n_recomputed=2264; all 9 numeric claims MATCH exactly (diff 0). The mechanical PROMOTE_OK only reflects the tiny +0.000037 Brier edge vs the ask price (ask is a cost, not no-vig fair); against Kalshi mid the primary dBrier is +7.34e-06 with 95% CI crossing 0 (p=0.38), and post-fee ROI is strongly negative. No economic edge.

## 5. Multiplicity ledger and gates
- Ledger rows: **840** (formal **616**; by family: {'ROI': 480, 'NEAR_MISS': 180, 'CALIB': 120, 'DESC': 60}). Non-formal rows are low-support cells (n<20 or <10 games) and ex-post near-miss diagnostics.
- BH q<=0.05 by gid: **0**; by date: **0**; Holm: **0**; family-wise BH: **0**. Six formal cells have uncorrected p_gid<0.05 (listed in 4c/4a), all q_bh=1.0.
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed).

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9989 rows total, 564 NHL rows, series {'KXNHLPTS': 564}; zero overlap with the 1132 KXNHLTOTAL tickers -> **maker_claim_allowed=False**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n=564, games=33, dates=6, fill_rate=0.172, y_all=0.500, y_fill=0.351, adverse_vs_all=-0.149, roi_fill_ceil=-15.32%. Not a maker claim for alt totals; under 15 dates.

## 7. Why it missed / Next hypothesis
- **Why it missed:** goalie workload fatigue and short-rest interactions are either already embedded in the total/alt-total price or their effect on total goals is tiny relative to hockey variance (~2.3 goal residual sd). Point estimates flip sign across seasons; real-price ROI is negative after vig/fee; F3 trigger samples (4-48 games; primary 42) cannot power a 15-date/50-bet conclusion; near-miss shares do not differ by trigger; near-miss ROI is selection-biased; inverse UNDER is not positive.
- **Next hypothesis:** (1) combine goalie fatigue with opponent high-danger chance quality / confirmed backup surprise in a larger forward multi-month alt-total panel, tested against real Kalshi asks and shadow maker fill sim once KXNHLTOTAL shadow rows exist; (2) test cross-market relative value between KXNHLTOTAL and KXNHLSPREAD when a fatigue/backup starter is confirmed, rather than a directional total trigger; (3) the small below_main OVER rung cells (e.g., N16 F3 +3.95%, p=0.018) are not multiplicity survivors but merit a powered preregistered follow-up with a longer F3 window.

## 8. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus are available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; new-variant triggers span 4-48 games (primary N17 has 42 games and 15 ET dates). Above/below-main alt-rung subsets can be very small (10-25 games) and underpowered.
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit-rate differences by trigger group are informative.
- Historical 2024-25/2025-26 real alt odds came from fbq797_nhl_alts_raw.parquet (4-7 books; latest pre-tip snapshot per book, best price across books, half-integer lines only); 2023-24 has no alt odds so F1 training uses B1 close-anchor residual distribution only.
- F3 quote_time_log parquet logs and research/forward_tracker/results.jsonl include files through 2026-12-27..30; all analyses were cut to <= 2026-12-26. Full gate (15+ ET dates, 23k+ legs) passes both full and <= 2026-12-26 audit.
- shadow_sim.parquet contains zero KXNHLTOTAL rows; fill-conditional maker adverse selection cannot be evaluated for this target panel and no maker ROI/EDGE claim is made. Diagnostic on available NHL KXNHLPTS shadow legs (6 dates) is not a maker claim.
- 2023-24 goalie workload uses team_games.pkl goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache); mean goalie_sa and >=35 SA share are somewhat higher than 2024-26 cache, so F1 training sees a wider high-shot tail.
- Blind recompute returns PROMOTE_OK mechanically because brier_skill_vs_market vs the ask price is +0.00027 (>0); vs Kalshi mid the model dBrier is +0.000007 with 95% CI crossing 0 (p=0.38) and post-fee ROI is -6.27%, so this is not an economic edge.
- No SQLite/database was opened; no translated_main_fair rows used; no live model code edited; no bets or APIs; no git commit/push.

## 9. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:

- Report: `research/freebuff_runs/FBQ-FS-20261228-2322-0044_goalie_fatigue_alt_totals.md`
- Compact results JSON: `research/freebuff_runs/FBQ-FS-20261228-2322-0044_goalie_fatigue_alt_totals.json`
- Ledger CSV: `research/freebuff_runs/FBQ-FS-20261228-2322-0044_goalie_fatigue_alt_totals_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/FBQ-FS-20261228-2322-0044_goalie_fatigue_alt_totals_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/`
  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/analysis_goalie_fatigue_alt_totals_v2.py` (Agent37 main analysis)
  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/coverage_audit.py`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/coverage_audit.json`
  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/maker_sim_check.py`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/maker_sim.json`
  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/results.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/ledger.csv`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/variant_summary.csv`
  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/agent37_run.log`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/agent37_run2.log`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/preds_sha256.txt`
  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/eval_f3_primary.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/blind_claims.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/blind_result.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/frozen_eval_stdout.json`
  - `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/hist_games.parquet`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/hist_alt_totals.parquet`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/f3_panel.parquet`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/coverage_audit.json`, `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs/maker_sim.json`
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261228_2322_0044_work/coverage_audit.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261228_2322_0044_work/analysis_goalie_fatigue_alt_totals_v2.py --input research/freebuff_runs/fbq_fs_20261228_2322_0044_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261228_2322_0044_work/a37_out2`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261228-2322-0044 --variant-id FBQGFAT2_F3_N17_rest_le2_sa25 --family goalie_fatigue_alt_totals --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261228_2322_0044_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump was deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 recorded in `research/freebuff_runs/fbq_fs_20261228_2322_0044_work/preds_sha256.txt`); no raw prediction parquet/CSV retained.

