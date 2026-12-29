# FBQ-612: Joint Multi-Leg NBA Pricing Shootout — 50k PBP Monte Carlo vs DuckDB Analog-Game Bootstrap vs Survival-Clayton/Student-t Lower-Tail Copulas

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); winner=COPULA; formal tests=390, BH<=0.05=0, Holm<=0.05=0, B=2000 gid/ET-date clustered.

## Method & Fixed Split
- **Expanding WF:** F1 `2023-24 -> 2024-25`, F2 `2023-24..2024-25 -> 2025-26`, F3 full Dec-2026 real Kalshi asks over 15+ ET slate dates; zero gid overlap; Nov 28-29 excluded.
- **Shared pre-tip marginals:** every engine is anchored to the exact same B1_market_close (real-vig `consensus_main` fair) / Kalshi mid (F3) marginals. Because marginals are identical, the independent-marginal baseline and B1/Kalshi-mid baseline both equal the product of those marginals (reported as B1 & INDEP).
- **PBP_MC:** 50,000-draw Q1-Q4 + OT game-script simulator (team pace/points/reb/ast/tpm, per-player shared usage, Q1-Q3 foul trouble, blowout starter-pull coefficients, residual bench share, negative-binomial counts), randomized rank-uniform anchored.
- **ANALOG_BOOT:** DuckDB empirical analog-game script resampling of real historical box game scripts matched on pregame spread, total, pace, physicality (top-200 KNN, inverse-distance weights), role-rank mapped to target rosters, weighted empirical PIT anchored to marginals.
- **COPULA:** Survival-Clayton + Student-t lower-tail copulas fitted on train-fold pairs (same-game and cross-game), equal-average probability; cross-game copula fitted separately.
- **ENSEMBLE_TOP2:** equal-weight average of the top-2 engines by fold-train joint log-loss (train seasons only).

## Coverage & Guardrails
- Global Dec-2026 quote_time_log + results.jsonl settled ET dates=20, valid settled ticker-sides=57,450; full F3 coverage gate=True.
- NBA historical real-vig consensus_main YES legs=71,857 (465 ET dates, 1,265 games); banned translated_main_fair rows=631,421, fair==ask rate=0.000000; used translated_main_fair=0.
- NBA F3 real-ask main legs=5,064 over 16 ET dates / 104 games (DNP excluded=0, unmatched=2).
- 80-94c tail legs: historical alt-ladder derived selected=18,535 over 1265 games/465 dates; F3 real Kalshi all-line selected=1,213 over 104 games/16 dates. Hist tail only diagnostic (no ROI claim).
- Datasets: {'hist': {'legs': 90392, 'combos': 12729, 'tails': 1265}, 'f3': {'legs': 6277, 'combos': 1054, 'tails': 104}}.

## Engine Runtime (local Python/NumPy/DuckDB)
| Engine | F3 ms/game | Avg ms/game | Fit/build sec | F3 slate sec (avg games/date) |
|---|---:|---:|---:|---:|
| PBP_MC (50k) | 510.3 | 510.3 | 0.0 | 3.32 |
| ANALOG_BOOT | 47.7 | 55.3 | 0.26 (match) | 0.31 |
| COPULA (Clayton+t) | 251.6 | 355.4 | 9.16 (fold fit) | 1.64 |
| ENSEMBLE_TOP2 (F3) | 380.9 | - | - | 2.48 |
- F3 average games per ET date=6.50.

## Joint OOS Calibration vs B1/Kalshi-mid & Independent Marginals
### F1 (test seasons: 2024-25)
| Cell | Model | n | dBrier | CI_gid dBrier | dBrier CI_date | dLL | CI_gid dLL | q_BH(LL) | pass |
|---|---|---:|---:|---|---|---:|---|---:|---|
| ALL_SG | PBP_MC | 3480 | 0.00030 | [0.0001, 0.0005] | [0.0001, 0.0005] | 0.00154 | [0.0006, 0.0025] | 1.0000 | False |
| ALL_SG | ANALOG_BOOT | 3480 | 0.00035 | [-0.0001, 0.0008] | [-0.0001, 0.0008] | 0.00210 | [0.0000, 0.0044] | 1.0000 | False |
| ALL_SG | COPULA | 3480 | 0.00015 | [-0.0000, 0.0003] | [-0.0000, 0.0003] | 0.00092 | [0.0001, 0.0017] | 1.0000 | False |
| ALL_SG | ENSEMBLE_TOP2 | 3480 | 0.00022 | [0.0000, 0.0004] | [0.0001, 0.0004] | 0.00121 | [0.0003, 0.0020] | 1.0000 | False |
| SG2 | PBP_MC | 870 | 0.00040 | [0.0000, 0.0008] | [-0.0000, 0.0008] | 0.00097 | [-0.0000, 0.0020] | 1.0000 | False |
| SG2 | ANALOG_BOOT | 870 | 0.00059 | [-0.0003, 0.0015] | [-0.0004, 0.0015] | 0.00160 | [-0.0005, 0.0037] | 1.0000 | False |
| SG2 | COPULA | 870 | 0.00025 | [-0.0000, 0.0005] | [0.0000, 0.0005] | 0.00058 | [-0.0000, 0.0011] | 1.0000 | False |
| SG2 | ENSEMBLE_TOP2 | 870 | 0.00032 | [0.0000, 0.0006] | [0.0000, 0.0006] | 0.00076 | [0.0001, 0.0014] | 1.0000 | False |
| SG3 | PBP_MC | 870 | 0.00039 | [0.0001, 0.0007] | [0.0001, 0.0007] | 0.00162 | [0.0003, 0.0028] | 1.0000 | False |
| SG3 | ANALOG_BOOT | 870 | 0.00029 | [-0.0007, 0.0012] | [-0.0006, 0.0012] | 0.00173 | [-0.0018, 0.0051] | 1.0000 | False |
| SG3 | COPULA | 870 | 0.00003 | [-0.0003, 0.0003] | [-0.0003, 0.0003] | 0.00024 | [-0.0008, 0.0012] | 1.0000 | False |
| SG3 | ENSEMBLE_TOP2 | 870 | 0.00020 | [-0.0001, 0.0005] | [-0.0001, 0.0005] | 0.00091 | [-0.0002, 0.0019] | 1.0000 | False |
| SG4 | PBP_MC | 870 | 0.00037 | [0.0001, 0.0006] | [0.0002, 0.0006] | 0.00248 | [0.0011, 0.0037] | 1.0000 | False |
| SG4 | ANALOG_BOOT | 870 | 0.00023 | [-0.0003, 0.0008] | [-0.0003, 0.0008] | 0.00118 | [-0.0020, 0.0044] | 1.0000 | False |
| SG4 | COPULA | 870 | 0.00028 | [0.0000, 0.0005] | [0.0000, 0.0005] | 0.00167 | [0.0005, 0.0029] | 1.0000 | False |
| SG4 | ENSEMBLE_TOP2 | 870 | 0.00031 | [0.0001, 0.0005] | [0.0001, 0.0005] | 0.00205 | [0.0009, 0.0032] | 1.0000 | False |
| SG6 | PBP_MC | 870 | 0.00004 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | 0.00108 | [-0.0005, 0.0025] | 1.0000 | False |
| SG6 | ANALOG_BOOT | 870 | 0.00027 | [0.0001, 0.0005] | [0.0000, 0.0005] | 0.00388 | [0.0003, 0.0086] | 1.0000 | False |
| SG6 | COPULA | 870 | 0.00006 | [-0.0001, 0.0002] | [-0.0001, 0.0002] | 0.00117 | [-0.0005, 0.0027] | 1.0000 | False |
| SG6 | ENSEMBLE_TOP2 | 870 | 0.00005 | [-0.0001, 0.0002] | [-0.0001, 0.0002] | 0.00111 | [-0.0005, 0.0026] | 1.0000 | False |
| ALL_XG | COPULA | 904 | 0.00000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 0.00000 | [0.0000, 0.0000] | 1.0000 | False |

### F2 (test seasons: 2025-26)
| Cell | Model | n | dBrier | CI_gid dBrier | dBrier CI_date | dLL | CI_gid dLL | q_BH(LL) | pass |
|---|---|---:|---:|---|---|---:|---|---:|---|
| ALL_SG | PBP_MC | 3421 | 0.00012 | [-0.0001, 0.0003] | [-0.0001, 0.0003] | 0.00038 | [-0.0009, 0.0015] | 1.0000 | False |
| ALL_SG | ANALOG_BOOT | 3421 | -0.00027 | [-0.0008, 0.0002] | [-0.0008, 0.0002] | -0.00022 | [-0.0024, 0.0018] | 1.0000 | False |
| ALL_SG | COPULA | 3421 | 0.00010 | [0.0000, 0.0002] | [-0.0000, 0.0002] | 0.00036 | [-0.0000, 0.0007] | 1.0000 | False |
| ALL_SG | ENSEMBLE_TOP2 | 3421 | 0.00010 | [-0.0000, 0.0002] | [-0.0000, 0.0002] | 0.00031 | [-0.0004, 0.0010] | 1.0000 | False |
| SG2 | PBP_MC | 856 | 0.00015 | [-0.0002, 0.0005] | [-0.0002, 0.0005] | 0.00032 | [-0.0007, 0.0013] | 1.0000 | False |
| SG2 | ANALOG_BOOT | 856 | -0.00038 | [-0.0014, 0.0006] | [-0.0014, 0.0007] | -0.00052 | [-0.0029, 0.0019] | 1.0000 | False |
| SG2 | COPULA | 856 | 0.00008 | [-0.0001, 0.0002] | [-0.0001, 0.0003] | 0.00017 | [-0.0002, 0.0005] | 1.0000 | False |
| SG2 | ENSEMBLE_TOP2 | 856 | 0.00011 | [-0.0001, 0.0003] | [-0.0001, 0.0003] | 0.00022 | [-0.0004, 0.0008] | 1.0000 | False |
| SG3 | PBP_MC | 856 | 0.00013 | [-0.0003, 0.0005] | [-0.0002, 0.0005] | 0.00037 | [-0.0011, 0.0018] | 1.0000 | False |
| SG3 | ANALOG_BOOT | 856 | -0.00076 | [-0.0018, 0.0002] | [-0.0018, 0.0003] | -0.00269 | [-0.0063, 0.0008] | 0.9680 | False |
| SG3 | COPULA | 856 | 0.00017 | [0.0000, 0.0003] | [0.0000, 0.0003] | 0.00050 | [0.0000, 0.0010] | 1.0000 | False |
| SG3 | ENSEMBLE_TOP2 | 856 | 0.00014 | [-0.0001, 0.0004] | [-0.0001, 0.0004] | 0.00038 | [-0.0005, 0.0012] | 1.0000 | False |
| SG4 | PBP_MC | 856 | 0.00018 | [-0.0001, 0.0004] | [-0.0001, 0.0004] | 0.00092 | [-0.0009, 0.0025] | 1.0000 | False |
| SG4 | ANALOG_BOOT | 856 | -0.00009 | [-0.0007, 0.0005] | [-0.0008, 0.0005] | -0.00052 | [-0.0041, 0.0030] | 1.0000 | False |
| SG4 | COPULA | 856 | 0.00014 | [0.0000, 0.0003] | [0.0000, 0.0003] | 0.00060 | [0.0000, 0.0011] | 1.0000 | False |
| SG4 | ENSEMBLE_TOP2 | 856 | 0.00015 | [-0.0000, 0.0003] | [-0.0000, 0.0003] | 0.00070 | [-0.0004, 0.0017] | 1.0000 | False |
| SG6 | PBP_MC | 853 | 0.00001 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | -0.00010 | [-0.0021, 0.0017] | 1.0000 | False |
| SG6 | ANALOG_BOOT | 853 | 0.00016 | [-0.0001, 0.0004] | [-0.0000, 0.0004] | 0.00284 | [-0.0002, 0.0062] | 1.0000 | False |
| SG6 | COPULA | 853 | 0.00002 | [-0.0000, 0.0001] | [-0.0000, 0.0001] | 0.00017 | [-0.0005, 0.0008] | 1.0000 | False |
| SG6 | ENSEMBLE_TOP2 | 853 | 0.00001 | [-0.0001, 0.0001] | [-0.0001, 0.0001] | -0.00004 | [-0.0013, 0.0011] | 1.0000 | False |
| ALL_XG | COPULA | 868 | 0.00001 | [-0.0002, 0.0002] | [-0.0002, 0.0002] | 0.00007 | [-0.0005, 0.0006] | 1.0000 | False |

### F3 (test seasons: 2026-27)
| Cell | Model | n | dBrier | CI_gid dBrier | dBrier CI_date | dLL | CI_gid dLL | q_BH(LL) | pass |
|---|---|---:|---:|---|---|---:|---|---:|---|
| ALL_SG | PBP_MC | 832 | -0.00007 | [-0.0006, 0.0005] | [-0.0007, 0.0005] | -0.00016 | [-0.0021, 0.0016] | 1.0000 | False |
| ALL_SG | ANALOG_BOOT | 832 | 0.00000 | [-0.0013, 0.0013] | [-0.0013, 0.0011] | 0.00010 | [-0.0040, 0.0036] | 1.0000 | False |
| ALL_SG | COPULA | 832 | 0.00007 | [-0.0011, 0.0012] | [-0.0010, 0.0011] | 0.00060 | [-0.0021, 0.0034] | 1.0000 | False |
| ALL_SG | ENSEMBLE_TOP2 | 832 | -0.00002 | [-0.0009, 0.0008] | [-0.0008, 0.0007] | 0.00014 | [-0.0018, 0.0020] | 1.0000 | False |
| SG2 | PBP_MC | 208 | -0.00011 | [-0.0007, 0.0005] | [-0.0008, 0.0005] | -0.00067 | [-0.0030, 0.0013] | 1.0000 | False |
| SG2 | ANALOG_BOOT | 208 | 0.00085 | [-0.0008, 0.0025] | [-0.0011, 0.0025] | 0.00272 | [-0.0027, 0.0080] | 1.0000 | False |
| SG2 | COPULA | 208 | 0.00005 | [-0.0005, 0.0006] | [-0.0004, 0.0005] | 0.00056 | [-0.0009, 0.0021] | 1.0000 | False |
| SG2 | ENSEMBLE_TOP2 | 208 | -0.00004 | [-0.0005, 0.0004] | [-0.0005, 0.0004] | -0.00009 | [-0.0015, 0.0012] | 1.0000 | False |
| SG3 | PBP_MC | 208 | 0.00002 | [-0.0007, 0.0007] | [-0.0006, 0.0007] | -0.00001 | [-0.0028, 0.0024] | 1.0000 | False |
| SG3 | ANALOG_BOOT | 208 | 0.00084 | [-0.0011, 0.0027] | [-0.0015, 0.0029] | 0.00202 | [-0.0033, 0.0070] | 1.0000 | False |
| SG3 | COPULA | 208 | -0.00011 | [-0.0012, 0.0010] | [-0.0009, 0.0007] | 0.00036 | [-0.0020, 0.0027] | 1.0000 | False |
| SG3 | ENSEMBLE_TOP2 | 208 | -0.00006 | [-0.0008, 0.0007] | [-0.0006, 0.0006] | 0.00011 | [-0.0019, 0.0020] | 1.0000 | False |
| SG4 | PBP_MC | 208 | -0.00016 | [-0.0010, 0.0006] | [-0.0013, 0.0008] | 0.00048 | [-0.0018, 0.0026] | 1.0000 | False |
| SG4 | ANALOG_BOOT | 208 | -0.00006 | [-0.0023, 0.0022] | [-0.0021, 0.0021] | 0.00129 | [-0.0043, 0.0068] | 1.0000 | False |
| SG4 | COPULA | 208 | -0.00022 | [-0.0019, 0.0014] | [-0.0019, 0.0015] | -0.00019 | [-0.0038, 0.0032] | 1.0000 | False |
| SG4 | ENSEMBLE_TOP2 | 208 | -0.00022 | [-0.0014, 0.0009] | [-0.0015, 0.0010] | 0.00008 | [-0.0024, 0.0025] | 1.0000 | False |
| SG6 | PBP_MC | 208 | -0.00002 | [-0.0010, 0.0009] | [-0.0010, 0.0008] | -0.00043 | [-0.0044, 0.0028] | 1.0000 | False |
| SG6 | ANALOG_BOOT | 208 | -0.00162 | [-0.0034, 0.0002] | [-0.0030, -0.0002] | -0.00563 | [-0.0119, -0.0001] | 0.9680 | False |
| SG6 | COPULA | 208 | 0.00057 | [-0.0016, 0.0027] | [-0.0016, 0.0026] | 0.00168 | [-0.0039, 0.0072] | 1.0000 | False |
| SG6 | ENSEMBLE_TOP2 | 208 | 0.00023 | [-0.0014, 0.0017] | [-0.0014, 0.0017] | 0.00045 | [-0.0037, 0.0044] | 1.0000 | False |
| ALL_XG | COPULA | 222 | 0.00000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 0.00000 | [0.0000, 0.0000] | 1.0000 | False |

## Downside Simultaneous-Bust Calibration (80-94c YES legs, P>=2 miss)
| Fold | Model | n | HitRate | ECE_model | ECE_base | dECE | CI_gid dECE | dBrier | dLL | q_BH(ECE) | pass |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| F1 | PBP_MC | 435 | n/a | 0.0411 | 0.0429 | -0.0018 | [-0.0107, 0.0133] | -0.0004 | -0.0009 | 1.0000 | False |
| F1 | ANALOG_BOOT | 435 | n/a | 0.0529 | 0.0429 | 0.0100 | [-0.0086, 0.0236] | 0.0014 | 0.0032 | 1.0000 | False |
| F1 | COPULA | 435 | n/a | 0.0300 | 0.0429 | -0.0129 | [-0.0487, 0.0350] | -0.0011 | -0.0025 | 1.0000 | False |
| F1 | ENSEMBLE_TOP2 | 435 | n/a | 0.0225 | 0.0429 | -0.0204 | [-0.0356, 0.0133] | -0.0010 | -0.0023 | 1.0000 | False |
| F2 | PBP_MC | 428 | n/a | 0.0583 | 0.0685 | -0.0102 | [-0.0168, 0.0011] | -0.0007 | -0.0016 | 0.9680 | False |
| F2 | ANALOG_BOOT | 428 | n/a | 0.0643 | 0.0685 | -0.0042 | [-0.0144, 0.0127] | 0.0001 | 0.0007 | 1.0000 | False |
| F2 | COPULA | 428 | n/a | 0.0265 | 0.0685 | -0.0420 | [-0.0606, 0.0078] | -0.0029 | -0.0063 | 0.9680 | False |
| F2 | ENSEMBLE_TOP2 | 428 | n/a | 0.0316 | 0.0685 | -0.0369 | [-0.0469, 0.0033] | -0.0025 | -0.0053 | 0.9680 | False |
| F3 | PBP_MC | 104 | n/a | 0.0617 | 0.0707 | -0.0090 | [-0.0341, 0.0142] | -0.0007 | -0.0013 | 1.0000 | False |
| F3 | ANALOG_BOOT | 104 | n/a | 0.0810 | 0.0707 | 0.0103 | [-0.0342, 0.0352] | -0.0018 | -0.0037 | 1.0000 | False |
| F3 | COPULA | 104 | n/a | 0.0530 | 0.0707 | -0.0177 | [-0.0732, 0.0254] | -0.0034 | -0.0070 | 1.0000 | False |
| F3 | ENSEMBLE_TOP2 | 104 | n/a | 0.0519 | 0.0707 | -0.0188 | [-0.0609, 0.0202] | -0.0022 | -0.0044 | 1.0000 | False |

## F3 Dec-2026 Real Kalshi Asks + H29 RFQ Markup, Exact Ceil Taker Fee ROI
| Cell | Model | n | dates | MeanCost | HitRate | RFQ_ALL ROI | CI_gid | RFQ_EDGE n | RFQ_EDGE ROI | CI_gid | CI_date | q_BH | pass |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|---|---:|---|
| ALL_SG | PBP_MC | 832 | 16 | 0.3733 | 0.3029 | -0.1886 | [-0.3113, -0.0750] | 0 | n/a | n/a | n/a | n/a | False |
| SG2 | PBP_MC | 208 | 16 | 0.5153 | 0.4952 | -0.0390 | [-0.1671, 0.0802] | 0 | n/a | n/a | n/a | n/a | False |
| SG3 | PBP_MC | 208 | 16 | 0.4134 | 0.3413 | -0.1744 | [-0.3144, -0.0341] | 0 | n/a | n/a | n/a | n/a | False |
| SG4 | PBP_MC | 208 | 16 | 0.3361 | 0.2452 | -0.2705 | [-0.4241, -0.1178] | 0 | n/a | n/a | n/a | n/a | False |
| SG6 | PBP_MC | 208 | 16 | 0.2283 | 0.1298 | -0.4314 | [-0.6160, -0.2461] | 0 | n/a | n/a | n/a | n/a | False |
| ALL_SG | ANALOG_BOOT | 832 | 16 | 0.3733 | 0.3029 | -0.1886 | [-0.3057, -0.0665] | 31 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] | 1.0000 | False |
| SG2 | ANALOG_BOOT | 208 | 16 | 0.5153 | 0.4952 | -0.0390 | [-0.1544, 0.0826] | 11 | n/a | n/a | n/a | n/a | False |
| SG3 | ANALOG_BOOT | 208 | 16 | 0.4134 | 0.3413 | -0.1744 | [-0.3069, -0.0337] | 8 | n/a | n/a | n/a | n/a | False |
| SG4 | ANALOG_BOOT | 208 | 16 | 0.3361 | 0.2452 | -0.2705 | [-0.4215, -0.1068] | 8 | n/a | n/a | n/a | n/a | False |
| SG6 | ANALOG_BOOT | 208 | 16 | 0.2283 | 0.1298 | -0.4314 | [-0.6166, -0.2510] | 4 | n/a | n/a | n/a | n/a | False |
| ALL_SG | COPULA | 832 | 16 | 0.3733 | 0.3029 | -0.1886 | [-0.3096, -0.0709] | 0 | n/a | n/a | n/a | n/a | False |
| SG2 | COPULA | 208 | 16 | 0.5153 | 0.4952 | -0.0390 | [-0.1548, 0.0770] | 0 | n/a | n/a | n/a | n/a | False |
| SG3 | COPULA | 208 | 16 | 0.4134 | 0.3413 | -0.1744 | [-0.3143, -0.0428] | 0 | n/a | n/a | n/a | n/a | False |
| SG4 | COPULA | 208 | 16 | 0.3361 | 0.2452 | -0.2705 | [-0.4295, -0.1086] | 0 | n/a | n/a | n/a | n/a | False |
| SG6 | COPULA | 208 | 16 | 0.2283 | 0.1298 | -0.4314 | [-0.6075, -0.2475] | 0 | n/a | n/a | n/a | n/a | False |
| ALL_XG | COPULA | 222 | 15 | 0.4311 | 0.3468 | -0.1954 | [-0.3239, -0.0726] | 0 | n/a | n/a | n/a | n/a | False |
| XG2 | COPULA | 72 | 15 | 0.5380 | 0.4861 | -0.0965 | [-0.2766, 0.0752] | 0 | n/a | n/a | n/a | n/a | False |
| XG3 | COPULA | 58 | 12 | 0.4422 | 0.3793 | -0.1423 | [-0.3747, 0.0769] | 0 | n/a | n/a | n/a | n/a | False |
| XG4 | COPULA | 50 | 9 | 0.3731 | 0.2600 | -0.3032 | [-0.5775, -0.0218] | 0 | n/a | n/a | n/a | n/a | False |
| XG6 | COPULA | 42 | 8 | 0.3012 | 0.1667 | -0.4467 | [-0.7859, -0.0753] | 0 | n/a | n/a | n/a | n/a | False |
| ALL_SG | ENSEMBLE_TOP2 | 832 | 16 | 0.3733 | 0.3029 | -0.1886 | [-0.3043, -0.0761] | 0 | n/a | n/a | n/a | n/a | False |
| SG2 | ENSEMBLE_TOP2 | 208 | 16 | 0.5153 | 0.4952 | -0.0390 | [-0.1542, 0.0865] | 0 | n/a | n/a | n/a | n/a | False |
| SG3 | ENSEMBLE_TOP2 | 208 | 16 | 0.4134 | 0.3413 | -0.1744 | [-0.3136, -0.0307] | 0 | n/a | n/a | n/a | n/a | False |
| SG4 | ENSEMBLE_TOP2 | 208 | 16 | 0.3361 | 0.2452 | -0.2705 | [-0.4170, -0.1256] | 0 | n/a | n/a | n/a | n/a | False |
| SG6 | ENSEMBLE_TOP2 | 208 | 16 | 0.2283 | 0.1298 | -0.4314 | [-0.6098, -0.2403] | 0 | n/a | n/a | n/a | n/a | False |

## Winner, Gates, Frozen Eval & Shadow Maker
- Winner (min pooled F1+F2 same-game log-loss): **COPULA**; pooled scores={"PBP_MC": {"n": 6901, "logloss": 0.3633966915169274, "brier": 0.11178199449337778}, "ANALOG_BOOT": {"n": 6901, "logloss": 0.363382003886271, "brier": 0.11161487299081409}, "COPULA": {"n": 6901, "logloss": 0.36307681798451796, "brier": 0.11170075304222214}, "ENSEMBLE_TOP2": {"n": 6901, "logloss": 0.3631993035417992, "brier": 0.11173361817998026}}
- Winner joint pass F1/F2/F3 (ALL_SG, Brier+LL, both B1 & INDEP, clustered CI<0, BH q<=0.05): {'F1': False, 'F2': False, 'F3': False}
- Winner tail pass F1/F2/F3 (Brier+LL+ECE vs both baselines): {'F1': False, 'F2': False, 'F3': False}
- Winner F3 RFQ_MODEL_EDGE positive-ROI passing cells (15+ dates, CI>0, BH q<=0.05): []
- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, **verdict=NO EDGE**.
- Frozen evaluator (winner F3 ALL_SG real-ask panel): n=832, hit_rate=0.3029, brier_model=0.1511, log_loss=0.4460, roi_post_fee=-0.1886; blind_recompute=PROMOTE_OK.
- Shadow maker diagnostic (no maker claim): cache_rows=9989, NBA yes rows=2767, dates=9 (<15 diagnostic).

## Artifacts & Guardrails
- Script: `fbq612_joint_pricing_shootout.py` (0 live wiring, read-only inputs, no SQLite opened/written).
- Metrics: `fbq612_cos085c_joint_sim_vs_analog_bootstrap_vs_tail_copula_shootout.json`; Report: `fbq612_cos085c_joint_sim_vs_analog_bootstrap_vs_tail_copula_shootout.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Temp prediction dumps deleted after frozen evaluator; no raw prediction parquet/CSV retained.

