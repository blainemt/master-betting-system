# SLQ-084 — Walk-forward validation of FBQ-821 posted-product inflation rule (target multiplier ladder)

- Generated: 2026-12-27T14:29:51.609326+00:00
- **Verdict: TOO SHORT** (EDGE=False, DEPLOYABLE_FIX=False, rule_validated_oos=False)
- **Confidence: low**
- **Rule unvalidated OOS: True** — no corrected construction table is delivered.

## 1. Strongest counterargument (tested head-on)
> Padding a ticket with extra legs to offset the posted-product haircut multiplies true hit probability by ~0.85-0.94 per leg and adds vig; it may lower EV and E[log W] versus accepting the lower un-padded multiplier. The in-sample haircut curve may also be non-stationary.

**Test:** Walk-forward OOS haircut models + per-ticket padded (real fill) vs unpadded (model-priced) EV and E[log W] using real Kalshi leg mids, FBQ-773 dependence adjustment, exact fees, clustered bootstraps and BH/Holm.

**Result:** EV cohort n=34 tickets / n_days=7 (2026-12-03..2026-12-17); mean EV/$1 delta (padded - unpadded) = 0.1019; mean E[logW] delta = -0.0071; mean relative hit-probability cost = 0.4433; mean realized padded minus model-predicted unpadded multiplier delta (a-b) = 167.2967. EV cell n_days=7 < 14 => TOO SHORT: this counterargument cannot be rejected or confirmed economically on this sample.

## 2. Data, coverage and guardrails

### 2.1 Receipt normalization (both schemas; no posted product imputed)
| step | rows |
|---|---:|
| total_rows | 2,173 |
| rows_legs_inline | 1,036 |
| rows_legs_file_only | 94 |
| rows_no_legs | 1,043 |
| rows_legs_unloadable_or_empty | 6 |
| rows_legs_no_realized_allin | 758 |
| rows_legs_with_realized_allin | 372 |
| rows_missing_asks_total | 32 |
| rows_missing_asks_with_fill_ts | 32 |
| rows_missing_asks_qlog_recovered | 0 |
| rows_missing_asks_excluded | 32 |
| rows_posted_missing_excluded | 32 |
| rows_excluded_nov28_29 | 27 |
| rows_excluded_void_scalar_out_dnp | 18 |
| rows_excluded_duplicate | — |
| rows_final | 289 |

- Final receipt panel: n=289, date_min=2026-10-21, date_max=2026-12-27, n_days=29; schemas={'inline': 239, 'legs_file': 50}; target_present=209; targets={'None': 80, '100': 28, '250': 30, '50': 24, '1000': 37, '500': 42, '750': 2, '10': 3, '12': 3, '1650': 1, '15': 2, '20': 1, '25': 6, '30': 1, '40': 1, '75': 1, '300': 1, '8': 1, '1500': 1, '85': 1, '198.9': 1, '150': 1, '4': 1, '50.2944': 1, '44.19': 1, '193.6585': 1, '160.57': 1, '376.7549': 1, '325.69': 1, '64.12': 1, '6421.3513': 1, '58.2133': 1, '17.15': 1, '14.9': 1, '61.92': 1, '98.48': 1, '10.18': 1, '98.39': 1, '2.3048': 1, '7.0714': 1, '33.7293': 1, '16.2984': 1, '519.27': 1}.
- Median all-in/posted ratio=0.6155, median posted=193.62, median all-in=106.26, median n_legs=33.0, median legs/game max=6.0, median same-game share=0.7000; YES-tiny (<=5c) any share=0.1211 (<=10c 0.5779).
- ET slate_date source: leg game_start_utc/tip UTC converted to America/New_York first; else Kalshi event date code (ET); else row slate_date; else fill timestamp converted to ET. Zero raw UTC [:10] slicing.

### 2.2 F3 coverage gate (quote_time_log + results.jsonl)
- quote_time_log: 544 files, 3,125,146 rows, 69,693 unique tickers, 26 ET dates (2026-12-03..2026-12-28).
- results.jsonl: 31,540 rows; joined unique tickers=31,351; joined ET dates=20 (2026-12-03..2026-12-25).
- F3 gate (>=15 ET dates, >=23k legs): **True**.
- fs_parlay_legs audit: rows=949,971, price_source={'consensus_main': 147886, 'translated_main_fair': 631421, 'book_contract': 102378, 'book_game_contract': 68286}; translated_main_fair_used=0 (banned rows present=631,421, none used).

### 2.3 Descriptive receipts by target bucket (all final tickets; descriptive only)
| target | n | n_days | date range | median posted | median realized all-in | median ratio | rule inflation | median posted/target | median legs | median legs/game max |
|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 250 | 30 | 13 | 2026-12-01..2026-12-26 | 363.08 | 219.99 | 0.6152 | 1.0 | 1.4523 | 36.0 | 6.5 |
| 500 | 42 | 12 | 2026-12-03..2026-12-26 | 807.45 | 381.68 | 0.4463 | 1.7 | 1.6149 | 39.0 | 8.5 |
| 1000 | 37 | 10 | 2026-12-03..2026-12-26 | 1,527.64 | 467.32 | 0.4480 | 2.2 | 1.5276 | 36.0 | 7.0 |

## 3. Walk-forward haircut model (expanding window by ET date, min 7 training dates)
- Eval coverage: n=245, n_days=22, date_min=2026-11-25, date_max=2026-12-27; training n per date min=44, median=139.0, max=288.

### 3.1 OOS model metrics (all eval tickets)
| model | n | n_days | date range | MAE ratio | median AE ratio | MAE log ratio | bias ratio | 80% PI coverage |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| OLS | 245 | 22 | 2026-11-25..2026-12-27 | 0.2985 | 0.1588 | 0.4408 | 0.0105 | 0.7796 |
| Isotonic(log posted) | 245 | 22 | 2026-11-25..2026-12-27 | 0.1807 | 0.1286 | 0.3254 | 0.0170 | 0.7673 |
| Isotonic(OLS score) | 245 | 22 | 2026-11-25..2026-12-27 | 0.2520 | 0.2066 | 0.5299 | 0.0135 | — |
| Naive constant (train median) | 245 | 22 | 2026-11-25..2026-12-27 | 0.2532 | 0.2112 | 0.5321 | -0.0086 | 0.8245 |

### 3.2 Fixed 1.0/1.7/2.2 rule vs fitted models vs naive constant (target-defined 250/500/1000 OOS subset)
- n=109, n_days=14, date range=2026-12-01..2026-12-26.

| model | MAE ratio | 80% PI coverage |
|---|---:|---:|
| FBQ-821 fixed rule | 0.2468 | 0.7615 |
| OLS | 0.2367 | 0.7706 |
| Isotonic(log posted) | 0.1656 | 0.7706 |
| Naive constant | 0.2281 | 0.8257 |

- Rule beats naive constant: **False**; beats OLS: **False**; beats isotonic: **False**; beats both fitted: **False**.

### 3.3 Predicted vs realized all-in multiplier by target (OOS eval)
| target | n | n_days | date range | rule factor | rule pred ratio | rule pred all-in (median from posted) | target multiple | realized all-in median | realized/rule-pred median | realized ratio median | OLS pred all-in median | iso pred all-in median | rule MAE ratio | OLS MAE ratio | iso MAE ratio | const MAE ratio |
|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 250 | 30 | 13 | 2026-12-01..2026-12-26 | 1.0 | 1.0000 | 363.08 | 250 | 219.99 | 0.6152 | 0.6152 | 155.63 | 244.61 | 0.3678 | 0.4750 | 0.1585 | 0.2002 |
| 500 | 42 | 12 | 2026-12-03..2026-12-26 | 1.7 | 0.5882 | 474.97 | 500 | 381.68 | 0.7587 | 0.4463 | 256.86 | 400.16 | 0.2027 | 0.1854 | 0.1699 | 0.2160 |
| 1000 | 37 | 10 | 2026-12-03..2026-12-26 | 2.2 | 0.4545 | 694.38 | 1,000.00 | 467.32 | 0.9857 | 0.4480 | 335.66 | 544.53 | 0.1988 | 0.1017 | 0.1663 | 0.2644 |

- Note: per-target cells each have n_days<14 (all TOO SHORT individually); the n_days=14 total refers to the union of dates across targets.

### 3.4 Drift / non-stationarity check
| period | n | n_days | date range | median ratio | median posted | median n_legs |
|---|---:|---:|---|---:|---:|---:|
| pre_Dec03 | 76 | 12 | 2026-10-21..2026-12-02 | 0.6601 | 185.82 | 22.0 |
| Dec03_Dec11 | 72 | 6 | 2026-12-03..2026-12-11 | 0.6004 | 150.90 | 33.0 |
| Dec12_Dec18 | 39 | 4 | 2026-12-12..2026-12-18 | 0.6763 | 454.97 | 35.0 |
| Dec19_Dec27 | 102 | 7 | 2026-12-20..2026-12-27 | 0.6035 | 209.48 | 37.0 |

OOS OLS residual by period: pre_Dec03: n=32, n_days=5, median actual=0.6580, median OLS=0.4429, median log resid=0.1128; Dec03_Dec11: n=72, n_days=6, median actual=0.6004, median OLS=0.4950, median log resid=0.1473; Dec12_Dec18: n=39, n_days=4, median actual=0.6763, median OLS=0.4971, median log resid=0.2389; Dec19_Dec27: n=102, n_days=7, median actual=0.6035, median OLS=0.5141, median log resid=0.0910

### 3.5 Walk-forward gates
| gate | pass |
|---|---|
| G1_n_days_ge_14_both_wf_and_ev | False |
| G2_rule_beats_naive_constant | False |
| G3_rule_beats_fitted_ols_and_isotonic | False |
| G4_rule_pi80_coverage_ge_0.70 | True |
| G5_economic_padding_EV_not_worse_with_14d_evidence | False |
| overall passes_oos | False |

## 4. Hit-probability cost and EV / E[log W] (a) padded vs (b) unpadded model-priced

### 4.1 Cohort and fair hit probability
- All-legs-settled tickets in results.jsonl: n=59, n_days=8, dates=['2026-12-03', '2026-12-04', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-12', '2026-12-16', '2026-12-17'], true hit rate=0.0000.
- Quote-mid cohort (all legs matched to real two-sided Kalshi quotes at fill, staleness<=30m, pregame): n=58, n_days=8, date_min=2026-12-03, date_max=2026-12-17, true hit rate=0.0000, mean product-of-mids=0.0293, mean FBQ-773 adjusted fair p=0.0336.
- Dependence adjustment diagnostics: {'same_game_cross_family_outcome_pairs': 105, 'multi_leg_games': 422, 'single_leg_games': 469, 'same_game_prop_prop_pairs': 2555, 'same_game_pairs_total': 2660, 'mean_pair_adjustment_ratio': 1.0311793232953863} 
- FBQ-773 adjustment: Same-game nested same-family margin/total outcome pairs collapse to min marginal (direct-leg rule). Other same-game pairs use phi=0.20 pairwise copula adjustment bounded by Frechet and capped at min marginal. Same-game prop pairs keep known dependence only via this generic prior because FBQ-773 has no prop-specific joint estimate.

### 4.2 EV and E[log W] per $1, (a) padded actual ticket vs (b) same ticket minus padding legs
- EV cohort: n=34, n_days=7, date_min=2026-12-03, date_max=2026-12-17; skipped={'not_padded_above_target': 19, 'no_target': 5}.
- TOO SHORT flag (n_days<14): **True**.

| arm | n | n_days | mean fair p | mean M all-in | mean EV/$1 | median EV/$1 | mean E[logW] | median E[logW] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| (a) padded actual (real fill) | 34 | 7 | 0.0097 | 279.57 | -0.1718 | -0.1901 | -0.0869 | -0.0881 |
| (b) unpadded, walk-forward OLS predicted M (model-priced) | 34 | 7 | 0.0157 | 112.27 | -0.2737 | -0.2859 | -0.0797 | -0.0836 |
| (b) sensitivity: isotonic predicted M | 34 | 7 | 0.0157 | — | -0.0828 | — | -0.0792 | — |
| (b) sensitivity: actual ticket ratio applied to P_b | 34 | 7 | 0.0157 | — | -0.2075 | — | -0.0808 | — |

- Mean deltas: EV(a-b)=0.1019; E[logW](a-b)=-0.0071; hit-prob delta(a-b)=-0.0060; relative hit-prob cost=0.4433; M delta(a-pred_b)=167.30; median padding legs=2.0; median legs a/b=32.0/29.5.

| target | n | n_days | date range | mean fair p (a) | mean fair p (b) | mean M(a) | mean M_pred(b) | mean EV delta | mean logW delta | mean rel hit cost | median padding legs | true hit rate |
|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 12 | 1 | 1 | 2026-12-10..2026-12-10 | 0.0706 | 0.1001 | 14.22 | 24.50 | -1.4472 | -0.0646 | 0.2943 | 2.0 | 0.0000 |
| 25 | 1 | 1 | 2026-12-17..2026-12-17 | 0.0293 | 0.0469 | 25.32 | 20.84 | -0.2356 | -0.0170 | 0.3750 | 1.0 | 0.0000 |
| 50 | 10 | 4 | 2026-12-03..2026-12-17 | 0.0160 | 0.0258 | 56.53 | 32.33 | 0.0421 | -0.0079 | 0.3784 | 2.0 | 0.0000 |
| 100 | 4 | 3 | 2026-12-03..2026-12-17 | 0.0081 | 0.0147 | 113.17 | 45.94 | 0.2289 | -0.0055 | 0.4444 | 1.5 | 0.0000 |
| 250 | 7 | 4 | 2026-12-03..2026-12-12 | 0.0034 | 0.0062 | 284.10 | 108.85 | 0.3016 | -0.0042 | 0.4441 | 2.0 | 0.0000 |
| 500 | 6 | 5 | 2026-12-03..2026-12-16 | 0.0016 | 0.0029 | 534.88 | 205.15 | 0.2563 | -0.0025 | 0.4474 | 2.0 | 0.0000 |
| 1000 | 5 | 2 | 2026-12-03..2026-12-08 | 0.0007 | 0.0018 | 649.96 | 254.38 | 0.0322 | -0.0030 | 0.6099 | 5.0 | 0.0000 |

### 4.3 Paired clustered bootstrap and multiplicity (full tested grid)
| contrast | group | n | n_days | date range | mean | ticket 95% CI | date-cluster 95% CI | game-cluster 95% CI | 5-day block total 95% CI | p_ticket | p_date | p_game | p_max | BH q | Holm q | TOO SHORT | EDGE |
|---|---|---:|---:|---|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| EV_padded_minus_unpadded | ev | 34 | 7 | 2026-12-03..2026-12-17 | 0.1019 | [-0.0375,0.2338] | [-0.1001,0.3814] | [-0.0538,0.2677] | [0.7280,6.1995] | 0.1484 | 0.2468 | 0.2124 | 0.2468 | 0.3393 | 1.0000 | True | False |
| logW_padded_minus_unpadded | ev | 34 | 7 | 2026-12-03..2026-12-17 | -0.0071 | [-0.0114,-0.0042] | [-0.0151,-0.0035] | [-0.0117,-0.0042] | [-0.3626,-0.1223] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| hit_prob_padded_minus_unpadded | ev | 34 | 7 | 2026-12-03..2026-12-17 | -0.0060 | [-0.0082,-0.0041] | [-0.0102,-0.0042] | [-0.0083,-0.0040] | [-0.3050,-0.1022] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| rel_hit_prob_cost_of_padding | ev | 34 | 7 | 2026-12-03..2026-12-17 | 0.4433 | [0.3903,0.4960] | [0.3361,0.4959] | [0.3825,0.5003] | [6.1683,23.9780] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| realized_M_padded_minus_pred_unpadded_M | ev | 34 | 7 | 2026-12-03..2026-12-17 | 167.2967 | [108.9773,227.6228] | [101.4392,245.1484] | [104.2563,226.1819] | [3,274.61,8,101.56] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| EV_padded_minus_unpadded_iso_sensitivity | ev_sens | 34 | 7 | 2026-12-03..2026-12-17 | -0.0890 | [-0.1987,0.0210] | [-0.2623,0.2490] | [-0.2149,0.0713] | [-9.7324,3.6806] | 0.1060 | 0.6460 | 0.2688 | 0.6460 | 0.7698 | 1.0000 | True | False |
| EV_padded_minus_unpadded_same_ratio_sensitivity | ev_sens | 34 | 7 | 2026-12-03..2026-12-17 | 0.0357 | [0.0224,0.0515] | [0.0141,0.0591] | [0.0187,0.0523] | [0.4698,1.9592] | 0.0000 | 0.0016 | 0.0000 | 0.0016 | 0.0035 | 0.0208 | True | False |
| EV_padded_minus_unpadded_T50 | ev_by_target | 10 | 4 | 2026-12-03..2026-12-17 | 0.0421 | [-0.0499,0.1415] | [-0.0788,0.1984] | [-0.0502,0.1381] | [0.4210,0.4210] | 0.3872 | 0.6648 | 0.4072 | 0.6648 | 0.7698 | 1.0000 | True | False |
| logW_padded_minus_unpadded_T50 | ev_by_target | 10 | 4 | 2026-12-03..2026-12-17 | -0.0079 | [-0.0108,-0.0049] | [-0.0111,-0.0031] | [-0.0109,-0.0048] | [-0.0790,-0.0790] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| EV_padded_minus_unpadded_T100 | ev_by_target | 4 | 3 | 2026-12-03..2026-12-17 | 0.2289 | [0.0743,0.3768] | [0.0105,0.3197] | [0.0743,0.3768] | [0.9156,0.9156] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| logW_padded_minus_unpadded_T100 | ev_by_target | 4 | 3 | 2026-12-03..2026-12-17 | -0.0055 | [-0.0100,-0.0010] | [-0.0120,-0.0030] | [-0.0100,-0.0010] | [-0.0220,-0.0220] | 0.0088 | 0.0000 | 0.0096 | 0.0096 | 0.0162 | 0.1056 | True | False |
| EV_padded_minus_unpadded_T250 | ev_by_target | 7 | 4 | 2026-12-03..2026-12-12 | 0.3016 | [0.0257,0.6109] | [0.0919,0.7554] | [0.0257,0.6054] | [2.1113,2.1113] | 0.0284 | 0.0000 | 0.0284 | 0.0284 | 0.0446 | 0.2556 | True | False |
| logW_padded_minus_unpadded_T250 | ev_by_target | 7 | 4 | 2026-12-03..2026-12-12 | -0.0042 | [-0.0066,-0.0020] | [-0.0052,-0.0029] | [-0.0065,-0.0021] | [-0.0295,-0.0295] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| EV_padded_minus_unpadded_T500 | ev_by_target | 6 | 5 | 2026-12-03..2026-12-16 | 0.2563 | [0.0586,0.5595] | [0.0589,0.6434] | [0.0585,0.5621] | [1.5378,1.5378] | 0.0008 | 0.0000 | 0.0020 | 0.0020 | 0.0040 | 0.0240 | True | False |
| logW_padded_minus_unpadded_T500 | ev_by_target | 6 | 5 | 2026-12-03..2026-12-16 | -0.0025 | [-0.0036,-0.0015] | [-0.0036,-0.0013] | [-0.0036,-0.0015] | [-0.0152,-0.0152] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| EV_padded_minus_unpadded_T1000 | ev_by_target | 5 | 2 | 2026-12-03..2026-12-08 | 0.0322 | [-0.1683,0.2885] | [-0.0035,0.1748] | [-0.1651,0.4813] | [0.1609,0.1609] | 0.8556 | 0.4936 | 0.7388 | 0.8556 | 0.8963 | 1.0000 | True | False |
| logW_padded_minus_unpadded_T1000 | ev_by_target | 5 | 2 | 2026-12-03..2026-12-08 | -0.0030 | [-0.0041,-0.0017] | [-0.0036,-0.0007] | [-0.0041,-0.0007] | [-0.0152,-0.0152] | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | True | False |
| MAE_improve_rule_vs_const | walk_forward | 109 | 14 | 2026-12-01..2026-12-26 | -0.0187 | [-0.0547,0.0151] | [-0.0437,-0.0043] | [-0.0508,0.0123] | [-2.9753,-1.0171] | 0.2648 | 0.0124 | 0.2232 | 0.2648 | 0.3427 | 1.0000 | False | False |
| MAE_improve_rule_vs_ols | walk_forward | 109 | 14 | 2026-12-01..2026-12-26 | -0.0101 | [-0.1125,0.1420] | [-0.1183,0.0931] | [-0.1218,0.1617] | [-13.6121,10.5492] | 0.7696 | 0.8144 | 0.8224 | 0.8224 | 0.8963 | 1.0000 | False | False |
| MAE_improve_rule_vs_isotonic | walk_forward | 109 | 14 | 2026-12-01..2026-12-26 | -0.0812 | [-0.1256,-0.0378] | [-0.1645,-0.0135] | [-0.1455,-0.0261] | [-17.9094,-1.2911] | 0.0000 | 0.0096 | 0.0036 | 0.0096 | 0.0162 | 0.1056 | False | False |
| MAE_improve_ols_vs_const | walk_forward | 109 | 14 | 2026-12-01..2026-12-26 | -0.0086 | [-0.1531,0.0875] | [-0.1082,0.0982] | [-0.1725,0.0917] | [-13.2608,11.9690] | 0.9680 | 0.8484 | 0.9776 | 0.9776 | 0.9776 | 1.0000 | False | False |
| MAE_improve_isotonic_vs_const | walk_forward | 109 | 14 | 2026-12-01..2026-12-26 | 0.0625 | [0.0240,0.1029] | [-0.0051,0.1424] | [0.0176,0.1185] | [-1.1117,16.4645] | 0.0008 | 0.0876 | 0.0008 | 0.0876 | 0.1285 | 0.7008 | False | False |

- Note: cells with n_days<=5 have degenerate 5-day circular block-bootstrap intervals (fewer than two independent blocks); rely on ticket/date/game clustered CIs for those cells.

## 5. Verdict, corrected construction table, and confidence
- **Verdict: TOO SHORT**; EDGE=False; DEPLOYABLE_FIX=False; confidence=low.
- **The FBQ-821 fixed 1.0/1.7/2.2 rule is NOT validated out of sample on this sample. No corrected construction table is delivered.**
- Required gates: G1 n_days>=14 both walk-forward and EV cells=False; G2 rule beats constant=False; G3 rule beats fitted OLS+isotonic=False; G4 PI80 coverage>=0.70=True; G5 economic padding EV not worse with 14d evidence=False.
- Why: the hit-probability/EV cell covers only 7 ET dates for n=34 padded settled tickets (need >=14 dates), so the economic counterargument cannot be resolved; and the walk-forward rule comparison shows rule MAE=0.2468 vs OLS=0.2367, isotonic=0.1656, constant=0.2281. All EDGE flags in the full tested grid=False.

## 6. Guardrails
- research_only: True
- read_only_inputs: True
- sqlite_opened: False
- sqlite_writes: 0
- live_orders_or_bet_api_calls: False
- translated_main_fair_used: 0
- synthetic_zero_vig_rows_used: 0
- real_two_sided_kalshi_quotes_only: True
- et_slate_date_from_game_start_utc: True
- no_raw_utc_slice_for_slate_date: True
- nov28_29_excluded: True
- void_scalar_out_dnp_excluded: True
- maker_priced_roi_or_edge_claims: 0
- secrets_printed_or_written: False
- git_commit_or_push: False
- bootstrap_B: 5000
- taker_fee_formula: ceil(0.07*p*(1-p)*100)/100 per contract
- rfq_exit_fee_formula: floor_to_centicent(C*g - 0.07*C*g*(1-g)) (formula implemented; not applied because all (a) multipliers are real receipt all-in multipliers and (b) is model-priced)
- maker_fill_simulator diagnostic: {'available': True, 'source': 'research/freebuff_runs/fbq404_work/shadow_sim.parquet', 'maker_roi_claim': False, 'ran': True, 'rows': 9989, 'series_counts': {'KXNCAAMBTOTAL': 1758, 'KXNCAAMBSPREAD': 1743, 'KXNBAREB': 1693, 'KXNBAPTS': 1480, 'KXNBA3PT': 1383, 'KXNBAAST': 980, 'KXNHLPTS': 564, 'KXNCAAMBGAME': 388}, 'overlap_with_study_series': {}, 'note': "maker_fill_simulator.standardize_shadow_cache run on shadow_sim.parquet; no maker-priced ROI/EDGE claim is made in this study; shadow_sim series has zero overlap with this study's receipt/quote series."}
- fs_parlay_legs audit: {'rows': 949971, 'price_source_counts': {'consensus_main': 147886, 'translated_main_fair': 631421, 'book_contract': 102378, 'book_game_contract': 68286}, 'translated_main_fair_rows_present': 631421, 'translated_main_fair_used': 0}
- No raw prediction CSV/parquet dumps were created; compact JSON/MD/script only.

## 7. Artifacts
- `research/freebuff_runs/slq084_fbq821_posted_product_inflation_rule_walk_forward_target_multiplier_ladder.py`
- `research/freebuff_runs/slq084_fbq821_posted_product_inflation_rule_walk_forward_target_multiplier_ladder.json`
- `research/freebuff_runs/slq084_fbq821_posted_product_inflation_rule_walk_forward_target_multiplier_ladder.md`
