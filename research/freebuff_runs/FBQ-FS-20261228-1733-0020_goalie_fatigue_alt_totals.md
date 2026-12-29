# FBQ-FS-20261228-1733-0020 — Goalie fatigue alt totals (NHL real alt odds + Dec-2026 Kalshi real asks)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** 2026-12-28T21:32:19-05:00  |  **Seed:** 20261228  |  **Bootstrap B:** 2000  |  **Primary new variant:** `V9_lowsv_rest2`

Scope: hypothesis family `goalie_fatigue_alt_totals` (focus sport ALL -> goalie-specific mechanism is NHL only; no other sport has goalies). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files under `research/freebuff_runs/`.

## 1. Bottom line
- **No goalie-fatigue alt-total variant is a demonstrable edge.** All 16 pre-registered variants were tested walk-forward on real sportsbook alternate-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Of **213 formal tests**, **0** have uncorrected cluster-bootstrap p<0.05 by game or date; BH q<=0.05 = 0 on both clusters; Holm = 0.
- **Model adjustment adds no OOS calibration skill.** Variant coefficient estimates are tiny; dBrier/dLogLoss vs the B1 market-close anchor are near zero and CIs cross 0 in both historical folds. Real sportsbook no-vig consensus / Kalshi mid also beats the models on Brier in F2 and F3.
- **ROI is negative or insignificant.** All formal real-ask/sportsbook ROI cells have CIs spanning zero or negative point estimates; no cell passes BH or the 15-ET-date floor. F3 trigger subsets are too small (e.g., primary V9 has 20 games on 9 dates; baseline V0 only 6 games).
- **Near-miss lines show no fatigue interaction.** Ex-post near-miss shares are essentially equal for trigger vs non-trigger (e.g., F1 V9 23.8% vs 23.1%; F2 19.5% vs 19.6%; F3 23.1% vs 19.8%); inverse (UNDER) side is not positive after real prices/fees. Near-miss ROI subsets are marked diagnostic only because selecting |final total - line|=0.5 after the game is selection-biased and inflates both sides.
- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows**; no maker ROI/EDGE claim is made. Diagnostic on available NHL KXNHLPTS shadow legs only (6 dates).
- **Frozen evaluator + blind recompute:** F3 primary (V9) 2,264 side rows / 17 ET dates: hit 50.0%, post-fee ROI -6.27%, Brier skill vs market -0.00108; blind recompute `REPRO_OK_NO_EDGE` (split CLEAN).

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **3,932** regular-season games, seasons {'2024-25': 1312, '2025-26': 1312, '2023-24': 1308}, dates 2023-10-10..2026-04-16; fatigue-any share 0.0893. Closing real-vig anchors `close_tot`/`close_p_over` from `games_analysis.pkl`; zero `translated_main_fair` rows loaded.
- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **22,670 game-line rows / 2,547 games** in {'2025-26': 12628, '2024-25': 10042} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL/KXNHLSPREAD from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **1,648 tickers / 129 games / 17 ET dates (2026-12-03..2026-12-26)**; total market 1132 tickers, spread 516. Feature merge ok, date_mismatch=0, fatigue_any share 0.0467.
- **Global F3 audit <= 2026-12-26:** quote_time_log 3,087,642 rows / 68,254 legs / 1,094 games / 24 ET dates; results.jsonl 34,399 rows / 24 settled dates; full 15+ date/23k+ leg gate = **True**. (Files after 2026-12-26 were excluded from analysis.)
- Confirmed pre-tip starter extraction exists (77 team rows/52 games across near_tip+DFO) but was not used as a trigger arm here; historical and F3 trigger definitions use causal prior-start boundary workload from box/goalie logs.

### Leakage / validity guards
- Workload features are strictly prior starts (sorted by starter,date with shift(1)); no same-game or post-game information.
- ET `slate_date` joins everywhere: historical dates from `games_analysis` ET; F3 `sd` from `game_start_utc` converted to America/New_York; alt-odds `et_date` from `commence_time` converted to ET. No raw UTC `[:10]` slicing on box-score JSON; F3 date_mismatch=0.
- 2023-24 goalie workload uses `team_games.pkl` goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache), so F1 train sees a somewhat wider high-SA tail (documented limitation).
- No `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.

## 3. Variants tested (pre-registered; all counted in ledger)
| id | definition | F1/F2/F3 test trigger games |
|---|---|---|
| `V0_baseline_ge35_le2` | either starter: prev start shotsAgainst>=35 and rest<=2 (FBQ-690 baseline) | 103/89/6 |
| `V1_ge35_rest3p` | either starter: prev SA>=35 and rest>=3 (workload-only control) | 275/248/22 |
| `V2_short_rest_le2` | either starter: rest<=2 (short-rest-only control) | 616/631/59 |
| `V3_b2b_le1` | either starter: rest<=1 (back-to-back only) | 28/35/5 |
| `V4_b2b_sa30` | either starter: rest<=1 and prev SA>=30 | 6/10/2 |
| `V5_sa3_100_rest2` | either starter: mean last-3 SA>=33.33 (sum>=100) and rest<=2 | 54/39/6 |
| `V6_sa3_105_rest1` | either starter: mean last-3 SA>=35 (sum>=105) and rest<=1 | 0/2/0 |
| `V7_ge40_rest3` | either starter: prev SA>=40 and rest<=3 | 53/46/4 |
| `V8_ge38_rest1` | either starter: prev SA>=38 and rest<=1 | 1/0/0 |
| `V9_lowsv_rest2` | PRIMARY: either starter: rest<=2 and prev SA>=25 and prior 3-start save%<0.90 | 181/208/20 |
| `V10_gsaa_neg_rest2` | either starter: rest<=2 and prior 3-start GSAA<-1.0 | 191/260/20 |
| `V11_severity_ge8` | either starter: fatigue severity>=8 (clipped prev SA-30 * rest_inv for prev SA>=35) | 45/44/5 |
| `V12_both_fatigued` | both starters meet V0 baseline fatigue | 3/2/0 |
| `V13_sa2_32_rest2` | either starter: mean last-2 SA>=32 and rest<=2 | 127/98/14 |
| `V14_highsa3_ge2_rest2` | either starter: >=2 of last 3 starts with SA>=35 and rest<=2 | 46/30/4 |
| `V15_anti_rest4_lowsa` | ANTI-CONTROL: either starter: rest>=4 and prev SA<=25 | 502/515/53 |

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. F1/F2 alternative-line probabilities use B1 market-close empirical residual model; variant adjustment is a 1-feature L2 logistic offset on logit(B1), fit only on training tickers (fair B1 0.10-0.90).

## 4. Out-of-sample results
### 4a. Descriptive total-goal effect (trigger minus non-trigger games)
| fold | variant | trigger games | mean total diff | 95% CI (gid) | p (gid) |
|---|---|---:|---:|---|---:|
| F1 | `V0_baseline_ge35_le2` | 103 | 0.386 | [-0.390, 0.392] | 0.9975 |
| F1 | `V1_ge35_rest3p` | 275 | 0.146 | [-0.299, 0.300] | 0.9535 |
| F1 | `V2_short_rest_le2` | 616 | 0.010 | [-0.265, 0.259] | 0.9755 |
| F1 | `V5_sa3_100_rest2` | 54 | 0.128 | [-0.582, 0.643] | 0.9845 |
| F1 | `V9_lowsv_rest2` | 181 | 0.002 | [-0.366, 0.351] | 0.9605 |
| F1 | `V11_severity_ge8` | 45 | 0.169 | [-0.574, 0.618] | 0.9665 |
| F1 | `V13_sa2_32_rest2` | 127 | 0.338 | [-0.387, 0.395] | 0.9805 |
| F1 | `V15_anti_rest4_lowsa` | 502 | 0.150 | [-0.267, 0.275] | 0.9805 |
| F2 | `V0_baseline_ge35_le2` | 89 | -0.260 | [-0.482, 0.506] | 0.9965 |
| F2 | `V1_ge35_rest3p` | 248 | -0.064 | [-0.288, 0.304] | 0.9545 |
| F2 | `V2_short_rest_le2` | 631 | -0.040 | [-0.242, 0.256] | 0.9985 |
| F2 | `V5_sa3_100_rest2` | 39 | -0.367 | [-0.806, 0.806] | 0.9615 |
| F2 | `V9_lowsv_rest2` | 208 | -0.050 | [-0.320, 0.351] | 0.9955 |
| F2 | `V11_severity_ge8` | 44 | -0.074 | [-0.628, 0.653] | 0.9665 |
| F2 | `V13_sa2_32_rest2` | 98 | -0.153 | [-0.477, 0.509] | 0.9715 |
| F2 | `V15_anti_rest4_lowsa` | 515 | 0.183 | [-0.259, 0.261] | 0.9925 |
| F3 | `V0_baseline_ge35_le2` | 6 | 0.085 | [-2.358, 2.442] | 0.9515 |
| F3 | `V1_ge35_rest3p` | 22 | -0.176 | [-1.107, 1.101] | 0.9555 |
| F3 | `V2_short_rest_le2` | 59 | -0.303 | [-0.838, 0.816] | 0.9475 |
| F3 | `V5_sa3_100_rest2` | 6 | 0.959 | [-2.678, 2.606] | 0.9635 |
| F3 | `V9_lowsv_rest2` | 20 | 0.333 | [-0.847, 0.856] | 0.9695 |
| F3 | `V11_severity_ge8` | 5 | 0.397 | [-2.753, 2.823] | 0.9815 |
| F3 | `V13_sa2_32_rest2` | 14 | 0.973 | [-1.501, 1.574] | 0.9995 |
| F3 | `V15_anti_rest4_lowsa` | 53 | -0.903 | [-0.819, 0.797] | 0.9985 |

Direction is unstable: e.g., primary V9 diff is +0.002 (F1), -0.050 (F2), +0.333 (F3), all CIs wide and p>0.9. Baseline V0 flips +0.386 (F1) to -0.260 (F2). Anti-control V15 (rest>=4, low SA) also shows no stable opposite effect.

### 4b. Calibration (Brier / log-loss and reliability)
| fold | variant | n tickers | coef b | Brier B1 | Brier model | dBrier | dBrier 95% CI (gid) | ECE B1 | ECE model |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| F1 | `V0_baseline_ge35_le2` | 7872 | 0.1169 | 0.18786 | 0.18775 | 0.0001 | [-9.94e-05, 0.0003] | 0.0180 | 0.0197 |
| F1 | `V9_lowsv_rest2` | 7872 | -0.1413 | 0.18786 | 0.18782 | 4.08e-05 | [-3.25e-04, 0.0004] | 0.0180 | 0.0150 |
| F2 | `V0_baseline_ge35_le2` | 7872 | 0.1903 | 0.18275 | 0.18288 | -1.31e-04 | [-4.55e-04, 0.0002] | 0.0162 | 0.0153 |
| F2 | `V9_lowsv_rest2` | 7872 | -0.0822 | 0.18275 | 0.18287 | -1.17e-04 | [-3.40e-04, 0.0001] | 0.0162 | 0.0186 |
| F3 | `V0_baseline_ge35_le2` | 785 | 0.1092 | 0.18298 | 0.18300 | -2.46e-05 | [-6.00e-04, 0.0006] | 0.0207 | 0.0242 |
| F3 | `V9_lowsv_rest2` | 785 | -0.0609 | 0.18298 | 0.18324 | -2.65e-04 | [-7.59e-04, 0.0002] | 0.0207 | 0.0219 |

Real-price calibration comparison (all variants had near-zero model adjustment):
- F1 real alt rows (n=9,989): batch Brier market consensus 0.15355 vs B1 0.15369 vs model 0.15367; logloss market 0.47159 vs model 0.47059.
- F2 real alt rows (n=10,243): batch Brier market consensus 0.14873 vs B1 0.14906 vs model 0.14914; logloss market 0.45943 vs model 0.45957.
- F3 KXNHLTOTAL tickers (n=785): Brier Kalshi mid 0.18298 vs model 0.18324; logloss mid 0.54823 vs model 0.54877. Calibration bins for V9 are reasonably monotonic (e.g., bin 0.1 mean_p 0.161 vs y 0.169; bin 0.8 mean_p 0.853 vs y 0.860) but no improvement over market mid.

### 4c. Out-of-sample real-price ROI (OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game.
| fold | variant | universe | side | n | games | dates | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---|---:|---:|---:|---:|---|---:|
| F1 | `V0_baseline_ge35_le2` | all | over | 764 | 96 | 73 | -8.5% | [-23.0%, +8.6%] | 0.8471 |
| F1 | `V0_baseline_ge35_le2` | all | under | 764 | 96 | 73 | -26.5% | [-37.7%, -15.5%] | 1.0000 |
| F1 | `V0_baseline_ge35_le2` | near_main | over | 288 | 96 | 73 | +1.1% | [-15.1%, +18.0%] | 0.4413 |
| F1 | `V0_baseline_ge35_le2` | near_main | under | 288 | 96 | 73 | -14.8% | [-31.1%, +2.3%] | 0.9555 |
| F1 | `V9_lowsv_rest2` | all | over | 1382 | 174 | 104 | -11.5% | [-23.1%, +1.5%] | 0.9595 |
| F1 | `V9_lowsv_rest2` | all | under | 1382 | 174 | 104 | -12.0% | [-23.3%, -0.7%] | 0.9805 |
| F1 | `V9_lowsv_rest2` | near_main | over | 522 | 174 | 104 | -6.5% | [-19.0%, +7.0%] | 0.8246 |
| F1 | `V9_lowsv_rest2` | near_main | under | 522 | 174 | 104 | -2.0% | [-15.1%, +11.2%] | 0.6302 |
| F2 | `V0_baseline_ge35_le2` | all | over | 846 | 87 | 57 | -20.9% | [-41.8%, +3.7%] | 0.9540 |
| F2 | `V0_baseline_ge35_le2` | all | under | 846 | 87 | 57 | +4.9% | [-15.1%, +27.9%] | 0.3453 |
| F2 | `V0_baseline_ge35_le2` | near_main | over | 260 | 87 | 57 | -13.3% | [-30.0%, +3.8%] | 0.9360 |
| F2 | `V0_baseline_ge35_le2` | near_main | under | 260 | 87 | 57 | +0.1% | [-18.4%, +18.1%] | 0.5137 |
| F2 | `V9_lowsv_rest2` | all | over | 1978 | 202 | 107 | -14.1% | [-29.3%, +3.9%] | 0.9395 |
| F2 | `V9_lowsv_rest2` | all | under | 1978 | 202 | 107 | -5.9% | [-17.2%, +5.7%] | 0.8436 |
| F2 | `V9_lowsv_rest2` | near_main | over | 603 | 202 | 107 | -3.9% | [-15.5%, +8.6%] | 0.7271 |
| F2 | `V9_lowsv_rest2` | near_main | under | 603 | 202 | 107 | -6.1% | [-18.7%, +5.7%] | 0.8381 |
| F3 | `V0_baseline_ge35_le2` | all | over | 53 | 6 | 5 | -1.8% | [-38.5%, +37.2%] | 0.5522 |
| F3 | `V0_baseline_ge35_le2` | all | under | 53 | 6 | 5 | -6.9% | [-58.2%, +43.3%] | 0.5847 |
| F3 | `V0_baseline_ge35_le2` | near_main | over | 17 | 6 | 5 | -16.3% | [-72.7%, +41.3%] | 0.6927 |
| F3 | `V0_baseline_ge35_le2` | near_main | under | 17 | 6 | 5 | +12.5% | [-72.5%, +103.0%] | 0.4038 |
| F3 | `V9_lowsv_rest2` | all | over | 173 | 20 | 9 | +2.8% | [-11.1%, +15.9%] | 0.3483 |
| F3 | `V9_lowsv_rest2` | all | under | 173 | 20 | 9 | -13.3% | [-30.9%, +5.7%] | 0.9135 |
| F3 | `V9_lowsv_rest2` | near_main | over | 53 | 20 | 9 | +20.9% | [-5.3%, +44.2%] | 0.0655 |
| F3 | `V9_lowsv_rest2` | near_main | under | 53 | 20 | 9 | -44.8% | [-81.5%, -3.9%] | 0.9810 |

Largest positive formal ROI point estimates (all CIs span zero; none BH-significant):
| variant | fold | universe | side | n | games | dates | ROI | 95% CI (gid) | p (gid) | q_BH (gid) |
|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
| `V4_b2b_sa30` | F2 | near_main | over | 30 | 10 | 10 | +23.9% | [-26.7%, +70.2%] | 0.1829 | 1.000 |
| `V5_sa3_100_rest2` | F2 | all | under | 360 | 37 | 32 | +23.7% | [-16.7%, +70.7%] | 0.1529 | 1.000 |
| `V9_lowsv_rest2` | F3 | near_main | over | 53 | 20 | 9 | +20.9% | [-5.3%, +44.2%] | 0.0655 | 1.000 |
| `V14_highsa3_ge2_rest2` | F2 | all | under | 275 | 29 | 26 | +18.8% | [-20.6%, +67.9%] | 0.2209 | 1.000 |
| `V10_gsaa_neg_rest2` | F3 | near_main | over | 52 | 20 | 13 | +15.5% | [-13.8%, +41.9%] | 0.1369 | 1.000 |
| `V13_sa2_32_rest2` | F3 | near_main | over | 40 | 14 | 7 | +10.7% | [-27.8%, +45.4%] | 0.2799 | 1.000 |
| `V13_sa2_32_rest2` | F3 | all | over | 124 | 14 | 7 | +9.7% | [-12.2%, +32.0%] | 0.1889 | 1.000 |
| `V14_highsa3_ge2_rest2` | F2 | near_main | under | 86 | 29 | 26 | +9.5% | [-22.3%, +40.9%] | 0.2914 | 1.000 |

### 4d. Near-miss lines and inverse side (diagnostic)
Near-miss line: |final total - line| = 0.5 (line ended within half a goal of final total). Shares and over-hit rates by trigger group are informative; ex-post near-miss ROI is selection-biased (both over and under ROI appear positive because the line is chosen after observing the total) and is marked `formal=False`, not tradable, and not EDGE evidence.
| fold | variant | group | lines | games | near-miss share | just-miss-over share | just-make-over share | near-miss over hit |
|---|---|---|---:|---:|---:|---:|---:|---:|
| F1 | `V0_baseline_ge35_le2` | trigger | 764 | 96 | 0.241 | 0.119 | 0.122 | 0.505 |
| F1 | `V0_baseline_ge35_le2` | non_trigger | 9278 | 1168 | 0.231 | 0.115 | 0.116 | 0.503 |
| F1 | `V9_lowsv_rest2` | trigger | 1382 | 174 | 0.238 | 0.117 | 0.121 | 0.508 |
| F1 | `V9_lowsv_rest2` | non_trigger | 8660 | 1090 | 0.231 | 0.115 | 0.116 | 0.503 |
| F2 | `V0_baseline_ge35_le2` | trigger | 846 | 87 | 0.193 | 0.099 | 0.093 | 0.485 |
| F2 | `V0_baseline_ge35_le2` | non_trigger | 11782 | 1196 | 0.196 | 0.098 | 0.098 | 0.500 |
| F2 | `V9_lowsv_rest2` | trigger | 1978 | 202 | 0.195 | 0.099 | 0.097 | 0.495 |
| F2 | `V9_lowsv_rest2` | non_trigger | 10650 | 1081 | 0.196 | 0.098 | 0.098 | 0.500 |
| F3 | `V0_baseline_ge35_le2` | trigger | 53 | 6 | 0.189 | 0.094 | 0.094 | 0.500 |
| F3 | `V0_baseline_ge35_le2` | non_trigger | 1079 | 123 | 0.204 | 0.101 | 0.103 | 0.505 |
| F3 | `V9_lowsv_rest2` | trigger | 173 | 20 | 0.231 | 0.116 | 0.116 | 0.500 |
| F3 | `V9_lowsv_rest2` | non_trigger | 959 | 109 | 0.198 | 0.098 | 0.100 | 0.505 |

Inverse-side (UNDER) ROI in the main table is negative in almost every cell (e.g., V9 F1 all UNDER -12.0%, F2 all UNDER -5.9%, F3 all UNDER -13.3%); no inverse fatigue edge appears.

### 4e. F3 frozen evaluator + blind recompute
- Frozen eval variant `FBQGFAT_F3_V9_lowsv_rest2`, rows=2,264, dates=17: hit_rate=0.5000, ROI pre-fee -2.55%, **ROI post-fee -6.27%** (p one-sided 0.881), Brier model 0.14026 vs market 0.14011, **Brier skill vs market -0.00108**, ECE10 0.0102.
- Blind recompute: **REPRO_OK_NO_EDGE**, split {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}, n_recomputed=2264.

## 5. Multiplicity ledger and gates
- Ledger rows: **397** (formal **213**; by family: {'ROI': 172, 'CALIB': 96, 'NEAR_MISS': 86, 'DESC': 43}). Non-formal rows are low-support cells (n<20 or <10 games) and ex-post near-miss diagnostics.
- BH q<=0.05 by gid: **0**; by date: **0**; Holm: **0**; family-wise BH: **0**. Zero formal cells have even uncorrected p_gid<0.05.
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed).

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` (identical sha256 copy at `fbq732_work/maker_fill_simulator.py`; also present at `fbq667_work/maker_fill_simulator.py`) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: 9989 rows total, 564 NHL rows, all `{'KXNHLPTS': 564}`; zero overlap with the 1132 KXNHLTOTAL tickers -> **maker_claim_allowed=False**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n=564, games=33, dates=6, fill_rate=0.172, y_all=0.500, y_fill=0.351, adverse_vs_all=-0.149, roi_fill_ceil=-15.3%. Not a maker claim for alt totals; under 15 dates.

## 7. Why it missed / Next hypothesis
- **Why it missed:** goalie workload fatigue is either already embedded in the total/alt-total price or its effect on total goals is tiny relative to hockey variance (~2.3 goal residual sd). Point estimates flip sign across seasons; real-price ROI is negative after vig/fee; F3 trigger samples (6-20 games) cannot power a 15-date/50-bet conclusion; near-miss shares do not differ by trigger.
- **Next hypothesis:** (1) combine goalie fatigue with opponent high-danger chance quality / confirmed backup surprise (pre-tip confirmed backup vs No.1) in a larger forward multi-month alt-total panel, tested against real Kalshi asks and shadow maker fill sim once KXNHLTOTAL shadow rows exist; (2) test cross-market relative value between KXNHLTOTAL and KXNHLSPREAD when a fatigue/backup starter is confirmed, rather than a directional total trigger.

## 8. Artifacts
- Report: `research/freebuff_runs/FBQ-FS-20261228-1733-0020_goalie_fatigue_alt_totals.md`
- JSON: `research/freebuff_runs/FBQ-FS-20261228-1733-0020_goalie_fatigue_alt_totals.json`
- Ledger CSV: `research/freebuff_runs/FBQ-FS-20261228-1733-0020_goalie_fatigue_alt_totals_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/FBQ-FS-20261228-1733-0020_goalie_fatigue_alt_totals_variant_summary.csv`
- Analysis script: `research/freebuff_runs/fbq_fs_20261228_1733_0020_goalie_fatigue_alt_totals.py`; panel builder: `research/freebuff_runs/fbq_gfat_alt_totals_work/build_panels.py`; compact panels/coverage/maker_sim/a37 logs under `research/freebuff_runs/fbq_gfat_alt_totals_work/`. Raw prediction dumps deleted after frozen evaluator; no raw prediction parquet/CSV retained.
