# FBQ-434: NHL Conditional PP1/Linemate Copula Under High-Penalty / High-PP-Opportunity & Backup-Goalie Regimes vs H29 Break-Even Cut

**Verdict: NO EDGE.** `EDGE=False`, `DEPLOYABLE_FIX=False`, `MONETIZATION_EDGE=False`. Seed=4342026, B=2000, H29 cut=1.0854 (CI95 [1.0276, 1.1977]), folds F1/F2 strict walk-forward + Dec-2026 real-Kalshi F3.

Research only. Read-only derived parquet/JSONL inputs; no SQLite opened, no writes to databases or `data/real_kalshi_combos.jsonl`, no bets/RFQs/APIs, no secrets, no live processes, no git push. All artifacts are under `research/freebuff_runs/`.

## Strongest counterargument (tested first)
1. **Regime shift makes the strict high-PP stratum vanish out-of-sample.** League trailing penalty rates fell after 2023-24: team-game mean `pens_drawn` was `4.034` in 2023-24 vs `3.350` in 2024-25 and `3.390` in 2025-26. With leak-free train-fold quartile thresholds, F1 test 2024-25 has **0** high-PP linemate pairs (`high_fixed_s1/s2`) and F2 test 2025-26 has only a handful; strict PP1-only cells are even smaller.
2. **Conditional high-PP lift does not clear the H29 1.0854x RFQ cut after exact ceil fees.** Even in rolling prior-window strata with usable sample, joint model probabilities imply break-even `cut*` medians well below 1.0854, and selected-pair OOS ROI is not positive with clustered CIs above zero and BH/Holm significance in both F1 and F2.
3. **Pregame totals and market prices already absorb backup-goalie/PK news.** Real-vig book asks include ~6.5% overround; after applying the 1.0854x RFQ multiplier and taker fees, very few pairs are selected and none pass multiplicity.
4. **Small conditional samples.** High-PP spots are ~1-4% of team-games; conditioning on both teams' penalty rate plus weak PK/backup leaves too few matched prop pairs for stable conditional copula parameters or clustered ROI inference.

## Data and validation gates (CoS-064)
- Folds: F1 train `2023-24` -> test `2024-25`; F2 train `2023-24+2024-25` -> test `2025-26`; F3 Dec-2026 real Kalshi asks (Nov 28-29 excluded). Rows excluded for Nov 28-29: dataset `540`, contracts `0`. Zero gid overlap across each train/test fold.
- **Guardrail 1 (Real-Vig Only):** No `translated_main_fair` rows used. Historical F1/F2 prices use `fs_nhl_contracts_features` real-vig book consensus `market_p` and reciprocal decimals (mean overround `0.0676`, share vig>0 `1.000`; market_p differs from ask_yes on `1.000` of rows). F3 uses real Kalshi yes/no asks, `ask_valid`, spread<=0.05, DNP/scalar/void excluded. Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` per contract.
- **Guardrail 2 (ET Date Join & Full F3):** No UTC `[:10]` slicing; F3 `slate_date` is converted from `game_start_utc` to `America/New_York` ET. Full multi-sport F3 coverage gate: `64912` unique quote legs over `23` ET dates (min 2026-12-03 00:00:00, max 2026-12-25 00:00:00) and `30799` results rows over `22` dates -> `full_f3_coverage_gate=True`. NHL KXNHLPTS line-0.5 subset: `320` settled matched tickers over `14` ET dates (<15 flag `True`; diagnostic only).
- **Guardrail 3 (Maker Fill-Conditional):** No maker-priced ROI/EDGE claim is made. All ROI uses taker exact ceil fees on real-vig or real Kalshi asks, so FBQ-400 maker simulator is not triggered.
- **PP1/linemate definitions:** PP1 proxy = top-5 team-game by strictly-prior `pp_unit_prior` in `fs_nhl_dataset`; `linemate_all` = all same-team skater prop pairs; `pp1_only` = both legs in the top-5 proxy. DNP excluded via `cur_toi>0` for F1/F2 and dataset TOI check where available for F3.
- **High-PP strata:** leak-free pregame trailing features only (`pens_drawn`/`opp_pens_drawn` trailing penalty-rate proxy, `opp_pk = 1 - opp_ppg_against/clip(pens_drawn,0.5)`, `opp_backup` confirmed opponent backup). `s1` = both teams individually top-quartile trailing pens; `s2` = game combined pens top-quartile; soft opponent = opponent bottom-quartile PK% OR opponent backup. `fixed` thresholds = train-fold only; `roll` thresholds = prior 600 team-games strictly before the game.

## 1. Fold audits and stratum sample sizes
| Fold | Panel | Train seasons | Test seasons | Thresholds (q75 pens / q25 opp_pk / q75 sum) | Test AB | Test C | Test high_fixed_s1 | Test high_fixed_s2 | Test high_roll_s1 | Test high_roll_s2 | Test opp_soft |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | linemate_all | 2023-24 | 2024-25 | 4.451 / 0.765 / 8.704 | 4900 | 4652 | 0 | 0 | 64 | 476 | 2131 |
| F2 | linemate_all | 2023-24,2024-25 | 2025-26 | 4.000 / 0.769 / 7.881 | 5425 | 6087 | 0 | 36 | 92 | 345 | 2550 |

Empirical RFQ cut distribution from `data/real_kalshi_combos.jsonl`: any-NHL pregame n=137, median=1.8062819234508563, q25/q75=1.3646055565392947/3.5451448034265685; all-NHL pregame n=1, median=1.4349081675394664. Primary break-even threshold H29 = 1.0854 (SLQ-028/FBQ-404 <25x median, CI95 [1.0276, 1.1977]).

## 2. OOS joint log-loss / Brier lift: conditional vs unconditional (linemate_all, F1/F2)
Positive delta = improvement over baseline; 95% CIs from gid-clustered and date-clustered bootstrap (B=2000). BH/Holm q-values are over all finite tests.
| Fold | Fam | Stratum | n test | Model | Cond LL | Uncond LL | Ind LL | dLL cond-uncond [gidCI / dateCI] | BH q / Holm p |
|---|---|---|---:|---|---:|---:|---:|---|---|
| F1 | A | high_roll_s1 | 64 | gaussian | 0.3898 | 0.4175 | 0.3994 | 0.02772 [0.01581,0.03698] / [0.01581,0.03698] | 0.0119 / 0.6537 |
| F1 | A | high_roll_s1 | 64 | bp | 0.4896 | 0.4012 | 0.3994 | -0.08841 [-0.14818,-0.01156] / [-0.14818,-0.01156] | 1.0000 / 1.0000 |
| F1 | A | high_roll_s1 | 64 | slq_gaussian | 0.4411 | 0.4530 | 0.3994 | 0.01192 [0.00930,0.01395] / [0.00930,0.01395] | 0.0119 / 0.6537 |
| F1 | A | high_roll_s2 | 476 | gaussian | 0.5094 | 0.5028 | 0.4977 | -0.00658 [-0.01617,0.00191] / [-0.01622,0.00224] | 1.0000 / 1.0000 |
| F1 | A | high_roll_s2 | 476 | bp | 0.4973 | 0.4948 | 0.4977 | -0.00255 [-0.03744,0.03107] / [-0.03853,0.03317] | 1.0000 / 1.0000 |
| F1 | A | high_roll_s2 | 476 | slq_gaussian | 0.5266 | 0.5221 | 0.4977 | -0.00452 [-0.01656,0.00735] / [-0.01638,0.00765] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s1 | 64 | gaussian | 0.6066 | 0.5943 | 0.6011 | -0.01238 [-0.03283,0.01392] / [-0.03283,0.01392] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s1 | 64 | bp | 0.6011 | 0.6010 | 0.6011 | -0.00009 [-0.00090,0.00095] / [-0.00090,0.00095] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s1 | 64 | slq_gaussian | 0.6004 | 0.5949 | 0.6011 | -0.00551 [-0.00840,-0.00180] / [-0.00840,-0.00180] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s2 | 476 | gaussian | 0.6338 | 0.6377 | 0.6455 | 0.00389 [-0.00535,0.01492] / [-0.00570,0.01461] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s2 | 476 | bp | 0.6200 | 0.6517 | 0.6455 | 0.03162 [-0.04710,0.09859] / [-0.04106,0.09532] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s2 | 476 | slq_gaussian | 0.6548 | 0.6590 | 0.6455 | 0.00419 [-0.00743,0.01909] / [-0.00757,0.01789] | 1.0000 / 1.0000 |
| F1 | C | high_roll_s2 | 459 | gaussian | 0.5990 | 0.6103 | 0.6075 | 0.01129 [-0.01014,0.04274] / [-0.00962,0.04398] | 1.0000 / 1.0000 |
| F1 | C | high_roll_s2 | 459 | bp | 0.5997 | 0.6089 | 0.6075 | 0.00913 [-0.00046,0.02368] / [-0.00015,0.02488] | 0.3981 / 1.0000 |
| F1 | C | high_roll_s2 | 459 | slq_gaussian | 0.6276 | 0.6445 | 0.6075 | 0.01688 [-0.00907,0.05389] / [-0.00773,0.05387] | 0.8761 / 1.0000 |
| F2 | A | high_fixed_s2 | 36 | gaussian | 0.7007 | 0.7047 | 0.7296 | NA | NA |
| F2 | A | high_fixed_s2 | 36 | bp | 0.7208 | 0.7115 | 0.7296 | NA | NA |
| F2 | A | high_fixed_s2 | 36 | slq_gaussian | 0.7241 | 0.7295 | 0.7296 | NA | NA |
| F2 | A | high_roll_s1 | 92 | gaussian | 0.3173 | 0.3622 | 0.3330 | 0.04488 [0.02942,0.05819] / [0.02942,0.05819] | 0.0119 / 0.6537 |
| F2 | A | high_roll_s1 | 92 | bp | 0.3910 | 0.3497 | 0.3330 | -0.04130 [-0.15092,0.00754] / [-0.15092,0.00754] | 1.0000 / 1.0000 |
| F2 | A | high_roll_s1 | 92 | slq_gaussian | 0.2926 | 0.3313 | 0.3330 | 0.03877 [0.02416,0.05141] / [0.02416,0.05141] | 0.0119 / 0.6537 |
| F2 | A | high_roll_s2 | 345 | gaussian | 0.4811 | 0.4787 | 0.4707 | -0.00231 [-0.00579,0.00135] / [-0.00582,0.00131] | 1.0000 / 1.0000 |
| F2 | A | high_roll_s2 | 345 | bp | 0.4854 | 0.4798 | 0.4707 | -0.00565 [-0.04204,0.02994] / [-0.04461,0.02976] | 1.0000 / 1.0000 |
| F2 | A | high_roll_s2 | 345 | slq_gaussian | 0.4787 | 0.4780 | 0.4707 | -0.00076 [-0.00262,0.00122] / [-0.00273,0.00131] | 1.0000 / 1.0000 |
| F2 | B | high_fixed_s2 | 36 | gaussian | 0.4167 | 0.4114 | 0.3838 | NA | NA |
| F2 | B | high_fixed_s2 | 36 | bp | 0.5350 | 0.4011 | 0.3838 | NA | NA |
| F2 | B | high_fixed_s2 | 36 | slq_gaussian | 0.4617 | 0.4560 | 0.3838 | NA | NA |
| F2 | B | high_roll_s1 | 92 | gaussian | 1.0660 | 0.9748 | 1.0305 | -0.09115 [-0.20166,-0.01652] / [-0.20166,-0.01652] | 1.0000 / 1.0000 |
| F2 | B | high_roll_s1 | 92 | bp | 0.9350 | 0.9961 | 1.0305 | 0.06117 [0.00693,0.11967] / [0.00693,0.11967] | 0.0119 / 0.6537 |
| F2 | B | high_roll_s1 | 92 | slq_gaussian | 1.0123 | 0.9379 | 1.0305 | -0.07447 [-0.16434,-0.01787] / [-0.16434,-0.01787] | 1.0000 / 1.0000 |
| F2 | B | high_roll_s2 | 345 | gaussian | 0.7020 | 0.7050 | 0.7211 | 0.00303 [-0.00222,0.00967] / [-0.00250,0.00986] | 0.9278 / 1.0000 |
| F2 | B | high_roll_s2 | 345 | bp | 0.6887 | 0.7149 | 0.7211 | 0.02620 [-0.01327,0.07721] / [-0.01278,0.07832] | 0.9061 / 1.0000 |
| F2 | B | high_roll_s2 | 345 | slq_gaussian | 0.7052 | 0.7065 | 0.7211 | 0.00131 [-0.00140,0.00450] / [-0.00131,0.00469] | 1.0000 / 1.0000 |
| F2 | C | high_fixed_s2 | 24 | gaussian | 0.4368 | 0.4260 | 0.4272 | NA | NA |
| F2 | C | high_fixed_s2 | 24 | bp | 0.4301 | 0.4282 | 0.4272 | NA | NA |
| F2 | C | high_fixed_s2 | 24 | slq_gaussian | 0.4500 | 0.4382 | 0.4272 | NA | NA |
| F2 | C | high_roll_s1 | 95 | gaussian | 0.8218 | 0.8222 | 0.8183 | 0.00033 [0.00023,0.00046] / [0.00023,0.00046] | 0.0119 / 0.6537 |
| F2 | C | high_roll_s1 | 95 | bp | 0.7432 | 0.8000 | 0.8183 | 0.05677 [0.02424,0.13065] / [0.02424,0.13065] | 0.0119 / 0.6537 |
| F2 | C | high_roll_s1 | 95 | slq_gaussian | 0.8296 | 0.8372 | 0.8183 | 0.00761 [0.00513,0.00968] / [0.00513,0.00968] | 0.0119 / 0.6537 |
| F2 | C | high_roll_s2 | 353 | gaussian | 0.6748 | 0.6867 | 0.6849 | 0.01198 [-0.00228,0.02797] / [-0.00147,0.02861] | 0.4854 / 1.0000 |
| F2 | C | high_roll_s2 | 353 | bp | 0.6699 | 0.6785 | 0.6849 | 0.00866 [-0.01086,0.03748] / [-0.01046,0.03825] | 1.0000 / 1.0000 |
| F2 | C | high_roll_s2 | 353 | slq_gaussian | 0.6810 | 0.6901 | 0.6849 | 0.00904 [-0.00185,0.02134] / [-0.00140,0.02095] | 0.4996 / 1.0000 |

## 3. Break-even RFQ cut and H29 fee-adjusted ROI (linemate_all conditional models)
| Fold | Fam | Stratum | Model | n test | cut* median | cut* p90 | share cut*>={H29} | n selected | ROI selected [gidCI / dateCI] | BH q / Holm p |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| F1 | A | high_roll_s1 | cond_gaussian | 64 | 0.756 | 0.787 | 0.000 | 0 | NA NA | NA |
| F1 | A | high_roll_s1 | cond_clayton | 64 | 0.813 | 0.831 | 0.000 | 0 | NA NA | NA |
| F1 | A | high_roll_s1 | cond_gumbel | 64 | 0.810 | 0.829 | 0.000 | 0 | NA NA | NA |
| F1 | A | high_roll_s1 | cond_bp | 64 | 1.154 | 1.507 | 0.547 | 35 | -0.5038 [-0.866,0.080] / [-0.866,0.080] | 1.0000 / 1.0000 |
| F1 | A | high_roll_s2 | cond_gaussian | 476 | 0.987 | 1.028 | 0.050 | 24 | -0.7569 [-1.000,-0.450] / [-1.000,-0.481] | 1.0000 / 1.0000 |
| F1 | A | high_roll_s2 | cond_clayton | 476 | 0.987 | 1.002 | 0.000 | 0 | NA NA | NA |
| F1 | A | high_roll_s2 | cond_gumbel | 476 | 0.986 | 1.046 | 0.050 | 24 | -0.7569 [-1.000,-0.464] / [-1.000,-0.465] | 1.0000 / 1.0000 |
| F1 | A | high_roll_s2 | cond_bp | 476 | 0.840 | 1.464 | 0.298 | 142 | 0.0056 [-0.703,0.699] / [-0.695,0.649] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s1 | cond_gaussian | 64 | 0.762 | 0.778 | 0.000 | 0 | NA NA | NA |
| F1 | B | high_roll_s1 | cond_clayton | 64 | 0.818 | 0.827 | 0.000 | 0 | NA NA | NA |
| F1 | B | high_roll_s1 | cond_gumbel | 64 | 0.814 | 0.824 | 0.000 | 0 | NA NA | NA |
| F1 | B | high_roll_s1 | cond_bp | 64 | 0.814 | 0.823 | 0.000 | 0 | NA NA | NA |
| F1 | B | high_roll_s2 | cond_gaussian | 476 | 0.968 | 1.003 | 0.017 | 8 | -0.2639 [-1.000,1.566] / [-1.000,1.496] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s2 | cond_clayton | 476 | 0.964 | 0.974 | 0.000 | 0 | NA NA | NA |
| F1 | B | high_roll_s2 | cond_gumbel | 476 | 0.967 | 1.020 | 0.017 | 8 | -0.2639 [-1.000,1.566] / [-1.000,1.518] | 1.0000 / 1.0000 |
| F1 | B | high_roll_s2 | cond_bp | 476 | 1.077 | 1.466 | 0.496 | 236 | 0.1700 [-0.340,0.653] / [-0.331,0.625] | 1.0000 / 1.0000 |
| F1 | C | high_roll_s2 | cond_gaussian | 459 | 0.944 | 0.970 | 0.000 | 0 | NA NA | NA |
| F1 | C | high_roll_s2 | cond_clayton | 459 | 0.952 | 0.961 | 0.000 | 0 | NA NA | NA |
| F1 | C | high_roll_s2 | cond_gumbel | 459 | 0.937 | 0.976 | 0.000 | 0 | NA NA | NA |
| F1 | C | high_roll_s2 | cond_bp | 459 | 0.832 | 0.897 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_fixed_s2 | cond_gaussian | 36 | 0.934 | 1.003 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_fixed_s2 | cond_clayton | 36 | 0.927 | 0.969 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_fixed_s2 | cond_gumbel | 36 | 0.935 | 1.020 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_fixed_s2 | cond_bp | 36 | 0.836 | 0.893 | 0.028 | 1 | 0.9258 NA | NA |
| F2 | A | high_roll_s1 | cond_gaussian | 92 | 0.760 | 0.793 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_roll_s1 | cond_clayton | 92 | 0.822 | 0.836 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_roll_s1 | cond_gumbel | 92 | 0.818 | 0.832 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_roll_s1 | cond_bp | 92 | 0.846 | 1.245 | 0.109 | 10 | -1.0000 NA | NA |
| F2 | A | high_roll_s2 | cond_gaussian | 345 | 0.934 | 1.012 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_roll_s2 | cond_clayton | 345 | 0.931 | 0.978 | 0.000 | 0 | NA NA | NA |
| F2 | A | high_roll_s2 | cond_gumbel | 345 | 0.934 | 1.032 | 0.012 | 4 | -1.0000 [-1.000,-1.000] / [-1.000,-1.000] | NA |
| F2 | A | high_roll_s2 | cond_bp | 345 | 1.078 | 1.613 | 0.490 | 169 | -0.0764 [-0.781,0.407] / [-0.700,0.438] | 1.0000 / 1.0000 |
| F2 | B | high_fixed_s2 | cond_gaussian | 36 | 0.916 | 0.932 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_fixed_s2 | cond_clayton | 36 | 0.915 | 0.922 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_fixed_s2 | cond_gumbel | 36 | 0.912 | 0.940 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_fixed_s2 | cond_bp | 36 | 1.212 | 1.330 | 0.667 | 24 | -0.6979 NA | NA |
| F2 | B | high_roll_s1 | cond_gaussian | 92 | 0.763 | 0.795 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_roll_s1 | cond_clayton | 92 | 0.821 | 0.837 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_roll_s1 | cond_gumbel | 92 | 0.818 | 0.833 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_roll_s1 | cond_bp | 92 | 1.153 | 1.396 | 0.554 | 51 | 0.3541 [0.069,1.364] / [0.069,1.364] | 0.0119 / 0.6537 |
| F2 | B | high_roll_s2 | cond_gaussian | 345 | 0.921 | 0.948 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_roll_s2 | cond_clayton | 345 | 0.920 | 0.929 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_roll_s2 | cond_gumbel | 345 | 0.919 | 0.962 | 0.000 | 0 | NA NA | NA |
| F2 | B | high_roll_s2 | cond_bp | 345 | 0.834 | 1.270 | 0.281 | 97 | 0.3537 [-0.217,1.959] / [-0.217,1.959] | 0.8716 / 1.0000 |
| F2 | C | high_fixed_s2 | cond_gaussian | 24 | 0.883 | 0.929 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_fixed_s2 | cond_clayton | 24 | 0.885 | 0.917 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_fixed_s2 | cond_gumbel | 24 | 0.878 | 0.937 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_fixed_s2 | cond_bp | 24 | 0.837 | 0.853 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_roll_s1 | cond_gaussian | 95 | 0.804 | 0.819 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_roll_s1 | cond_clayton | 95 | 0.817 | 0.833 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_roll_s1 | cond_gumbel | 95 | 0.813 | 0.828 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_roll_s1 | cond_bp | 95 | 0.958 | 1.424 | 0.253 | 24 | 0.9812 NA | NA |
| F2 | C | high_roll_s2 | cond_gaussian | 353 | 0.870 | 0.897 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_roll_s2 | cond_clayton | 353 | 0.872 | 0.893 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_roll_s2 | cond_gumbel | 353 | 0.869 | 0.897 | 0.000 | 0 | NA NA | NA |
| F2 | C | high_roll_s2 | cond_bp | 353 | 0.829 | 1.227 | 0.218 | 77 | 0.2430 [-0.294,0.976] / [-0.294,0.976] | 1.0000 / 1.0000 |

## 4. Multiplicity and gate result
- All directional tests: planned `1524`, finite `1308`, BH q<=0.05 count `61`, Holm p<=0.05 count `0`, min BH q `0.011884966607605288`, min Holm p `0.6536731634182908`.
- Primary cond-vs-uncond/ROI subset: planned `705`, finite `597`, BH sig `41`, Holm sig `0`, min BH `0.007851337489150161`, min Holm `0.2983508245877061`.
- Deployable both-fold candidates (CI>0, BH & Holm<=0.05): `[]`; EDGE both-fold candidates: `[]`; F3 positive high-PP ROI: `True`; F3 coverage gate: `True`.
- Literal point-estimate DEPLOYABLE sensitivity disclosure (fails Holm; not claimed): linemate_all fam A high_roll_s1 slq_gaussian: dLL_F1=0.0119, dLL_F2=0.0388, BH q F1/F2=0.011884966607605288/0.011884966607605288, Holm p F1/F2=0.6536731634182908/0.6536731634182908; linemate_all fam A high_roll_s1 slq_gumbel: dLL_F1=0.0182, dLL_F2=0.0257, BH q F1/F2=0.011884966607605288/0.011884966607605288, Holm p F1/F2=0.6536731634182908/0.6536731634182908; linemate_all fam C high_roll_s2 slq_gaussian: dLL_F1=0.0169, dLL_F2=0.0090, BH q F1/F2=0.8760568169523485/0.4995930606125509, Holm p F1/F2=1.0/1.0; linemate_all fam C high_roll_s2 slq_clayton: dLL_F1=0.0100, dLL_F2=0.0061, BH q F1/F2=0.9974150855606679/0.6046476761619191, Holm p F1/F2=1.0/1.0; linemate_all fam C high_roll_s2 slq_gumbel: dLL_F1=0.0128, dLL_F2=0.0079, BH q F1/F2=0.8847697363439493/0.42699617932969, Holm p F1/F2=1.0/1.0.
- **Verdict: NO EDGE.** Gate rule: EDGE requires high-PP conditional pairs with positive OOS ROI in F1+F2 (gid & date 95% CIs >0, BH q<=0.05 and Holm p<=0.05) plus positive F3 real-Kalshi high-PP ROI and full F3 coverage. DEPLOYABLE_FIX requires conditional joint log-loss improvement >=0.005 over unconditional SLQ-046 copula in both F1/F2 with clustered CIs >0 and BH/Holm<=0.05; the literal point-estimate scan is also disclosed (deploy_literal_sensitivity_candidates): rolling high-PP family-A SLQ cells show >=0.005 in both folds with BH q<=0.05 but fail Holm, and the primary fixed-threshold high-PP stratum has zero F1 test sample, so DEPLOYABLE_FIX is not claimed under the multiplicity-controlled gate; else NO EDGE.

## 5. F3 Dec-2026 real Kalshi coverage and pair diagnostics
- Full multi-sport quote_time_log: `2882364` rows, `64912` unique legs, `23` ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl `30799` rows, `22` settle dates; gate=True.
- NHL KXNHLPTS line-0.5 subset: `320` settled matched tickers, `14` ET dates, pid map coverage `1.0`, PP1 share `0.159375`, DNP-like excluded `0`. Pairs: all linemate `325`, pp1_only `7`, high_roll_s1 `7`, high_roll_s2 `38`.
| Panel | Fam | Stratum | n | Model | Joint LL | ROI H29 selected | n sel | BH q / Holm p |
|---|---|---|---:|---|---:|---:|---:|---|
| linemate_all | A | high_roll_s1 | 7 | cond_independence | 0.1247 | NA | 0 | NA |
| linemate_all | A | high_roll_s1 | 7 | cond_gaussian | 0.1711 | -1.0 | 7 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s1 | 7 | cond_clayton | 0.1620 | -1.0 | 7 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s1 | 7 | cond_gumbel | 0.1772 | -1.0 | 7 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s1 | 7 | cond_slq_independence | 0.1512 | -1.0 | 2 | NA |
| linemate_all | A | high_roll_s1 | 7 | cond_slq_gaussian | 0.1912 | -1.0 | 7 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s1 | 7 | cond_slq_clayton | 0.1881 | -1.0 | 6 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s1 | 7 | cond_slq_gumbel | 0.1926 | -1.0 | 7 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s1 | 7 | cond_bp | 0.1247 | NA | 0 | NA |
| linemate_all | A | high_roll_s2 | 38 | cond_independence | 0.3002 | NA | 0 | NA |
| linemate_all | A | high_roll_s2 | 38 | cond_gaussian | 0.3149 | -0.5256215703477239 | 32 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s2 | 38 | cond_clayton | 0.3104 | -0.5327516427704643 | 15 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s2 | 38 | cond_gumbel | 0.3183 | -0.5256215703477239 | 32 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s2 | 38 | cond_slq_independence | 0.3208 | 0.11016727156720854 | 7 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s2 | 38 | cond_slq_gaussian | 0.3321 | -0.6406837363067626 | 22 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s2 | 38 | cond_slq_clayton | 0.3292 | -0.6105780461099269 | 19 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s2 | 38 | cond_slq_gumbel | 0.3343 | -0.6540689605778232 | 23 | 1.0000 / 1.0000 |
| linemate_all | A | high_roll_s2 | 38 | cond_bp | 0.3037 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_independence | 0.7959 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_gaussian | 0.7306 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_clayton | 0.7197 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_gumbel | 0.7368 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_slq_independence | 0.8772 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_slq_gaussian | 0.8131 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_slq_clayton | 0.8113 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_slq_gumbel | 0.8154 | NA | 0 | NA |
| linemate_all | B | high_roll_s1 | 7 | cond_bp | 0.7723 | NA | 0 | NA |
| linemate_all | B | high_roll_s2 | 38 | cond_independence | 0.6323 | NA | 0 | NA |
| linemate_all | B | high_roll_s2 | 38 | cond_gaussian | 0.6238 | NA | 0 | NA |
| linemate_all | B | high_roll_s2 | 38 | cond_clayton | 0.6206 | NA | 0 | NA |
| linemate_all | B | high_roll_s2 | 38 | cond_gumbel | 0.6253 | NA | 0 | NA |
| linemate_all | B | high_roll_s2 | 38 | cond_slq_independence | 0.6645 | -0.49932964244486217 | 7 | 1.0000 / 1.0000 |
| linemate_all | B | high_roll_s2 | 38 | cond_slq_gaussian | 0.6554 | -0.15262082367637061 | 13 | 1.0000 / 1.0000 |
| linemate_all | B | high_roll_s2 | 38 | cond_slq_clayton | 0.6533 | 0.014572808417116922 | 13 | 1.0000 / 1.0000 |
| linemate_all | B | high_roll_s2 | 38 | cond_slq_gumbel | 0.6564 | -0.15262082367637061 | 13 | 1.0000 / 1.0000 |
| linemate_all | B | high_roll_s2 | 38 | cond_bp | 0.6220 | 0.0675883968663997 | 23 | 1.0000 / 1.0000 |

## 6. Confidence, limitations, artifacts
- **High confidence:** Leak-free feature construction from strictly-prior trailing columns; F1/F2 chronological splits with zero gid overlap; Nov 28-29 excluded; real-vig/real-Kalshi pricing with exact ceil fees; full multi-sport Dec-2026 quote_time_log+results coverage gate checked; clustered gid/date bootstrap B=2000.
- **Moderate confidence:** Conditional high-PP cells are small (stratum prevalence ~1-4% of team-games; PP1-only panel even smaller); F3 NHL KXNHLPTS subset has fewer ET dates and matched results than full multi-sport F3 gate.
- **Low/unknown:** Historical book-contract asks have fixed ~6.5% overround and no bid-ask spread column, so the 5c spread filter is applied only to F3 real Kalshi quotes; Dec-2026 trailing pens/PK features are carried forward from last non-null 2026-27 pregame values; no maker ROI claim is made.
- Historical F1/F2 asks are real-vig sportsbook reciprocal-decimal consensus proxies, not executable Kalshi RFQ quotes; no bid-ask spread field exists, so the 5c liquidity filter is applied only to F3 Kalshi quotes.
- No 2-leg all-NHL pregame RFQ quote exists in real_kalshi_combos.jsonl; H29 cut 1.0854 is the SLQ-028/FBQ-404 <25x posted-multiplier median, and empirical any/all-NHL cuts are reported for context.
- DNP exclusion for F1/F2 uses cur_toi>0 from fs_nhl_dataset; F3 uses finalized yes/no results, excludes scalar/void, and checks dataset TOI only for dates with dataset game rows.
- Dec-2026 team trailing penalty/PK features are missing in fs_nhl_dataset, so F3 carries forward last non-null 2026-27 pregame values; F3 is a diagnostic, not a substitute for F1/F2 OOS.
- No maker-priced ROI/EDGE claim is made; FBQ-400 maker simulator is therefore not triggered.
- Multiplicity spans all finite directional tests (including secondary panels/strata/models); BH/Holm q-values are correspondingly conservative.
- A literal point-estimate scan finds rolling prior-window high-PP family-A SLQ copula cells with >=0.005 joint LL gain in both F1/F2 (BH q<=0.05) but they fail Holm (min p=0.65) and are sensitivity strata, so no DEPLOYABLE_FIX claim is made under the multiplicity-controlled gate.
- **Artifacts:** script `research/freebuff_runs/fbq434_nhl_conditional_pp1_whistle_goalie_copula_lift.py`; metrics JSON `research/freebuff_runs/fbq434_nhl_conditional_pp1_whistle_goalie_copula_lift.json`; report `research/freebuff_runs/fbq434_nhl_conditional_pp1_whistle_goalie_copula_lift.md`; frozen evaluator summary `research/freebuff_runs/fbq434_frozen_eval_summary.json`; raw prediction dumps deleted after frozen evaluator; appended 5-line summary to `research/freebuff_runs/MASTER_FINDINGS.md`.

## 7. Five-line verified summary
1. **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); leak-free high-PP regime conditioned on strictly-prior trailing penalties/PK/backup, conditional BP+Clayton/Gumbel copulas vs unconditional SLQ-046 copula, F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26, F3 Dec-2026 real Kalshi, Nov 28-29 excluded, B=2000 gid/date clustered bootstrap.
2. **Strict high-PP out-of-sample failure:** train-fold quartile thresholds give F1 test high_fixed_s1/s2 = 0/0 linemate pairs (0 due to 2023-24->2024-25 penalty-rate drop), F2 = 0/36 pairs; rolling prior-window strata restore sample (F1 high_roll_s2=476, F2=345 pairs); literal rolling family-A SLQ copula cells show >=0.005 joint LL gain in F1/F2 (BH q=0.012) but fail Holm (p=0.65), so no DEPLOYABLE_FIX claim.
3. **H29 cut & ROI:** H29 cut 1.0854 (CI95 [1.0276, 1.1977]); selected-pair fee-adjusted OOS ROI in both F1 and F2 with CIs>0 and BH/Holm<=0.05 for high-PP conditional models: 0 candidates; all-test multiplicity m=1308, BH<=0.05=61, Holm<=0.05=0.
4. **F3 coverage:** full multi-sport Dec-2026 quote_time_log 64912 legs / 23 ET dates + results.jsonl 30799 rows / 22 dates -> gate=True; NHL KXNHLPTS line-0.5 matched 320 tickers / 14 ET dates (flagged too_short), F3 high-PP positive=True.
5. **Artifacts:** `fbq434_nhl_conditional_pp1_whistle_goalie_copula_lift.py/.json/.md`, `fbq434_frozen_eval_summary.json`; no synthetic translated_main_fair rows, no SQLite, no bets/APIs/secrets/live processes, no raw prediction dumps retained, no git push.
