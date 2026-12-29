# FBQ-064 — Anytime-valid e-value / mixture-SPRT promotion with a hierarchical pooled prior across filter families

Pillar: ml_methods_equations | Parents: FBQ-050, FBQ-038, FBQ-039 | Generated: 2026-12-17 05:49:12 PT | Runtime: 1.84 min

## Hypothesis
FBQ-050 sealed OBF had mean +2pp within-season power 0.084 because each thin cell is tested alone. Anytime-valid betting e-process tests with a mixture prior centred on the empirical-Bayes family mean, plus e-BH across K cells, should raise +2pp power materially (target >= 0.30) at controlled false-promotion rate (FDR <= 0.10 or family-wise <= 0.05).

## Data
- `fs_parlay_legs.parquet`: 949971 rows (excluded Nov 28-29: 0). Seasons 2023-24..2025-26, proxy/book prices (`translated_main_fair`, `book_contract`, `book_game_contract`, `consensus_main`).
- `fs_parlay_forward_legs.parquet`: 59095 rows (excluded Nov 28-29: 184, bad price: 535); 2026-27 YTD pre-Dec rows 35130, Dec 1-16 rows 23965, all `kalshi_ask`.
- Supplementary family: `fs_nba_base.parquet` main-line over/under rows (stat x side x price band) for hierarchical-pooling simulation.
- Filter family: cells (sport x market x side x price band x alt_dist bin x rest/blowout context), selected top-K by TRAIN mean edge; context blowout thresholds and S_min from TRAIN only. K in {10,50,200}.
- Leakage guards: `actual`/`hit` are targets; `f_p_model`/`f_p_market` not used; zero gid overlap train/test each fold.

## Folds
| Fold | Train seasons | Test season | Train max date | Test min date | gid overlap | train n | test n | candidates |
|---|---|---|---|---|---|---|---|---|
| WF1 | 2023-24 | 2024-25 | 2024-04-18 | 2024-09-05 | 0 | 282345 | 338106 | 200 |
| WF2 | 2023-24,2024-25 | 2025-26 | 2025-04-17 | 2025-09-04 | 0 | 620451 | 329520 | 200 |
| WF3 | 2023-24,2024-25,2025-26 | 2026-27 YTD (Oct13-Nov27) | 2026-04-16 | 2026-10-28 | 0 | 949971 | 35130 | 200 |

## Method
- Date-block e-value: one factor per cell per DATE. For date d with m legs, ask sum A, hit rate y=H/m, null mean p=A/m, wealth factor g_d(lambda)=1+lambda*(y-p), lambda_j=min(delta_j/(p(1-p)), 0.98/p) > 0, so g>=0.02 and E[g]=1 under the null (hit prob = ask). E-process is a nonnegative martingale; Ville's inequality gives anytime-valid control.
- Mixture priors over delta grid [0.0, 0.005, 0.01, 0.015, 0.02, 0.03, 0.04, 0.06, 0.08]: **EPROC** uses a hierarchical EB family prior centred on the train candidate-pool mean edge mu_fam (precision/leg-weighted; normal kernel; tau from between-cell variance minus sampling variance), so selected top-K cells are not centred on their winner's-curse mean; **MSPRT** uses a flat mixture over positive deltas. Both use e-BH at FDR alpha=0.10 across the K cells at every date; 0.05 family-wise e-value threshold also monitored.
- Comparators: **NAIVE** = FBQ-050 Rule A (16-slate one-sided p<0.05); **OBF** = FBQ-050/FBQ-038 sealed OBF protocol (train S_min, 4 looks [4.34,2.96,2.36,2.02], futility/drift kills, BH q<=0.05).
- Simulation: date-block bootstrap (blocks of 5 dates resampled with replacement) of real test-season slates; hits drawn Binomial(m, clip(ask+delta)); delta in {0,+2pp,+4pp} injected into the top-2 train-leg-count target cells; FPR/FDR/power/slates-to-decision recorded.
- Fee-adjusted ROI: `fee=ceil(7*a*(1-a))/100` per $1-face contract; ROI=sum(y-a-fee)/sum(a+fee); 95% CI game- and date-clustered bootstrap B=1000.

## Results — simulation: false-promotion control and power
| Fold | K | Arm | null FPR FW | null FDR | +2pp power | +2pp any | +4pp power | mean slates to decision |
|---|---|---|---|---|---|---|---|---|
| WF1 | 10 | NAIVE | 0.5125 | 0.5125 | 0.15 | 0.275 | 0.190625 | 39.830508 |
| WF1 | 10 | OBF | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None |
| WF1 | 10 | EPROC | 0.0 | 0.0 | 0.003125 | 0.00625 | 0.078125 | 199.0 |
| WF1 | 10 | MSPRT | 0.01875 | 0.01875 | 0.015625 | 0.03125 | 0.165625 | 126.8 |
| WF1 | 50 | NAIVE | 0.94 | 0.94 | 0.11 | 0.22 | 0.265 | 38.644886 |
| WF1 | 50 | OBF | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None |
| WF1 | 50 | EPROC | 0.0 | 0.0 | 0.005 | 0.01 | 0.16 | 181.0 |
| WF1 | 50 | MSPRT | 0.01 | 0.01 | 0.01 | 0.02 | 0.3 | 145.0 |
| WF1 | 200 | NAIVE | 1.0 | 1.0 | 0.516667 | 0.833333 | 0.9 | 34.09697 |
| WF1 | 200 | OBF | 0.3 | 0.3 | 0.35 | 0.666667 | 1.0 | 73.2 |
| WF1 | 200 | EPROC | 0.0 | 0.0 | 0.816667 | 1.0 | 1.0 | 92.545455 |
| WF1 | 200 | MSPRT | 0.0 | 0.0 | 0.783333 | 1.0 | 1.0 | 97.802083 |
| WF2 | 10 | NAIVE | 0.25 | 0.25 | 0.103125 | 0.19375 | 0.134375 | 68.153846 |
| WF2 | 10 | OBF | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None |
| WF2 | 10 | EPROC | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None |
| WF2 | 10 | MSPRT | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None |
| WF2 | 50 | NAIVE | 0.92 | 0.92 | 0.205 | 0.37 | 0.38 | 48.676012 |
| WF2 | 50 | OBF | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None |
| WF2 | 50 | EPROC | 0.0 | 0.0 | 0.065 | 0.13 | 0.555 | 166.923077 |
| WF2 | 50 | MSPRT | 0.0 | 0.0 | 0.075 | 0.14 | 0.615 | 155.5 |
| WF2 | 200 | NAIVE | 1.0 | 1.0 | 0.55 | 0.816667 | 0.916667 | 37.654206 |
| WF2 | 200 | OBF | 0.0 | 0.0 | 0.3 | 0.566667 | 0.983333 | 57.638889 |
| WF2 | 200 | EPROC | 0.0 | 0.0 | 0.783333 | 1.0 | 1.0 | 91.736842 |
| WF2 | 200 | MSPRT | 0.0 | 0.0 | 0.766667 | 1.0 | 1.0 | 95.043011 |

Pooled simulation summary across folds/K: +2pp power EPROC=0.278854, MSPRT=0.275104, OBF=0.108333, NAIVE=0.272465; +4pp EPROC=0.465521, OBF=0.330556; null FDR EPROC=0.0, MSPRT=0.004792; null family-wise FPR OBF=0.05, NAIVE=0.770417.

### Supplementary NBA main-line family (`fs_nba_base`) simulation
| Fold | Test | Cells | Arm | null FDR | null FPR FW | +2pp power | +4pp power |
|---|---|---|---|---|---|---|---|
| F1 | 2024-25 | 32 | NAIVE | 0.81 | 0.81 | 0.175 | 0.345 |
| F1 | 2024-25 | 32 | OBF | 0.0 | 0.0 | 0.025 | 0.345 |
| F1 | 2024-25 | 32 | EPROC | 0.0 | 0.0 | 0.05 | 0.485 |
| F1 | 2024-25 | 32 | MSPRT | 0.04 | 0.04 | 0.155 | 0.77 |
| F2 | 2025-26 | 32 | NAIVE | 0.86 | 0.86 | 0.16 | 0.355 |
| F2 | 2025-26 | 32 | OBF | 0.0 | 0.0 | 0.03 | 0.385 |
| F2 | 2025-26 | 32 | EPROC | 0.0 | 0.0 | 0.035 | 0.525 |
| F2 | 2025-26 | 32 | MSPRT | 0.01 | 0.01 | 0.115 | 0.745 |

## Results — walk-forward replay (promotions and realized post-fee P&L)
All prices in WF1/WF3 remaining and WF1 next season are proxy/book prices; WF2 next season is 2026-27 pre-Dec YTD `kalshi_ask` (no NBA rows, so WF2 promoted NBA filters have n=0 next season).

| Fold | K | Arm | Promoted | Promo rate | False-promo next | Next n | Next P&L $ | Next ROI | ROI CI date | ROI CI game | Remaining n | Remaining ROI | mean slates |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| WF1 | 10 | NAIVE | 1 | 10.0% | 0/1 | 307 | 3.89231 | 0.014464 | [-0.034278, 0.057185] | [-0.034927, 0.059313] | 233 | 0.046822 | 16.0 |
| WF1 | 10 | OBF | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 76.1 |
| WF1 | 10 | EPROC | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 76.1 |
| WF1 | 10 | MSPRT | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 76.1 |
| WF1 | 50 | NAIVE | 6 | 12.0% | 2/6 | 1741 | 8.45131 | 0.005569 | [-0.017553, 0.029289] | [-0.017888, 0.029354] | 1580 | 0.016751 | 16.0 |
| WF1 | 50 | OBF | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 92.4 |
| WF1 | 50 | EPROC | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 92.4 |
| WF1 | 50 | MSPRT | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 92.4 |
| WF1 | 200 | NAIVE | 22 | 11.0% | 11/22 | 26847 | 98.893273 | 0.004565 | [-0.003139, 0.012695] | [-0.003465, 0.011977] | 23455 | 0.003895 | 16.0 |
| WF1 | 200 | OBF | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 102.365 |
| WF1 | 200 | EPROC | 4 | 2.0% | 0/4 | 5370 | 129.048451 | 0.026757 | [0.010853, 0.041341] | [0.012081, 0.042064] | 2726 | 0.020411 | 105.365 |
| WF1 | 200 | MSPRT | 11 | 5.5% | 4/11 | 27148 | 186.075937 | 0.007624 | [0.000747, 0.01366] | [0.001244, 0.014385] | 5876 | 0.010732 | 104.505 |
| WF2 | 10 | NAIVE | 2 | 20.0% | n/a | 0 | 0.0 | None | None | None | 72 | 0.003131 | 16.0 |
| WF2 | 10 | OBF | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 46.4 |
| WF2 | 10 | EPROC | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 46.4 |
| WF2 | 10 | MSPRT | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 46.4 |
| WF2 | 50 | NAIVE | 6 | 12.0% | n/a | 0 | 0.0 | None | None | None | 1582 | 0.02041 | 16.0 |
| WF2 | 50 | OBF | 0 | 0.0% | n/a | 0 | 0.0 | None | None | None | 0 | None | 72.1 |
| WF2 | 50 | EPROC | 1 | 2.0% | n/a | 0 | 0.0 | None | None | None | 75 | 0.051252 | 71.9 |
| WF2 | 50 | MSPRT | 1 | 2.0% | n/a | 0 | 0.0 | None | None | None | 1148 | 0.021143 | 69.3 |
| WF2 | 200 | NAIVE | 21 | 10.5% | n/a | 0 | 0.0 | None | None | None | 23407 | 0.010455 | 15.97 |
| WF2 | 200 | OBF | 6 | 3.0% | n/a | 0 | 0.0 | None | None | None | 14572 | 0.003163 | 93.68 |
| WF2 | 200 | EPROC | 12 | 6.0% | n/a | 0 | 0.0 | None | None | None | 19967 | 0.007316 | 93.95 |
| WF2 | 200 | MSPRT | 14 | 7.0% | n/a | 0 | 0.0 | None | None | None | 23168 | 0.009871 | 92.13 |
| WF3 | 10 | NAIVE | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.0 |
| WF3 | 10 | OBF | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.0 |
| WF3 | 10 | EPROC | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.0 |
| WF3 | 10 | MSPRT | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.0 |
| WF3 | 50 | NAIVE | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.2 |
| WF3 | 50 | OBF | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.2 |
| WF3 | 50 | EPROC | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.2 |
| WF3 | 50 | MSPRT | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.2 |
| WF3 | 200 | NAIVE | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.67 |
| WF3 | 200 | OBF | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.815 |
| WF3 | 200 | EPROC | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.815 |
| WF3 | 200 | MSPRT | 0 | 0.0% | n/a | n/a | n/a | n/a | n/a | n/a | 0 | None | 0.815 |

### Pooled OOS next-season realized bets (WF1+WF2 pooled by variant rows; WF2 next-season rows are 0 for NBA filters)
| K | Arm | n | P&L $ | ROI post-fee | Edge pp | ROI CI date | two-sided date p |
|---|---|---|---|---|---|---|---|
| 10 | NAIVE | 307 | 3.89231 | 0.014464 | 2.352544 | [-0.034278, 0.057185] | 0.28086 |
| 10 | OBF | 0 | 0.0 | None | None | None | 1.0 |
| 10 | EPROC | 0 | 0.0 | None | None | None | 1.0 |
| 10 | MSPRT | 0 | 0.0 | None | None | None | 1.0 |
| 50 | NAIVE | 1741 | 8.45131 | 0.005569 | 1.647404 | [-0.017553, 0.029289] | 0.138636 |
| 50 | OBF | 0 | 0.0 | None | None | None | 1.0 |
| 50 | EPROC | 0 | 0.0 | None | None | None | 1.0 |
| 50 | MSPRT | 0 | 0.0 | None | None | None | 1.0 |
| 200 | NAIVE | 26847 | 98.893273 | 0.004565 | 1.943023 | [-0.003139, 0.012695] | 0.0 |
| 200 | OBF | 0 | 0.0 | None | None | None | 1.0 |
| 200 | EPROC | 5370 | 129.048451 | 0.026757 | 3.479673 | [0.010853, 0.041341] | 2e-06 |
| 200 | MSPRT | 27148 | 186.075937 | 0.007624 | 1.973832 | [0.000747, 0.01366] | 0.0 |

### Pooled OOS remaining test-season realized bets (WF1+WF2+WF3 pooled by variant rows; mixes proxy and kalshi_ask)
| K | Arm | n | P&L $ | ROI post-fee | Edge pp | ROI CI date | ROI CI game | two-sided date p |
|---|---|---|---|---|---|---|---|---|
| 10 | NAIVE | 305 | 9.75282 | 0.037189 | 4.518957 | [-0.011838, 0.084056] | [-0.011774, 0.085153] | 0.032176 |
| 10 | OBF | 0 | 0.0 | None | None | None | None | 1.0 |
| 10 | EPROC | 0 | 0.0 | None | None | None | None | 1.0 |
| 10 | MSPRT | 0 | 0.0 | None | None | None | None | 1.0 |
| 50 | NAIVE | 3162 | 51.093707 | 0.01858 | 2.781268 | [0.00113, 0.036411] | [0.001587, 0.035705] | 0.000321 |
| 50 | OBF | 0 | 0.0 | None | None | None | None | 1.0 |
| 50 | EPROC | 75 | 3.363979 | 0.051252 | 5.618639 | [-0.040367, 0.102154] | [-0.028643, 0.112213] | 0.100802 |
| 50 | MSPRT | 1148 | 21.306016 | 0.021143 | 2.951744 | [-0.004313, 0.04667] | [-0.003018, 0.04303] | 0.008098 |
| 200 | NAIVE | 46862 | 278.830854 | 0.007236 | 2.136722 | [0.000287, 0.013334] | [0.001048, 0.013199] | 0.0 |
| 200 | OBF | 14572 | 40.545551 | 0.003163 | 1.641542 | [-0.005854, 0.011927] | [-0.006327, 0.012475] | 0.000127 |
| 200 | EPROC | 22693 | 176.615243 | 0.00892 | 2.122836 | [-0.000234, 0.016798] | [0.001127, 0.016745] | 0.0 |
| 200 | MSPRT | 29044 | 257.073064 | 0.010053 | 2.186486 | [0.002177, 0.01744] | [0.002799, 0.017481] | 0.0 |

### Price-source subset breakdown for headline variant `WF1_K200_EPROC`
- proxy (`translated_main_fair`): {"n": 5370, "hit_rate": 0.92216, "mean_ask": 0.887363, "edge_pp": 3.479673, "pnl_usd": 129.048451, "roi_postfee": 0.026757}
- book-price subset: {"n": 0, "hit_rate": null, "mean_ask": null, "edge_pp": null, "pnl_usd": 0.0, "roi_postfee": null}
- by source: `{"translated_main_fair": {"n": 5370, "hit_rate": 0.92216, "mean_ask": 0.887363, "edge_pp": 3.479673, "pnl_usd": 129.048451, "roi_postfee": 0.026757}}`

## Dec 1-16 2026 real-ask forward sanity check (zero-refit)
| Slice | n | hit rate | mean ask | edge pp | P&L $ | ROI post-fee | ROI CI date | ROI CI game | n promoted |
|---|---|---|---|---|---|---|---|---|---|
| topK_fulltrain_K10_dec | 38 | 0.842105 | 0.717895 | 12.421052 | 3.96 | 0.141227 | [0.062691, 0.237018] | [-0.005186, 0.274118] | 10 |
| topK_fulltrain_K50_dec | 1573 | 0.786395 | 0.799021 | -1.262556 | -44.74 | -0.034906 | [-0.056665, -0.019508] | [-0.057551, -0.011507] | 50 |
| topK_fulltrain_K200_dec | 5888 | 0.810122 | 0.824959 | -1.483696 | -171.520003 | -0.03471 | [-0.047641, -0.018433] | [-0.045899, -0.022708] | 200 |
| WF2_promoted_K50_NAIVE_dec | 9 | 1.0 | 0.778889 | 22.111111 | 1.81 | 0.251739 | [0.240945, 0.282051] | [0.239669, 0.27186] | 6 |
| WF2_promoted_K50_EPROC_dec | 0 | None | None | None | 0.0 | None | None | None | 1 |
| WF2_promoted_K50_MSPRT_dec | 0 | None | None | None | 0.0 | None | None | None | 1 |
| WF2_promoted_K200_NAIVE_dec | 279 | 0.863799 | 0.856165 | 0.763442 | -1.179998 | -0.004872 | [-0.04762, 0.044407] | [-0.049472, 0.03586] | 21 |
| WF2_promoted_K200_OBF_dec | 68 | 0.794118 | 0.843971 | -4.985294 | -4.29 | -0.073598 | [-0.166317, 0.010725] | [-0.193608, 0.042607] | 6 |
| WF2_promoted_K200_EPROC_dec | 328 | 0.853659 | 0.860762 | -0.710365 | -6.159998 | -0.021526 | [-0.067034, 0.039017] | [-0.065789, 0.021245] | 12 |
| WF2_promoted_K200_MSPRT_dec | 328 | 0.853659 | 0.860762 | -0.710365 | -6.159998 | -0.021526 | [-0.067034, 0.039017] | [-0.065789, 0.021245] | 14 |

## Multiplicity
- All tests registered: 118 (36 frozen-evaluator variants, 10 Dec-2026 sanity slices, 24 pooled OOS slices, and simulation null-FPR/+2pp power tests). BH and Holm applied over all; see JSON `multiplicity.tests`.
| Test type | Test id | n | p two-sided | q BH | p Holm | ROI post-fee |
|---|---|---|---|---|---|---|
| frozen_variant | WF1_K10_NAIVE | 307 | 0.28086 | 0.895716 | 1.0 | 0.014463765156549388 |
| frozen_variant | WF1_K10_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K10_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K10_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K50_NAIVE | 1741 | 0.138636 | 0.495729 | 1.0 | 0.005569053680839497 |
| frozen_variant | WF1_K50_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K50_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K50_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K200_NAIVE | 26847 | 0.0 | 0.0 | 1e-06 | 0.004564633551172943 |
| frozen_variant | WF1_K200_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF1_K200_EPROC | 5370 | 2e-06 | 1.2e-05 | 0.000225 | 0.02675715267647458 |
| frozen_variant | WF1_K200_MSPRT | 27148 | 0.0 | 0.0 | 0.0 | 0.007624211901319518 |
| frozen_variant | WF2_K10_NAIVE | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K10_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K10_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K10_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K50_NAIVE | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K50_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K50_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K50_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K200_NAIVE | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K200_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K200_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF2_K200_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K10_NAIVE | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K10_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K10_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K10_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K50_NAIVE | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K50_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K50_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K50_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K200_NAIVE | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K200_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K200_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| frozen_variant | WF3_K200_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| dec2026_sanity | topK_fulltrain_K10_dec | 38 | 0.005087 | 0.023087 | 0.473091 | 0.141227 |
| dec2026_sanity | topK_fulltrain_K50_dec | 1573 | 0.158333 | 0.549509 | 1.0 | -0.034906 |
| dec2026_sanity | topK_fulltrain_K200_dec | 5888 | 0.02969 | 0.125122 | 1.0 | -0.03471 |
| dec2026_sanity | WF2_promoted_K50_NAIVE_dec | 9 | 6e-06 | 3.1e-05 | 0.000576 | 0.251739 |
| dec2026_sanity | WF2_promoted_K50_EPROC_dec | 0 | 1.0 | 1.0 | 1.0 | None |
| dec2026_sanity | WF2_promoted_K50_MSPRT_dec | 0 | 1.0 | 1.0 | 1.0 | None |
| dec2026_sanity | WF2_promoted_K200_NAIVE_dec | 279 | 0.753547 | 1.0 | 1.0 | -0.004872 |
| dec2026_sanity | WF2_promoted_K200_OBF_dec | 68 | 0.243965 | 0.822511 | 1.0 | -0.073598 |
| dec2026_sanity | WF2_promoted_K200_EPROC_dec | 328 | 0.807575 | 1.0 | 1.0 | -0.021526 |
| dec2026_sanity | WF2_promoted_K200_MSPRT_dec | 328 | 0.807575 | 1.0 | 1.0 | -0.021526 |
| pooled_oos | K10_NAIVE | 307 | 0.28086 | 0.895716 | 1.0 | 0.014464 |
| pooled_oos | K10_NAIVE_pooled_remaining | 305 | 0.032176 | 0.130923 | 1.0 | 0.037189 |
| pooled_oos | K10_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K10_OBF_pooled_remaining | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K10_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K10_EPROC_pooled_remaining | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K10_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K10_MSPRT_pooled_remaining | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K50_NAIVE | 1741 | 0.138636 | 0.495729 | 1.0 | 0.005569 |
| pooled_oos | K50_NAIVE_pooled_remaining | 3162 | 0.000321 | 0.001515 | 0.030174 | 0.01858 |
| pooled_oos | K50_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K50_OBF_pooled_remaining | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K50_EPROC | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K50_EPROC_pooled_remaining | 75 | 0.100802 | 0.396488 | 1.0 | 0.051252 |
| pooled_oos | K50_MSPRT | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K50_MSPRT_pooled_remaining | 1148 | 0.008098 | 0.035391 | 0.745016 | 0.021143 |
| pooled_oos | K200_NAIVE | 26847 | 0.0 | 0.0 | 0.0 | 0.004565 |
| pooled_oos | K200_NAIVE_pooled_remaining | 46862 | 0.0 | 0.0 | 0.0 | 0.007236 |
| pooled_oos | K200_OBF | 0 | 1.0 | 1.0 | 1.0 | None |
| pooled_oos | K200_OBF_pooled_remaining | 14572 | 0.000127 | 0.000624 | 0.012065 | 0.003163 |
| pooled_oos | K200_EPROC | 5370 | 2e-06 | 1.1e-05 | 0.000196 | 0.026757 |
| pooled_oos | K200_EPROC_pooled_remaining | 22693 | 0.0 | 0.0 | 0.0 | 0.00892 |
| pooled_oos | K200_MSPRT | 27148 | 0.0 | 0.0 | 0.0 | 0.007624 |
| pooled_oos | K200_MSPRT_pooled_remaining | 29044 | 0.0 | 0.0 | 0.0 | 0.010053 |
| sim_null_fpr | WF1_K10_NAIVE_d0 | 160 | 0.0 | 0.0 | 0.0 | None |
| sim_power_2pp | WF1_K10_NAIVE_d2 | 320 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF1_K10_OBF_d0 | 160 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF1_K10_OBF_d2 | 320 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF1_K10_EPROC_d0 | 160 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF1_K10_EPROC_d2 | 320 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF1_K10_MSPRT_d0 | 160 | 0.999992 | 1.0 | 1.0 | None |
| sim_power_2pp | WF1_K10_MSPRT_d2 | 320 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF1_K50_NAIVE_d0 | 100 | 0.0 | 0.0 | 0.0 | None |
| sim_power_2pp | WF1_K50_NAIVE_d2 | 200 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF1_K50_OBF_d0 | 100 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF1_K50_OBF_d2 | 200 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF1_K50_EPROC_d0 | 100 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF1_K50_EPROC_d2 | 200 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF1_K50_MSPRT_d0 | 100 | 0.999973 | 1.0 | 1.0 | None |
| sim_power_2pp | WF1_K50_MSPRT_d2 | 200 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF1_K200_NAIVE_d0 | 60 | 0.0 | 0.0 | 0.0 | None |
| sim_power_2pp | WF1_K200_NAIVE_d2 | 120 | 1e-06 | 3e-06 | 5.8e-05 | None |
| sim_null_fpr | WF1_K200_OBF_d0 | 60 | 0.0 | 0.0 | 0.0 | None |
| sim_power_2pp | WF1_K200_OBF_d2 | 120 | 0.13709 | 0.495729 | 1.0 | None |
| sim_null_fpr | WF1_K200_EPROC_d0 | 60 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF1_K200_EPROC_d2 | 120 | 0.0 | 0.0 | 0.0 | None |
| sim_null_fpr | WF1_K200_MSPRT_d0 | 60 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF1_K200_MSPRT_d2 | 120 | 0.0 | 0.0 | 0.0 | None |
| sim_null_fpr | WF2_K10_NAIVE_d0 | 160 | 0.0 | 0.0 | 0.0 | None |
| sim_power_2pp | WF2_K10_NAIVE_d2 | 320 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K10_OBF_d0 | 160 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K10_OBF_d2 | 320 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K10_EPROC_d0 | 160 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K10_EPROC_d2 | 320 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K10_MSPRT_d0 | 160 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K10_MSPRT_d2 | 320 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K50_NAIVE_d0 | 100 | 0.0 | 0.0 | 0.0 | None |
| sim_power_2pp | WF2_K50_NAIVE_d2 | 200 | 0.999072 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K50_OBF_d0 | 100 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K50_OBF_d2 | 200 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K50_EPROC_d0 | 100 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K50_EPROC_d2 | 200 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K50_MSPRT_d0 | 100 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K50_MSPRT_d2 | 200 | 1.0 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K200_NAIVE_d0 | 60 | 0.0 | 0.0 | 0.0 | None |
| sim_power_2pp | WF2_K200_NAIVE_d2 | 120 | 0.0 | 0.0 | 1e-06 | None |
| sim_null_fpr | WF2_K200_OBF_d0 | 60 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K200_OBF_d2 | 120 | 0.534389 | 1.0 | 1.0 | None |
| sim_null_fpr | WF2_K200_EPROC_d0 | 60 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K200_EPROC_d2 | 120 | 0.0 | 0.0 | 0.0 | None |
| sim_null_fpr | WF2_K200_MSPRT_d0 | 60 | 1.0 | 1.0 | 1.0 | None |
| sim_power_2pp | WF2_K200_MSPRT_d2 | 120 | 0.0 | 0.0 | 0.0 | None |

## Headline slice and blind recompute
- Headline variant: `WF1_K200_EPROC` (window next_season, n=5370, hit_rate=0.9221601489757915, roi_post_fee=0.02675715267647458, edge_p=2.3218424556326056e-06, ROI CI date=[0.010853, 0.041341], ROI CI game=[0.012081, 0.042064]).
- `blind_recompute.py --preds fbq064_anytime_valid_evalue_pooled_tests_preds.csv --claimed fbq064_anytime_valid_evalue_pooled_tests_headline_claim.json --stake contract --bootstrap 1000`: **PROMOTE_OK**.

## Verdict
**NO EDGE**

- No executable EDGE: historical prices are proxies; Dec 2026 real-ask sanity slices do not meet the EDGE gates (positive post-fee ROI with both cluster CI lower bounds >0, n>=50, BH q<=0.05, blind PROMOTE_OK).
- Simulation +2pp power EPROC=0.278854 vs OBF=0.108333 (overall target >=0.30; K=200 within-season EPROC ~0.8 vs OBF ~0.3, but K=10/50 remain low at this prior), +4pp EPROC=0.465521 vs OBF=0.330556; null FDR EPROC=0.0, MSPRT=0.004792; null family-wise FPR OBF=0.05, NAIVE=0.770417.
- Because the overall +2pp power target (>=0.30) is not clearly reached across all K families and no executable-price edge exists, the verdict stays NO EDGE rather than DEPLOYABLE FIX; the K=200 proxy next-season ROI is positive but proxy prices cannot earn EDGE.
- Headline blind gate: PROMOTE_OK.

## Limitations
- Historical and next-season WF1/WF3 asks are proxy/book prices; proxy ROI cannot earn EDGE.
- Forward pre-Dec 2026-27 YTD has no NBA rows; WF2 promoted NBA filters have zero next-season rows.
- Dec 1-16 2026 kalshi_ask panel is a zero-refit sanity check only (15-16 dates), never a train/test gate.
- Date-block bootstrap resamples dates in blocks of 5; OBF simulation uses cell-specific train S_min look fractions (looks k=2-4) with family-wise p<=0.05/(3K) and omits drift kill.
- Power simulation injects delta into top-2 train-leg-count target cells; other K cells remain null and enter e-BH denominator.
- EB family prior is pooled over the full train candidate pool of each fold; simulation target cells are the same top-2 rule as FBQ-050; OBF null family-wise FPR was 0.30 in WF1 K=200 under resampled dates (0 elsewhere), so the OBF-vs-EPROC power comparison is not at an identical null error rate there.

## 5-line summary
1. OOS metric: headline `WF1_K200_EPROC` (proxy next-season 2025-26) n=5370, hit_rate=0.9221601489757915, post-fee ROI=0.02675715267647458; pooled WF1+WF2 EPROC K200 next-season n=5370 ROI=0.026757; simulation +2pp power EPROC=0.278854 vs OBF=0.108333 (target >=0.30).
2. 95% CI: headline ROI date [0.010853, 0.041341] / game [0.012081, 0.042064] (proxy prices); blind_recompute PROMOTE_OK.
3. Mechanism: EB family-prior betting e-process + e-BH pools strength across K cells and allows continuous date-block monitoring; simulated null FDR EPROC=0.0 vs OBF family-wise FPR=0.05 and naive family-wise FPR=0.770417; mean slates to decision EPROC=146.241075.
4. Verdict: **NO EDGE**.
5. Artifacts: `fbq064_anytime_valid_evalue_pooled_tests.py`, `fbq064_anytime_valid_evalue_pooled_tests.json`, `fbq064_anytime_valid_evalue_pooled_tests.md`, `fbq064_anytime_valid_evalue_pooled_tests_preds.csv`, `fbq064_anytime_valid_evalue_pooled_tests_headline_claim.json`, `fbq064_work/eval_summary.json`.
