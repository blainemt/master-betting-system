# Target 4 — 1Q / 1H Fractional Scaling Shortcuts

Generated 2026-12-28T10:43:18.846409+00:00. Research only; read-only inputs.

**Question:** Are 1Q/1H lines just constant fractions (0.25x / 0.50x) of full-game lines, or do they track true period-specific variance/script?

## Inputs

| period_snapshot_rows | period_series | empirical_nba_games | empirical_date_min | empirical_date_max |
|---|---|---|---|---|
| 80002 | ['KXNBA1H', 'KXNBA1HSPREAD', 'KXNBA1HTEAMTOTAL', 'KXNBA1HTOTAL', 'KXNBA1Q', 'KXNBA1QSPREAD', 'KXNBA1QTOTAL', 'KXNBA2H', 'KXNBA2HSPREAD', 'KXNBA2HTOTAL', 'KXNBA2Q', 'KXNBA2QSPREAD', 'KXNBA2QTOTAL', 'KXNBA3Q', 'KXNBA3QSPREAD', 'KXNBA3QTOTAL', 'KXNBA4Q', 'KXNBA4QSPREAD', 'KXNBA4QTOTAL', 'KXNHL1P', 'KXNHL1PSPREAD', 'KXNHL1PTOTAL', 'KXNHL2P', 'KXNHL2PSPREAD', 'KXNHL2PTOTAL', 'KXNHL3P', 'KXNHL3PSPREAD', 'KXNHL3PTOTAL'] | 344 | 2026-10-20 | 2026-12-26 |

## Kalshi period line / full-game line ratios

| ratio_test | n_games | period_mean | full_mean | ratio_mean | ratio_median | ratio_sd | ratio_p10 | ratio_p90 | ols_slope | ols_intercept | ols_resid_sd | pearson_r | pct_within_2pp_of_frac |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBA1QTOTAL|total | 131 | 56.3015 | 223.2023 | 0.2523 | 0.2539 | 0.0075 | 0.2428 | 0.2612 | 0.1725 | 17.7924 | 1.5605 | 0.6300 | 100.0000 |
| KXNBA1HTOTAL|total | 131 | 112.1183 | 223.2023 | 0.5025 | 0.5099 | 0.0137 | 0.4849 | 0.5179 | 0.3501 | 33.9647 | 2.8569 | 0.6686 | 93.8931 |
| KXNBA1QSPREAD|spread | 131 | 2.0115 | 5.6832 | 0.4718 | 0.3333 | 0.2700 | 0.2308 | 1.0000 | 0.2139 | 0.7957 | 0.5437 | 0.8155 | 11.4504 |
| KXNBA1HSPREAD|spread | 131 | 3.1565 | 5.6832 | 0.6080 | 0.5862 | 0.2112 | 0.3333 | 1.0000 | 0.5326 | 0.1293 | 0.7566 | 0.9296 | 0.0000 |
| KXNHL1PTOTAL|total | 144 | 1.5000 | 6.2222 | 0.2424 | 0.2308 | 0.0189 | 0.2308 | 0.2727 | -0.0000 | 1.5000 | 0.0000 |  |  |
| KXNHL1PSPREAD|spread | 144 | 1.5000 | 1.5208 | 0.9917 | 1.0000 | 0.0573 | 1.0000 | 1.0000 | 0.0000 | 1.5000 | 0.0000 |  |  |

## Empirical 2026-27 NBA ratio tests (actual quarter scores)

| ratio_test | n_games | period_mean | full_mean | ratio_mean | ratio_median | ratio_sd | ratio_p10 | ratio_p90 | ols_slope | ols_intercept | ols_resid_sd | pearson_r | pct_within_2pp_of_frac |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA_emp|1Q_total|ratio | 344 | 56.1657 | 226.1221 | 0.2487 | 0.2466 | 0.0325 | 0.2065 | 0.2903 | 0.1978 | 11.4283 | 7.2693 | 0.4484 | 45.0581 |
| NBA_emp|1H_total|ratio | 344 | 112.9448 | 226.1221 | 0.5000 | 0.5021 | 0.0387 | 0.4486 | 0.5490 | 0.4156 | 18.9589 | 8.6730 | 0.6620 | 38.9535 |
| NBA_emp|1Q_spread|ratio | 344 |  |  | 1.0412 | 0.5455 | 1.5990 | 0.0909 | 2.1900 |  |  |  |  |  |
| NBA_emp|1H_spread|ratio | 344 |  |  | 1.1658 | 0.7183 | 1.8081 | 0.1585 | 2.1829 |  |  |  |  |  |

### Empirical 1H total / 1Q total

| n_games | mean | median | sd |
|---|---|---|---|
| 344.0000 | 2.0327 | 2.0190 | 0.2165 |

## Period quote tail calibration (settled results)

| series | side | bucket | n | mean_book_prob | emp_hit_rate | tail_residual_emp_minus_book | mean_spread |
|---|---|---|---|---|---|---|---|
| KXNBA1H | no_ceiling | 95-98 | 319 | 0.9626 | 0.9718 | 0.0091 | 0.0174 |
| KXNBA1HSPREAD | no_ceiling | 85-90 | 818 | 0.8740 | 0.8704 | -0.0036 | 0.0194 |
| KXNBA1HSPREAD | no_ceiling | 90-95 | 1193 | 0.9250 | 0.9162 | -0.0088 | 0.0219 |
| KXNBA1HSPREAD | no_ceiling | 95-98 | 581 | 0.9570 | 0.9294 | -0.0275 | 0.0282 |
| KXNBA1HTEAMTOTAL | no_ceiling | 85-90 | 631 | 0.8736 | 0.8732 | -0.0004 | 0.0666 |
| KXNBA1HTEAMTOTAL | no_ceiling | 90-95 | 293 | 0.9123 | 0.9352 | 0.0228 | 0.0769 |
| KXNBA1HTEAMTOTAL | yes_floor | 85-90 | 619 | 0.8740 | 0.9015 | 0.0274 | 0.0657 |
| KXNBA1HTEAMTOTAL | yes_floor | 90-95 | 201 | 0.9115 | 0.9403 | 0.0288 | 0.0424 |
| KXNBA1HTOTAL | no_ceiling | 85-90 | 456 | 0.8738 | 0.8882 | 0.0144 | 0.0273 |
| KXNBA1HTOTAL | no_ceiling | 90-95 | 578 | 0.9237 | 0.9394 | 0.0158 | 0.0319 |
| KXNBA1HTOTAL | no_ceiling | 95-98 | 96 | 0.9554 | 0.9688 | 0.0133 | 0.0356 |
| KXNBA1HTOTAL | yes_floor | 85-90 | 406 | 0.8733 | 0.8867 | 0.0134 | 0.0260 |
| KXNBA1HTOTAL | yes_floor | 90-95 | 591 | 0.9227 | 0.9222 | -0.0006 | 0.0312 |
| KXNBA1HTOTAL | yes_floor | 95-98 | 90 | 0.9561 | 0.9111 | -0.0449 | 0.0368 |
| KXNBA1Q | no_ceiling | 90-95 | 52 | 0.9431 | 0.9231 | -0.0200 | 0.0112 |
| KXNBA1Q | no_ceiling | 95-98 | 276 | 0.9558 | 0.9457 | -0.0102 | 0.0220 |
| KXNBA1QSPREAD | no_ceiling | 85-90 | 632 | 0.8745 | 0.8718 | -0.0026 | 0.0235 |
| KXNBA1QSPREAD | no_ceiling | 90-95 | 783 | 0.9243 | 0.9221 | -0.0022 | 0.0308 |
| KXNBA1QSPREAD | no_ceiling | 95-98 | 78 | 0.9533 | 0.9359 | -0.0174 | 0.0355 |
| KXNBA1QTOTAL | no_ceiling | 85-90 | 319 | 0.8752 | 0.9185 | 0.0433 | 0.0258 |
| KXNBA1QTOTAL | no_ceiling | 90-95 | 384 | 0.9227 | 0.9349 | 0.0122 | 0.0292 |
| KXNBA1QTOTAL | no_ceiling | 95-98 | 19 | 0.9539 | 1.0000 | 0.0461 | 0.0332 |
| KXNBA1QTOTAL | yes_floor | 85-90 | 301 | 0.8752 | 0.8704 | -0.0048 | 0.0254 |
| KXNBA1QTOTAL | yes_floor | 90-95 | 377 | 0.9226 | 0.9072 | -0.0154 | 0.0273 |
| KXNBA1QTOTAL | yes_floor | 95-98 | 28 | 0.9525 | 0.9286 | -0.0239 | 0.0300 |
| KXNBA2H | no_ceiling | 95-98 | 279 | 0.9632 | 0.9642 | 0.0010 | 0.0520 |
| KXNBA2HSPREAD | no_ceiling | 85-90 | 910 | 0.8741 | 0.8945 | 0.0204 | 0.0545 |
| KXNBA2HSPREAD | no_ceiling | 90-95 | 1314 | 0.9250 | 0.9231 | -0.0019 | 0.0565 |
| KXNBA2HSPREAD | no_ceiling | 95-98 | 337 | 0.9560 | 0.9466 | -0.0094 | 0.0459 |
| KXNBA2HTOTAL | no_ceiling | 85-90 | 522 | 0.8736 | 0.8678 | -0.0058 | 0.0608 |
| KXNBA2HTOTAL | no_ceiling | 90-95 | 497 | 0.9175 | 0.9155 | -0.0020 | 0.0674 |
| KXNBA2HTOTAL | no_ceiling | 95-98 | 31 | 0.9529 | 0.9677 | 0.0148 | 0.0787 |
| KXNBA2HTOTAL | yes_floor | 85-90 | 505 | 0.8747 | 0.9069 | 0.0322 | 0.0783 |
| KXNBA2HTOTAL | yes_floor | 90-95 | 426 | 0.9199 | 0.9249 | 0.0050 | 0.0594 |
| KXNBA2HTOTAL | yes_floor | 95-98 | 16 | 0.9537 | 0.9375 | -0.0162 | 0.0437 |
| KXNBA2Q | no_ceiling | 90-95 | 46 | 0.9436 | 0.9130 | -0.0305 | 0.0380 |
| KXNBA2Q | no_ceiling | 95-98 | 279 | 0.9536 | 0.9642 | 0.0105 | 0.0354 |
| KXNBA2QSPREAD | no_ceiling | 85-90 | 643 | 0.8734 | 0.8787 | 0.0053 | 0.0446 |
| KXNBA2QSPREAD | no_ceiling | 90-95 | 819 | 0.9221 | 0.9255 | 0.0034 | 0.0459 |
| KXNBA2QSPREAD | no_ceiling | 95-98 | 47 | 0.9543 | 0.9787 | 0.0245 | 0.0362 |
| KXNBA2QTOTAL | no_ceiling | 85-90 | 305 | 0.8744 | 0.8885 | 0.0141 | 0.0400 |
| KXNBA2QTOTAL | no_ceiling | 90-95 | 385 | 0.9209 | 0.9247 | 0.0038 | 0.0396 |
| KXNBA2QTOTAL | no_ceiling | 95-98 | 20 | 0.9550 | 1.0000 | 0.0450 | 0.0380 |
| KXNBA2QTOTAL | yes_floor | 85-90 | 276 | 0.8747 | 0.8877 | 0.0130 | 0.0429 |
| KXNBA2QTOTAL | yes_floor | 90-95 | 436 | 0.9236 | 0.9266 | 0.0030 | 0.0439 |
| KXNBA2QTOTAL | yes_floor | 95-98 | 57 | 0.9546 | 0.9123 | -0.0424 | 0.0444 |
| KXNBA3Q | no_ceiling | 90-95 | 65 | 0.9442 | 0.9538 | 0.0097 | 0.0520 |
| KXNBA3Q | no_ceiling | 95-98 | 250 | 0.9550 | 0.9240 | -0.0310 | 0.0360 |
| KXNBA3QSPREAD | no_ceiling | 85-90 | 633 | 0.8726 | 0.8499 | -0.0227 | 0.0470 |
| KXNBA3QSPREAD | no_ceiling | 90-95 | 825 | 0.9218 | 0.9176 | -0.0043 | 0.0472 |
| KXNBA3QSPREAD | no_ceiling | 95-98 | 45 | 0.9523 | 0.9111 | -0.0412 | 0.0447 |
| KXNBA3QTOTAL | no_ceiling | 85-90 | 315 | 0.8741 | 0.8444 | -0.0297 | 0.0406 |
| KXNBA3QTOTAL | no_ceiling | 90-95 | 415 | 0.9229 | 0.9060 | -0.0169 | 0.0426 |
| KXNBA3QTOTAL | no_ceiling | 95-98 | 42 | 0.9537 | 1.0000 | 0.0463 | 0.0479 |
| KXNBA3QTOTAL | yes_floor | 85-90 | 289 | 0.8747 | 0.8927 | 0.0180 | 0.0420 |
| KXNBA3QTOTAL | yes_floor | 90-95 | 401 | 0.9226 | 0.9177 | -0.0049 | 0.0420 |
| KXNBA3QTOTAL | yes_floor | 95-98 | 31 | 0.9552 | 0.9677 | 0.0126 | 0.0490 |
| KXNBA4Q | no_ceiling | 90-95 | 102 | 0.9433 | 0.9020 | -0.0413 | 0.0544 |
| KXNBA4Q | no_ceiling | 95-98 | 217 | 0.9527 | 0.9493 | -0.0034 | 0.0376 |
| KXNBA4QSPREAD | no_ceiling | 85-90 | 614 | 0.8729 | 0.8941 | 0.0212 | 0.0481 |
| KXNBA4QSPREAD | no_ceiling | 90-95 | 864 | 0.9240 | 0.9317 | 0.0077 | 0.0483 |
| KXNBA4QSPREAD | no_ceiling | 95-98 | 146 | 0.9556 | 0.9795 | 0.0239 | 0.0457 |
| KXNBA4QTOTAL | no_ceiling | 85-90 | 337 | 0.8748 | 0.8576 | -0.0172 | 0.0413 |
| KXNBA4QTOTAL | no_ceiling | 90-95 | 389 | 0.9210 | 0.9100 | -0.0110 | 0.0443 |
| KXNBA4QTOTAL | yes_floor | 85-90 | 296 | 0.8751 | 0.8818 | 0.0067 | 0.0451 |
| KXNBA4QTOTAL | yes_floor | 90-95 | 364 | 0.9206 | 0.9203 | -0.0003 | 0.0454 |
| KXNHL1PSPREAD | no_ceiling | 85-90 | 241 | 0.8774 | 0.8755 | -0.0019 | 0.0226 |
| KXNHL1PSPREAD | no_ceiling | 90-95 | 348 | 0.9177 | 0.8937 | -0.0241 | 0.0231 |
| KXNHL1PSPREAD | no_ceiling | 95-98 | 22 | 0.9577 | 0.9545 | -0.0032 | 0.0255 |
| KXNHL1PTOTAL | yes_floor | 85-90 | 106 | 0.8582 | 0.8491 | -0.0091 | 0.0201 |
| KXNHL2PSPREAD | no_ceiling | 85-90 | 317 | 0.8746 | 0.8612 | -0.0134 | 0.0261 |
| KXNHL2PSPREAD | no_ceiling | 90-95 | 222 | 0.9140 | 0.8874 | -0.0266 | 0.0249 |
| KXNHL2PTOTAL | yes_floor | 85-90 | 178 | 0.8875 | 0.9045 | 0.0170 | 0.0273 |
| KXNHL2PTOTAL | yes_floor | 90-95 | 157 | 0.9060 | 0.8535 | -0.0525 | 0.0317 |
| KXNHL3PSPREAD | no_ceiling | 85-90 | 268 | 0.8707 | 0.8769 | 0.0062 | 0.0278 |
| KXNHL3PSPREAD | no_ceiling | 90-95 | 80 | 0.9148 | 0.9125 | -0.0023 | 0.0269 |
| KXNHL3PTOTAL | yes_floor | 85-90 | 41 | 0.8926 | 0.9512 | 0.0587 | 0.0329 |
| KXNHL3PTOTAL | yes_floor | 90-95 | 294 | 0.9115 | 0.9150 | 0.0035 | 0.0300 |

## Period quote summary by series

| series | n_quotes | n_events | mean_spread | share_with_result |
|---|---|---|---|---|
| KXNBA1H | 982 | 328 | 0.0154 | 1.0000 |
| KXNBA1HSPREAD | 6227 | 328 | 0.0188 | 1.0000 |
| KXNBA1HTEAMTOTAL | 7207 | 328 | 0.0648 | 1.0000 |
| KXNBA1HTOTAL | 6229 | 328 | 0.0244 | 1.0000 |
| KXNBA1Q | 984 | 328 | 0.0170 | 1.0000 |
| KXNBA1QSPREAD | 4258 | 328 | 0.0214 | 1.0000 |
| KXNBA1QTOTAL | 4262 | 328 | 0.0220 | 1.0000 |
| KXNBA2H | 938 | 328 | 0.0591 | 1.0000 |
| KXNBA2HSPREAD | 6222 | 328 | 0.0523 | 1.0000 |
| KXNBA2HTOTAL | 6232 | 328 | 0.0663 | 1.0000 |
| KXNBA2Q | 981 | 328 | 0.0311 | 1.0000 |
| KXNBA2QSPREAD | 4253 | 328 | 0.0373 | 1.0000 |
| KXNBA2QTOTAL | 4262 | 328 | 0.0361 | 1.0000 |
| KXNBA3Q | 971 | 328 | 0.0409 | 1.0000 |
| KXNBA3QSPREAD | 4255 | 328 | 0.0423 | 1.0000 |
| KXNBA3QTOTAL | 4258 | 328 | 0.0404 | 1.0000 |
| KXNBA4Q | 975 | 328 | 0.0477 | 1.0000 |
| KXNBA4QSPREAD | 4235 | 328 | 0.0459 | 1.0000 |
| KXNBA4QTOTAL | 4250 | 328 | 0.0436 | 1.0000 |
| KXNHL1P | 1005 | 335 | 0.0164 | 1.0000 |
| KXNHL1PSPREAD | 670 | 335 | 0.0226 | 1.0000 |
| KXNHL1PTOTAL | 1005 | 335 | 0.0152 | 1.0000 |
| KXNHL2P | 1001 | 335 | 0.0233 | 1.0000 |
| KXNHL2PSPREAD | 669 | 335 | 0.0253 | 1.0000 |
| KXNHL2PTOTAL | 1004 | 335 | 0.0227 | 1.0000 |
| KXNHL3P | 997 | 335 | 0.0227 | 1.0000 |
| KXNHL3PSPREAD | 669 | 335 | 0.0280 | 1.0000 |
| KXNHL3PTOTAL | 1001 | 335 | 0.0253 | 1.0000 |

## Caveats

- Kalshi period lines are the strike with mid closest to 0.5 at the single recorded snapshot per ticker; full-game lines are the strike closest to 0.5 at the last pregame snapshot per event.
- Ratio SD includes 0.5/1.0 point line rounding and different snapshot timestamps between period and full snapshots.
- Empirical ratios use 2026-27 NBA quarter linescores from data/raw/nba_v2/summary (344 games).
- Period outcome calibration uses Kalshi settled results joined from mk_*.json; no ROI/EDGE claim.
